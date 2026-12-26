"""Data for the prop research dashboard (prop_dashboard/index.html), from our own reads only.

- Slate and every allowlisted sportsbook's player-prop quotes: SportsGameOdds per-book
  quotes (its precomputed fair or consensus fields are never read; sgo_client drops them).
- Kalshi and Polymarket US: public GETs (venues.live_fetchers). Their prices are shown as
  American odds of the all-in cost: the ask plus the taker fee per contract.
- Hit rates and game logs: box scores from SportsGameOdds results, cached by `cli replay`
  in data/replay/sgo/ (one file per date).
- Matchup context: Court AI facts that Claude saves to data/propdash/matchup_<date>.json.
  Court AI prices never enter any number here.
- Line history: our own snapshots. Every fetch appends one file under
  data/propdash/snapshots/<date>/ and nothing is rewritten, so the history only starts
  with our first read of the day.

Fair prices for positive EV are the no-vig price of the OTHER sportsbooks posting both
sides of the same line (power devig, config.BOOK_WEIGHTS), so a book is never compared
with itself. Arbitrage and middles use the best fresh price per book, line and side.
Research only: nothing here places or routes an order anywhere.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from . import config
from .boxscores import box_score_rows
from .ingest import player_rows, quote_rows
from .odds_math import american_to_decimal, no_vig_two_way, prob_to_american
from .schedule import et_date
from .storage import to_naive_utc, utcnow

OUT_DIR = config.DATA_DIR / "propdash"
INJURY_STATUSES = ("Out", "Doubtful", "Questionable", "Probable")
INJURY_MIN_MPG = 20.0
SNAP_DIR = OUT_DIR / "snapshots"
BOX_DIR = config.DATA_DIR / "replay" / "sgo"
TEMPLATE = config.REPO_DIR / "prop_dashboard" / "index.html"
PAGE = OUT_DIR / "index.html"

MARKETS = {"points": "Points", "rebounds": "Rebounds", "assists": "Assists", "threes": "Threes made",
           "steals": "Steals", "blocks": "Blocks", "turnovers": "Turnovers", "pra": "Pts+Reb+Ast",
           "pr": "Pts+Reb", "pa": "Pts+Ast", "ra": "Reb+Ast", "stocks": "Steals+Blocks"}
BOX_COL = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "fg3m",
           "steals": "stl", "blocks": "blk", "turnovers": "tov"}
BOOK_NAMES = {"pinnacle": "Pinnacle", "circa": "Circa", "draftkings": "DraftKings", "betmgm": "BetMGM",
              "caesars": "Caesars", "bet365": "bet365", "betonline": "BetOnline", "bovada": "Bovada",
              "lowvig": "LowVig", "espnbet": "ESPN BET", "fanatics": "Fanatics", "hardrockbet": "Hard Rock Bet",
              "betrivers": "BetRivers", "williamhill": "William Hill", "ballybet": "Bally Bet",
              "betparx": "betPARX", "thescorebet": "theScore Bet",
              "kalshi": "Kalshi", "polymarket_us": "Polymarket US"}
VENUES = ("kalshi", "polymarket_us")

TOP_N = 10                  # overs and unders each
MIN_GAMES = 10              # games played this season before a prop makes the lists
PRICE_FLOOR = -250          # heavier favorites stay off the hit-rate lists
MIN_FAIR_BOOKS = 3          # other books posting both sides of the line, for a fair price
EV_MIN, EV_MAX = 0.02, 0.25  # above EV_MAX a stale or wrong quote is likelier than value
MAX_LEG_AGE_MIN = 60        # EV, arbitrage and middle legs must have updated this recently
LEG_PRICES = (-400, 400)    # EV, arbitrage and middle legs: far-off venue lines at 1-2 cents are left out
MIDDLE_MIN_ONE_SIDE = -0.08  # middles whose single-side result loses more than this are dropped
MAX_ROWS = 40


# --- reads ---------------------------------------------------------------------------------
def fetch_slate(d: date, client=None, now=utcnow) -> tuple[list[dict], datetime, int]:
    """One SportsGameOdds /events call for the date's games (about one object per game)."""
    from .pipeline import slate_params
    from .sgo_client import SGOClient
    client = client or SGOClient()
    res = client.events(slate_params(d), max_objects=30, note=f"propdash:{d.isoformat()}")
    return res.events, now(), res.objects


def save_snapshot(d: date, ts: datetime, events: list[dict], venue_q: pd.DataFrame,
                  snap_dir: Path = SNAP_DIR) -> Path:
    """Append one snapshot file; existing files are never touched."""
    folder = snap_dir / d.isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{ts:%Y%m%dT%H%M%S}Z.json"
    vq = venue_q.assign(quote_ts=venue_q.quote_ts.map(_iso)).to_dict("records") if len(venue_q) else []
    f.write_text(json.dumps({"ts": _iso(ts), "events": events, "venue_quotes": vq}))
    return f


def load_snapshots(d: date, snap_dir: Path = SNAP_DIR) -> list[dict]:
    folder = snap_dir / d.isoformat()
    out = []
    for f in sorted(folder.glob("*.json")) if folder.exists() else []:
        body = json.loads(f.read_text())
        body["ts"] = to_naive_utc(body["ts"])
        out.append(body)
    return out


def venue_quotes(events: list[dict], ts: datetime, fetchers=None) -> tuple[pd.DataFrame, list[str]]:
    """Kalshi and Polymarket US asks for the slate, mapped to a player on one of the game's two
    rosters (by name, within the game) and converted to all-in American odds."""
    from . import fees, kalshi, polymarket_us
    from .venues import live_fetchers, roster_keys
    f = fetchers or live_fetchers()
    clock = f.clock or utcnow
    kdf = None
    if f.kalshi_markets is not None:
        try:
            kdf = kalshi.parse_markets(f.kalshi_markets())
        except Exception as exc:
            f.errors.append(f"kalshi: {type(exc).__name__}: {exc}")
    k_ts = clock()
    rows = []
    for ev in events:
        g = game_info(ev)
        if g is None:
            continue
        roster = pd.DataFrame(player_rows(ev, ts))
        if roster.empty:
            continue
        by_key, ambiguous = roster_keys(roster)
        parts = []
        if kdf is not None and len(kdf):
            code = kalshi.event_code(g["date"], g["away"], g["home"])
            k = kdf[kdf.event_ticker.isin({f"{s}-{code}" for s in config.KALSHI_SERIES.values()})]
            parts.append(k.assign(venue="kalshi", fee_rate=None, read_ts=k_ts))
        if f.pm_us_event is not None:
            try:
                pe = f.pm_us_event(g["away"], g["home"], g["date"])
                if pe:
                    parts.append(polymarket_us.prop_markets(pe, config.ALL_STATS).assign(read_ts=clock()))
            except Exception as exc:
                f.errors.append(f"polymarket_us {g['away']}@{g['home']}: {type(exc).__name__}")
        for m in (m for part in parts for m in part.itertuples()):
            if m.parse_error or not m.key or m.stat not in MARKETS or m.key in ambiguous or m.key not in by_key:
                continue
            r = by_key[m.key]
            if m.venue == "kalshi" and m.team and r.team_abbr and m.team != r.team_abbr:
                continue
            rate = m.fee_rate if m.venue == "polymarket_us" and pd.notna(m.fee_rate) else None
            for side, px in (("over", m.yes_ask), ("under", m.no_ask)):
                if px is None or pd.isna(px) or not 0 < px < 1:
                    continue
                cost = fees.all_in_cost(m.venue, float(px), rate=rate)
                if not 0 < cost < 1:
                    continue
                rows.append({"event_id": g["event_id"], "player_id": r.player_id, "stat": m.stat, "side": side,
                             "book": m.venue, "line": float(m.line), "odds_american": round(prob_to_american(cost)),
                             "quote_ts": m.read_ts, "ask": float(px), "all_in": round(cost, 4)})
    return pd.DataFrame(rows, columns=["event_id", "player_id", "stat", "side", "book", "line",
                                       "odds_american", "quote_ts", "ask", "all_in"]), f.errors


def sgo_quotes(events: list[dict], ts: datetime) -> pd.DataFrame:
    """Priced sportsbooks' main-line player-prop quotes that are up (DFS placeholders and the
    venues as SportsGameOdds labels them are left out: the venues are read directly)."""
    rows = [r for ev in events for r in quote_rows(ev, ts, "propdash")]
    cols = ["event_id", "player_id", "stat", "side", "book", "line", "odds_american", "quote_ts"]
    if not rows:
        return pd.DataFrame(columns=cols)
    q = pd.DataFrame(rows)
    q = q[(q.book_role == "reference") & q.available & q.is_main_line & q.line.notna() & q.odds_american.notna()
          & q.stat.isin(MARKETS)]
    return q[cols].reset_index(drop=True)


def all_quotes(events: list[dict], ts: datetime, venue_q: pd.DataFrame) -> pd.DataFrame:
    parts = [p for p in (sgo_quotes(events, ts), venue_q.drop(columns=["ask", "all_in"], errors="ignore")) if len(p)]
    q = (pd.concat(parts, ignore_index=True) if parts
         else pd.DataFrame(columns=["event_id", "player_id", "stat", "side", "book", "line", "odds_american", "quote_ts"]))
    if q.empty:
        return q.assign(age_min=pd.Series(dtype=float))
    q["quote_ts"] = pd.to_datetime(q.quote_ts, utc=True).dt.tz_localize(None)
    q["age_min"] = ((pd.Timestamp(ts) - q.quote_ts).dt.total_seconds() / 60).clip(lower=0).round(1)
    q["line"] = q.line.astype(float)
    q["odds_american"] = q.odds_american.astype(float)
    return q


# --- games, players, box scores ---------------------------------------------------------------
def game_info(ev: dict) -> dict | None:
    teams, status = ev.get("teams") or {}, ev.get("status") or {}
    tip = to_naive_utc(status.get("startsAt"))
    if tip is None:
        return None
    return {"event_id": ev["eventID"], "tip": tip, "date": et_date(tip),
            "away": config.team_abbr((teams.get("away") or {}).get("teamID")),
            "home": config.team_abbr((teams.get("home") or {}).get("teamID")),
            "started": bool(status.get("started")), "cancelled": bool(status.get("cancelled"))}


def box_logs(before: date, box_dir: Path = BOX_DIR) -> pd.DataFrame:
    """Every game played this season before `before`, one row per player-game, with each
    market's stat (combos are the sum of their parts)."""
    rows = []
    for f in sorted(box_dir.glob("*.json")):
        d = date.fromisoformat(f.stem)
        if d >= before:
            continue
        for ev in json.loads(f.read_text()):
            pr, _ = box_score_rows(ev, datetime.combine(d, datetime.min.time()), "propdash")
            rows += pr
    if not rows:
        return pd.DataFrame(columns=["player_id", "starts_at", "date", "opponent", *MARKETS])
    df = pd.DataFrame(rows)
    df = df[df.played & (df.minutes.isna() | (df.minutes > 0))].copy()
    df["date"] = df.starts_at.map(lambda t: et_date(t).isoformat())
    for stat, col in BOX_COL.items():
        df[stat] = df[col]
    for combo, parts in config.COMBO_PARTS.items():
        df[combo] = df[list(parts)].sum(axis=1, min_count=len(parts))
    return df.sort_values("starts_at").reset_index(drop=True)


def hit_rates(vals: list[float], line: float, side: str) -> dict:
    """Share of the last 5, 10 and 20 games played (newest first in `vals`) that cleared the side."""
    out = {}
    for n in (5, 10, 20):
        v = [x for x in vals[:n] if x is not None and not pd.isna(x)]
        if not v:
            out[f"l{n}"] = None
            continue
        hits = sum((x > line) if side == "over" else (x < line) for x in v)
        out[f"l{n}"] = {"pct": round(100 * hits / len(v), 1), "hits": int(hits), "games": len(v)}
    return out


# --- prices --------------------------------------------------------------------------------
def main_line(over_lines: pd.Series) -> float | None:
    """The line most sportsbooks post; a tie goes to the line nearest the posted median."""
    lines = over_lines.dropna()
    if lines.empty:
        return None
    counts = lines.value_counts()
    top = counts[counts == counts.max()].index
    med = lines.median()
    return float(min(top, key=lambda x: (abs(x - med), x)))


def book_fair_overs(ref: pd.DataFrame) -> pd.DataFrame:
    """Per sportsbook and line: the no-vig P(over) of its own two prices, when both sides are up
    and its overround is sane. Columns: event_id, player_id, stat, line, book, p_over, weight."""
    keys = ["event_id", "player_id", "stat", "line", "book"]
    if ref.empty:
        return pd.DataFrame(columns=keys + ["p_over", "weight"])
    wide = ref.pivot_table(index=keys, columns="side", values="odds_american", aggfunc="first").reset_index()
    if "over" not in wide or "under" not in wide:
        return pd.DataFrame(columns=keys + ["p_over", "weight"])
    wide = wide.dropna(subset=["over", "under"])
    lo, hi = config.OVERROUND_RANGE
    out = []
    for r in wide.itertuples():
        po, pu = 1 / american_to_decimal(r.over), 1 / american_to_decimal(r.under)
        if not lo <= po + pu <= hi:
            continue
        p_over, _ = no_vig_two_way(r.over, r.under, config.VIG_METHOD)
        out.append({**{k: getattr(r, k) for k in keys}, "p_over": p_over,
                    "weight": config.BOOK_WEIGHTS.get(r.book, config.DEFAULT_BOOK_WEIGHT)})
    return pd.DataFrame(out, columns=keys + ["p_over", "weight"])


def fair_over(fair: pd.DataFrame, key: tuple, exclude: str | None) -> tuple[float | None, int]:
    """Weighted no-vig P(over) of the other books at this exact line, and how many there are."""
    ev, pid, stat, line = key
    sub = fair[(fair.event_id == ev) & (fair.player_id == pid) & (fair.stat == stat) & (fair.line == line)
               & (fair.book != exclude)]
    if sub.empty:
        return None, 0
    return float((sub.p_over * sub.weight).sum() / sub.weight.sum()), len(sub)


def legs(q: pd.DataFrame) -> pd.DataFrame:
    """Quotes fit to be a leg: updated recently and priced inside LEG_PRICES."""
    lo, hi = LEG_PRICES
    return q[(q.age_min <= MAX_LEG_AGE_MIN) & (q.odds_american >= lo) & (q.odds_american <= hi)]


def positive_ev(q: pd.DataFrame) -> list[dict]:
    fresh = legs(q)
    ok = q[q.age_min <= MAX_LEG_AGE_MIN]
    fair = book_fair_overs(ok[~ok.book.isin(VENUES)])
    rows = []
    for r in fresh.itertuples():
        p_over, n = fair_over(fair, (r.event_id, r.player_id, r.stat, r.line), r.book)
        if p_over is None or n < MIN_FAIR_BOOKS:
            continue
        p = p_over if r.side == "over" else 1 - p_over
        ev = p * american_to_decimal(r.odds_american) - 1
        if EV_MIN <= ev <= EV_MAX:
            rows.append({"event_id": r.event_id, "player_id": r.player_id, "stat": r.stat, "side": r.side,
                         "line": r.line, "book": r.book, "price": int(r.odds_american),
                         "fair_price": int(round(prob_to_american(p))), "ev_pct": round(100 * ev, 1),
                         "fair_books": n, "age_min": r.age_min})
    return sorted(rows, key=lambda x: -x["ev_pct"])[:MAX_ROWS]


def _best(sub: pd.DataFrame) -> pd.DataFrame:
    """Best price per book, line and side (a venue can post one line twice)."""
    return sub.sort_values("odds_american", ascending=False).drop_duplicates(["book", "line", "side"])


def arbitrage(q: pd.DataFrame) -> list[dict]:
    fresh = legs(q)
    rows = []
    for (ev, pid, stat, line), sub in fresh.groupby(["event_id", "player_id", "stat", "line"]):
        b = _best(sub)
        overs, unders = b[b.side == "over"], b[b.side == "under"]
        best = None
        for o in overs.itertuples():
            for u in unders.itertuples():
                if o.book == u.book:
                    continue
                s = 1 / american_to_decimal(o.odds_american) + 1 / american_to_decimal(u.odds_american)
                if s < 1 and (best is None or s < best[0]):
                    best = (s, o, u)
        if best:
            s, o, u = best
            rows.append({"event_id": ev, "player_id": pid, "stat": stat, "line": float(line),
                         "profit_pct": round(100 * (1 / s - 1), 2),
                         "legs": [_leg(o), _leg(u)]})
    return sorted(rows, key=lambda x: -x["profit_pct"])[:MAX_ROWS]


def middles(q: pd.DataFrame) -> list[dict]:
    fresh = legs(q)
    rows = []
    for (ev, pid, stat), sub in fresh.groupby(["event_id", "player_id", "stat"]):
        b = _best(sub)
        overs = b[b.side == "over"].sort_values("odds_american", ascending=False).drop_duplicates("line")
        unders = b[b.side == "under"].sort_values("odds_american", ascending=False).drop_duplicates("line")
        for o in overs.itertuples():
            for u in unders.itertuples():
                if u.line - o.line < 1 or o.book == u.book:
                    continue
                s = 1 / american_to_decimal(o.odds_american) + 1 / american_to_decimal(u.odds_american)
                one = 1 / s - 1
                if one < MIDDLE_MIN_ONE_SIDE:
                    continue
                rows.append({"event_id": ev, "player_id": pid, "stat": stat, "gap": round(u.line - o.line, 1),
                             "one_side_pct": round(100 * one, 1), "both_pct": round(100 * (2 / s - 1), 1),
                             "legs": [_leg(o), _leg(u)]})
    return sorted(rows, key=lambda x: (-x["gap"], -x["one_side_pct"]))[:MAX_ROWS]


def _leg(r) -> dict:
    return {"book": BOOK_NAMES.get(r.book, r.book), "side": r.side, "line": float(r.line),
            "price": int(r.odds_american), "age_min": None if pd.isna(r.age_min) else float(r.age_min)}


# --- the snapshot the page reads -------------------------------------------------------------
def _iso(ts) -> str | None:
    if ts is None or (not isinstance(ts, str) and pd.isna(ts)):
        return None
    return pd.Timestamp(ts).strftime("%Y-%m-%dT%H:%M:%SZ")


def _pid_slug(pid: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", pid).strip("-")


def prop_id(ev: str, pid: str, stat: str, side: str, line: float) -> str:
    return f"{ev}-{_pid_slug(pid)}-{stat}-{side}-{line:g}"


def load_matchups(d: date, out_dir: Path = OUT_DIR) -> dict:
    f = out_dir / f"matchup_{d.isoformat()}.json"
    return json.loads(f.read_text()) if f.exists() else {}


def load_injuries(d: date, out_dir: Path = OUT_DIR) -> dict | None:
    """The official injury report as Court AI stored it (facts only), saved by hand before a run."""
    f = out_dir / f"injuries_{d.isoformat()}.json"
    return json.loads(f.read_text()) if f.exists() else None


def sideword(side: str) -> str:
    return "Over" if side == "over" else "Under"


def load_courtai(d: date, out_dir: Path = OUT_DIR) -> dict:
    """Court AI's matchup scores and minutes read for the slate (its own reads, saved by hand)."""
    f = out_dir / f"courtai_{d.isoformat()}.json"
    return json.loads(f.read_text()) if f.exists() else {}


def teammates_listed(inj: dict | None, team: str, name: str) -> list[dict]:
    """Teammates the injury report lists Out, Doubtful or Questionable who play INJURY_MIN_MPG+ minutes."""
    from .venues import name_key
    return [p for p in (inj or {}).get("players", []) if p.get("team") == team and name_key(p["name"]) != name_key(name)
            and p.get("status") in ("Out", "Doubtful", "Questionable") and (p.get("mpg") or 0) >= INJURY_MIN_MPG]


def without_split(logs: pd.DataFrame, pid: str, team: str, stat: str, line: float, side: str, mate: str) -> dict | None:
    """This season, our box scores: how often the side cleared in games the teammate missed and played."""
    from .venues import name_key
    if not len(logs):
        return None
    mate_rows = logs[(logs.team == team) & (logs.player_name.map(name_key) == name_key(mate))]
    games = logs[(logs.player_id == pid) & (logs.team == team)]
    if games.empty or mate_rows.empty:
        return None
    games = games[games.starts_at >= mate_rows.starts_at.min()]      # only games since he joined the team
    mate_ev = set(mate_rows.event_id)
    hit = games[stat] > line if side == "over" else games[stat] < line
    off = ~games.event_id.isin(mate_ev)
    return {"without": [int(hit[off].sum()), int(off.sum())], "with": [int(hit[~off].sum()), int((~off).sum())]}


def courtai_items(ca: dict, name: str, team: str, stat: str, min_l10: float | None) -> list[dict]:
    from .venues import name_key
    items = []
    sc = {name_key(k.split("|")[0]) + "|" + k.split("|")[1]: v for k, v in ca.get("scores", {}).items()}.get(
        f"{name_key(name)}|{stat}")
    if sc:
        l15 = ("Last 15 agrees" if sc.get("l15") is None else
               f"Last 15 disagrees: {sc['l15']:+g}%" if sc["l15"] else "Last 15 disagrees: 0%")
        items.append({"label": f"Court AI matchup score, {MARKETS[stat].lower()}", "value": f"{sc['season']:+g}% vs league",
                      "note": l15 + ("; low confidence" if sc.get("low") else "") + "; positive means more of the stat"})
    mn = {name_key(k): v for k, v in ca.get("minutes", {}).items()}.get(name_key(name))
    if mn:
        bits = [mn["role"], f"last five {mn['last5']:g}" if mn.get("last5") is not None else "no last five",
                f"our L10 average {min_l10:.1f}" if min_l10 is not None else None, mn.get("why")]
        for mate, alt in ca.get("if_sits", {}).items():
            got = {name_key(k): v for k, v in alt.items()}.get(name_key(name))
            if got is not None:
                bits.append(f"{got:g} if {mate} sits")
        note = "; ".join(b for b in bits if b)
        if ca.get("team_notes", {}).get(team):
            note += ". " + ca["team_notes"][team]
        items.append({"label": f"Court AI minutes read tonight (made {ca.get('minutes_made', 'time not given')})",
                      "value": f"{mn['min']:g} ({mn['lo']:g}-{mn['hi']:g})", "note": note})
    return items


def courtai_row(ca: dict, name: str, stat: str) -> dict:
    from .venues import name_key
    sc = {name_key(k.split("|")[0]) + "|" + k.split("|")[1]: v for k, v in ca.get("scores", {}).items()}.get(
        f"{name_key(name or '')}|{stat}")
    mn = {name_key(k): v for k, v in ca.get("minutes", {}).items()}.get(name_key(name or ""))
    return {"ca_score": sc["season"] if sc else None, "ca_low": bool(sc and sc.get("low")),
            "ca_min": {k: mn[k] for k in ("min", "lo", "hi", "role")} if mn else None}


def injury_notices(inj: dict, props: list[dict], logs: pd.DataFrame) -> list[str]:
    """Report statuses for the players shown, then teammates listed Out, Doubtful or Questionable
    who play INJURY_MIN_MPG+ minutes, with how many of the team's last 10 games they missed."""
    from .venues import name_key
    shown = {name_key(r["player"]): r["team"] for r in props if r.get("player")}
    listed = [p for p in inj.get("players", []) if p.get("status") in INJURY_STATUSES]
    head = f"Official NBA injury report ({inj.get('report_time', 'time not given')}, via Court AI):"
    hit = [p for p in listed if name_key(p["name"]) in shown]
    out = [head + (" of the players shown, " + "; ".join(f"{p['name']} ({p['team']}) is {p['status']}" for p in hit) + "."
                   if hit else " none of the players shown is listed.")]
    played = logs[logs.played.fillna(False).astype(bool)] if len(logs) else logs
    mates = []
    for p in listed:
        if (p["team"] not in set(shown.values()) or p["status"] == "Probable" or name_key(p["name"]) in shown
                or (p.get("mpg") or 0) < INJURY_MIN_MPG):
            continue
        games = (logs[logs.team == p["team"]].drop_duplicates("event_id").sort_values("starts_at").event_id.tail(10)
                 if len(logs) else pd.Series(dtype=str))
        were = set(played[played.player_name.map(name_key) == name_key(p["name"])].event_id) if len(played) else set()
        missed = sum(g not in were for g in games)
        mates.append(f"{p['name']} ({p['team']}, {p['status']}, {p['mpg']:.1f} min, missed {missed} of {len(games)})")
    if mates:
        out.append(f"Teammates of shown players listed Out, Doubtful or Questionable who average {INJURY_MIN_MPG:.0f}+ "
                   "minutes: " + "; ".join(mates) + ". Missed counts are of the team's last 10 games in our box "
                   "scores; hit rates from games they played may not carry over.")
    return out


def _and(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def source_detail(sources: list[dict] | None, courtai: dict | None) -> str:
    """The footer's "Data from ...": only the sources this run actually loaded."""
    ok = {s["name"] for s in (sources or []) if s.get("status") == "ok"}
    if sources is None:                                   # built without a source list (tests): name them all
        ok = {"SportsGameOdds odds", "Kalshi", "Polymarket US", "Box scores", "Court AI matchup", "Injury report"}
    ca = courtai or {}
    parts = ["SportsGameOdds per-book quotes"] if "SportsGameOdds odds" in ok else []
    venues = [v for v in ("Kalshi", "Polymarket US") if v in ok]
    if venues:
        parts.append(_and(venues) + " public prices")
    if "Box scores" in ok:
        parts.append("box scores")
    court = [t for t, on in (("matchup facts", "Court AI matchup" in ok), ("matchup scores", bool(ca.get("scores"))),
                             ("minutes read", bool(ca.get("minutes")))) if on]
    if court:
        parts.append("Court AI's " + _and(court))
    if "Injury report" in ok:
        parts.append("the official injury report via Court AI")
    return _and(parts) if parts else "no sources"


def build(d: date, events: list[dict], ts: datetime, venue_q: pd.DataFrame, logs: pd.DataFrame,
          snapshots: list[dict] | None = None, matchups: dict | None = None,
          focus: tuple[str, str] = ("Austin Reaves", "assists"), sources: list[dict] | None = None,
          errors: list[str] | None = None, courtai: dict | None = None, injuries: dict | None = None) -> dict:
    snapshots = snapshots or []
    courtai = courtai or {}
    matchups = matchups or {}
    games = [g for g in (game_info(ev) for ev in events) if g and not g["cancelled"]]
    live = {g["event_id"] for g in games if not g["started"]}
    gmap = {g["event_id"]: g for g in games}
    names = {}
    for ev in events:
        for p in player_rows(ev, ts):
            names[(ev["eventID"], p["player_id"])] = (p["name"], p["team_abbr"])
    q = all_quotes([ev for ev in events if ev["eventID"] in live], ts, venue_q)
    as_of = _iso(ts)

    def team_of(ev, pid):
        return names.get((ev, pid), (None, None))[1]

    def opp_of(ev, pid):
        g, t = gmap.get(ev), team_of(ev, pid)
        if not g or not t:
            return None, None
        return (g["away"], True) if t == g["home"] else (g["home"], False)

    logs_by = {pid: grp for pid, grp in logs.groupby("player_id")} if len(logs) else {}

    # candidate props: each player's main sportsbook line per market, both sides
    cands = []
    books_only = q[~q.book.isin(VENUES)] if len(q) else q
    for (ev, pid, stat), sub in (books_only.groupby(["event_id", "player_id", "stat"]) if len(books_only) else []):
        line = main_line(sub[sub.side == "over"].line)
        if line is None:
            continue
        hist = logs_by.get(pid)
        vals = [] if hist is None else hist[stat].iloc[::-1].tolist()
        for side in ("over", "under"):
            at = q[(q.event_id == ev) & (q.player_id == pid) & (q.stat == stat) & (q.line == line) & (q.side == side)]
            if at.empty:
                continue
            best = at.sort_values(["odds_american", "age_min"], ascending=[False, True]).iloc[0]
            cands.append({"event_id": ev, "player_id": pid, "stat": stat, "side": side, "line": line,
                          "book": best.book, "price": int(best.odds_american), "games": len(vals),
                          "hr": hit_rates(vals, line, side)})

    def score(c):
        return tuple((c["hr"].get(k) or {}).get("pct") or -1 for k in ("l10", "l20", "l5"))

    from .venues import name_key
    ruled_out = {name_key(p["name"]) for p in (injuries or {}).get("players", []) if p.get("status") == "Out"}
    dropped_out = sorted({names.get((c["event_id"], c["player_id"]), ("",))[0] for c in cands
                          if name_key(names.get((c["event_id"], c["player_id"]), ("",))[0] or "") in ruled_out})
    cands = [c for c in cands if name_key(names.get((c["event_id"], c["player_id"]), ("",))[0] or "") not in ruled_out]
    eligible = [c for c in cands if c["games"] >= MIN_GAMES and c["price"] >= PRICE_FLOOR]
    chosen = []
    for side in ("over", "under"):
        chosen += sorted([c for c in eligible if c["side"] == side], key=score, reverse=True)[:TOP_N]
    fname, fstat = focus
    focus_rows = [c for c in cands if c["stat"] == fstat
                  and (names.get((c["event_id"], c["player_id"]), ("",))[0] or "").lower() == fname.lower()]
    for c in focus_rows:
        if c not in chosen:
            chosen.append(c)

    fair = book_fair_overs(q[(~q.book.isin(VENUES)) & (q.age_min <= MAX_LEG_AGE_MIN)]) if len(q) else None
    props, details = [], {}
    for c in chosen:
        ev, pid, stat = c["event_id"], c["player_id"], c["stat"]
        name, team = names.get((ev, pid), (None, None))
        opp, home = opp_of(ev, pid)
        rid = prop_id(ev, pid, stat, c["side"], c["line"])
        hist = logs_by.get(pid)
        min_l10 = (float(hist.minutes.tail(10).mean()) if hist is not None and "minutes" in hist and hist.minutes.tail(10).notna().any()
                   else None)
        props.append({**courtai_row(courtai, name, stat), "min_l10": min_l10, "id": rid, "game_id": ev, "player": name, "team": team, "opponent": opp, "home": home,
                      "market": MARKETS[stat], "side": c["side"], "line": c["line"],
                      "book": BOOK_NAMES.get(c["book"], c["book"]), "price": c["price"], "hr": c["hr"],
                      "as_of": as_of})
        last = [] if hist is None else hist.tail(20)
        card = ({"status": "ok", "stat_label": MARKETS[stat],
                 "games": [{"date": r.date, "opp": r.opponent, "value": None if pd.isna(getattr(r, stat)) else float(getattr(r, stat))}
                           for r in last.itertuples()]}
                if len(last) else {"status": "empty", "note": "No box scores for this player this season."})
        sub = q[(q.event_id == ev) & (q.player_id == pid) & (q.stat == stat)]
        fair_p, n_fair = (fair_over(fair, (ev, pid, stat, c["line"]), None) if fair is not None else (None, 0))
        books = {"status": "ok" if len(sub) else "empty", "as_of": as_of,
                 "fair": None if fair_p is None or n_fair < MIN_FAIR_BOOKS else
                 {"price": int(round(prob_to_american(fair_p if c["side"] == "over" else 1 - fair_p))), "books": n_fair},
                 "rows": [{"book": BOOK_NAMES.get(r.book, r.book), "game_id": ev, "side": r.side, "line": float(r.line),
                           "price": int(r.odds_american), "age_min": None if pd.isna(r.age_min) else float(r.age_min)}
                          for r in sub.itertuples()]}
        m = matchups.get(f"{name}|{stat}") or {}
        items = list(m.get("items") or []) + courtai_items(courtai, name or "", team, stat, min_l10)
        for mate in teammates_listed(injuries, team, name or ""):
            w = without_split(logs, pid, team, stat, c["line"], c["side"], mate["name"])
            if w and w["without"][1]:
                (a, n), (b, k) = w["without"], w["with"]
                items.append({"label": f"Without {mate['name']} ({mate['status']} tonight)", "value": f"{a} of {n}",
                              "note": f"{sideword(c['side'])} {c['line']:g} cleared in games he missed this season, our box "
                                      f"scores; with him {b} of {k}" + ("; under 3 games, too few to read" if n < 3 else "")})
        ca_note = ("Court AI matchup scores and minutes read are Court AI's own reads, not tested here for an edge; "
                   f"{courtai.get('matchup_as_of', '')}." if courtai else "")
        matchup = ({"status": "ok", "items": items, "as_of": m.get("as_of"),
                    "note": " ".join(x for x in (m.get("note"), ca_note) if x) or None} if items else
                   {"status": "not_loaded", "note": "No Court AI matchup or minutes read loaded for this player, and no "
                                                    "teammate of his is listed out."})
        details[rid] = {"card": card, "books": books, "matchup": matchup,
                        "history": line_history(snapshots, ev, pid, stat, c["book"], c["side"], c["line"])}

    focus_id = None
    if focus_rows:
        best_focus = max(focus_rows, key=score)
        focus_id = prop_id(best_focus["event_id"], best_focus["player_id"], fstat, best_focus["side"], best_focus["line"])
    focus_note = None if focus_id else (
        f"No {MARKETS[fstat].lower()} line for {fname} on this slate." if games else "No slate loaded.")

    def label_rows(rows, kind):
        for i, r in enumerate(rows):
            name, team = names.get((r["event_id"], r["player_id"]), (None, None))
            r.update({"id": f"{kind}-{i}", "game_id": r.pop("event_id"), "player": name, "team": team,
                      "market": MARKETS[r.pop("stat")]})
            r.pop("player_id")
            if "book" in r:
                r["book"] = BOOK_NAMES.get(r["book"], r["book"])
        return rows

    ev_rows = label_rows(positive_ev(q), "ev") if len(q) else []
    arb_rows = label_rows(arbitrage(q), "arb") if len(q) else []
    mid_rows = label_rows(middles(q), "mid") if len(q) else []
    n_snap = len(snapshots)
    view = lambda rows: {"status": "ok", "as_of": as_of, "rows": rows}  # noqa: E731
    return {
        "schema": 1,
        "source": "Own data",
        "source_detail": source_detail(sources, courtai),
        "connected": True,
        "tools_run_at": as_of,
        "as_of": as_of,
        "slate_date": d.isoformat(),
        "notices": [{"level": "info", "text": n} for n in _notices(d, games, live, q, errors)] + (
            [{"level": "info", "text": "Left off the props list because the injury report lists them Out, though a book "
                                       "still posts their lines: " + ", ".join(dropped_out) + "."}] if dropped_out else []),
        "plan": {"status": "ok", "label": "Sources",
                 "name": f"{sum(t['status'] == 'ok' for t in sources or [])} of {len(sources or [])} loaded",
                 "tools": sources or []},
        "games": [{"id": g["event_id"], "away": g["away"], "home": g["home"], "start": _iso(g["tip"])} for g in games],
        "props": {"status": "ok" if props else "empty", "as_of": as_of, "rows": props,
                  "caution": ("In a replay of Nov 1 to Dec 8 against Kalshi prices, the top 10 by this ranking won 53% "
                              "when Kalshi said 59% and lost 13.7% after fees. Hit rates are already in the price, so "
                              "use this list to look things up."),
                  "method": (f"Main sportsbook line per player and market; up to {TOP_N} overs and {TOP_N} unders "
                             f"ranked by L10, then L20 and L5, with at least {MIN_GAMES} games played and a best "
                             f"price of {PRICE_FLOOR} or better. Price is the best price at that line; Kalshi and "
                             f"Polymarket US prices include the taker fee. Court AI min is Court AI's minutes read for "
                             f"tonight (hover it for our L10 average); Court AI matchup is its season matchup score for "
                             f"the market, where positive means more of the stat. Both are Court AI's own reads, not "
                             f"tested here for an edge."),
                  "note": None if props else "No props cleared the filters on this slate."},
        "focus": {"player": fname, "market": MARKETS[fstat], "id": focus_id,
                  "status": "ok" if focus_id else "empty", "note": focus_note},
        "details": details,
        "history_note": f"{n_snap} snapshot{'s' if n_snap != 1 else ''} today; history starts with our first read.",
        "views": {
            "positive_ev": {**view(ev_rows), "blurb": f"Each price against the no-vig price of at least {MIN_FAIR_BOOKS} "
                            f"other sportsbooks at the same line, EV {int(100 * EV_MIN)}% to {int(100 * EV_MAX)}%, "
                            f"quotes updated in the last {MAX_LEG_AGE_MIN} minutes, prices from {LEG_PRICES[0]} to +{LEG_PRICES[1]}."},
            "arbitrage": {**view(arb_rows), "blurb": "Best over and best under at the same line at two different "
                          f"books whose prices add to less than 100% implied, quotes updated in the last "
                          f"{MAX_LEG_AGE_MIN} minutes, legs priced {LEG_PRICES[0]} to +{LEG_PRICES[1]}. Large returns "
                          "usually mean a stale quote or one with little size behind it."},
            "middles": {**view(mid_rows), "blurb": "An over at a lower line and an under at a higher line at two "
                        "books, with even payouts: the result if one side wins and if the game lands between "
                        f"the lines. Legs priced {LEG_PRICES[0]} to +{LEG_PRICES[1]}; single-side losses worse than "
                        f"{int(-100 * MIDDLE_MIN_ONE_SIDE)}% are left out."},
        },
    }


def line_history(snapshots: list[dict], ev: str, pid: str, stat: str, book: str, side: str,
                 line: float | None = None) -> dict:
    """One book's quote over today's snapshots. Sportsbooks: their main line, which can move.
    Kalshi and Polymarket US list a ladder, so with `line` they are followed at that rung."""
    points = []
    for s in snapshots:
        if book in VENUES:
            vq = pd.DataFrame(s.get("venue_quotes") or [])
            if vq.empty:
                continue
            hit = vq[(vq.event_id == ev) & (vq.player_id == pid) & (vq.stat == stat) & (vq.book == book) & (vq.side == side)]
            if line is not None:
                hit = hit[(hit.line - line).abs() < 1e-9]
            hit = hit.sort_values("odds_american", ascending=False).head(1)
        else:
            sq = sgo_quotes([e for e in s["events"] if e.get("eventID") == ev], s["ts"])
            hit = sq[(sq.player_id == pid) & (sq.stat == stat) & (sq.book == book) & (sq.side == side)].head(1)
        if len(hit):
            h = hit.iloc[0]
            points.append({"t": _iso(s["ts"]), "line": float(h.line), "price": int(h.odds_american)})
    if not points:
        return {"status": "empty", "note": "This book's quote is not in our saved snapshots."}
    return {"status": "ok", "as_of": points[-1]["t"], "book": BOOK_NAMES.get(book, book), "points": points}


def _notices(d: date, games: list[dict], live: set, q: pd.DataFrame, errors: list[str] | None) -> list[str]:
    out = []
    if not games:
        out.append(f"No NBA games found for {d:%a %b %-d}.")
    elif not live:
        out.append("Every game on this slate has started; pre-game prices are gone.")
    if len(q) and (q.age_min > MAX_LEG_AGE_MIN).all():
        out.append(f"Every quote is more than {MAX_LEG_AGE_MIN} minutes old, so positive EV, arbitrage and "
                   "middles are empty until books update.")
    for e in errors or []:
        out.append(f"Read problem: {e}")
    return out


def render(snapshot: dict, template: Path = TEMPLATE, out: Path = PAGE) -> Path:
    """Write the page with the data block replaced; the template's layout is untouched."""
    html = template.read_text()
    data = json.dumps(snapshot, separators=(",", ":"), default=_iso).replace("</", "<\\/")
    new, n = re.subn(r'(<script id="snapshot" type="application/json">)(.*?)(</script>)',
                     lambda m: m.group(1) + "\n" + data + "\n" + m.group(3), html, count=1, flags=re.S)
    if n != 1:
        raise ValueError("template has no snapshot block")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(new)
    return out


def run(d: date, fetch: bool = True, client=None, fetchers=None, focus=("Austin Reaves", "assists")) -> dict:
    """Read the slate (one SportsGameOdds call) and the venues, append a snapshot, build and render."""
    errors: list[str] = []
    sources = []
    if fetch:
        events, ts, spent = fetch_slate(d, client)
        live_events = [ev for ev in events if not (ev.get("status") or {}).get("started")]
        try:
            venue_q, errs = venue_quotes(live_events, ts, fetchers)
            errors += errs
        except Exception as exc:              # a venue outage never costs the SportsGameOdds read
            venue_q = pd.DataFrame(columns=["event_id", "player_id", "stat", "side", "book", "line",
                                            "odds_american", "quote_ts"])
            errors.append(f"venues: {type(exc).__name__}: {exc}")
        save_snapshot(d, ts, events, venue_q)
        sources.append({"name": "SportsGameOdds odds", "status": "ok", "note": f"{len(events)} games, {spent} objects"})
    snaps = load_snapshots(d)
    if not snaps:
        raise SystemExit(f"no snapshot saved for {d}; run without --no-fetch first")
    last = snaps[-1]
    events, ts = last["events"], last["ts"]
    venue_q = pd.DataFrame(last.get("venue_quotes") or [],
                           columns=["event_id", "player_id", "stat", "side", "book", "line", "odds_american", "quote_ts"])
    if not fetch:
        sources.append({"name": "SportsGameOdds odds", "status": "ok", "note": "saved snapshot"})
    for v in VENUES:
        n = int((venue_q.book == v).sum()) if len(venue_q) else 0
        bad = [e for e in errors if e.startswith(v)]
        sources.append({"name": BOOK_NAMES[v], "status": "error" if bad and not n else ("ok" if n else "empty"),
                        "note": f"{n} prices" if n else ("read failed" if bad else "no listings matched")})
    logs = box_logs(d)
    last_day = logs.date.max() if len(logs) else None
    sources.append({"name": "Box scores", "status": "ok" if len(logs) else "empty",
                    "note": f"through {last_day}" if last_day else "none cached"})
    matchups = load_matchups(d)
    sources.append({"name": "Court AI matchup", "status": "ok" if matchups else "not_loaded",
                    "note": f"{len(matchups)} player markets" if matchups else "not loaded"})
    inj = load_injuries(d)
    sources.append({"name": "Injury report", "status": "ok" if inj else "not_loaded",
                    "note": f"official, {inj.get('report_time')}" if inj else "not loaded"})
    sources.append({"name": "Line history", "status": "ok", "note": f"{len(snaps)} snapshot{'s' if len(snaps) != 1 else ''} today"})
    courtai = load_courtai(d)
    sources.insert(-1, {"name": "Court AI reads", "status": "ok" if courtai else "not_loaded",
                        "note": (f"{len(courtai.get('scores', {}))} matchup scores, {len(courtai.get('minutes', {}))} "
                                 f"minutes reads") if courtai else "not loaded"})
    snap = build(d, events, ts, venue_q, logs, snaps, matchups, focus, sources, errors, courtai, inj)
    if inj:
        shown, *mates = injury_notices(inj, snap["props"]["rows"], logs)
        snap["notices"].append({"level": "info", "text": shown})
        for t in mates:                       # a long list: one line on the page, the list behind it
            n = t.count(" min, missed ")
            snap["notices"].append({"level": "info", "more": t, "text": f"{n} teammate{'s' if n != 1 else ''} of shown "
                                    f"players listed Out, Doubtful or Questionable"})
    (OUT_DIR / f"data_{d.isoformat()}.json").write_text(json.dumps(snap, default=_iso))
    render(snap)
    return snap
