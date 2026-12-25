from datetime import date

import pandas as pd
import pytest

from cold_start_usage import crossvenue, fees


def _k(rows):
    return pd.DataFrame([{"key": "a b", "stat": "points", "player": "A B", "ticker": f"K{i}", **r}
                         for i, r in enumerate(rows)])


def _p(rows):
    return pd.DataFrame([{"key": "a b", "stat": "points", "player": "A B", "ticker": f"P{i}", "fee_rate": 0.0695, **r}
                         for i, r in enumerate(rows)])


def test_game_of_reads_the_event_ticker():
    assert crossvenue.game_of("KXNBAPTS-26DEC25OKCMIN") == (date(2026, 12, 25), "OKC", "MIN")
    assert crossvenue.game_of("KXNBAPTS-junk") is None


def test_arbitrage_pays_at_least_a_dollar_and_skips_lower_no_rungs():
    k = _k([{"threshold": 25, "yes_bid": 0.38, "yes_ask": 0.40, "no_ask": 0.62}])
    p = _p([{"threshold": 25, "yes_bid": 0.62, "yes_ask": 0.66, "no_ask": 0.38},
            {"threshold": 20, "yes_bid": 0.80, "yes_ask": 0.83, "no_ask": 0.20}])
    arb = crossvenue.arbitrage(k, p)
    best = arb.iloc[0]
    paid = fees.all_in_cost("kalshi", 0.40) + fees.all_in_cost("polymarket_us", 0.38, rate=0.0695)
    assert (best.yes, best.no) == ("kalshi 25+", "polymarket_us 25+")
    assert best.edge_c == pytest.approx(100 * (1 - paid), abs=0.01)
    # NO 20+ with YES 25+ can lose both legs (a 22-point night), so it is never paired
    assert not ((arb.yes == "kalshi 25+") & (arb.no == "polymarket_us 20+")).any()


def test_gap_is_the_other_venues_mid_minus_the_all_in_ask():
    k = _k([{"threshold": 25, "yes_bid": 0.48, "yes_ask": 0.52, "no_ask": 0.52}])
    p = _p([{"threshold": 25, "yes_bid": 0.40, "yes_ask": 0.44, "no_ask": 0.60}])
    g = crossvenue.gaps(k, p)
    top = g.iloc[0]
    assert (top.buy, top.side) == ("polymarket_us", "YES")
    assert top.gap_c == pytest.approx(100 * (0.50 - fees.all_in_cost("polymarket_us", 0.44, rate=0.0695)), abs=0.01)
    # a one-sided reference book has no midpoint, so nothing is measured against it
    one_sided = _p([{"threshold": 25, "yes_bid": 0.0, "yes_ask": 0.44, "no_ask": 1.0}])
    assert (crossvenue.gaps(k, one_sided).buy == "kalshi").sum() == 0


def test_ladder_arbitrage_within_one_venue_needs_a_higher_no_rung():
    p = _p([{"threshold": 20, "yes_bid": 0.55, "yes_ask": 0.30, "no_ask": 0.45},
            {"threshold": 25, "yes_bid": 0.40, "yes_ask": 0.42, "no_ask": 0.60}])
    arb = crossvenue.ladder_arbitrage(p, "polymarket_us")
    assert list(arb.yes) == ["polymarket_us 20+"] and list(arb.no) == ["polymarket_us 25+"]
    paid = fees.all_in_cost("polymarket_us", 0.30, rate=0.0695) + fees.all_in_cost("polymarket_us", 0.60, rate=0.0695)
    assert arb.cost.iloc[0] == pytest.approx(paid, abs=1e-4)


def test_fill_price_walks_the_book_and_ignores_dust():
    levels = [(0.05, 0.06), (0.11, 1.0), (0.12, 20.0)]
    assert crossvenue.fill_price(levels, 10) == 0.12
    assert crossvenue.fill_price(levels, 1) == 0.11
    assert crossvenue.fill_price(levels[:2], 10) is None
