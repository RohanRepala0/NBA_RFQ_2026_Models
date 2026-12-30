"""desk/clock.py: the desk keeps its own time, prices 15 minutes before tip, and never hands off
to the next run just before a pass."""
import gzip
import json
from datetime import datetime, timedelta

import pytest

from desk import clock, engine

T = datetime(2026, 12, 30, 0, 0)          # a 7:00 pm ET tip
M = timedelta(minutes=1)


def epoch(t):
    return f"{(t - datetime(1970, 1, 1)).total_seconds():.0f}"


def test_each_tip_gets_a_price_pass_at_15_and_record_passes_merged_with_their_neighbours():
    assert clock.targets([T]) == [T - 45 * M, T - 35 * M, T - 25 * M, T - 15 * M, T - 7 * M]
    # The 12:30 am tip's 45-minute pass is the 7 pm tip's price pass, and its 35 is 2 minutes from
    # the 7 pm tip's 7: both are dropped.
    assert clock.targets([T, T + 30 * M]) == [T - 45 * M, T - 35 * M, T - 25 * M, T - 15 * M, T - 7 * M,
                                               T + 5 * M, T + 15 * M, T + 23 * M]


def test_a_pass_starts_on_its_target_runs_late_up_to_5_minutes_and_is_skipped_after():
    assert clock.next_pass(T - 60 * M, [T]) == T - 45 * M
    assert clock.next_pass(T - 17 * M, [T], last=T - 25 * M) == T - 15 * M
    assert clock.next_pass(T - 12 * M, [T], last=T - 25 * M) == T - 12 * M     # 3 minutes late: run it now
    assert clock.next_pass(T - 9 * M, [T], last=T - 25 * M) == T - 7 * M       # 6 late: skipped, the next one
    assert clock.next_pass(T - 15 * M + 20 * timedelta(seconds=1), [T], last=T - 15 * M) == T - 7 * M
    assert clock.next_pass(T - 6 * M, [T], last=T - 7 * M) is None


def test_a_run_takes_a_pass_due_just_after_its_time_and_hands_off_before_a_later_one():
    until = T - 16 * M
    assert clock.wait_for(T - 20 * M, [T], T - 25 * M, until) == T - 15 * M     # 1 min past its time: its own
    assert clock.wait_for(T - 30 * M, [T], T - 35 * M, T - 26 * M) == T - 25 * M
    assert clock.wait_for(T - 30 * M, [T], T - 35 * M, T - 29 * M) is None      # 4 min after: the next run's
    assert clock.wait_for(T - 50 * M, [T + 60 * M], None, T - 40 * M) is None


def test_the_chain_ends_after_the_nights_last_pass_and_waits_for_a_window_within_9_hours():
    assert clock.needs_run(T - 6 * M, [T], last=T - 7 * M) is False
    assert clock.needs_run(T - (clock.HORIZON_H * 60 + 44) * M, [T])
    assert not clock.needs_run(T - (clock.HORIZON_H * 60 + 46) * M, [T])
    assert not clock.needs_run(T, [])


def test_wait_prints_whole_seconds_or_done_and_takes_the_last_pass_from_the_saved_reads():
    said = []
    now = T - 60 * M + timedelta(seconds=0.5)
    clock.main(["--wait"], now=now, tips=[T], out=said.append, latest=lambda: None)
    clock.main(["--wait", "--until", epoch(T - 50 * M)], now=T - 60 * M, tips=[T], out=said.append, latest=lambda: None)
    clock.main(["--wait", "--last", ""], now=T - 14 * M, tips=[T], out=said.append, latest=lambda: T - 15 * M)
    assert said == [15 * 60, "done", 7 * 60]


def test_without_the_listing_the_chain_keeps_to_the_game_hours_and_the_runs_time(capsys):
    def broken():
        raise RuntimeError("Kalshi timed out")

    old, clock.tips_now = clock.tips_now, broken
    said = []
    try:
        assert clock.main(["--chain"], now=datetime(2026, 12, 29, 23, 0)) == 0
        assert clock.main(["--chain"], now=datetime(2026, 12, 29, 9, 0)) == 1
        night = datetime(2026, 12, 29, 23, 0)
        clock.main(["--wait"], now=night, out=said.append)
        clock.main(["--wait", "--until", epoch(night + 5 * M)], now=night, out=said.append)
    finally:
        clock.tips_now = old
    assert said == [clock.STEP_MIN * 60, "done"]
    assert "couldn't read Kalshi's listing" in capsys.readouterr().err


def test_the_newest_saved_read_is_the_last_pass(tmp_path):
    for read in ("2026-12-29 23:15:04", "2026-12-29 23:45:10", "2026-12-29 23:35:08"):
        out = tmp_path / "2026-12-29" / f"CHI-ATL_{read[11:13]}{read[14:16]}.json.gz"
        out.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(out, "wt") as fh:
            json.dump({"read_utc": read}, fh)
    assert clock.latest_read(tmp_path, today=datetime(2026, 12, 29).date()) == datetime(2026, 12, 29, 23, 45, 10)
    # A long pass: its last game read 2.5 minutes after the pass began. The pass's start is the last
    # pass, so the next one, 3 minutes after it, isn't taken as done.
    with gzip.open(tmp_path / "2026-12-29" / "MIA-DAL_2347.json.gz", "wt") as fh:
        json.dump({"read_utc": "2026-12-29 23:47:30", "pass_utc": "2026-12-29 23:45:00"}, fh)
    last = clock.latest_read(tmp_path, today=datetime(2026, 12, 29).date())
    assert last == datetime(2026, 12, 29, 23, 45, 10)
    assert clock.next_pass(last + 3 * M, [last + 3 * M + 15 * M], last) == last + 3 * M


def simulate(tips, start, run_min=50, startup=2 * M, pass_len=1 * M):
    """desk/loop.sh's runs: each starts with the newest saved read as its last pass, takes passes
    until wait_for says hand off, then asks --chain, waits out its time and starts the next run,
    which is up `startup` later."""
    passes, runs, now, saved = [], [], start, None
    while True:
        until, last, began = now + run_min * M, saved, now
        while (nxt := clock.wait_for(now, tips, last, until)) is not None:
            now = last = saved = max(now, nxt)
            passes.append(now)
            now += pass_len
        runs.append((began, max(now, until)))
        if not clock.needs_run(now, tips, saved):
            return passes, runs
        now = max(now, until) + startup


TONIGHT = [T, T, T, T + 60 * M, T + 60 * M, T + 60 * M, T + 3 * 60 * M, T + 3 * 60 * M, T + 210 * M]


@pytest.mark.parametrize("offset", range(0, 50, 1))
def test_from_any_start_every_tip_is_priced_exactly_15_minutes_before_and_runs_stay_in_time(offset):
    passes, runs = simulate(TONIGHT, start=T - (7 * 60 + offset) * M)
    lo, hi = engine.PRICE_WINDOW_MIN
    for tip in TONIGHT:
        first = min(p for p in passes if tip - hi * M <= p <= tip - lo * M)
        assert first == tip - 15 * M, (tip, first)
    assert all(b - a <= (50 + clock.GRACE_MIN + 1) * M for a, b in runs)
    assert all(b <= a2 for (_, b), (a2, _) in zip(runs, runs[1:]))           # one run at a time
    assert passes == sorted(set(passes)) and passes[-1] == T + 210 * M - 7 * M


@pytest.mark.parametrize("offset", range(0, 50, 7))
def test_a_slate_tipping_every_5_minutes_is_still_priced_within_a_minute_of_15(offset):
    tips = [T + 5 * i * M for i in range(13)]
    passes, runs = simulate(tips, start=T - (3 * 60 + offset) * M)
    for tip in tips:
        first = min(p for p in passes if tip - 16 * M <= p <= tip - 5 * M)
        assert tip - 15 * M <= first <= tip - 14 * M, (tip, first)
    assert all(b - a <= (50 + clock.GRACE_MIN + 1) * M for a, b in runs)


def test_a_start_too_early_stops_and_waits_for_a_later_one():
    passes, runs = simulate([T], start=T - (clock.HORIZON_H * 60 + 60) * M)
    assert passes == [] and len(runs) == 1
