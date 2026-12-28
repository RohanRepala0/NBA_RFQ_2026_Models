"""Fill and size math for paper tickets: plain functions, no network, no clock.

A leg buys `contracts` from an ask ladder (cheapest first) and pays the worst price it needs for
every contract, plus the venue's fee at that order size. That is a little dearer than a real
fill, which pays each level's price, and it is how the exam prices R1. A ladder never fills more
than it has on offer.
"""
from __future__ import annotations

import math

from cold_start_usage import fees

KELLY_FRACTION = 0.25          # quarter Kelly (CLAUDE.md, Rohan's answer 5)
COMPARE_AT = 10                # contracts the venues are compared at for a leg with no venue named


def fill_price(levels, contracts: float) -> float | None:
    """The worst ask needed to fill `contracts`, or None if the ladder can't fill them."""
    got = 0.0
    for price, size in levels or []:
        got += size
        if got >= contracts - 1e-9:
            return float(price)
    return None


def on_offer(levels, limit: float) -> float:
    """Contracts on offer at or below `limit`."""
    return sum(size for price, size in levels or [] if price <= limit + 1e-9)


def all_in(venue: str, price: float, contracts: float, rate=None) -> float:
    """One contract's cost with the venue's fee for an order of `contracts`."""
    return fees.all_in_cost(venue, price, contracts=contracts, rate=rate)


def market(doc: dict, venue: str, ticker: str) -> dict | None:
    return next((m for m in (doc.get("venues") or {}).get(venue, []) if m.get("ticker") == ticker), None)


def better_ask(doc: dict, key: str, stat: str, threshold: int, side: str, contracts: float = COMPARE_AT) -> dict | None:
    """The venue whose ask for this contract costs least after its fee at `contracts`: the
    {venue, ticker} to buy, or None if neither venue can fill that many."""
    best = None
    for venue in sorted((doc.get("venues") or {})):
        for m in doc["venues"][venue]:
            if (m.get("key"), m.get("stat"), m.get("threshold")) != (key, stat, threshold):
                continue
            p = fill_price(m.get(side.lower()), contracts)
            if p is None or not 0 < p < 1:
                continue
            cost = all_in(venue, p, contracts, m.get("fee_rate"))
            if best is None or cost < best["cost"] - 1e-12:
                best = {"venue": venue, "ticker": m["ticker"], "cost": cost}
    return best


def kelly_usd(p_model: float, cost: float, bankroll: float, kept: float, fraction: float = KELLY_FRACTION) -> float:
    """Rohan's ticket size: quarter Kelly on the model's probability after pulling it toward the
    price. `kept` is the share of the model's edge over the price that held up on practice
    tickets (lab.coach), clamped to 0..1: 0 means the price was right and nothing is bet."""
    if not (0 < cost < 1) or not math.isfinite(p_model) or bankroll <= 0:
        return 0.0
    k = min(1.0, max(0.0, kept if kept is not None and math.isfinite(kept) else 0.0))
    p = cost + k * (p_model - cost)
    edge = (p - cost) / (1 - cost)
    return max(0.0, fraction * edge * bankroll)
