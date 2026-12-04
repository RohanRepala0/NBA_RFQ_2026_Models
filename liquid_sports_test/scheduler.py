"""Unattended snapshot schedule (public API only, no sign-in).

Per game: T-24h, T-6h, T-2h, T-30m, T-5m (the "close"), plus a sweep of every
listed game on a 30-minute grid. Every third hour the grid sweep also takes the
NBA champion market and one NFL comparator. Outcome 1 is pulled once per game
to confirm it mirrors outcome 0.
"""
from __future__ import annotations

import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .config import CHECKPOINTS_H, INVENTORY_WINDOW_H, RAW_DIR, ROOT, SWEEP_EVERY_MIN
from .hl_client import HLClient, utcnow
from .inventory import MarketSide, games_in_window, nba_champion, nba_games, other_contests
from .snapshot import ingest_sweep, save_outcome_meta, sweep
from .store import connect

LOG = ROOT / "data" / "scheduler.log"
BRANCH = "claude/laughing-darwin-p2eel2"


def log(msg: str):
    line = f"{utcnow():%Y-%m-%dT%H:%M:%SZ} {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(line + "\n")


@dataclass
class Universe:
    games: list[MarketSide]            # outcome-0 rows, NBA games tipping in window
    champion: list[MarketSide]
    comparator: list[MarketSide]       # every NFL game in the window (outcome-0 rows)
    side1: dict = field(default_factory=dict)   # market_id -> outcome-1 MarketSide


def build_universe(meta: dict, now: datetime) -> Universe:
    sides = games_in_window(nba_games(meta), now, INVENTORY_WINDOW_H)
    games = [s for s in sides if s.outcome_id == "0"]
    end = now + timedelta(hours=INVENTORY_WINDOW_H)
    nfl = [s for s in other_contests(meta, "NFL") if s.outcome_id == "0" and s.tip_utc and now < s.tip_utc <= end]
    nfl.sort(key=lambda s: (s.tip_utc, int(s.market_id)))
    return Universe(sorted(games, key=lambda s: (s.tip_utc, int(s.market_id))),
                    nba_champion(meta), nfl, {s.market_id: s for s in sides if s.outcome_id == "1"})


def plan_events(u: Universe, after: datetime, until: datetime) -> list[tuple[datetime, str, list[str]]]:
    """Sorted (when, label, due market ids). Events within 60 s are merged."""
    raw: list[tuple[datetime, str, str | None]] = []
    for m in u.games + u.comparator:
        for cp, h in CHECKPOINTS_H.items():
            t = m.tip_utc - timedelta(hours=h)
            if after < t <= until:
                raw.append((t, cp, m.market_id))
    step = timedelta(minutes=SWEEP_EVERY_MIN)
    t = after.replace(second=0, microsecond=0)
    t = t - timedelta(minutes=t.minute % SWEEP_EVERY_MIN) + step
    while t <= until:
        raw.append((t, "grid", None))
        t += step
    raw.sort(key=lambda e: e[0])
    merged: list[tuple[datetime, str, list[str]]] = []
    for when, label, mid in raw:
        if merged and (when - merged[-1][0]).total_seconds() <= 60:
            w0, l0, ids = merged[-1]
            labels = l0.split("+")
            if label not in labels:
                labels.append(label)
            merged[-1] = (w0, "+".join(labels), ids + ([mid] if mid else []))
        else:
            merged.append((when, label, [mid] if mid else []))
    return merged


def targets_for(u: Universe, when: datetime, label: str, due: list[str], mirror_done: set[str],
                context: bool) -> list[tuple[MarketSide, str]]:
    by_id = {m.market_id: m for m in u.games + u.comparator}
    out: list[tuple[MarketSide, str]] = [(by_id[i], "0") for i in dict.fromkeys(due) if i in by_id]
    if "grid" in label:
        out += [(m, "0") for m in u.games if m.tip_utc > when and m.market_id not in due]
        if context:
            out += [(m, "0") for m in u.champion]
            out += [(m, "0") for m in u.comparator if m.market_id not in due]
    # Mirror check: pull outcome 1 right after outcome 0 (seconds apart), once per game.
    fetched0 = {m.market_id for m, oid in out if oid == "0"}
    for m in u.games:
        if m.market_id not in mirror_done and m.tip_utc > when:
            if m.market_id not in fetched0:
                out.append((m, "0"))
            i = max(i for i, (s, oid) in enumerate(out) if s.market_id == m.market_id and oid == "0")
            out.insert(i + 1, (u.side1.get(m.market_id, m), "1"))
            mirror_done.add(m.market_id)
    return out


def git_sync(message: str):
    paths = ["liquid_sports_test/data/raw"]
    try:
        cwd = ROOT.parent
        subprocess.run(["git", "add", *paths], cwd=cwd, check=True, capture_output=True)
        diff = subprocess.run(["git", "diff", "--cached", "--quiet", "--", *paths], cwd=cwd)
        if diff.returncode == 0:
            return
        body = (f"{message}\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n"
                "Claude-Session: https://claude.ai/code/session_01WScxv9J9TBm4ThyUEVHkym")
        subprocess.run(["git", "commit", "-q", "-m", body, "--", *paths], cwd=cwd, check=True,
                       capture_output=True)
        for wait in (0, 2, 4, 8, 16):
            time.sleep(wait)
            r = subprocess.run(["git", "push", "-q", "-u", "origin", BRANCH], cwd=cwd, capture_output=True)
            if r.returncode == 0:
                log(f"git: pushed '{message}'")
                return
        log(f"git: push failed: {r.stderr.decode()[-200:]}")
    except subprocess.CalledProcessError as exc:
        log(f"git: {exc} {exc.stderr.decode()[-200:] if exc.stderr else ''}")


def mirror_checked_markets() -> set[str]:
    con = connect()
    try:
        return {r[0] for r in con.execute(
            "SELECT DISTINCT market_id FROM book_metrics WHERE outcome_id = '1'").fetchall()}
    finally:
        con.close()


def run(max_minutes: float = 115, push: bool = True) -> int:
    client = HLClient()
    started = utcnow()
    deadline = started + timedelta(minutes=max_minutes)
    meta_at, u = None, None
    mirror_done = mirror_checked_markets()
    last_event = started - timedelta(seconds=1)
    last_push = started
    fails = 0
    log(f"scheduler start, until {deadline:%H:%M:%SZ}")
    first = True
    while True:
        now = utcnow()
        if u is None or now - meta_at > timedelta(hours=3):
            meta, mpath = save_outcome_meta(client)
            meta_at = now
            u = build_universe(meta, now)
            log(f"inventory: {len(u.games)} NBA games in {INVENTORY_WINDOW_H:.0f}h, "
                f"{len(u.champion)} champion outcomes, comparator "
                f"{[m.title for m in u.comparator]} ({mpath.name})")
        if first:
            events = [(now, "grid+launch", [])]
            first = False
        else:
            events = plan_events(u, last_event, deadline)
        if not events:
            log("no events left before deadline; exiting")
            break
        when, label, due = events[0]
        while (wait := (when - utcnow()).total_seconds()) > 0:
            time.sleep(min(wait, 30))
        context = "launch" in label or (when.minute < SWEEP_EVERY_MIN and when.hour % 3 == 0 and "grid" in label)
        targets = targets_for(u, when, label, due, mirror_done, context)
        if not targets:
            last_event = when
            continue
        path, errors = sweep(client, targets, label.replace("+", "_"))
        con = connect()
        try:
            n = ingest_sweep(con, path)
        finally:
            con.close()
        log(f"sweep {label} due={due} books={n} file={path.name} errors={len(errors)}")
        last_event = when
        if errors:
            fails += 1
            log(f"ERROR: {errors[0]}")
            if fails >= 2:
                log("two failed sweeps in a row: stopping to report (rule 7)")
                if push:
                    git_sync(f"WS1 snapshots through {utcnow():%Y-%m-%d %H:%MZ} (stopped on errors)")
                return 2
        else:
            fails = 0
        if push and ("T-" in label or utcnow() - last_push > timedelta(minutes=60)):
            git_sync(f"WS1 snapshots through {utcnow():%Y-%m-%d %H:%MZ} ({label})")
            last_push = utcnow()
    if push:
        git_sync(f"WS1 snapshots through {utcnow():%Y-%m-%d %H:%MZ}")
    return 0


if __name__ == "__main__":
    sys.exit(run(float(sys.argv[1]) if len(sys.argv) > 1 else 115))
