"""Turn order-book responses into price levels.

Two sources, one shape:
- Co-Invest `show_prediction_orderbook` text: "Outcome 0: bids 53.001% x 165, ...; asks ..."
- Hyperliquid public `l2Book` JSON for coin "#<market_id><outcome_id>".

Prices are cents per $1 contract (the Co-Invest tool prints them as `%`).
The parser fails loudly on anything it can't read: it never returns an empty
book in place of an error.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field


class BookParseError(ValueError):
    """Raised when a response can't be read as an order book."""


@dataclass(frozen=True)
class Level:
    price_c: float  # cents per $1 contract
    contracts: float

    @property
    def dollars(self) -> float:
        return self.price_c / 100.0 * self.contracts


@dataclass
class Book:
    bids: list[Level]  # best (highest) first
    asks: list[Level]  # best (lowest) first
    market_id: str | None = None
    outcome_id: str | None = None
    source: str = ""
    exchange_time_ms: int | None = None
    orders_per_level: dict = field(default_factory=dict)  # side -> [n, ...] when known

    def mirrored(self) -> "Book":
        """The other outcome's book. In a two-outcome market, buying outcome 1
        at p is the same trade as selling outcome 0 at 100 - p."""
        other = None
        if self.outcome_id in ("0", "1"):
            other = "1" if self.outcome_id == "0" else "0"
        return Book(
            bids=[Level(round(100.0 - l.price_c, 6), l.contracts) for l in self.asks],
            asks=[Level(round(100.0 - l.price_c, 6), l.contracts) for l in self.bids],
            market_id=self.market_id,
            outcome_id=other,
            source=self.source + "+mirrored",
            exchange_time_ms=self.exchange_time_ms,
        )


# A level: "53.001% x 165" or "47.528% x 10,036" (thousands separators have no space).
_LEVEL_RE = re.compile(r"(\d+(?:\.\d+)?)%\s*x\s*(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)")
_OUTCOME_RE = re.compile(r"Outcome\s+(\S+?):\s*bids\s+(.*?);\s*asks\s+(.*)$", re.MULTILINE)
_MARKET_RE = re.compile(r"marketID\s+(\d+)")


def _parse_side(text: str, side: str) -> list[Level]:
    text = text.strip().rstrip(".")
    items = [t.strip() for t in re.split(r",\s+", text) if t.strip()]
    levels: list[Level] = []
    for item in items:
        m = _LEVEL_RE.fullmatch(item)
        if not m:
            raise BookParseError(f"Unreadable {side} level {item!r} in {text[:120]!r}")
        price = float(m.group(1))
        size = float(m.group(2).replace(",", ""))
        levels.append(Level(price, size))
    if not levels:
        raise BookParseError(f"No {side} levels found in {text[:120]!r}")
    return levels


def _validate(book: Book) -> Book:
    for side, levels in (("bid", book.bids), ("ask", book.asks)):
        for l in levels:
            if not (0.0 < l.price_c < 100.0):
                raise BookParseError(f"{side} price {l.price_c} outside (0, 100) cents")
            if l.contracts <= 0:
                raise BookParseError(f"{side} size {l.contracts} not positive")
    if any(book.bids[i].price_c < book.bids[i + 1].price_c for i in range(len(book.bids) - 1)):
        raise BookParseError("Bids are not sorted best-first (descending)")
    if any(book.asks[i].price_c > book.asks[i + 1].price_c for i in range(len(book.asks) - 1)):
        raise BookParseError("Asks are not sorted best-first (ascending)")
    if book.bids and book.asks and book.bids[0].price_c >= book.asks[0].price_c:
        raise BookParseError(
            f"Crossed or locked book: best bid {book.bids[0].price_c} >= best ask {book.asks[0].price_c}")
    return book


def parse_coinvest_text(text: str, outcome_id: str | None = None) -> Book:
    """Parse Co-Invest `show_prediction_orderbook` text.

    If the text holds more than one outcome line, pass outcome_id to pick one.
    """
    if not isinstance(text, str) or not text.strip():
        raise BookParseError("Empty response")
    matches = list(_OUTCOME_RE.finditer(text))
    if not matches:
        raise BookParseError(f"No 'Outcome N: bids ...; asks ...' line found in {text[:160]!r}")
    if outcome_id is not None:
        matches = [m for m in matches if m.group(1) == str(outcome_id)]
        if not matches:
            raise BookParseError(f"Outcome {outcome_id} not in response")
    if len(matches) > 1:
        raise BookParseError("Several outcome lines; pass outcome_id to choose one")
    m = matches[0]
    bids = _parse_side(m.group(2), "bid")
    asks = _parse_side(m.group(3), "ask")
    # Cross-check: every '% x' token must have been read.
    tokens = len(re.findall(r"%\s*x", m.group(2) + " ; " + m.group(3)))
    if tokens != len(bids) + len(asks):
        raise BookParseError(f"Read {len(bids) + len(asks)} levels but saw {tokens} '% x' tokens")
    mk = _MARKET_RE.search(text)
    return _validate(Book(bids=bids, asks=asks, market_id=mk.group(1) if mk else None,
                          outcome_id=m.group(1), source="coinvest"))


def hl_coin(market_id: str | int, outcome_id: str | int) -> str:
    """Hyperliquid's public coin name for a HIP-4 outcome side: '#' + market id + side."""
    return f"#{int(market_id)}{int(outcome_id)}"


def parse_hl_l2book(body: str | dict, market_id: str | None = None,
                    outcome_id: str | None = None) -> Book:
    """Parse Hyperliquid public `l2Book` JSON (prices are dollars per contract)."""
    data = json.loads(body) if isinstance(body, str) else body
    if data is None:
        raise BookParseError("l2Book returned null (unknown coin?)")
    try:
        bids_raw, asks_raw = data["levels"]
    except (KeyError, TypeError, ValueError) as exc:
        raise BookParseError(f"l2Book JSON has no [bids, asks] levels: {str(data)[:160]!r}") from exc

    def side(raw, name):
        out = []
        for l in raw:
            try:
                out.append(Level(round(float(l["px"]) * 100.0, 6), float(l["sz"])))
            except (KeyError, TypeError, ValueError) as exc:
                raise BookParseError(f"Unreadable {name} level {l!r}") from exc
        return out

    coin = data.get("coin", "")
    if market_id is None and coin.startswith("#") and len(coin) > 2:
        market_id, outcome_id = coin[1:-1], coin[-1]
    book = Book(bids=side(bids_raw, "bid"), asks=side(asks_raw, "ask"),
                market_id=market_id, outcome_id=outcome_id, source="hl_public",
                exchange_time_ms=data.get("time"),
                orders_per_level={"bid": [l.get("n") for l in bids_raw],
                                  "ask": [l.get("n") for l in asks_raw]})
    return _validate(book)
