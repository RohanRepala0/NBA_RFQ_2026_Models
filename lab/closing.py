"""How prices moved between the read the desk prices on and the last read before tip.

The desk prices each game on its pass 15 minutes before tip, and the exam takes the read closest
to 15. The recorder reads each game again about 7 minutes before tip. The move between the two
(edge-machine checks its buys against closing prices the same way) says two things:
  - for the market: how much of the book moves in those minutes, and which way, so whether 15
    minutes is a good time to buy;
  - for a ticket: whether the price it paid was still the price at the last read. Above zero,
    the price rose after it bought; below zero, it fell and the buy was early.
From our own reads only: no new source, and no outcome. A move isn't a result. A ticket bought
before its price rose can still lose, and one bought before it fell can still win.

python -m lab.closing [--date YYYY-MM-DD]     one night's moves by venue (default: the last recorded)
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
from pathlib import Path

from . import books

TARGET_MIN = 15.0


def reads_by_game(paths: list[Path]) -> dict[tuple[str, str], list[dict]]:
    out: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for p in paths:
        doc = books.load(p)
        out[(doc["et_date"], doc["game"])].append({**doc, "_file": p.name})
    return out


def priced_and_last(docs: list[dict]) -> tuple[dict, dict] | None:
    """The read closest to 15 minutes before tip, and the last read before tip after it."""
    at = min(docs, key=lambda d: abs(d["minutes_before_tip"] - TARGET_MIN))
    later = [d for d in docs if 0 < d["minutes_before_tip"] < at["minutes_before_tip"]]
    return (at, min(later, key=lambda d: d["minutes_before_tip"])) if later else None


def best_ask(doc: dict, venue: str, ticker: str, side: str) -> float | None:
    for m in doc["venues"].get(venue, []):
        if m["ticker"] == ticker:
            ladder = m.get(side.lower()) or []
            return float(ladder[0][0]) if ladder else None
    return None


def market_moves(night: date | str, root: Path | None = None) -> dict[str, dict]:
    """For each venue: best asks on both reads, how many moved, up and down, and the mean move in
    cents, over every game of the night and both sides of every market."""
    night = str(night)
    paths = [p for p in books.reads(root, date.fromisoformat(night)) if p.parent.name == night]
    out = {}
    for (_, _), docs in sorted(reads_by_game(paths).items()):
        pair = priced_and_last(docs)
        if not pair:
            continue
        at, last = pair
        for venue, markets in at["venues"].items():
            v = out.setdefault(venue, {"asks": 0, "moved": 0, "up": 0, "down": 0, "sum_c": 0.0, "games": 0})
            v["games"] += 1
            for m in markets:
                for side in ("yes", "no"):
                    a, b = best_ask(at, venue, m["ticker"], side), best_ask(last, venue, m["ticker"], side)
                    if a is None or b is None:
                        continue
                    v["asks"] += 1
                    move = round(100 * (b - a), 4)
                    v["sum_c"] += move
                    if move:
                        v["moved"] += 1
                        v["up" if move > 0 else "down"] += 1
    for v in out.values():
        v["mean_c"] = round(v.pop("sum_c") / v["asks"], 2) if v["asks"] else None
    return out


def _paid(t: dict) -> list[tuple[str, str, str, float]]:
    if "legs" in t:
        return [(g["venue"], g["ticker"], g["side"], float(g.get("ask", g.get("price")))) for g in t["legs"]]
    return [(t["yes_venue"], t["yes_ticker"], "yes", float(t["yes_price"])),
            (t["no_venue"], t["no_ticker"], "no", float(t["no_price"]))]


def ticket_move(t: dict, last: dict) -> float | None:
    """Cents a contract, summed over the ticket's legs: the last read's best ask minus the price
    paid. None if a leg has no ask on the last read."""
    total = 0.0
    for venue, ticker, side, price in _paid(t):
        b = best_ask(last, venue, ticker, side)
        if b is None:
            return None
        total += 100 * (b - price)
    return round(total, 4)


def ticket_moves(tickets: list[dict], paths: list[Path]) -> list[float]:
    """The closing move of every ticket (exam rows with et_date, game and read_file) that has a
    later read of its game."""
    by = reads_by_game(paths)
    out = []
    for t in tickets:
        docs = by.get((t["et_date"], t["game"]), [])
        at = next((d for d in docs if d["_file"] == t["read_file"]), None)
        later = [d for d in docs if at and 0 < d["minutes_before_tip"] < at["minutes_before_tip"]]
        if later:
            m = ticket_move(t, min(later, key=lambda d: d["minutes_before_tip"]))
            if m is not None:
                out.append(m)
    return out


def describe(night: str, moves: dict[str, dict]) -> list[str]:
    names = {"kalshi": "Kalshi", "polymarket_us": "Polymarket US"}
    out = []
    for venue, v in sorted(moves.items()):
        if v["asks"]:
            out.append(f"{names.get(venue, venue)}: {v['moved']} of {v['asks']} best asks moved ({v['up']} up, "
                       f"{v['down']} down), mean {v['mean_c']:+.2f}c, over {v['games']} games")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--date", default=None)
    a = ap.parse_args(argv)
    night = a.date or max((p.parent.name for p in books.reads()), default=None)
    if not night:
        print("No reads recorded yet.")
        return 0
    lines = describe(night, market_moves(night))
    print(f"Closing move, {night}: from the read closest to 15 minutes before tip to the last read before tip")
    for line in lines or ["no game has two reads"]:
        print(f"  {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
