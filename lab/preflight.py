"""Check once a day, before the first tip, that both venues still list tonight's props and that
our code still reads them. (Adapted from edge-machine's lane preflight.)

For tonight's ET slate:
  Kalshi         each stat's series answers, its markets parse, and each game has markets
  Polymarket US  each game is found and its props parse
  both           each game has players listed on both venues, the pairs R1 prices

A PROBLEM is something our code can't read: a series or game that errors, or markets that are
listed but none of which parse. That fails the run, because a changed format would otherwise empty
the exam's reads in silence. A warning is a fact that may be normal: props not posted yet, or a
game Polymarket US doesn't list.

The result goes to lab/data/preflight/<ET date>.json, which the brief reads (lab.health).

python -m lab.preflight               check now, and save the result
python -m lab.preflight --once-a-day  the same, unless today's file exists or it's outside game hours

Public GETs only, no key, no SportsGameOdds objects. Nothing here places an order.
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

from cold_start_usage import config, kalshi, polymarket_us
from cold_start_usage.crossvenue import game_of
from cold_start_usage.schedule import et_date

DIR = Path(__file__).resolve().parent / "data" / "preflight"
GAME_HOURS_UTC = (15, 4)       # from 10 am to 11 pm ET in winter: tonight's props are posted by then


def path_for(d: date, root: Path | None = None) -> Path:
    return (root or DIR) / f"{d.isoformat()}.json"


def _parsed(df: pd.DataFrame) -> pd.DataFrame:
    return df[df.parse_error.isna() & df.stat.isin(config.STATS) & df.threshold.notna()]


def _first_error(df: pd.DataFrame) -> str:
    errs = df.parse_error.dropna()
    return str(errs.iloc[0]) if len(errs) else ""


def check(now: datetime, reader, session) -> dict:
    """One preflight of tonight's slate. `now` is naive UTC."""
    d = et_date(now)
    problems, warnings, raw = [], [], []
    for stat in config.STATS:
        series = config.KALSHI_SERIES[stat]
        try:
            raw += reader.open_markets(series)
        except Exception as exc:
            problems.append(f"Kalshi {series} can't be read: {exc}")
    k = kalshi.parse_markets(raw)
    bad = int(k.parse_error.notna().sum()) if len(k) else 0
    if len(k) and bad == len(k):
        problems.append(f"Kalshi: none of its {len(k)} open markets parse, e.g. {_first_error(k)}")
    elif bad:
        warnings.append(f"Kalshi: {bad} of {len(k)} open markets don't parse, e.g. {_first_error(k)}")
    ok = _parsed(k) if len(k) else k
    games = {}
    if len(ok):
        for event, tip in ok.dropna(subset=["tip_est"]).groupby("event_ticker").tip_est.min().items():
            g = game_of(event)
            if g and g[0] == d:
                games[g] = tip
    if not games:
        warnings.append(f"Kalshi lists no player props for {d} yet")
    out = []
    for g, tip in sorted(games.items(), key=lambda x: (x[1], x[0])):
        _, away, home = g
        kg = ok[ok.event_ticker.map(game_of) == g]
        row = {"game": f"{away} @ {home}", "tip_utc": f"{pd.Timestamp(tip):%Y-%m-%d %H:%M:%S}",
               "kalshi_markets": int(len(kg)), "polymarket_markets": 0, "polymarket_parse_errors": 0, "on_both": 0}
        try:
            ev = polymarket_us.find_game(away, home, d, session)
        except Exception as exc:
            problems.append(f"Polymarket US can't be read for {away} @ {home}: {exc}")
            out.append(row)
            continue
        if ev is None:
            warnings.append(f"Polymarket US doesn't list {away} @ {home}")
            out.append(row)
            continue
        pg = polymarket_us.prop_markets(ev)
        p_bad = int(pg.parse_error.notna().sum()) if len(pg) else 0
        row.update(polymarket_markets=int(len(pg)), polymarket_parse_errors=p_bad)
        if not len(pg):
            warnings.append(f"Polymarket US has no player props for {away} @ {home} yet")
        elif p_bad == len(pg):
            problems.append(f"Polymarket US: none of the {len(pg)} props for {away} @ {home} parse, e.g. {_first_error(pg)}")
        else:
            if p_bad:
                warnings.append(f"Polymarket US: {p_bad} of {len(pg)} props for {away} @ {home} don't parse, e.g. {_first_error(pg)}")
            both = set(zip(kg.key, kg.stat)) & set(zip(_parsed(pg).key, _parsed(pg).stat))
            row["on_both"] = len(both)
            if not both:
                warnings.append(f"no player-stat is listed on both venues for {away} @ {home}")
        out.append(row)
    return {"checked_utc": f"{now:%Y-%m-%d %H:%M:%S}", "et_date": d.isoformat(), "games": out,
            "problems": problems, "warnings": warnings}


def save(doc: dict, root: Path | None = None) -> Path:
    p = path_for(date.fromisoformat(doc["et_date"]), root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, indent=1) + "\n")
    return p


def load(d: date, root: Path | None = None) -> dict | None:
    p = path_for(d, root)
    return json.loads(p.read_text()) if p.exists() else None


def in_game_hours(now: datetime) -> bool:
    start, end = GAME_HOURS_UTC
    return now.hour >= start or now.hour < end


def main(argv=None, now: datetime | None = None, root: Path | None = None, reader=None, session=None, out=print) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--once-a-day", action="store_true")
    a = ap.parse_args(argv)
    now = now or datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    if a.once_a_day and (not in_game_hours(now) or path_for(et_date(now), root).exists()):
        return 0
    if reader is None:
        import requests
        session = session or requests.Session()
        reader = kalshi.KalshiReader(session)
    doc = check(now, reader, session)
    save(doc, root)
    n = len(doc["games"])
    out(f"Preflight {doc['et_date']}: {n} game{'' if n == 1 else 's'} on Kalshi, "
        f"{sum(g['polymarket_markets'] > 0 for g in doc['games'])} with Polymarket US props, "
        f"{sum(g['on_both'] > 0 for g in doc['games'])} with players on both venues")
    for w in doc["warnings"]:
        out(f"  warning: {w}")
    for p in doc["problems"]:
        out(f"PROBLEM: {p}")
    return 1 if doc["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
