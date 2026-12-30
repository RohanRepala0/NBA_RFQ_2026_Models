"""Record both venues' order books before each tip: the exam's data.

The desk's workflow (.github/workflows/desk.yml) runs this on each pass desk/clock.py sets: 45,
35, 25, 15 and 7 minutes before each tip. For every game that tips in 5 to 45 minutes it saves
one read of Kalshi's and Polymarket US's player points, rebounds and assists books, with the ask
ladders on both sides, to lab/data/exam/books/<ET date>/<game>_<HHMM UTC>.json.gz. Public GETs
only, no key, no SportsGameOdds objects. Files are only ever added.

Each game's read is stamped when that game's first GET starts (pass_utc is when the pass began,
for desk/clock.py), and its timing_utc says when
each part was read, to the millisecond:
  kalshi_books       Kalshi's books, 100 markets a request
  polymarket_top     straight after, Polymarket US's game listing: every market's best bid and
                     ask in one call. With Kalshi's books, this is the matched snapshot: both
                     venues' prices a second or two apart.
  polymarket_books   Polymarket US's full books, one market a request, paced under its limit
Each Polymarket US market keeps the snapshot's best asks as `top`. A full book whose best ask is
cheaper than `top` shows a price that wasn't there when Kalshi was read (out_of_sync), the kind
of gap that makes a pair across the venues look better than it was.

python -m lab.books --record     record the games that are due now
python -m lab.books --list       list what's been recorded
"""
from __future__ import annotations

import argparse
import gzip
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from cold_start_usage import config, kalshi, polymarket_us
from cold_start_usage.crossvenue import game_of
from cold_start_usage.schedule import et_date
from cold_start_usage.storage import utcnow

BOOKS_DIR = Path(__file__).resolve().parent / "data" / "exam" / "books"
WINDOW_MIN = (5, 45)          # minutes before tip a read may be taken
LEVELS = 10                   # ask levels kept per side
PM_PER_S = 15                 # Polymarket US allows 20 requests a second per IP (docs/VENUES.md)
PRICED_AT_MIN = 15.0          # the desk prices on the read 15 minutes before tip


def _ladder(levels) -> list[list[float]]:
    return [[round(float(p), 4), round(float(s), 2)] for p, s in (levels or [])[:LEVELS]]


def _price(x) -> float | None:
    return None if x is None or pd.isna(x) else round(float(x), 4)


def _market(row, book: dict, top: bool = False) -> dict:
    out = {"key": row.key, "player": row.player, "stat": row.stat, "threshold": int(row.threshold),
           "ticker": row.ticker, "fee_rate": None if pd.isna(getattr(row, "fee_rate", None)) else float(row.fee_rate),
           "yes": _ladder(book.get("YES")), "no": _ladder(book.get("NO"))}
    if top:
        out["top"] = {"yes": _price(getattr(row, "yes_ask", None)), "no": _price(getattr(row, "no_ask", None))}
    return out


def _precise() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _ms(t: datetime) -> str:
    return f"{t:%Y-%m-%d %H:%M:%S.%f}"[:-3]


def due_games(k: pd.DataFrame, now: datetime, window=WINDOW_MIN) -> dict[tuple[date, str, str], datetime]:
    """Games whose tip is `window` minutes away, from Kalshi's listing: {(ET date, away, home): tip}."""
    out = {}
    lo, hi = (now + timedelta(minutes=m) for m in window)
    for event, tip in k.dropna(subset=["tip_est"]).groupby("event_ticker").tip_est.min().items():
        g = game_of(event)
        if g and lo <= tip <= hi:
            out[g] = tip.to_pydatetime() if hasattr(tip, "to_pydatetime") else tip
    return out


def path_for(g: tuple[date, str, str], now: datetime, root: Path | None = None) -> Path:
    root = root or BOOKS_DIR
    d, away, home = g
    return root / d.isoformat() / f"{away}-{home}_{now:%H%M}.json.gz"


def listing(reader) -> pd.DataFrame:
    """Kalshi's open points, rebounds and assists markets: the games and tickers to read."""
    raw = []
    for stat in config.STATS:
        raw += reader.open_markets(config.KALSHI_SERIES[stat])
    k = kalshi.parse_markets(raw)
    return k[k.parse_error.isna() & k.stat.isin(config.STATS) & k.threshold.notna()]


def read_game(g: tuple[date, str, str], tip: datetime, k: pd.DataFrame, reader, session, now: datetime,
              clock=_precise) -> dict:
    """One read of both venues' books for one game, stamped `now` (taken before the first GET):
    the matched snapshot first (Kalshi's books, then Polymarket US's listing), then Polymarket
    US's full books, paced under PM_PER_S."""
    d, away, home = g
    kg = k[k.event_ticker.map(game_of) == g]
    t0 = clock()
    k_books = reader.orderbooks(list(kg.ticker))
    t1 = clock()
    ev = polymarket_us.find_game(away, home, d, session)
    t2 = clock()
    pg = polymarket_us.prop_markets(ev) if ev else polymarket_us.prop_markets({})
    pg = pg[pg.parse_error.isna() & pg.threshold.notna()]
    pace, p_books = kalshi.Throttle(1 / PM_PER_S), {}
    for t in pg.ticker:
        pace.wait()
        p_books[t] = polymarket_us.book(t, session)
    t3 = clock()
    return {"read_utc": f"{now:%Y-%m-%d %H:%M:%S}", "tip_utc": f"{tip:%Y-%m-%d %H:%M:%S}",
            "minutes_before_tip": round((tip - now).total_seconds() / 60, 1),
            "game": f"{away} @ {home}", "et_date": d.isoformat(),
            "timing_utc": {"kalshi_books": [_ms(t0), _ms(t1)], "polymarket_top": [_ms(t1), _ms(t2)],
                           "polymarket_books": [_ms(t2), _ms(t3)]},
            "sources": {"kalshi": f"{kalshi.BASE}/markets/orderbooks",
                        "polymarket_us_top": f"{polymarket_us.GATEWAY}/v1/events/slug/<slug>",
                        "polymarket_us": f"{polymarket_us.GATEWAY}/v1/markets/<slug>/book"},
            "venues": {"kalshi": [_market(r, k_books.get(r.ticker, {})) for r in kg.itertuples(index=False)],
                       polymarket_us.VENUE: [_market(r, p_books.get(r.ticker, {}), top=True) for r in pg.itertuples(index=False)]}}


def out_of_sync(doc: dict, venue: str, ticker: str, side: str) -> bool | None:
    """True if this Polymarket US market's full book offered `side` cheaper than the matched
    snapshot did (or offered it when the snapshot had no ask): a price that wasn't there when
    Kalshi's books were read. False for Kalshi, whose books are the snapshot, and for a price at
    or above the snapshot's. None if the read has no snapshot (reads taken before it was kept)."""
    if venue != polymarket_us.VENUE:
        return False
    if "polymarket_top" not in (doc.get("timing_utc") or {}):
        return None
    for m in doc["venues"].get(venue, []):
        if m["ticker"] == ticker:
            ladder, top = m.get(side.lower()) or [], (m.get("top") or {}).get(side.lower())
            if not ladder:
                return False
            return top is None or ladder[0][0] < top - 1e-9
    return None


def ticket_legs(t: dict) -> list[tuple[str, str, str]]:
    """(venue, ticker, side) for each leg of a ticket: R1's pair fields, or a list of legs."""
    if "legs" in t:
        return [(g["venue"], g["ticker"], g["side"]) for g in t["legs"]]
    return [(t["yes_venue"], t["yes_ticker"], "yes"), (t["no_venue"], t["no_ticker"], "no")]


def save(doc: dict, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt", encoding="utf-8") as fh:
        json.dump(doc, fh, separators=(",", ":"))
    return out


def record(now: datetime | None = None, root: Path | None = None, session=None,
           problems: list[str] | None = None, clock=None) -> list[Path]:
    """Read every due game, each stamped when its own read starts (`clock`; a fixed `now` given
    without one stamps every game with it). A game that can't be read is added to `problems` and
    skipped, so the games after it are still read."""
    import requests

    clock = clock or ((lambda: now) if now else utcnow)
    now = now or clock()
    session = session or requests.Session()
    reader = kalshi.KalshiReader(session)
    k = listing(reader)
    written = []
    # The games being priced on this pass first, so a long pass reads them closest to their time.
    due = sorted(due_games(k, now).items(),
                 key=lambda gt: (abs((gt[1] - now).total_seconds() / 60 - PRICED_AT_MIN), gt[0]))
    for g, tip in due:
        start = clock().replace(microsecond=0)
        out = path_for(g, start, root)
        if out.exists():
            continue
        try:
            doc = {**read_game(g, tip, k, reader, session, start), "pass_utc": f"{now:%Y-%m-%d %H:%M:%S}"}
        except Exception as exc:
            if problems is None:
                raise
            problems.append(f"couldn't read {g[1]} @ {g[2]}: {exc}")
            continue
        written.append(save(doc, out))
    return written


def load(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def reads(root: Path | None = None, start: date | None = None) -> list[Path]:
    """Every recorded read, oldest first, from `start` on."""
    out = sorted((root or BOOKS_DIR).glob("*/*.json.gz"))
    return [p for p in out if start is None or date.fromisoformat(p.parent.name) >= start]


def one_per_game(paths: list[Path], target_min: float = 15.0) -> list[Path]:
    """The read closest to `target_min` minutes before tip for each game."""
    best: dict[tuple[str, str], tuple[float, Path]] = {}
    for p in paths:
        doc = load(p)
        k = (doc["et_date"], doc["game"])
        gap = abs(doc["minutes_before_tip"] - target_min)
        if k not in best or gap < best[k][0]:
            best[k] = (gap, p)
    return [best[k][1] for k in sorted(best)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    problems = []
    if a.record:
        for p in record(problems=problems):
            print(f"recorded {p.relative_to(config.REPO_DIR)}")
        for p in problems:
            print(f"PROBLEM: {p}")
    if a.list or not a.record:
        paths = reads()
        print(f"{len(paths)} reads, {len(one_per_game(paths))} games")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
