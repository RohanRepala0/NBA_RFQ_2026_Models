"""Is every part of the project running? (edge-machine's control center and watchdog, adapted.)

Each part is ok, stale, a problem, or can't be told. It's never assumed fine because nothing
complained, the way the brief once said "Problems: None" while the daily job failed for a month.

  the daily job    its last successful run on GitHub, expected within DAILY_H hours
  the desk         its last successful run on GitHub, expected within DESK_H hours
  the tests        the last finished run of the tests workflow passed
  the preflight    tonight's problems and warnings (lab.preflight)
  each night       games Kalshi listed (from that night's preflight) against games the exam
                   recorded, and games with a read in the engine's pricing window

The workflow runs come from GitHub's record of this repo's runs, the one read here that isn't a
project file. If it can't be read, the line says so.

python -m lab.health
"""
from __future__ import annotations

import os
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from cold_start_usage.schedule import et_date

from . import books, preflight

REPO = os.environ.get("GITHUB_REPOSITORY") or "RohanRepala0/NBA_RFQ_2026_Models"
WORKFLOWS = {"daily job": "nba-daily.yml", "desk": "desk.yml", "tests": "tests.yml"}
DAILY_H = 30
DESK_H = 30
NIGHTS = 7


def fetch_runs(workflow: str, success: bool) -> list[dict]:
    """The newest run of a workflow (only successful ones if `success`), from GitHub's REST API."""
    import requests
    params = {"per_page": 1, **({"status": "success"} if success else {"status": "completed"})}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    headers = {"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {token}"} if token else {})}
    r = requests.get(f"https://api.github.com/repos/{REPO}/actions/workflows/{workflow}/runs",
                     params=params, headers=headers, timeout=20)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    return r.json().get("workflow_runs") or []


def _t(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc).replace(tzinfo=None)


def _age(now: datetime, then: datetime) -> str:
    h = (now - then).total_seconds() / 3600
    return f"{h:.0f} hours" if h < 48 else f"{h / 24:.0f} days"


def workflow_lines(now: datetime, fetch=fetch_runs) -> list[dict]:
    out = []
    for part, wf in WORKFLOWS.items():
        try:
            ok = fetch(wf, True)
            last = fetch(wf, False)
        except Exception as exc:
            out.append({"part": part, "status": "unknown", "says": f"can't tell: GitHub's run record couldn't be read ({exc})"})
            continue
        if part == "tests":
            if not last:
                out.append({"part": part, "status": "unknown", "says": "can't tell: no finished run of the tests workflow yet"})
            elif last[0].get("conclusion") == "success":
                out.append({"part": part, "status": "ok", "says": f"passed on the last run, {_t(last[0]['created_at']):%Y-%m-%d %H:%M} UTC"})
            else:
                out.append({"part": part, "status": "problem",
                            "says": f"the last run, {_t(last[0]['created_at']):%Y-%m-%d %H:%M} UTC, ended {last[0].get('conclusion')}"})
            continue
        limit = DAILY_H if part == "daily job" else DESK_H
        if not ok:
            tail = f"; the last run, {_t(last[0]['created_at']):%Y-%m-%d %H:%M} UTC, ended {last[0].get('conclusion')}" if last else ""
            out.append({"part": part, "status": "stale", "says": f"no successful run on GitHub yet{tail}"})
            continue
        when = _t(ok[0]["created_at"])
        if now - when > timedelta(hours=limit):
            tail = f"; the last run ended {last[0].get('conclusion')}" if last and last[0].get("conclusion") != "success" else ""
            out.append({"part": part, "status": "stale",
                        "says": f"last successful run {_age(now, when)} ago ({when:%Y-%m-%d %H:%M} UTC), over the {limit}-hour limit{tail}"})
        else:
            out.append({"part": part, "status": "ok", "says": f"last successful run {when:%Y-%m-%d %H:%M} UTC"})
    return out


def preflight_line(now: datetime, root: Path | None = None) -> dict:
    d = et_date(now)
    doc = preflight.load(d, root)
    if doc is None:
        return {"part": "preflight", "status": "unknown", "says": f"no preflight for {d} yet (the desk's first pass of the day runs it)"}
    if doc["problems"]:
        return {"part": "preflight", "status": "problem", "says": f"{d}: " + "; ".join(doc["problems"])}
    n = len(doc["games"])
    warn = f"; {len(doc['warnings'])} warning(s), first: {doc['warnings'][0]}" if doc["warnings"] else ""
    return {"part": "preflight", "status": "ok", "says": f"{d}: {n} games on Kalshi, "
            f"{sum(g['on_both'] > 0 for g in doc['games'])} with players on both venues{warn}"}


def engine_window() -> tuple[int, int]:
    from desk import engine
    return engine.PRICE_WINDOW_MIN


def night_lines(now: datetime, reads_root: Path | None = None, preflight_root: Path | None = None) -> list[dict]:
    """One line per recent ET night: what was listed against what the exam recorded."""
    today = et_date(now)
    recorded: dict[date, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for p in books.reads(reads_root, today - timedelta(days=NIGHTS)):
        try:
            doc = books.load(p)
        except Exception:
            continue
        recorded[date.fromisoformat(doc["et_date"])][doc["game"]].append(float(doc["minutes_before_tip"]))
    out = []
    for i in range(NIGHTS, 0, -1):
        d = today - timedelta(days=i)
        games = recorded.get(d, {})
        lo, hi = engine_window()
        priced = sum(any(lo <= m <= hi for m in mins) for mins in games.values())
        listed = preflight.load(d, preflight_root)
        got = f"{len(games)} game{'' if len(games) == 1 else 's'} recorded, {priced} with a read {lo} to {hi} minutes before tip"
        if listed is None:
            status = "unknown" if not games or priced < len(games) else "ok"
            out.append({"part": f"night {d}", "status": status,
                        "says": f"{got}; no preflight, so how many games were listed can't be told"})
            continue
        n = len(listed["games"])
        missing = sorted({g["game"] for g in listed["games"]} - set(games))
        status = "ok" if not missing and priced >= n else "stale"
        tail = f"; missing: {', '.join(missing)}" if missing else ""
        out.append({"part": f"night {d}", "status": status, "says": f"{n} listed, {got}{tail}"})
    return out


def check(now: datetime, fetch=fetch_runs, reads_root: Path | None = None, preflight_root: Path | None = None) -> list[dict]:
    return workflow_lines(now, fetch) + [preflight_line(now, preflight_root)] + night_lines(now, reads_root, preflight_root)


def main() -> int:
    now = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    lines = check(now)
    for x in lines:
        print(f"{x['status']:>8}  {x['part']}: {x['says']}")
    return 1 if any(x["status"] in ("stale", "problem") for x in lines) else 0


if __name__ == "__main__":
    raise SystemExit(main())
