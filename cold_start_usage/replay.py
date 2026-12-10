"""Replay the projection model over past dates the live job missed (a backtest, never a ticket).

The live job logs odds, projections and venue quotes before each game. A day it didn't run
can only be rebuilt from what survives afterwards, and that is less:

- SportsGameOdds keeps finished games' box scores, but every per-book prop quote on a
  finished game was overwritten in-game (its lastUpdatedAt is after tip). The only pre-game
  line left is SportsGameOdds' own blended close, which this project doesn't use. So the
  sportsbooks' consensus can't be rebuilt.
- Kalshi keeps every settled market and its 1-minute bid/ask candles (public GETs, no key).

So the replay prices Kalshi against Kalshi: at the decision time (tip - DECISION_MIN) each
player's ladder of mids implies a mean, which stands in for the books' consensus in the live
rules (decision.evaluate_contract, unchanged): blend 20% of the way to the model, need EV of
at least tau on the blend AND a non-negative EV on the ladder's own fair price, skip tail
rungs, size with the same quarter-Kelly caps. Settled by Kalshi's result.

What the replay knows that the live job also knew at T-15m: who is active (here taken from
the box score: a rotation player missing from the game's box score is marked out; minutes
and stats are never used). What it assumes: the planned size was available at the top-of-book
ask (candles carry prices, not depth). Points, rebounds and assists only; Kalshi only.

Fetching is resumable: one JSON per date (SportsGameOdds) and per Kalshi event, under
data/replay/ (git-ignored).
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

from . import config
from .config import team_abbr
from .schedule import et_date

REPLAY_DIR = config.DATA_DIR / "replay"
SGO_DIR = REPLAY_DIR / "sgo"
KALSHI_DIR = REPLAY_DIR / "kalshi"
DECISION_MIN = 15                     # minutes before tip: the live job's last signal checkpoint
CANDLE_MINUTES = 45                   # candles fetched from tip - 45m to tip
REPLAY_STATS = ("points", "rebounds", "assists")
HEADERS = {"User-Agent": "cold-start-usage-research/1.0"}


def _dates(start: date, end: date):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


# --- SportsGameOdds: finished games (box scores, players, tips) -----------------------------
def fetch_sgo(start: date, end: date, client=None, out_dir: Path = SGO_DIR) -> int:
    """One events call per date (about one object per game). Odds are dropped: on a finished
    game they are in-game quotes."""
    from .pipeline import slate_params
    from .sgo_client import SGOClient
    client = client or SGOClient()
    out_dir.mkdir(parents=True, exist_ok=True)
    spent = 0
    for d in _dates(start, end):
        f = out_dir / f"{d.isoformat()}.json"
        if f.exists():
            continue
        params = slate_params(d)
        params.pop("bookmakerID", None)               # finished games match no bookmaker filter
        params.pop("oddsAvailable", None)
        res = client.events(params, max_objects=40, note=f"replay:{d.isoformat()}")
        spent += res.objects
        events = []
        for ev in res.events:
            if not (ev.get("status") or {}).get("finalized"):
                continue
            ev = dict(ev)
            ev["odds"] = {}
            events.append(ev)
        f.write_text(json.dumps(events))
        print(f"{d}: {len(events)} final games ({res.objects} objects)", flush=True)
    return spent


def load_sgo(d: date, out_dir: Path = SGO_DIR) -> list[dict]:
    f = out_dir / f"{d.isoformat()}.json"
    return json.loads(f.read_text()) if f.exists() else []


def game_info(ev: dict) -> dict:
    teams = ev.get("teams") or {}
    tip = pd.Timestamp(ev["status"]["startsAt"]).tz_convert("UTC").tz_localize(None).to_pydatetime()
    return {"event_id": ev["eventID"], "tip": tip, "date": et_date(tip),
            "away": team_abbr((teams.get("away") or {}).get("teamID")),
            "home": team_abbr((teams.get("home") or {}).get("teamID"))}


# --- Kalshi: settled ladders and their 1-minute candles ------------------------------------
class _Kalshi:
    def __init__(self, interval: float = 5.0):
        from .kalshi import BASE
        self.base, self.interval, self._last = BASE, interval, 0.0
        self.session = requests.Session()

    def get(self, path: str, params: dict, tries: int = 8) -> dict:
        delay = 60.0                                  # a 429 means a penalty window: sit it out
        for _ in range(tries):
            gap = time.monotonic() - self._last
            if gap < self.interval:
                time.sleep(self.interval - gap)
            self._last = time.monotonic()
            try:
                r = self.session.get(f"{self.base}{path}", params=params, headers=HEADERS, timeout=60)
            except requests.RequestException:
                time.sleep(delay)
                delay = min(delay * 2, 60)
                continue
            if r.status_code == 429 or r.status_code >= 500:
                print(f"  kalshi HTTP {r.status_code} on {path}; waiting {delay:.0f}s", flush=True)
                time.sleep(delay)
                delay = min(delay * 2, 240)
                continue
            if r.status_code == 404:
                return {}
            r.raise_for_status()
            return r.json()
        raise RuntimeError(f"Kalshi GET {path}: retries exhausted")  # caller logs and moves on

    def markets(self, event_ticker: str) -> list[dict]:
        """One event's markets (GET /events/{ticker} with its markets nested; [] if Kalshi has none)."""
        body = self.get(f"/events/{event_ticker}", {"with_nested_markets": "true"})
        return (body.get("event") or {}).get("markets") or body.get("markets") or []

    def settled(self, series: str, start: date, end: date) -> dict[str, list[dict]]:
        """event ticker -> its settled markets, for markets closing from `start` to `end` + 1 day
        (one paged listing per series instead of one request per game)."""
        lo = int(datetime.combine(start, datetime.min.time(), timezone.utc).timestamp())
        hi = int(datetime.combine(end + timedelta(days=2), datetime.min.time(), timezone.utc).timestamp())
        out: dict[str, list[dict]] = {}
        cursor = None
        for _ in range(200):
            body = self.get("/markets", {"series_ticker": series, "status": "settled", "min_close_ts": lo,
                                         "max_close_ts": hi, "limit": 1000, **({"cursor": cursor} if cursor else {})},
                            tries=3)
            for m in body.get("markets") or []:
                out.setdefault(m["event_ticker"], []).append({k: m.get(k) for k in MARKET_KEYS})
            cursor = body.get("cursor")
            if not cursor:
                break
        return out

    def candles(self, series: str, event_ticker: str, start: int, end: int) -> dict[str, list[dict]]:
        """ticker -> 1-minute candles, paging when the server shortens the window."""
        out: dict[str, list[dict]] = {}
        for _ in range(20):
            body = self.get(f"/series/{series}/events/{event_ticker}/candlesticks",
                            {"start_ts": start, "end_ts": end, "period_interval": 1})
            for t, cs in zip(body.get("market_tickers") or [], body.get("market_candlesticks") or []):
                out.setdefault(t, []).extend(cs or [])
            adj = body.get("adjusted_end_ts")
            if not adj or int(adj) >= end:
                break
            start = int(adj)
        return out


MARKET_KEYS = ("ticker", "event_ticker", "title", "yes_sub_title", "floor_strike", "strike_type", "result",
               "settlement_value_dollars", "occurrence_datetime", "expected_expiration_time", "close_time",
               "status", "volume_fp", "open_interest_fp")


def _slim(c: dict) -> dict:
    """A candle's end time and closing YES bid and ask: all the replay reads."""
    return {"end_period_ts": c.get("end_period_ts"),
            "yes_bid": {"close_dollars": (c.get("yes_bid") or {}).get("close_dollars")},
            "yes_ask": {"close_dollars": (c.get("yes_ask") or {}).get("close_dollars")}}


def fetch_kalshi(start: date, end: date, out_dir: Path = KALSHI_DIR, sgo_dir: Path = SGO_DIR,
                 wait_for_sgo: bool = False) -> int:
    """One JSON per Kalshi event (series x game): its settled markets (one listing per series)
    and their 1-minute candles from tip - CANDLE_MINUTES to tip (one request per event; the
    batch endpoint is rate limited much harder). An event that keeps failing is skipped and
    picked up by the next run."""
    from .kalshi import event_code
    k = _Kalshi()
    out_dir.mkdir(parents=True, exist_ok=True)
    listed = {}
    for stat in REPLAY_STATS:
        series = config.KALSHI_SERIES[stat]
        cache = out_dir / f"_settled_{series}_{start}_{end}.json"
        if not cache.exists():
            try:
                cache.write_text(json.dumps(k.settled(series, start, end)))
            except RuntimeError as exc:                # the listing is throttled hardest: go game by game
                print(f"  {series} listing unavailable ({exc}); reading its events one by one", flush=True)
                continue
        listed.update(json.loads(cache.read_text()))
    print(f"{len(listed)} settled Kalshi events listed", flush=True)
    n = 0
    for d in _dates(start, end):
        f = sgo_dir / f"{d.isoformat()}.json"
        while wait_for_sgo and not f.exists():
            time.sleep(15)
        for ev in load_sgo(d, sgo_dir):
            g = game_info(ev)
            tip = int(g["tip"].replace(tzinfo=timezone.utc).timestamp())
            for stat in REPLAY_STATS:
                series = config.KALSHI_SERIES[stat]
                ticker = f"{series}-{event_code(g['date'], g['away'], g['home'])}"
                path = out_dir / f"{ticker}.json"
                if path.exists():
                    continue
                try:
                    markets = listed.get(ticker)
                    if markets is None:
                        markets = [{k_: m.get(k_) for k_ in MARKET_KEYS} for m in k.markets(ticker)]
                    raw = k.candles(series, ticker, tip - CANDLE_MINUTES * 60, tip) if markets else {}
                except RuntimeError as exc:
                    print(f"  skipped {ticker}: {exc}", flush=True)
                    continue
                candles = {t: [_slim(c) for c in cs] for t, cs in raw.items()}
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps({"event_id": g["event_id"], "tip": g["tip"].isoformat(),
                                           "markets": markets, "candles": candles}))
                tmp.replace(path)                          # never a half-written file
                n += 1
        print(f"{d}: kalshi done", flush=True)
    return n



# --- Rebuild: events, rosters and box scores in a fresh replay DB --------------------------
def build_db(storage, start: date, end: date, sgo_dir: Path = SGO_DIR) -> int:
    """Every finished game from `start` to `end`: its event row and listed players (stamped
    6 hours before tip, so a projection at T-20m sees them) and its box score."""
    from .boxscores import store_box_scores
    from .ingest import store_snapshot
    n = 0
    for d in _dates(start, end):
        events = load_sgo(d, sgo_dir)
        for ev in events:
            g = game_info(ev)
            store_snapshot(storage, [ev], g["tip"] - timedelta(hours=6), "replay")
            n += 1
        store_box_scores(storage, events, datetime.combine(d, datetime.min.time()), source="replay")
    return n


def mark_inactive(storage, event_id: str, tip: datetime, box_hist: pd.DataFrame, teams: tuple[str, str]) -> list[str]:
    """Players known inactive at T-15m: listed for the game but without a line in its box score,
    or a regular (20+ mpg over his team's last 10 games) missing from the game entirely. Logged
    as status 'out' on the event's roster, which the rolling model reads as out_ids. Minutes and
    stats of this game are never read."""
    this = storage.query("SELECT player_id, player_name, team, played FROM box_scores WHERE event_id = ?",
                         [event_id])
    played = set(this[this.played].player_id)
    listed = set(this.player_id)
    out = []
    for team in teams:
        mine = box_hist[box_hist.team == team] if len(box_hist) else box_hist
        if not len(mine):
            continue
        games = mine.drop_duplicates("event_id").sort_values("starts_at", ascending=False).event_id.head(10)
        part = mine[mine.event_id.isin(set(games))]
        mpg = part.groupby("player_id").minutes.sum() / max(1, len(games))
        names = part.drop_duplicates("player_id").set_index("player_id").player_name
        for pid, m in mpg.items():
            if pid in played:
                continue
            if pid in listed or m >= 20:
                out.append({"ts": tip - timedelta(hours=6) + timedelta(seconds=1), "event_id": event_id,
                            "player_id": pid, "team_id": None, "team_abbr": team,
                            "name": names.get(pid), "status": "out"})
    if out:
        storage.append("event_players", out)
    return [r["player_id"] for r in out]


def project_dates(storage, start: date, end: date, scen_dir: Path) -> list[str]:
    """Rolling projections for every game, as of 20 minutes before its tip, with each team's
    rotation built from box scores before that date (a hand-built report for the day wins)."""
    from . import autorotation
    from .features import history
    from .pipeline import events_on, run_projections
    from .usage_model import load_players
    players = load_players()
    notes = []
    for d in _dates(start, end):
        ev = events_on(storage, d)
        if ev.empty:
            continue
        box, _ = history(storage, ev.starts_at.min())
        choice, _ = autorotation.choose(box, sorted(set(ev.away_abbr) | set(ev.home_abbr)), d,
                                        scenarios_dir=scen_dir, players=players)
        for e in ev.itertuples():
            tip = pd.Timestamp(e.starts_at).to_pydatetime()
            mark_inactive(storage, e.event_id, tip, box, (e.away_abbr, e.home_abbr))
            try:
                run_projections(storage, d, tip - timedelta(minutes=DECISION_MIN + 5), choice, players=players,
                                scenarios_dir=scen_dir, event_ids={e.event_id}, source="rolling")
            except Exception as exc:                 # one game's bad input never stops the others
                notes.append(f"{d} {e.away_abbr}@{e.home_abbr}: {type(exc).__name__}: {exc}")
        print(f"{d}: projected {len(ev)} games", flush=True)
    return notes


# --- Kalshi books at the decision time ----------------------------------------------------
def _f(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if 0 < v < 1 else None


def book_at(candles: list[dict], ts: int) -> tuple[float | None, float | None]:
    """(YES bid, YES ask) as of `ts`: the last 1-minute candle ending at or before it."""
    best = None
    for c in candles:
        end = int(c.get("end_period_ts") or 0)
        if end <= ts and (best is None or end > int(best["end_period_ts"])):
            best = c
    if best is None:
        return None, None
    return _f((best.get("yes_bid") or {}).get("close_dollars")), _f((best.get("yes_ask") or {}).get("close_dollars"))


def game_quotes(g: dict, decision: datetime, kalshi_dir: Path = KALSHI_DIR) -> pd.DataFrame:
    """Every Kalshi rung of the game with its book at the decision time and at tip, and its
    settlement."""
    from .kalshi import event_code, parse_markets
    rows = []
    t_dec = int(decision.replace(tzinfo=timezone.utc).timestamp())
    t_tip = int(g["tip"].replace(tzinfo=timezone.utc).timestamp())
    for stat in REPLAY_STATS:
        f = kalshi_dir / f"{config.KALSHI_SERIES[stat]}-{event_code(g['date'], g['away'], g['home'])}.json"
        if not f.exists():
            continue
        body = json.loads(f.read_text())
        if not body["markets"]:
            continue
        df = parse_markets(body["markets"])
        settle = {m["ticker"]: (m.get("result"), _num(m.get("settlement_value_dollars"))) for m in body["markets"]}
        for r in df.to_dict("records"):
            cs = body["candles"].get(r["ticker"]) or []
            bid, ask = book_at(cs, t_dec)
            cbid, cask = book_at(cs, t_tip - 60)
            result, value = settle.get(r["ticker"], (None, None))
            if value is None and result in ("yes", "no"):
                value = 1.0 if result == "yes" else 0.0
            rows.append({**r, "venue": "kalshi", "fee_rate": None, "quote_ts": decision,
                         "yes_bid": bid, "yes_ask": ask,
                         "no_bid": None if ask is None else round(1 - ask, 4),
                         "no_ask": None if bid is None else round(1 - bid, 4),
                         "yes_ask_size": ASSUMED_DEPTH, "no_ask_size": ASSUMED_DEPTH,
                         "close_mid": None if cbid is None or cask is None else (cbid + cask) / 2,
                         "result": result, "settle_yes": value})
    return pd.DataFrame(rows)


def _num(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


ASSUMED_DEPTH = 500.0                 # contracts at the top ask: candles carry no depth


def ladder_mean(stat: str, rungs: pd.DataFrame) -> float | None:
    """The mean whose model P(YES) best fits the ladder's mids (least squares over rungs with a
    two-sided book no wider than 10c and a mid between 3% and 97%); None under two such rungs."""
    from .distributions import side_p
    ok = rungs[rungs.yes_bid.notna() & rungs.yes_ask.notna()]
    ok = ok[(ok.yes_ask - ok.yes_bid <= 0.10 + 1e-9)]
    mids = (ok.yes_bid + ok.yes_ask) / 2
    ok = ok[(mids >= 0.03) & (mids <= 0.97)]
    if len(ok) < 2:
        return None
    lines, target = ok.line.astype(float).tolist(), ((ok.yes_bid + ok.yes_ask) / 2).tolist()

    def err(m: float) -> float:
        return sum((side_p(stat, m, ln, "YES") - t) ** 2 for ln, t in zip(lines, target))
    lo, hi = 0.3, max(lines) + 15
    grid = [lo + i * (hi - lo) / 200 for i in range(201)]
    m = min(grid, key=err)
    step = (hi - lo) / 200
    for _ in range(30):                                   # golden-section polish around the grid best
        a, b = m - step, m + step
        c1, c2 = b - 0.618 * (b - a), a + 0.618 * (b - a)
        if err(c1) < err(c2):
            m, step = (a + c2) / 2, (c2 - a) / 2
        else:
            m, step = (c1 + b) / 2, (b - c1) / 2
    return max(m, 0.05)


# --- Decide, size, settle -----------------------------------------------------------------
def replay_game(storage, g: dict, prior, bankroll: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(decision rows for every rung side, one accuracy row per player-stat) for one game."""
    from types import SimpleNamespace

    from .decision import Context, evaluate_contract, pick_per_group, robust_p, size_positions
    from .pipeline import latest_projections
    from .venues import roster_keys
    decision = g["tip"] - timedelta(minutes=DECISION_MIN)
    quotes = game_quotes(g, decision)
    if quotes.empty:
        return pd.DataFrame(), pd.DataFrame()
    roster = storage.query("""SELECT player_id, name, team_abbr, status FROM (
        SELECT *, row_number() OVER (PARTITION BY player_id ORDER BY ts DESC) rn
        FROM event_players WHERE event_id = ? AND ts <= ?) WHERE rn = 1""", [g["event_id"], decision])
    by_key, dupes = roster_keys(roster)
    projs = {(p.player_id, p.stat): p for p in latest_projections(storage, g["event_id"], decision).itertuples()}
    box = storage.query("SELECT player_id, played, pts, reb, ast FROM box_scores WHERE event_id = ?",
                        [g["event_id"]]).set_index("player_id")
    game = f"{g['away']} @ {g['home']}"
    rows, acc = [], []
    for (key, stat), rungs in quotes[quotes.parse_error.isna()].groupby(["key", "stat"]):
        r = by_key.get(key)
        team_ok = r is not None and rungs.team.iloc[0] in (None, r.team_abbr)
        pid = r.player_id if team_ok and key not in dupes else None
        m_k = ladder_mean(stat, rungs)
        p = projs.get((pid, stat))
        model = None if p is None or pd.isna(p.mean) else float(p.mean)
        cons = None if m_k is None else SimpleNamespace(
            mean=m_k, line=float(rungs.line.iloc[(rungs.line - m_k).abs().argmin()]), n_books=3,
            snapshot_ts=decision, abstain_reason=None, stat=stat, p_over=None)
        actual = None
        if pid in box.index and bool(box.loc[pid, "played"]):
            actual = _num(box.loc[pid, {"points": "pts", "rebounds": "reb", "assists": "ast"}[stat]])
        if pid is not None:
            acc.append({"date": g["date"], "event_id": g["event_id"], "game": game, "player_id": pid,
                        "player": rungs.player.iloc[0], "stat": stat, "model_mean": model, "kalshi_mean": m_k,
                        "actual": actual})
        ctx = Context(now=decision, tip=g["tip"], event_id=g["event_id"], game=game, player_id=pid, stat=stat,
                      status=None if r is None or pd.isna(r.status) else str(r.status).lower(),
                      consensus=cons, model_mean=model, projection_ts=None if p is None else p.ts,
                      model_version=None if p is None else p.model_version)
        for q in rungs.to_dict("records"):
            for side in ("YES", "NO"):
                row = evaluate_contract(q, side, ctx, tag="replay")
                p_model = None
                if model is not None and q.get("line") is not None:
                    p_model, _ = robust_p(model, float(q["line"]), side, stat=stat)
                row.update(date=g["date"], p_model=p_model, close_mid=q["close_mid"],
                           settle_yes=q["settle_yes"], result=q["result"], actual=actual,
                           kalshi_mean=m_k)
                rows.append(row)
    df = pd.DataFrame(rows)
    if df.empty:
        return df, pd.DataFrame(acc)
    df = size_positions(pick_per_group(df, prior.filled), bankroll, prior)
    for t in df[(df.decision == "actionable") & (_stake(df) > 0)].itertuples():
        frac = float(t.stake_usd) / bankroll
        prior.slate += frac
        prior.game[t.event_id] = prior.game.get(t.event_id, 0.0) + frac
        grp = (t.event_id, t.player_id)
        prior.group[grp] = prior.group.get(grp, 0.0) + frac
    return df, pd.DataFrame(acc)


def _stake(df: pd.DataFrame) -> pd.Series:
    return pd.to_numeric(df.stake_usd, errors="coerce").fillna(0.0)


def settle(rows: pd.DataFrame) -> pd.DataFrame:
    """Payout per contract (YES: the settlement value; NO: 1 - it) and P&L at the all-in cost."""
    out = rows.copy()
    v = out.settle_yes.astype(float)
    out["payout"] = v.where(out.side == "YES", 1 - v)
    out["won"] = out.payout > 0.5
    out["pnl_usd"] = out.contracts.astype(float) * out.payout - out.stake_usd.astype(float)
    mid = out.close_mid.astype(float)
    out["clv"] = mid.where(out.side == "YES", 1 - mid) - out.ask.astype(float)
    return out


def run(start: date, end: date, history_start: date = config.SEASON_OPENER, bankroll: float = 5000.0,
        db_path: Path | None = None, out_dir: Path = REPLAY_DIR) -> dict:
    """Rebuild, project and replay `start`..`end`. Returns the decision rows, the tickets and the
    accuracy rows (also written under data/replay/)."""
    import shutil

    from .decision import Exposure
    from .pipeline import events_on
    from .storage import Storage
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = db_path or out_dir / "replay.duckdb"
    for p in (db_path, Path(str(db_path) + ".wal")):
        if p.exists():
            p.unlink()
    scen_dir = out_dir / "scenarios"
    if scen_dir.exists():
        shutil.rmtree(scen_dir)
    shutil.copytree(config.SCENARIOS_DIR, scen_dir)
    storage = Storage(db_path)
    try:
        n = build_db(storage, history_start, end)
        print(f"{n} games stored", flush=True)
        notes = project_dates(storage, start, end, scen_dir)
        all_rows, all_acc = [], []
        for d in _dates(start, end):
            prior = Exposure()
            for e in events_on(storage, d).itertuples():
                g = {"event_id": e.event_id, "tip": pd.Timestamp(e.starts_at).to_pydatetime(), "date": d,
                     "away": e.away_abbr, "home": e.home_abbr}
                rows, acc = replay_game(storage, g, prior, bankroll)
                all_rows.append(rows)
                all_acc.append(acc)
            print(f"{d}: replayed", flush=True)
    finally:
        storage.close()
    rows = pd.concat([r for r in all_rows if len(r)], ignore_index=True)
    acc = pd.concat([a for a in all_acc if len(a)], ignore_index=True)
    picked = rows[(rows.decision == "actionable") & (_stake(rows) > 0)]
    unsettled = picked[picked.settle_yes.isna()]
    if len(unsettled):
        notes.append(f"{len(unsettled)} ticket(s) on contracts Kalshi hasn't settled: left out")
    tickets = settle(picked[picked.settle_yes.notna()])
    rows.to_pickle(out_dir / "rows.pkl")
    acc.to_csv(out_dir / "accuracy.csv", index=False)
    tickets.to_csv(out_dir / "tickets.csv", index=False)
    return {"rows": rows, "tickets": tickets, "accuracy": acc, "notes": notes}


# --- The model alone: what it would have bought without a market anchor --------------------
STRUCTURAL = ("unmatched name", "player listed", "unparsed", "after tip", "no ask", "no tip time")


def model_only(rows: pd.DataFrame, bankroll: float = 5000.0) -> pd.DataFrame:
    """Tickets from the projection alone: P(side) under the model (the lower of the two
    dispersion models) minus the all-in cost at the ask, at least the live tau, under the live
    15pp sanity cap, asks between 5c and 95c, one pick per player-stat, sized with the live
    quarter-Kelly caps game by game. The live rules refuse these ("model-only value")."""
    from .decision import Exposure, pick_per_group, size_positions, tau_for
    from .fees import fee_per_contract
    r = rows[rows.p_model.notna() & rows.ask.notna() & rows.player_id.notna() & rows.settle_yes.notna()].copy()
    r = r[~r.reason.fillna("").str.startswith(STRUCTURAL)]
    r = r[(r.ask >= 0.05) & (r.ask <= 0.95)]
    r["cost"] = [a + fee_per_contract("kalshi", config.PLANNED_CONTRACTS, a) for a in r.ask]
    r["tau"] = [tau_for("kalshi", 3, s) for s in r.stat]
    r["ev_model"] = r.p_model - r.cost
    ok = (r.ev_model >= r.tau) & (r.ev_model <= config.MAX_CREDIBLE_EDGE)
    r["decision"] = ok.map({True: "actionable", False: "abstain"})
    r["reason"] = "model only"
    r = r[ok].copy()
    if r.empty:
        return r
    r = r.assign(ev_blend=r.ev_model, p_blend=r.p_model, p_market=r.p_model, ev_market=r.ev_model,
                 size_at_edge=ASSUMED_DEPTH, ladder="", max_price=None, kelly=None, stake_frac=None,
                 contracts=None, stake_usd=None)
    out = []
    for d, day in r.groupby("date", sort=True):
        prior = Exposure()
        for _, game in day.sort_values("tip_ts").groupby("event_id", sort=False):
            g = size_positions(pick_per_group(game), bankroll, prior)
            g = g[(g.decision == "actionable") & (_stake(g) > 0)]
            for t in g.itertuples():
                frac = float(t.stake_usd) / bankroll
                prior.slate += frac
                prior.game[t.event_id] = prior.game.get(t.event_id, 0.0) + frac
                prior.group[(t.event_id, t.player_id)] = prior.group.get((t.event_id, t.player_id), 0.0) + frac
            out.append(g)
    return settle(pd.concat(out, ignore_index=True)) if out else r.iloc[0:0]


# --- Report ---------------------------------------------------------------------------------
def _money(x: float) -> str:
    return f"{'-' if x < 0 else '+'}${abs(x):,.2f}"


def _record(t: pd.DataFrame) -> dict:
    if t.empty:
        return {"tickets": 0, "won": 0, "expected": 0.0, "staked": 0.0, "pnl": 0.0, "yield": float("nan"),
                "clv": float("nan")}
    p = t.p_blend.astype(float)
    return {"tickets": len(t), "won": int(t.won.sum()), "expected": float(p.sum()),
            "staked": float(t.stake_usd.astype(float).sum()), "pnl": float(t.pnl_usd.sum()),
            "yield": float(t.pnl_usd.sum() / t.stake_usd.astype(float).sum()),
            "clv": float(100 * t.clv.astype(float).mean())}


def _record_table(t: pd.DataFrame, by: str | None, label: str) -> list[str]:
    lines = [f"| {label} | Tickets | Won (expected) | Staked | P&L | Yield | CLV |", "|---|---|---|---|---|---|---|"]
    if by == "week":                                     # calendar order, not alphabetical
        t = t.sort_values("date")
    groups = [("All", t)] + ([] if by is None else
                             [(str(k), g) for k, g in t.groupby(by, sort=by != "week", observed=True)])
    for name, g in groups:
        r = _record(g)
        if not r["tickets"]:
            lines.append(f"| {name} | 0 | | | | | |")
            continue
        staked = f"${r['staked']:,.0f}" if r["staked"] >= 100 else f"${r['staked']:,.2f}"
        lines.append(f"| {name} | {r['tickets']} | {r['won']} ({r['expected']:.1f}) | {staked} | "
                     f"{_money(r['pnl'])} | {100 * r['yield']:+.1f}% | {r['clv']:+.1f}c |")
    return lines


def _week(dates: pd.Series) -> pd.Series:
    """'Nov 2-8' labels for the Monday-to-Sunday week of each date."""
    d = pd.to_datetime(dates)
    mon = d - pd.to_timedelta(d.dt.weekday, unit="D")
    sun = mon + pd.Timedelta(days=6)
    return [f"{a:%b} {a.day}-{b.day}" if a.month == b.month else f"{a:%b} {a.day}-{b:%b} {b.day}"
            for a, b in zip(mon, sun)]


def _yield_interval(t: pd.DataFrame, reps: int = 2000, seed: int = 7) -> tuple[float, float]:
    """Bootstrap the yield over game days (a slate's bets are correlated, so resample days)."""
    import numpy as np
    days = t.groupby("date").agg(pnl=("pnl_usd", "sum"), staked=("stake_usd", lambda x: x.astype(float).sum()))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(days), size=(reps, len(days)))
    ys = days.pnl.to_numpy()[idx].sum(1) / days.staked.to_numpy()[idx].sum(1)
    return float(np.quantile(ys, 0.025)), float(np.quantile(ys, 0.975))


def _brier_logloss(p: pd.Series, y: pd.Series) -> tuple[float, float]:
    import numpy as np
    p = p.clip(0.01, 0.99)
    return float(((p - y) ** 2).mean()), float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def live_comparison(tickets: pd.DataFrame, solo: pd.DataFrame, start: date, end: date,
                    ledger: Path | None = None) -> list[str]:
    """The paper record in bets/ledger.csv (logged before tip, books as the anchor) beside the
    replay on the same dates, and how many of the live contracts the replay also picked."""
    ledger = ledger or config.REPO_DIR / "bets" / "ledger.csv"
    if not ledger.exists():
        return []
    live = pd.read_csv(ledger)
    live["date"] = pd.to_datetime(live.date_et).dt.date
    live = live[(live.date >= start) & (live.date <= end) & live.settlement_value.notna()]
    if live.empty:
        return []
    staked = live.suggested_stake_usd.astype(float).sum()
    pnl = live.pnl_suggested_usd.astype(float).sum()
    out = ["## Check against the live paper record", "",
           "These dates have a real paper record in `bets/ledger.csv`, logged before tip with the sportsbooks' "
           "consensus as the anchor and the hand-built rotations of the day (which the replay also uses).", "",
           "| | Tickets | Won (expected) | Staked | P&L | Yield |", "|---|---|---|---|---|---|",
           f"| Live paper record | {len(live)} | {int((live.outcome == 'won').sum())} ({live.p_blend.astype(float).sum():.1f}) | "
           f"${staked:,.0f} | {_money(pnl)} | {100 * pnl / staked:+.1f}% |"]
    for name, t in (("Replay, live rules on Kalshi", tickets), ("Replay, model alone", solo)):
        r = _record(t)
        if r["tickets"]:
            out.append(f"| {name} | {r['tickets']} | {r['won']} ({r['expected']:.1f}) | ${r['staked']:,.0f} | "
                       f"{_money(r['pnl'])} | {100 * r['yield']:+.1f}% |")
    keys = set(zip(live.ticker, live.side.str.upper()))
    if len(tickets):
        both = sum(1 for k in zip(tickets.ticker, tickets.side) if k in keys)
        out += ["", f"{both} of the replay's {len(tickets)} live-rule tickets are contracts the live job also "
                f"ticketed (same contract and side; {len(keys)} live contracts in all)."]
    return out + [""]


def report(rows: pd.DataFrame, tickets: pd.DataFrame, acc: pd.DataFrame, solo: pd.DataFrame,
           start: date, end: date, title: str | None = None, intro: str | None = None,
           extra: list[str] | None = None) -> str:
    from .decision import blend
    from .distributions import side_p
    acc = acc[acc.model_mean.notna() & acc.kalshi_mean.notna() & acc.actual.notna()].copy()
    acc["blend_mean"] = [blend(m, k, stat=s)[0] for m, k, s in zip(acc.model_mean, acc.kalshi_mean, acc.stat)]
    games = rows.event_id.nunique()
    out = [title or f"# NBA replay, {start:%b %-d} to {end:%b %-d}", "",
           intro or ("A backtest of the projection model on the dates the live job missed. Nothing here was "
                     "logged before the games: it is rebuilt afterwards from SportsGameOdds box scores and "
                     "Kalshi's public price history, and it is kept apart from the paper record in `bets/`."), "",
           f"**Coverage:** {rows.date.nunique()} game days, {games} games, {acc.player_id.nunique()} players, "
           f"{rows.ticker.nunique():,} Kalshi contracts (points, rebounds, assists) priced "
           f"{DECISION_MIN} minutes before tip.", ""]

    out += ["## 1. Projection accuracy: the model against Kalshi's own price", "",
            "Each player's Kalshi ladder 15 minutes before tip implies a mean; the model's projection was made "
            "from box scores before that date. Mean absolute error against what the player actually did "
            "(players who played).", "",
            "| Stat | Player-games | Model MAE | Kalshi MAE | Blend MAE (20% model) | Model closer | Model bias | "
            "Signal in the disagreement |",
            "|---|---|---|---|---|---|---|---|"]
    for stat in REPLAY_STATS:
        a = acc[acc.stat == stat]
        if a.empty:
            continue
        em, ek, eb = (a.model_mean - a.actual).abs(), (a.kalshi_mean - a.actual).abs(), (a.blend_mean - a.actual).abs()
        closer = ((a.model_mean - a.actual).abs() < (a.kalshi_mean - a.actual).abs()).mean()
        signal = (a.model_mean - a.kalshi_mean).corr(a.actual - a.kalshi_mean)
        out.append(f"| {stat.title()} | {len(a):,} | {em.mean():.2f} | {ek.mean():.2f} | {eb.mean():.2f} | "
                   f"{100 * closer:.0f}% | {(a.model_mean - a.actual).mean():+.2f} | {signal:+.2f} |")
    out += ["", "*Signal in the disagreement*: the correlation between how far the model sat from Kalshi and how "
            "far the player then landed from Kalshi, in the same direction. Zero means the model's disagreement "
            "carried no information the price didn't already have.", ""]

    cal = rows[(rows.side == "YES") & rows.p_model.notna() & rows.bid.notna() & rows.ask.notna()
               & rows.result.isin(["yes", "no"]) & rows.kalshi_mean.notna()].copy()
    cal = cal[(cal.ask - cal.bid <= 0.10 + 1e-9)]
    cal["mid"] = (cal.bid + cal.ask) / 2
    cal = cal[(cal.mid >= 0.03) & (cal.mid <= 0.97)]
    if len(cal):
        y = (cal.result == "yes").astype(float)
        cal["p_center"] = [side_p(s, m, float(ln), "YES") if pd.notna(m) else None
                           for s, m, ln in zip(cal.stat, cal.model_mean, cal.line)]
        cal["p_blend_c"] = [side_p(s, blend(m, k, stat=s)[0], float(ln), "YES")
                            for s, m, k, ln in zip(cal.stat, cal.model_mean, cal.kalshi_mean, cal.line)]
        out += ["Every two-sided rung (spread 10c or less, mid 3-97%), as a probability of YES. Lower is better.", "",
                "| Forecast | Rungs | Brier | Log loss |", "|---|---|---|---|"]
        for name, col in (("Kalshi mid", "mid"), ("Model", "p_center"), ("Blend (20% model)", "p_blend_c")):
            b, ll = _brier_logloss(cal[col].astype(float), y)
            out.append(f"| {name} | {len(cal):,} | {b:.4f} | {ll:.4f} |")
        out.append("")

    out += ["## 2. The live rules, with Kalshi standing in for the sportsbooks", "",
            "The live job's rules unchanged (decision.py): the blend must clear the fee-adjusted ask by at least "
            "4pp (6pp rebounds), the market's own fair price must not be below the ask, tail rungs are skipped, "
            "quarter Kelly with the 0.5% / 1.5% / 3% caps on a $5,000 bankroll. The market here is the Kalshi "
            "ladder's implied mean, since the books' pre-game lines can't be rebuilt.", ""]
    out += _record_table(tickets, "stat", "Stat") + [""]
    if len(tickets):
        out += _record_table(tickets.assign(week=_week(tickets.date)), "week", "Week") + [""]
    if len(tickets) >= 10:
        lo, hi = _yield_interval(tickets)
        out += [f"95% interval for the yield, resampling whole game days: {100 * lo:+.0f}% to {100 * hi:+.0f}%.", ""]
    if len(tickets):
        out += ["| Date | Game | Contract | Ask | Contracts | Stake | Model | Kalshi | Result | P&L |",
                "|---|---|---|---|---|---|---|---|---|---|"]
        for t in tickets.sort_values(["date", "tip_ts"]).itertuples():
            out.append(f"| {t.date} | {t.game} | {t.player} {t.contract} | {100 * t.ask:.0f}c | {t.contracts:g} | "
                       f"${t.stake_usd:,.2f} | {t.model_mean:.1f} | {t.kalshi_mean:.1f} | "
                       f"{'won' if t.won else 'lost'} | {_money(t.pnl_usd)} |")
        out.append("")

    out += ["## 3. The model alone against Kalshi's asks", "",
            "What the projection would have bought with no market anchor: its own probability at least the "
            "live edge above the all-in ask, one pick per player and stat, same sizing caps. The live rules "
            "refuse these (\"model-only value\"); this measures whether that refusal was right.", ""]
    out += _record_table(solo, "stat", "Stat") + [""]
    if len(solo):
        solo = solo.copy()
        solo["edge"] = pd.cut(solo.ev_model.astype(float), [0, 0.06, 0.09, 0.12, 0.151],
                              labels=["4-6pp", "6-9pp", "9-12pp", "12-15pp"])
        out += _record_table(solo, "edge", "Model edge") + [""]
        out += _record_table(solo.assign(week=_week(solo.date)), "week", "Week") + [""]
        lo, hi = _yield_interval(solo)
        out += [f"95% interval for the yield, resampling whole game days: {100 * lo:+.0f}% to {100 * hi:+.0f}%.", ""]

    out += extra or []
    out += ["## Method and limits", "",
            "- **Rebuilt after the fact.** Projections use only box scores from earlier dates; Kalshi prices are "
            f"the last 1-minute candle at or before tip - {DECISION_MIN}m; results are Kalshi's settlements "
            "(a player who never checked in settles at Kalshi's fair price).",
            "- **Who played is known.** A rotation player missing from the game's box score is treated as out, "
            "as the injury report would have said by T-15m. Nothing else from the game is read.",
            "- **No sportsbook consensus.** SportsGameOdds overwrites finished games' per-book quotes with "
            "in-game ones; only its own blended close survives, which this project doesn't use.",
            "- **Not the live strategy.** With Kalshi's own ladder as the anchor, the same rules pick mostly "
            "different contracts from the ones the live job picked with the sportsbooks. "
            "`docs/REPLAY_OCTOBER.md` puts the two side by side on dates with a live record.",
            "- **Fills are assumed.** Candles carry prices, not depth: each ticket assumes its size was "
            "available at the top ask. Stakes are at most $25; the live tickets in October found a median of "
            "166 contracts at or under their limit.",
            "- **Correlated sample.** Bets on one slate share news and minutes; treat these as a few dozen "
            "independent days, not hundreds of independent bets.", "",
            f"Reproduce: `python -m cold_start_usage.cli replay --start {start} --end {end}`. Tickets, "
            "decision rows and the accuracy table are written under `data/replay/` (git-ignored)."]
    return "\n".join(out) + "\n"


def replay(start: date, end: date, fetch: bool = True, rerun: bool = True, docs: bool = False,
           out_dir: Path = REPLAY_DIR, doc_name: str = "REPLAY.md") -> str:
    """Fetch what's missing, replay, and write the report (data/replay/REPLAY.md; with `docs`,
    also docs/REPLAY.md). Returns the report."""
    if fetch:
        print(f"SportsGameOdds objects spent: {fetch_sgo(config.SEASON_OPENER, end)}", flush=True)
        print(f"Kalshi events written: {fetch_kalshi(start, end)}", flush=True)
    if rerun:
        out = run(start, end, out_dir=out_dir)
        for n in out["notes"][:20]:
            print("note:", n)
        rows, tickets, acc = out["rows"], out["tickets"], out["accuracy"]
    else:
        rows = pd.read_pickle(out_dir / "rows.pkl")
        f = out_dir / "tickets.csv"
        tickets = pd.read_csv(f) if f.stat().st_size > 1 else pd.DataFrame()
        acc = pd.read_csv(out_dir / "accuracy.csv")
    solo = model_only(rows)
    solo.to_csv(out_dir / "model_only.csv", index=False)
    title = intro = None
    extra = live_comparison(tickets, solo, start, end)
    if extra:
        title = f"# NBA replay, {start:%b %-d} to {end:%b %-d}: a check against the paper record"
        intro = ("The same replay run on dates the live job did cover, to see how far a rebuilt-afterwards "
                 "backtest sits from what was logged before tip. A backtest, kept apart from `bets/`.")
    md = report(rows, tickets, acc, solo, start, end, title=title, intro=intro, extra=extra)
    (out_dir / doc_name).write_text(md)
    if docs:
        (config.REPO_DIR / "docs" / doc_name).write_text(md)
    return md


if __name__ == "__main__":
    mode, a, b = sys.argv[1], date.fromisoformat(sys.argv[2]), date.fromisoformat(sys.argv[3])
    if mode == "sgo":
        print(f"objects spent: {fetch_sgo(a, b)}")
    elif mode == "kalshi":
        print(f"events written: {fetch_kalshi(a, b, wait_for_sgo=True)}")
    elif mode in ("run", "report"):
        print(replay(a, b, fetch=False, rerun=mode == "run"))
