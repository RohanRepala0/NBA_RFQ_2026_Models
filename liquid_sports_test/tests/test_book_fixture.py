"""Regression: the Oct 29, 2026 76ers vs Knicks book (market 17603, depth 20).
Expected values are from handoff section 5, re-verified on Dec 4."""
from pathlib import Path

import pytest

from liquid_sports_test.metrics import book_metrics, depth_within, market_buy, mid, spread
from liquid_sports_test.parse_book import BookParseError, parse_coinvest_text

FIX = Path(__file__).parent / "fixtures" / "phi_nyk_20261029.txt"
TOL = 0.01


@pytest.fixture(scope="module")
def book():
    return parse_coinvest_text(FIX.read_text())


def test_levels_parsed_with_comma_sizes(book):
    assert len(book.bids) == 20 and len(book.asks) == 20
    assert book.bids[2].contracts == 1000  # "52.968% x 1,000"
    assert book.asks[-1].contracts == 1505  # "99.667% x 1,505"


def test_mid_and_spread(book):
    assert mid(book) == pytest.approx(53.13, abs=TOL)
    assert spread(book) == pytest.approx(0.27, abs=TOL)


def test_depth(book):
    m = mid(book)
    assert depth_within(book.asks, m, 1) == pytest.approx(1746, abs=1)
    assert depth_within(book.asks, m, 3) == pytest.approx(2309, abs=1)
    assert depth_within(book.bids, m, 3) == pytest.approx(2594, abs=1)


@pytest.mark.parametrize("usd,slip", [(250, 0.26), (500, 0.32), (1000, 0.35)])
def test_market_buy_slippage(book, usd, slip):
    w = market_buy(book, usd)
    assert w.full
    assert w.slippage_c == pytest.approx(slip, abs=TOL)


def test_2500_only_partially_fills(book):
    w = market_buy(book, 2500)
    assert not w.full
    assert w.filled_usd == pytest.approx(2309, abs=1)
    assert w.describe() == "only $2,309 fills"


def test_book_metrics_row(book):
    row = book_metrics(book)
    assert row["ask_1c"] == pytest.approx(1746, abs=1)
    assert row["fill_2500"] == pytest.approx(2309, abs=1)


@pytest.mark.parametrize("bad", [
    "",
    "Orderbook for marketID 1\nno book here",
    "Outcome 0: bids 53.0% x 10, 52.9% @ 5; asks 53.2% x 10",       # unreadable level
    "Outcome 0: bids 53.0% x 10; asks ",                              # empty side
    "Outcome 0: bids 53.0% x 10, 53.5% x 5; asks 54% x 1",            # bids unsorted
    "Outcome 0: bids 53.5% x 10; asks 53.0% x 5",                     # crossed
    "Outcome 0: bids 53.0 x 10; asks 54.0 x 5",                       # no % sign (format change)
])
def test_fails_loudly(bad):
    with pytest.raises(BookParseError):
        parse_coinvest_text(bad)
