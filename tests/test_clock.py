"""desk/clock.py: the desk keeps its own time, because GitHub's schedule doesn't."""
from datetime import datetime, timedelta

from desk import clock, engine

T = datetime(2026, 12, 30, 0, 0)          # a 7:00 pm ET tip
M = timedelta(minutes=1)


def test_a_pass_is_due_at_once_inside_a_window_and_ten_minutes_after_the_last():
    assert clock.next_pass(T - 30 * M, [T]) == T - 30 * M
    assert clock.next_pass(T - 30 * M, [T], last=T - 33 * M) == T - 23 * M
    assert clock.next_pass(T - 7 * M, [T], last=T - 9 * M) is None          # the window shuts at tip - 5


def test_between_windows_the_next_pass_is_when_the_next_one_opens():
    assert clock.next_pass(T - 3 * 60 * M, [T]) == T - 45 * M
    late = T + 3 * 60 * M
    assert clock.next_pass(T - 4 * M, [T, late]) == late - 45 * M
    assert clock.next_pass(T + M, [T]) is None


def test_a_run_starts_the_next_only_while_a_window_is_open_or_opens_within_the_horizon():
    assert clock.needs_run(T - 30 * M, [T])
    assert clock.needs_run(T - (clock.HORIZON_H * 60 + 44) * M, [T])
    assert not clock.needs_run(T - (clock.HORIZON_H * 60 + 46) * M, [T])
    assert not clock.needs_run(T - 4 * M, [T])                              # the last window has shut
    assert not clock.needs_run(T, [])


def test_wait_says_done_when_the_next_pass_is_after_this_runs_time():
    said = []
    now = T - 60 * M
    clock.main(["--wait", "--until", f"{(now + 10 * M - datetime(1970, 1, 1)).total_seconds():.0f}"], now=now, tips=[T], out=said.append)
    clock.main(["--wait"], now=now, tips=[T], out=said.append)
    assert said == ["done", 15 * 60]


def test_without_the_listing_the_chain_keeps_to_the_game_hours(capsys):
    def broken():
        raise RuntimeError("Kalshi timed out")

    import desk.clock as c
    old, c.tips_now = c.tips_now, broken
    try:
        assert c.main(["--chain"], now=datetime(2026, 12, 29, 23, 0)) == 0
        assert c.main(["--chain"], now=datetime(2026, 12, 29, 9, 0)) == 1
    finally:
        c.tips_now = old
    assert "couldn't read Kalshi's listing" in capsys.readouterr().err


def simulate(tips, start, run_min=50, gap_min=3):
    """desk/loop.sh's passes: runs of run_min minutes, each started gap_min after the last ends."""
    passes, now = [], start
    while clock.needs_run(now, tips):
        until, last = now + run_min * M, None
        while True:
            nxt = clock.next_pass(now, tips, last)
            if nxt is None or nxt > until:
                break
            now = last = nxt
            passes.append(now)
            now += 2 * M                                                     # a pass takes a couple of minutes
        now = max(now, until) + gap_min * M
    return passes


def test_one_start_covers_a_whole_night_every_tip_gets_its_engine_pass():
    # Tonight's slate as Kalshi listed it: 7:00, 8:00, 10:00 and 10:30 pm ET tips.
    tips = [T, T, T, T + 60 * M, T + 60 * M, T + 60 * M, T + 3 * 60 * M, T + 3 * 60 * M, T + 210 * M]
    passes = simulate(tips, start=T - 5 * 60 * M)                            # started at 2 pm ET
    lo, hi = engine.PRICE_WINDOW_MIN
    for tip in tips:
        assert any(tip - hi * M <= p <= tip - lo * M for p in passes), tip
    assert passes[-1] <= tips[-1] - 5 * M


def test_a_start_too_early_stops_and_waits_for_a_later_one():
    assert simulate([T], start=T - (clock.HORIZON_H * 60 + 60) * M) == []
