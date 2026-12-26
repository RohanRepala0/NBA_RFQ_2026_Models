"""The Coach: the autopsy's arithmetic, one lesson a night, the promotion tests, and exam windows."""
import csv
from datetime import date, datetime

import pandas as pd
import pytest

from lab import coach, exam, trials

LEDGER_COLS = ["date_et", "outcome", "side", "stat", "venue", "checkpoint", "cost", "p_blend", "p_market",
               "settlement_value", "pnl_suggested_usd", "suggested_stake_usd", "clv"]


def _ledger(tmp_path, rows):
    f = tmp_path / "ledger.csv"
    with f.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=LEDGER_COLS)
        w.writeheader()
        w.writerows([dict(zip(LEDGER_COLS, r)) for r in rows])
    return f


def test_autopsy_counts_wins_from_each_side_and_compares_three_forecasts(tmp_path):
    f = _ledger(tmp_path, [
        ("2026-10-20", "won", "YES", "points", "kalshi", "t-15m", "0.50", "0.60", "0.55", "1", "10", "20", "0.01"),
        ("2026-10-20", "lost", "NO", "points", "kalshi", "t-15m", "0.40", "0.50", "0.45", "1", "-8", "8", ""),
        ("2026-10-21", "pending", "YES", "assists", "kalshi", "t-15m", "0.30", "0.40", "0.35", "", "", "", ""),
    ])
    t = coach.closed([f])
    assert len(t) == 2                                       # the pending ticket isn't closed
    assert list(t.value) == [1.0, 0.0]                       # a NO ticket loses when YES settles at 1
    top = coach.slices(t)[0]
    assert (top["won"], top["expected"], top["books"], top["price"]) == (1.0, 1.1, 1.0, 0.9)
    assert top["pnl"] == 2.0 and top["yield_pct"] == pytest.approx(7.1)
    assert coach.edge_kept(top) == 0.5                       # (1 - 0.9) / (1.1 - 0.9)
    assert coach.edge_kept({"won": 1, "expected": 0.8, "price": 0.9}) is None
    assert coach.closed([f], after=date(2026, 10, 20)).empty


def test_one_lesson_a_night_and_the_next_autopsy_starts_after_it(tmp_path):
    f = _ledger(tmp_path, [("2026-10-20", "won", "YES", "points", "kalshi", "t-15m", "0.5", "0.6", "0.55", "1", "1", "2", "")])
    lessons = tmp_path / "lessons.md"
    a = coach.autopsy([f], lessons)
    assert a["through"]["tickets"] == date(2026, 10, 20)
    night = datetime(2026, 12, 27, 3, 0)                     # 10 PM ET on Dec 26
    entry = coach.add_lesson("Prices ran high.", "python -m lab.coach", night, a, lessons)
    assert "## 2026-12-26" in entry and lessons.read_text().startswith("# Lessons")
    with pytest.raises(SystemExit, match="one a night"):
        coach.add_lesson("Another.", "x", datetime(2026, 12, 27, 4, 0), a, lessons)
    with pytest.raises(SystemExit, match="evidence"):
        coach.add_lesson("No evidence.", " ", datetime(2026, 12, 28, 3, 0), a, lessons)
    assert coach.cursor(lessons)["tickets"] == date(2026, 10, 20)
    assert coach.autopsy([f], lessons)["tickets"].empty


def test_worst_drawdown_counts_from_zero():
    assert coach.worst_drawdown(pd.Series([5.0, -10.0, 3.0, -4.0])) == 11.0
    assert coach.worst_drawdown(pd.Series([-3.0, 1.0])) == 3.0
    assert coach.worst_drawdown(pd.Series([2.0, 2.0])) == 0.0


def test_promotion_needs_all_four_tests():
    # no champion yet: only the Skeptic and the luck bar apply
    assert coach.tests(True, 3.4, 3.0)["result"] == "first champion"
    assert coach.tests(True, 2.9, 3.0)["result"] == "not promoted"
    assert coach.tests(False, 9.0, 3.0)["result"] == "not promoted"
    cp = pd.Series([1.0, -2.0, 1.0, 0.0, 1.0, -1.0])
    good = cp + pd.Series([2.0, 2.2, 1.8, 2.1, 1.9, 2.0])     # beats it every day, smaller drawdown
    r = coach.tests(True, 3.5, 3.0, good, cp)
    assert r["gain"] and r["drawdown"] and r["result"] == "promoted"
    risky = cp + pd.Series([3.0, -6.0, 3.0, 4.0, 3.0, 3.0])   # more money, but a deeper hole
    r = coach.tests(True, 3.5, 3.0, risky, cp)
    assert r["drawdown"] is False and r["result"] == "not promoted"
    noisy = cp + pd.Series([5.0, -4.0, 4.0, -3.0, 0.5, 0.0])  # ahead on average, t of the gain under 2
    assert coach.tests(True, 3.5, 3.0, noisy, cp)["gain"] is False


def test_champion_is_the_last_rule_promoted(tmp_path):
    f = tmp_path / "promotions.csv"
    assert coach.champion(f) is None
    rows = [{"rule": "R1", "result": "first champion"}, {"rule": "C1", "result": "not promoted"},
            {"rule": "C2", "result": "promoted"}]
    with f.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=coach.PROMO_COLUMNS)
        w.writeheader()
        w.writerows([{c: r.get(c, "") for c in coach.PROMO_COLUMNS} for r in rows])
    assert coach.champion(f) == "C2"


def test_an_exam_starts_the_day_after_registration_us_eastern(tmp_path):
    f = tmp_path / "trials.csv"
    for rule, logged in (("R1", "2026-12-26 00:15:18"), ("C1", "2027-01-06 04:30:00"), ("C2", "2027-01-05 15:00:00")):
        trials.append({"logged_utc": logged, "rule": rule, "stage": "exam-registered"}, f)
    assert exam.exam_start("R1", f) == date(2026, 12, 26)    # 7:15 PM ET on Dec 25
    assert exam.exam_start("C1", f) == date(2027, 1, 6)      # 11:30 PM ET on Jan 5
    assert exam.exam_start("C2", f) == date(2027, 1, 6)
    assert exam.exam_start("R9", f) == exam.EXAM_START       # no registration: never before the window


def test_a_registration_with_no_time_has_no_exam_start(tmp_path):
    f = tmp_path / "trials.csv"
    trials.append({"rule": "C9", "stage": "exam-registered"}, f)
    with pytest.raises(SystemExit, match="no time logged"):
        exam.exam_start("C9", f)
