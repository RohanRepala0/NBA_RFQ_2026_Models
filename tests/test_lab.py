import gzip
import json
import math
from datetime import date, datetime

import pandas as pd
import pytest

from cold_start_usage import fees
from lab import books, exam, trials
from lab.strategies import r1_cross_venue_arb as r1


def _m(venue, thr, yes=None, no=None, key="a b", stat="points"):
    return {"key": key, "player": "A B", "stat": stat, "threshold": thr, "ticker": f"{venue[0]}{thr}",
            "fee_rate": 0.0695 if venue == "polymarket_us" else None, "yes": yes or [], "no": no or []}


def _read(k, p):
    return {"venues": {"kalshi": k, "polymarket_us": p}}


def test_r1_buys_a_pair_that_pays_a_dollar_for_less_and_sizes_it_to_the_book():
    t = r1.tickets(_read([_m("kalshi", 25, yes=[[0.40, 50]])], [_m("polymarket_us", 25, no=[[0.50, 40]])]))
    assert len(t) == 1
    t = t[0]
    assert (t["yes_venue"], t["no_venue"], t["contracts"]) == ("kalshi", "polymarket_us", 40)
    paid = fees.all_in_cost("kalshi", 0.40, contracts=40) + fees.all_in_cost("polymarket_us", 0.50, contracts=40, rate=0.0695)
    assert t["cost_per_pair"] == pytest.approx(paid, abs=1e-4)
    assert t["staked"] == pytest.approx(40 * paid, abs=0.01)


def test_r1_ignores_dust_lower_no_rungs_and_pairs_over_99c():
    dust = [_m("polymarket_us", 25, no=[[0.30, 0.06], [0.70, 100]])]
    assert r1.tickets(_read([_m("kalshi", 25, yes=[[0.40, 50]])], dust)) == []
    lower = [_m("polymarket_us", 20, no=[[0.30, 100]])]           # YES 25+ with NO 20+ can lose both legs
    assert r1.tickets(_read([_m("kalshi", 25, yes=[[0.40, 50]])], lower)) == []
    dear = [_m("polymarket_us", 25, no=[[0.57, 100]])]
    assert r1.tickets(_read([_m("kalshi", 25, yes=[[0.40, 50]])], dear)) == []


def test_r1_takes_the_cheapest_pair_once_per_player_and_stat_and_caps_the_stake():
    k = [_m("kalshi", 25, yes=[[0.40, 1000]]), _m("kalshi", 30, no=[[0.45, 1000]])]
    p = [_m("polymarket_us", 25, no=[[0.50, 1000]]), _m("polymarket_us", 30, no=[[0.48, 1000]]),
         _m("polymarket_us", 20, yes=[[0.45, 1000]])]
    t = r1.tickets(_read(k, p))
    assert len(t) == 1 and t[0]["staked"] <= r1.CAP_USD
    assert t[0]["cost_per_pair"] == min(x["cost_per_pair"] for x in [
        r1.tickets(_read([k[0]], [p[0]]))[0], r1.tickets(_read([k[0]], [p[1]]))[0], r1.tickets(_read([k[1]], [p[2]]))[0]])


def test_r1_is_unchanged_since_its_exam_registration():
    reg = exam.registration("R1")
    assert reg is not None and reg["code_sha256"] == trials.sha256(exam.module_path("R1"))


def test_trials_only_add_rows_with_the_next_id(tmp_path):
    path = tmp_path / "trials.csv"
    a = trials.append({"rule": "X", "stage": "practice"}, path)
    before = path.read_text()
    b = trials.append({"rule": "Y", "stage": "exam"}, path)
    assert (a["trial_id"], b["trial_id"]) == ("T001", "T002")
    assert path.read_text().startswith(before)
    with pytest.raises(ValueError):
        trials.append({"rule": "Z", "stage": "tuning"}, path)
    with pytest.raises(ValueError):
        trials.append({"rule": "Z", "stage": "exam", "pnl_edited": 1}, path)


def _write_read(root, d, game, minutes, read_utc, venues):
    out = root / d / f"{game.replace(' @ ', '-')}_{read_utc[11:13]}{read_utc[14:16]}.json.gz"
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt") as fh:
        json.dump({"et_date": d, "game": game, "minutes_before_tip": minutes, "read_utc": read_utc,
                   "venues": venues}, fh)
    return out


def test_one_read_per_game_the_closest_to_15_minutes(tmp_path):
    a = _write_read(tmp_path, "2026-12-26", "OKC @ MIN", 41.0, "2026-12-27 00:20:00", {})
    b = _write_read(tmp_path, "2026-12-26", "OKC @ MIN", 11.0, "2026-12-27 00:50:00", {})
    c = _write_read(tmp_path, "2026-12-26", "DEN @ GSW", 38.0, "2026-12-27 02:50:00", {})
    assert books.one_per_game(books.reads(tmp_path)) == [c, b]
    assert a not in books.one_per_game(books.reads(tmp_path))


def test_due_games_are_the_ones_tipping_in_5_to_45_minutes():
    now = datetime(2026, 12, 27, 0, 50)
    k = pd.DataFrame({"event_ticker": ["KXNBAPTS-26DEC26OKCMIN", "KXNBAPTS-26DEC26DENGSW", "KXNBAPTS-26DEC26BOSNYK"],
                      "tip_est": [datetime(2026, 12, 27, 1, 0), datetime(2026, 12, 27, 3, 30), datetime(2026, 12, 27, 0, 52)]})
    assert list(books.due_games(k, now)) == [(date(2026, 12, 26), "OKC", "MIN")]


def test_grade_counts_a_scratch_at_the_venues_fair_prices():
    t = pd.DataFrame([{"yes_venue": "kalshi", "yes_ticker": "K25", "no_venue": "polymarket_us", "no_ticker": "P25",
                       "contracts": 10, "cost_per_pair": 0.95, "staked": 9.5, "read_utc": "x", "player": "A", "stat": "points",
                       "et_date": "2026-12-26"}])
    win = exam.grade(t, {("kalshi", "K25"): 1.0, ("polymarket_us", "P25"): 1.0})
    assert win.pnl.iloc[0] == pytest.approx(0.5)
    scratch = exam.grade(t, {("kalshi", "K25"): 0.21, ("polymarket_us", "P25"): 0.25})
    assert scratch.payoff.iloc[0] == pytest.approx(0.96) and scratch.pnl.iloc[0] == pytest.approx(0.1)
    assert exam.grade(t, {("kalshi", "K25"): 1.0}).empty               # a leg not settled yet is left out


def test_stats_report_an_infinite_t_stat_when_every_trade_pays_the_same():
    df = pd.DataFrame({"pnl": [0.5] * 4, "staked": [9.5] * 4, "ret": [0.05] * 4,
                       "et_date": ["2026-12-26", "2026-12-26", "2026-12-27", "2026-12-27"]})
    st = exam.stats(df)
    assert st["trades"] == 4 and st["t_stat"] == math.inf
    assert st["halves"][0] == pytest.approx(0.5 / 9.5) and st["halves"][1] == pytest.approx(0.5 / 9.5)


def test_score_refuses_a_changed_file_an_early_exam_and_a_retake(tmp_path, monkeypatch):
    path = tmp_path / "trials.csv"
    monkeypatch.setattr(trials, "TRIALS", path)
    monkeypatch.setattr(books, "BOOKS_DIR", tmp_path / "books")
    now = datetime(2026, 12, 27, 12, 0)
    with pytest.raises(SystemExit, match="no exam registration"):
        exam.score("R1", now)
    trials.append({"logged_utc": "2026-12-25 20:00:00", "rule": "R1", "stage": "exam-registered", "code_sha256": "0" * 64}, path)
    with pytest.raises(SystemExit, match="changed since its registration"):
        exam.score("R1", now)
    trials.append({"logged_utc": "2026-12-25 20:00:00", "rule": "R1", "stage": "exam-registered",
                   "code_sha256": trials.sha256(exam.module_path("R1"))}, path)
    with pytest.raises(SystemExit, match="ends at 100 tickets"):
        exam.score("R1", now)
    trials.append({"rule": "R1", "stage": "exam"}, path)
    with pytest.raises(SystemExit, match="never retaken"):
        exam.score("R1", datetime(2027, 4, 1))
