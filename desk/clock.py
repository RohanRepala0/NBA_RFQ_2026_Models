"""The desk's own clock: when the next pass is due, and whether the night needs another run.

GitHub starts scheduled runs late or not at all. The daily job gets about 3 or 4 of its 19 slots a
day, some of them two hours late, and the desk workflow got 1 of its first ~130. A schedule can't
hit a 15-minute pricing window. So the desk keeps its own time (the same fix edge-machine uses,
there with an always-on server): once any run starts, it makes a pass every STEP_MIN minutes
while a game is inside the recorder's window (5 to 45 minutes before tip), sleeps between
windows, and before it ends starts the next run itself, until the night's last window has closed.

A run starts from the schedule, from the daily job finishing, or by hand. Whatever starts it,
the night stays covered from then on, as long as the next window opens within HORIZON_H hours.
Kalshi lists the next day's games too, so the horizon is what stops the chain after the night's
last game instead of running on until tomorrow's.

python -m desk.clock --wait [--last EPOCH] [--until EPOCH]
    seconds to sleep before the next pass, or "done" when there is none before --until
python -m desk.clock --chain
    exit 0 if the night needs another run, 1 if not

Public GETs only (Kalshi's listing, the same one the recorder reads). No order code.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone

from lab import books

STEP_MIN = 10                 # minutes between passes
HORIZON_H = 9                 # a run starts the next one only if a window opens within this: from
                              # the first slot at 15:05 UTC it reaches a 7 pm ET tip's window
GAME_HOURS_UTC = (15, 4)      # if the listing can't be read: keep going from 15:00 to 04:00 UTC


def windows(tips: list[datetime], window=books.WINDOW_MIN) -> list[tuple[datetime, datetime]]:
    """Each game's recorder window, (tip - 45 min, tip - 5 min), soonest first. The engine's
    pricing window (5 to 20 minutes) sits inside it."""
    lo, hi = window
    return sorted((t - timedelta(minutes=hi), t - timedelta(minutes=lo)) for t in tips)


def next_pass(now: datetime, tips: list[datetime], last: datetime | None = None) -> datetime | None:
    """The earliest time from now, at least STEP_MIN after the last pass, that is inside a game's
    window. None if every window has closed."""
    earliest = now if last is None else max(now, last + timedelta(minutes=STEP_MIN))
    for start, end in windows(tips):
        if end < earliest:
            continue
        return max(start, earliest)
    return None


def needs_run(now: datetime, tips: list[datetime]) -> bool:
    """Another run is needed if a window is open or opens within HORIZON_H hours."""
    nxt = next_pass(now, tips)
    return nxt is not None and nxt <= now + timedelta(hours=HORIZON_H)


def in_game_hours(now: datetime) -> bool:
    start, end = GAME_HOURS_UTC
    return now.hour >= start or now.hour < end


def tips_now() -> list[datetime]:
    """Tip times of the games on Kalshi's open listing that haven't tipped. DESK_CLOCK_TIPS, a
    comma-separated list of UTC times, stands in for the listing in a dry run of desk/loop.sh."""
    import os
    if os.environ.get("DESK_CLOCK_TIPS"):
        return sorted(datetime.fromisoformat(t.strip()) for t in os.environ["DESK_CLOCK_TIPS"].split(","))
    import requests

    from cold_start_usage import kalshi
    from cold_start_usage.crossvenue import game_of
    k = books.listing(kalshi.KalshiReader(requests.Session()))
    tips = k.dropna(subset=["tip_est"]).groupby("event_ticker").tip_est.min()
    out = []
    for event, tip in tips.items():
        if game_of(event):
            out.append(tip.to_pydatetime() if hasattr(tip, "to_pydatetime") else tip)
    return sorted(out)


def _utc(epoch: str | None) -> datetime | None:
    return None if epoch in (None, "") else datetime.fromtimestamp(int(float(epoch)), timezone.utc).replace(tzinfo=None)


def main(argv=None, now: datetime | None = None, tips=None, out=print) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--wait", action="store_true")
    ap.add_argument("--chain", action="store_true")
    ap.add_argument("--last", default=None)
    ap.add_argument("--until", default=None)
    a = ap.parse_args(argv)
    now = now or datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    try:
        tips = tips_now() if tips is None else tips
    except Exception as exc:       # can't read the listing: fall back to the game hours
        print(f"PROBLEM: couldn't read Kalshi's listing: {exc}", file=sys.stderr)
        if a.chain:
            return 0 if in_game_hours(now) else 1
        out("done" if not in_game_hours(now) else STEP_MIN * 60)
        return 0
    if a.chain:
        return 0 if needs_run(now, tips) else 1
    nxt = next_pass(now, tips, _utc(a.last))
    until = _utc(a.until)
    if nxt is None or (until is not None and nxt > until):
        out("done")
    else:
        out(int((nxt - now).total_seconds()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
