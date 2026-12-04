"""Book metrics (handoff section 5).

- Mid = (best bid + best ask) / 2. Spread = best ask - best bid.
- Depth within c cents = sum of level dollars with |price - mid| <= c.
- Placeholder filter: only levels within 3 cents of mid count for fills.
- Market-buy cost for $X: walk asks from best, stop at any level more than 3c
  above mid; at each level take min(remaining $, level $).
  Slippage = (cost / contracts * 100) - mid, in cents.
"""
from __future__ import annotations

from dataclasses import dataclass

from .config import DEPTH_BANDS_C, PLACEHOLDER_BAND_C, TICKETS_USD
from .parse_book import Book, Level

_EPS = 1e-9


class OneSidedBook(ValueError):
    """Mid is undefined when either side is empty."""


def mid(book: Book) -> float:
    if not book.bids or not book.asks:
        raise OneSidedBook(f"bids={len(book.bids)} asks={len(book.asks)}")
    return (book.bids[0].price_c + book.asks[0].price_c) / 2.0


def spread(book: Book) -> float:
    if not book.bids or not book.asks:
        raise OneSidedBook(f"bids={len(book.bids)} asks={len(book.asks)}")
    return book.asks[0].price_c - book.bids[0].price_c


def depth_within(levels: list[Level], m: float, cents: float) -> float:
    return sum(l.dollars for l in levels if abs(l.price_c - m) <= cents + _EPS)


@dataclass
class Walk:
    target_usd: float
    filled_usd: float
    contracts: float
    avg_price_c: float | None
    slippage_c: float | None  # avg price minus mid, cents (includes half the spread)

    @property
    def full(self) -> bool:
        return self.filled_usd >= self.target_usd - 1e-6

    def describe(self) -> str:
        if self.slippage_c is None:
            return "nothing fills within 3c"
        if self.full:
            return f"{self.slippage_c:+.2f}c"
        return f"only ${self.filled_usd:,.0f} fills"


def market_buy(book: Book, usd: float, band_c: float = PLACEHOLDER_BAND_C) -> Walk:
    m = mid(book)
    remaining, cost, contracts = float(usd), 0.0, 0.0
    for l in book.asks:
        if l.price_c > m + band_c + _EPS:
            break
        take = min(remaining, l.dollars)
        cost += take
        contracts += take / (l.price_c / 100.0)
        remaining -= take
        if remaining <= _EPS:
            break
    if contracts <= 0:
        return Walk(usd, 0.0, 0.0, None, None)
    avg = cost / contracts * 100.0
    return Walk(usd, cost, contracts, avg, avg - m)


def book_metrics(book: Book) -> dict:
    """All per-snapshot numbers for one outcome's book (buying outcome 0 walks
    its asks; buying the other outcome walks this book's bids, mirrored)."""
    out: dict = {"n_bids": len(book.bids), "n_asks": len(book.asks)}
    try:
        m, s = mid(book), spread(book)
    except OneSidedBook:
        out.update(mid=None, spread=None, one_sided=True)
        return out
    out.update(mid=m, spread=s, one_sided=False,
               best_bid=book.bids[0].price_c, best_ask=book.asks[0].price_c)
    for c in DEPTH_BANDS_C:
        tag = f"{c:g}c"
        out[f"ask_{tag}"] = depth_within(book.asks, m, c)
        out[f"bid_{tag}"] = depth_within(book.bids, m, c)
    other = book.mirrored()
    for usd in TICKETS_USD:
        w = market_buy(book, usd)
        out[f"slip_{usd}"] = w.slippage_c
        out[f"fill_{usd}"] = w.filled_usd
        w1 = market_buy(other, usd)
        out[f"o1_slip_{usd}"] = w1.slippage_c
        out[f"o1_fill_{usd}"] = w1.filled_usd
    return out
