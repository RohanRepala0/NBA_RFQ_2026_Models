"""R1, cross-venue arbitrage (reports/ideas.md, 2026-12-25).

15 minutes before tip, for every player and stat listed on both venues, buy YES N+ on one venue
and NO M+ (M at least N) on the other when the prices to fill 10 contracts, fees included, add up
to $0.99 or less. That locks in at least 1c. One ticket per player and stat (the cheapest pair),
sized to the most contracts both books fill at those prices, up to the desk's 2% cap.

The pair pays at least $1 whatever the player does: YES N+ pays when he reaches N, and NO M+ pays
when he stays under M, and M >= N means at least one of them happens. The one exception is a
player who doesn't play: each venue settles him at a fair price it sets, and the two can differ.

Input: one read of both venues' books for one game (lab/books.py's format). Output: tickets.
Same input, same output: no clock, no network, no randomness.
"""
from __future__ import annotations

import math

from cold_start_usage import fees

RULE = "R1"
NAME = "Cross-venue arbitrage"
MAX_COST = 0.99          # both legs, fees included, per $1 the pair pays
CONTRACTS = 10           # the size every price is checked at
CAP_USD = 100.0          # 2% of the $5,000 paper bankroll; the risk wall applies the live cap


def fill_price(levels, contracts: float):
    """Worst price paid to fill `contracts` from an ask ladder (cheapest first), else None."""
    got = 0.0
    for price, size in levels or []:
        got += size
        if got >= contracts - 1e-9:
            return price
    return None


def size_at(levels, limit: float) -> float:
    """Contracts on offer at or below `limit`."""
    return sum(size for price, size in levels or [] if price <= limit + 1e-9)


def _leg_cost(venue: str, price: float, contracts: float, rate) -> float:
    return fees.all_in_cost(venue, price, contracts=contracts, rate=rate)


def tickets(read: dict) -> list[dict]:
    """Every R1 ticket in one read: {"venues": {venue: [market, ...]}}, where each market has
    key, player, stat, threshold, ticker, yes and no (ask ladders, cheapest first), fee_rate."""
    venues = read.get("venues") or {}
    names = sorted(venues)
    best: dict[tuple, dict] = {}
    for yes_venue in names:
        for no_venue in names:
            if yes_venue == no_venue:
                continue
            for y in venues[yes_venue]:
                py = fill_price(y.get("yes"), CONTRACTS)
                if py is None or not 0 < py < 1:
                    continue
                for n in venues[no_venue]:
                    if (n["key"], n["stat"]) != (y["key"], y["stat"]) or n["threshold"] < y["threshold"]:
                        continue
                    pn = fill_price(n.get("no"), CONTRACTS)
                    if pn is None or not 0 < pn < 1:
                        continue
                    cost10 = _leg_cost(yes_venue, py, CONTRACTS, y.get("fee_rate")) + \
                        _leg_cost(no_venue, pn, CONTRACTS, n.get("fee_rate"))
                    if cost10 > MAX_COST + 1e-9:
                        continue
                    qty = min(size_at(y.get("yes"), py), size_at(n.get("no"), pn))
                    qty = min(qty, math.floor(CAP_USD / cost10))
                    if qty < CONTRACTS:
                        continue
                    cost = (_leg_cost(yes_venue, py, qty, y.get("fee_rate")) +
                            _leg_cost(no_venue, pn, qty, n.get("fee_rate")))
                    t = {"rule": RULE, "player": y["player"], "key": y["key"], "stat": y["stat"],
                         "yes_venue": yes_venue, "yes_ticker": y["ticker"], "yes_threshold": y["threshold"], "yes_price": py,
                         "no_venue": no_venue, "no_ticker": n["ticker"], "no_threshold": n["threshold"], "no_price": pn,
                         "contracts": qty, "cost_per_pair": round(cost, 4), "staked": round(qty * cost, 2)}
                    k = (y["key"], y["stat"])
                    if k not in best or t["cost_per_pair"] < best[k]["cost_per_pair"]:
                        best[k] = t
    return [best[k] for k in sorted(best)]


def payoff(ticket: dict, yes_value: float, no_market_yes_value: float) -> float:
    """What one pair pays per contract: the YES leg's settlement plus 1 minus the NO market's
    YES settlement (both 1, 0 or a fair price for a player who didn't play)."""
    return yes_value + (1 - no_market_yes_value)
