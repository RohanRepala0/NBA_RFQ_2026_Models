"""Figures for docs/STRESS_TEST.md, from the exam's own reads: how thin the books are, and how close
R1 has come to its $0.99 limit. Reads files only: no network.

    python -m lab.stress
"""
from __future__ import annotations

import statistics
from pathlib import Path

from lab import books, exam
from lab.strategies import r1_cross_venue_arb as r1


def cheapest_pair(read: dict) -> float | None:
    """R1's cheapest pair at its 10 contracts, fees included, before its $0.99 limit: the same
    pairs R1 prices (YES N+ on one venue, NO M+ on the other, M at least N), with no limit."""
    venues = read.get("venues") or {}
    best = None
    for yv in venues:
        for nv in venues:
            if yv == nv:
                continue
            for y in venues[yv]:
                py = r1.fill_price(y.get("yes"), r1.CONTRACTS)
                if py is None or not 0 < py < 1:
                    continue
                for n in venues[nv]:
                    if (n["key"], n["stat"]) != (y["key"], y["stat"]) or n["threshold"] < y["threshold"]:
                        continue
                    pn = r1.fill_price(n.get("no"), r1.CONTRACTS)
                    if pn is None or not 0 < pn < 1:
                        continue
                    c = r1._leg_cost(yv, py, r1.CONTRACTS, y.get("fee_rate")) + \
                        r1._leg_cost(nv, pn, r1.CONTRACTS, n.get("fee_rate"))
                    best = c if best is None or c < best else best
    return best


def figures(root: Path | None = None) -> dict:
    paths = books.reads(root, exam.EXAM_START)
    ladders: dict[str, list[int]] = {}          # venue: [ladders, empty, less than 1 contract on top]
    pairs = []
    for p in paths:
        doc = books.load(p)
        for venue, ms in (doc.get("venues") or {}).items():
            n = ladders.setdefault(venue, [0, 0, 0])
            for m in ms:
                for side in ("yes", "no"):
                    lad = m.get(side) or []
                    n[0] += 1
                    n[1] += not lad
                    n[2] += bool(lad) and lad[0][1] < 1
        c = cheapest_pair(doc)
        if c is not None:
            pairs.append((c, p.name))
    pairs.sort()
    return {"reads": len(paths), "games": len(books.one_per_game(paths)), "ladders": ladders,
            "reads_with_a_pair": len(pairs),
            "cheapest_pair": pairs[0] if pairs else None,
            "median_cheapest_pair": statistics.median(c for c, _ in pairs) if pairs else None,
            "pairs_under_limit": sum(c <= r1.MAX_COST + 1e-9 for c, _ in pairs)}


def main() -> int:
    f = figures()
    print(f"{f['reads']} exam reads of {f['games']} games, from {exam.EXAM_START}")
    for venue, (n, empty, dust) in sorted(f["ladders"].items()):
        print(f"{venue}: {n} ask ladders, {empty} empty, {dust} with less than one contract at the best price")
    if f["cheapest_pair"]:
        c, name = f["cheapest_pair"]
        print(f"R1's cheapest pair at {r1.CONTRACTS} contracts, fees included: ${c:.4f} ({name}); "
              f"median of each read's cheapest ${f['median_cheapest_pair']:.4f}; "
              f"{f['pairs_under_limit']} of {f['reads_with_a_pair']} reads had one at or under ${r1.MAX_COST:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
