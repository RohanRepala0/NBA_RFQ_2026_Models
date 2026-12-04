"""The public Hyperliquid book and Co-Invest's text describe the same book."""
import json
from pathlib import Path

import pytest

from liquid_sports_test.metrics import book_metrics, mid
from liquid_sports_test.parse_book import BookParseError, hl_coin, parse_coinvest_text, parse_hl_l2book

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def test_coin_name():
    assert hl_coin("54724", "0") == "#547240"
    assert hl_coin(17603, 1) == "#176031"


def test_public_book_parses_and_mirrors():
    b0 = parse_hl_l2book((RAW / "hl" / "20261204T194328Z_l2Book_547240.json").read_text())
    b1 = parse_hl_l2book((RAW / "hl" / "20261204T194330Z_l2Book_547241.json").read_text())
    assert (b0.market_id, b0.outcome_id) == ("54724", "0")
    assert len(b0.bids) == 20
    # Outcome 1's bids are outcome 0's asks at 100 - p, same sizes (one unified book).
    m = b1.mirrored()
    for a, b in zip(b0.asks[:10], m.asks[:10]):
        assert a.price_c == pytest.approx(b.price_c, abs=1e-6)
        assert a.contracts == b.contracts


def test_coinvest_matches_public_bids():
    """Co-Invest text = public l2Book x 100 (bids taken 0-2 s apart; top size moved)."""
    raw = (RAW / "coinvest" / "20261204T194300Z_show_prediction_orderbook_54724_0_d20.txt").read_text()
    ci = parse_coinvest_text(raw)
    hl = parse_hl_l2book((RAW / "hl" / "20261204T194328Z_l2Book_547240.json").read_text())
    assert [l.price_c for l in ci.bids] == pytest.approx([l.price_c for l in hl.bids])
    assert [l.contracts for l in ci.bids] == [l.contracts for l in hl.bids]
    assert mid(ci) == pytest.approx(mid(hl), abs=0.01)


def test_hl_null_fails_loudly():
    with pytest.raises(BookParseError):
        parse_hl_l2book("null")


def test_one_sided_book_is_data_not_error():
    row = book_metrics(parse_hl_l2book({"coin": "#10", "levels": [[{"px": "0.5", "sz": "10", "n": 1}], []]}))
    assert row["one_sided"] and row["mid"] is None
