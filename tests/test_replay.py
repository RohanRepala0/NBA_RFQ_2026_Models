from datetime import date, datetime

import pandas as pd
import pytest

from cold_start_usage import replay
from cold_start_usage.distributions import side_p


def test_book_at_takes_the_last_candle_at_or_before_the_time():
    candles = [{"end_period_ts": 100, "yes_bid": {"close_dollars": "0.40"}, "yes_ask": {"close_dollars": "0.42"}},
               {"end_period_ts": 160, "yes_bid": {"close_dollars": "0.45"}, "yes_ask": {"close_dollars": "0.47"}},
               {"end_period_ts": 220, "yes_bid": {"close_dollars": "0.60"}, "yes_ask": {"close_dollars": "0.62"}}]
    assert replay.book_at(candles, 200) == (0.45, 0.47)
    assert replay.book_at(candles, 99) == (None, None)
    one_sided = [{"end_period_ts": 100, "yes_bid": {"close_dollars": "0.0000"}, "yes_ask": {"close_dollars": "0.05"}}]
    assert replay.book_at(one_sided, 100) == (None, 0.05)        # no bid: no NO ask either


@pytest.mark.parametrize("stat,mean", [("points", 22.4), ("rebounds", 7.3), ("assists", 4.1)])
def test_ladder_mean_recovers_the_mean_behind_the_mids(stat, mean):
    lines = [mean - 4.5, mean - 1.5, mean + 1.5, mean + 4.5]
    lines = [round(x) + 0.5 for x in lines]
    mids = [side_p(stat, mean, ln, "YES") for ln in lines]
    rungs = pd.DataFrame({"line": lines, "yes_bid": [m - 0.01 for m in mids], "yes_ask": [m + 0.01 for m in mids]})
    assert replay.ladder_mean(stat, rungs) == pytest.approx(mean, abs=0.05)


def test_ladder_mean_needs_two_usable_rungs():
    rungs = pd.DataFrame({"line": [19.5, 24.5], "yes_bid": [0.55, 0.10], "yes_ask": [0.57, 0.40]})   # 30c wide
    assert replay.ladder_mean("points", rungs) is None


def test_settle_pays_yes_no_and_the_fair_price():
    t = pd.DataFrame({"side": ["YES", "NO", "YES"], "settle_yes": [1.0, 1.0, 0.3], "contracts": [10, 10, 10],
                      "stake_usd": [5.0, 3.0, 2.0], "close_mid": [0.55, 0.65, 0.2], "ask": [0.5, 0.3, 0.2]})
    out = replay.settle(t)
    assert out.pnl_usd.tolist() == pytest.approx([5.0, -3.0, 1.0])
    assert out.won.tolist() == [True, False, False]
    assert out.clv.tolist() == pytest.approx([0.05, 0.05, 0.0])


def test_model_only_needs_the_live_edge_and_one_pick_per_player_stat():
    tip = datetime(2026, 11, 3, 0, 0)
    base = {"date": date(2026, 11, 2), "event_id": "E1", "tip_ts": tip, "player_id": "P1", "player": "A B",
            "stat": "points", "venue": "kalshi", "fee_rate": None, "reason": "EV 1.0pp < 4.0pp after fees",
            "settle_yes": 1.0, "close_mid": 0.5, "event_ticker": "K", "contract": "20+", "game": "X @ Y"}
    rows = pd.DataFrame([
        {**base, "ticker": "T1", "side": "YES", "ask": 0.40, "p_model": 0.55},   # ~13pp after fees: a pick
        {**base, "ticker": "T2", "side": "YES", "ask": 0.30, "p_model": 0.38},   # ~6pp, same player-stat
        {**base, "ticker": "T3", "side": "YES", "ask": 0.40, "p_model": 0.43},   # under the edge
        {**base, "ticker": "T4", "side": "YES", "ask": 0.40, "p_model": 0.70,    # structural abstain
         "reason": "player listed out"},
    ])
    out = replay.model_only(rows, bankroll=5000.0)
    assert out.ticker.tolist() == ["T1"]
    assert float(out.stake_usd.iloc[0]) <= 5000 * 0.005 + 1e-9
