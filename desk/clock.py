"""The desk's own clock: when the next pass is due, and whether the night needs another run.

GitHub starts scheduled runs late or not at all. The daily job gets about 3 or 4 of its 19 slots a
day, some of them two hours late, and the desk workflow got 1 of its first ~130. A schedule can't
hit a 15-minute pricing window. So the desk keeps its own time (the same fix edge-machine uses,
there with an always-on server): once any run starts, it makes a pass at set times before each
tip, sleeps between them, and before it ends starts the next run itself, until the night's last
pass is done.

The passes for each tip:
  15 minutes before    the price pass (Rohan: price once, 15 minutes before tip). The engine
                       prices on it, and the exam takes the read closest to it.
  45, 35, 25, 7        the exam's other reads of the game, for the depth of the record and the
                       closing move (lab/closing.py). One within MERGE_MIN of another pass is
                       dropped, because each pass reads every game that's due.
A pass missed by up to LATE_MIN is run late rather than skipped.

Handoffs never land just before a pass. A run ends at its time (desk/loop.sh's 50 minutes) only
if the next pass is at least STARTUP_MIN after the handoff, the time a new run takes to start;
otherwise it takes that pass itself, going up to GRACE_MIN past its time.

A run starts from the schedule, from the daily job finishing, or by hand. Whatever starts it,
the night stays covered from then on, as long as the next pass is within HORIZON_H hours.
Kalshi lists the next day's games too, so the horizon is what stops the chain after the night's
last game instead of running on until tomorrow's.

python -m desk.clock --wait [--last EPOCH] [--until EPOCH]
    seconds to sleep before the next pass, or "done" when this run shouldn't take one
python -m desk.clock --chain [--last EPOCH]
    exit 0 if the night needs another run, 1 if not
Without --last, the last pass is the newest read saved in lab/data/exam/books/.

Public GETs only (Kalshi's listing, the same one the recorder reads). No order code.
"""
from __future__ import annotations

import argparse
import math
import sys
from datetime import date, datetime, timedelta, timezone

from lab import books

PRICE_AT_MIN = 15                 # the price pass
RECORD_AT_MIN = (45, 35, 25, 7)   # the exam's other reads, inside the recorder's 5 to 45
MERGE_MIN = 3                     # a record pass this close to another pass is dropped
DONE_S = 60                       # a pass this soon after the last one counts as done
LATE_MIN = 5                      # a pass missed by up to this much is run late
STARTUP_MIN = 3                   # a new run is up within this; a pass due sooner is this run's
GRACE_MIN = 15                    # how far past its time a run goes to take such a pass
HORIZON_H = 9                 # a run starts the next one only if a pass is due within this: from
                              # the first slot at 15:05 UTC it reaches a 7 pm ET tip's passes
GAME_HOURS_UTC = (15, 4)      # if the listing can't be read: keep going from 15:00 to 04:00 UTC
STEP_MIN = 10                 # the pass interval when the listing can't be read


def targets(tips: list[datetime]) -> list[datetime]:
    """Every pass time for these tips, soonest first: each tip's price pass, and its record
    passes that aren't within MERGE_MIN of a pass already kept."""
    kept = sorted({t - timedelta(minutes=PRICE_AT_MIN) for t in tips})
    for r in sorted({t - timedelta(minutes=m) for t in tips for m in RECORD_AT_MIN}):
        if all(abs(r - k) >= timedelta(minutes=MERGE_MIN) for k in kept):
            kept.append(r)
    return sorted(kept)


def next_pass(now: datetime, tips: list[datetime], last: datetime | None = None) -> datetime | None:
    """When the next pass should start: its target time, or now if it's up to LATE_MIN late.
    A target at or within DONE_S after the last pass counts as done. None if none is left."""
    floor = now - timedelta(minutes=LATE_MIN)
    for t in targets(tips):
        if t < floor or (last is not None and t <= last + timedelta(seconds=DONE_S)):
            continue
        return max(t, now)
    return None


def wait_for(now: datetime, tips: list[datetime], last: datetime | None, until: datetime | None) -> datetime | None:
    """The next pass this run takes, or None if it should hand off to the next run."""
    q = next_pass(now, tips, last)
    if q is None or until is None or q <= until:
        return q
    handoff = max(now, until)
    if q - handoff < timedelta(minutes=STARTUP_MIN) and q <= until + timedelta(minutes=GRACE_MIN):
        return q
    return None


def needs_run(now: datetime, tips: list[datetime], last: datetime | None = None) -> bool:
    """Another run is needed if a pass is due now or within HORIZON_H hours."""
    nxt = next_pass(now, tips, last)
    return nxt is not None and nxt <= now + timedelta(hours=HORIZON_H)


def latest_read(root=None, today: date | None = None) -> datetime | None:
    """When the pass of the newest saved exam read began (this ET night or the one before), else
    None. Reads from before pass_utc was kept give their own stamp."""
    from cold_start_usage.schedule import et_date
    today = today or et_date(datetime.now(timezone.utc).replace(tzinfo=None))
    newest = None
    for p in books.reads(root, today - timedelta(days=1)):
        try:
            doc = books.load(p)
            t = datetime.strptime(doc.get("pass_utc") or doc["read_utc"], "%Y-%m-%d %H:%M:%S")
        except Exception:
            continue
        newest = t if newest is None or t > newest else newest
    return newest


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


def main(argv=None, now: datetime | None = None, tips=None, out=print, latest=latest_read) -> int:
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
        until = _utc(a.until)
        late = until is not None and now + timedelta(minutes=STEP_MIN) > until
        out("done" if late or not in_game_hours(now) else STEP_MIN * 60)
        return 0
    last = _utc(a.last) if a.last not in (None, "") else latest()
    if a.chain:
        return 0 if needs_run(now, tips, last) else 1
    nxt = wait_for(now, tips, last, _utc(a.until))
    out("done" if nxt is None else math.ceil((nxt - now).total_seconds()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
