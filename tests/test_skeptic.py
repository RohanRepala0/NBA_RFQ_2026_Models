import csv
import gzip
import json
import math
import subprocess

import pytest

from cold_start_usage import config, fees
from lab import books, exam, skeptic, trials


def test_luck_bar_matches_the_desk_prompt_and_never_drops_below_3():
    assert skeptic.luck_bar(26) == 3.0 and skeptic.luck_bar(100) == 3.0
    assert round(skeptic.luck_bar(1000), 2) == 3.26 and round(skeptic.luck_bar(10000), 2) == 3.86


def test_registrations_are_not_counted_as_tries():
    rows = [{"stage": "before-desk"}, {"stage": "exam-registered"}, {"stage": "exam"}]
    assert skeptic.tries(rows) == 2


GOOD = {"stage": "exam", "trades": "120", "t_stat": "3.4", "roi_after_costs": "+2.1%", "range_95": "+0.8% to +3.5%",
        "halves": "+1.9% / +2.3%", "code": "lab/strategies/r1_cross_venue_arb.py"}


def test_an_exam_that_clears_every_gate_is_accepted_and_each_gate_can_reject_it():
    assert skeptic.verdict(GOOD, 30, 3.0)["verdict"] == "ACCEPTED"
    for change, why in [({"stage": "practice"}, "not an exam"), ({"trades": "99"}, "99 trades, under 100"),
                        ({"t_stat": "2.9"}, "under the luck bar"), ({"t_stat": ""}, "no t-stat"),
                        ({"roi_after_costs": "-0.1%"}, "doesn't beat not betting"),
                        ({"range_95": "-0.2% to +3.5%"}, "95% range"), ({"halves": "+4.0% / -0.1%"}, "halves")]:
        v = skeptic.verdict({**GOOD, **change}, 30, 3.0)
        assert v["verdict"] == "REJECTED" and why in v["reasons"], change
    assert skeptic.verdict({**GOOD, "t_stat": "3.1"}, 30, 3.26)["verdict"] == "REJECTED"


def test_a_rerun_that_disagrees_or_finds_missing_costs_or_late_reads_rejects():
    ok = {"trades": 120, "roi_pct": 2.5, "cost_errors": [], "after_tip": []}
    assert skeptic.gates(GOOD, 3.0, ok) == []
    assert "doesn't reproduce" in skeptic.gates(GOOD, 3.0, {**ok, "roi_pct": 3.1})[0]
    assert "doesn't reproduce" in skeptic.gates(GOOD, 3.0, {**ok, "trades": 119})[0]
    assert "without their full costs" in skeptic.gates(GOOD, 3.0, {**ok, "cost_errors": ["x"]})[0]
    assert "at or after tip" in skeptic.gates(GOOD, 3.0, {**ok, "after_tip": ["y"]})[0]


def _book(root, d, game, minutes, read, tip, kalshi, pm):
    out = root / d / f"{game.replace(' @ ', '-')}_{read[11:13]}{read[14:16]}.json.gz"
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt") as fh:
        json.dump({"et_date": d, "game": game, "minutes_before_tip": minutes, "read_utc": read, "tip_utc": tip,
                   "venues": {"kalshi": kalshi, "polymarket_us": pm}}, fh)


def _m(venue, thr, yes=None, no=None):
    return {"key": "a b", "player": "A B", "stat": "points", "threshold": thr, "ticker": f"{venue[0]}{thr}",
            "fee_rate": 0.0695 if venue == "polymarket_us" else None, "yes": yes or [], "no": no or []}


def test_regrade_rebuilds_the_exam_from_the_raw_reads(tmp_path, monkeypatch):
    monkeypatch.setattr(books, "BOOKS_DIR", tmp_path / "books")
    monkeypatch.setattr(exam, "SETTLEMENTS", tmp_path / "settlements.csv")
    _book(tmp_path / "books", "2026-12-26", "OKC @ MIN", 12.0, "2026-12-27 00:48:00", "2026-12-27 01:00:00",
          [_m("kalshi", 25, yes=[[0.40, 50]])], [_m("polymarket_us", 25, no=[[0.50, 50]])])
    with exam.SETTLEMENTS.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["venue", "ticker", "yes_value", "fetched_utc"])
        w.writerow(["kalshi", "k25", 1.0, "x"])
        w.writerow(["polymarket_us", "p25", 1.0, "x"])
    r = skeptic.regrade("R1")
    legs = fees.all_in_cost("kalshi", 0.40, contracts=50) + fees.all_in_cost("polymarket_us", 0.50, contracts=50, rate=0.0695)
    assert r["trades"] == 1 and r["cost_errors"] == [] and r["after_tip"] == []
    assert r["roi_pct"] == pytest.approx(100 * (1 - legs) / legs)


def test_a_read_stamped_after_tip_is_caught(tmp_path, monkeypatch):
    monkeypatch.setattr(books, "BOOKS_DIR", tmp_path / "books")
    monkeypatch.setattr(exam, "SETTLEMENTS", tmp_path / "settlements.csv")
    _book(tmp_path / "books", "2026-12-26", "OKC @ MIN", -3.0, "2026-12-27 01:03:00", "2026-12-27 01:00:00", [], [])
    assert skeptic.regrade("R1")["after_tip"] == ["OKC-MIN_0103.json.gz"]


def test_verdicts_add_rows_and_winners_list_only_accepted_exams(tmp_path, monkeypatch):
    monkeypatch.setattr(trials, "TRIALS", tmp_path / "trials.csv")
    monkeypatch.setattr(skeptic, "VERDICTS", tmp_path / "verdicts.csv")
    monkeypatch.setattr(skeptic, "WINNERS", tmp_path / "winners.csv")
    trials.append({"rule": "Old idea", "stage": "before-desk", "trades": 500, "roi_after_costs": "-3.0%"})
    trials.append({"rule": "R9", "stage": "exam", **{k: v for k, v in GOOD.items() if k != "stage"}})
    new = skeptic.review(write=True)
    assert [v["verdict"] for v in new] == ["REJECTED", "ACCEPTED"]
    with skeptic.WINNERS.open() as fh:
        assert [r["rule"] for r in csv.DictReader(fh)] == ["R9"]
    assert skeptic.review(write=True) == []                        # judged once, never again
    skeptic.reject("T002", "fills assumed a book the venue never showed", "lab/data/exam/books/x.json.gz:1")
    with skeptic.WINNERS.open() as fh:
        assert list(csv.DictReader(fh)) == []
    with pytest.raises(SystemExit):
        skeptic.reject("T002", "", "")


def test_append_only_catches_an_edited_row(tmp_path, monkeypatch):
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path,  # noqa: E731
                                    check=True, capture_output=True)
    git("init", "-q")
    monkeypatch.setattr(config, "REPO_DIR", tmp_path)
    f = tmp_path / "trials.csv"
    f.write_text("a\n1\n")
    git("add", "."); git("commit", "-qm", "one")
    f.write_text("a\n1\n2\n")
    git("commit", "-qam", "two")
    assert skeptic.append_only(f) == []
    f.write_text("a\nX\n2\n")
    assert "uncommitted edits" in skeptic.append_only(f)[0]
    git("commit", "-qam", "three")
    assert "lost or changed rows" in skeptic.append_only(f)[0]


def nights_of(rets_by_night):
    return [(f"2027-01-{i + 1:02d}", r, r * 10, 10.0) for i, rets in enumerate(rets_by_night) for r in rets]


def test_the_evidence_test_counts_nights_not_tickets_when_a_nights_tickets_move_together():
    # 12 nights of 10 tickets each; every ticket on a night does the same thing.
    nights = [[0.30] * 10 if i % 3 else [-0.25] * 10 for i in range(12)]
    ev = skeptic.evidence(nights_of(nights))
    flat = [r for night in nights for r in night]
    mean = sum(flat) / len(flat)
    plain_t = mean / (math.sqrt(sum((r - mean) ** 2 for r in flat) / (len(flat) - 1)) / math.sqrt(len(flat)))
    assert ev["nights"] == 12 and plain_t > 3 > ev["t_by_night"] > 0          # 120 tickets look like more than 12 nights are


def test_an_exam_carried_by_one_night_isnt_up_without_it():
    ev = skeptic.evidence(nights_of([[2.0] * 10] + [[-0.05] * 10] * 11))
    assert ev["without_best_night_pct"] == pytest.approx(-5.0) and ev["nights"] == 12
    assert skeptic.evidence(nights_of([[0.1, 0.2]]))["without_best_night_pct"] is None     # one night: nothing left


def test_the_evidence_gates_reject_few_nights_a_low_t_by_night_or_one_lucky_night():
    ok = {"trades": 120, "roi_pct": 2.5, "cost_errors": [], "after_tip": [], "nights": 12, "t_by_night": 3.5,
          "without_best_night_pct": 1.2}
    assert skeptic.gates(GOOD, 3.0, ok) == []
    assert skeptic.gates(GOOD, 3.0, {**ok, "nights": 9}) == ["tickets on 9 separate nights, under 10"]
    assert skeptic.gates(GOOD, 3.0, {**ok, "t_by_night": 2.4}) == [
        "t-stat 2.40 once each night's tickets move together, under the luck bar of 3.00"]
    assert skeptic.gates(GOOD, 3.0, {**ok, "without_best_night_pct": -0.3}) == ["not up without its best night (-0.3%)"]
    assert skeptic.gates(GOOD, 3.0, {**ok, "without_best_night_pct": None}) == ["not up without its best night"]
