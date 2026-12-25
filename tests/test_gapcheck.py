from __future__ import annotations

import pandas as pd
import pytest

from cold_start_usage import gapcheck as gc


def rows(spec):
    """spec: (player, line, bid, ask, p_model, settle_yes) -> replay-style YES and NO rows"""
    out = []
    for pid, line, bid, ask, p, settle in spec:
        base = {"event_id": "E", "player_id": pid, "stat": "points", "line": line, "date": "2026-11-10",
                "ticker": f"T-{pid}-{line}", "settle_yes": settle}
        out.append({**base, "side": "YES", "bid": bid, "ask": ask, "p_model": p})
        out.append({**base, "side": "NO", "bid": 1 - ask, "ask": 1 - bid, "p_model": 1 - p})
    return pd.DataFrame(out)


def test_pick_takes_the_favoured_side_and_buys_it_at_the_ask_with_fees():
    y = gc.rungs(rows([("A", 20.5, 0.48, 0.52, 0.70, 1.0), ("B", 10.5, 0.48, 0.52, 0.30, 1.0)]))
    p = gc.pick(y, "p_model").set_index(y.player_id)
    assert p.loc["A", "side"] == "over" and p.loc["A", "won"] == 1 and p.loc["A", "said"] == pytest.approx(0.70)
    assert p.loc["B", "side"] == "under" and p.loc["B", "won"] == 0 and p.loc["B", "market"] == pytest.approx(0.50)
    assert p.loc["A", "cost"] > 0.52 and p.loc["B", "cost"] > 0.52       # the fee is on top of the ask
    assert p.gap.tolist() == pytest.approx([20.0, 20.0])


def test_rungs_drop_tails_and_main_rung_is_nearest_fifty_cents():
    y = gc.rungs(rows([("A", 10.5, 0.97, 0.99, 0.99, 1.0), ("A", 20.5, 0.45, 0.47, 0.5, 0.0),
                       ("A", 25.5, 0.20, 0.22, 0.3, 0.0)]))
    assert sorted(y.line) == [20.5, 25.5]                                 # the 98-cent rung is out
    assert gc.main_rung(y).line.tolist() == [20.5]


def test_by_gap_groups_bets_and_reports_roi():
    y = gc.rungs(rows([("A", 20.5, 0.48, 0.52, 0.53, 1.0), ("B", 20.5, 0.48, 0.52, 0.90, 0.0)]))
    t = gc.by_gap(gc.pick(y, "p_model"), gc.MODEL_EDGES)
    assert t["Gap (points)"].tolist() == ["0 to 5", "15+"]
    assert t.Bets.tolist() == [1, 1] and t.Won.tolist() == ["100.0%", "0.0%"]
