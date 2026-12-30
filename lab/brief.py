"""The morning brief: what the night shift did, and the one decision it needs from Rohan.

    python -m lab.brief                                         print it
    python -m lab.brief --write --decision "..." --why "..."    write reports/brief.md
    python -m lab.brief --log research done "2 rules"           log how a night task ended

Every number comes from a file or a run in the project: the desk's tickets, the exams, the logs
the night shift appends to, git, and GitHub's record of the project's own workflow runs (lab.health). Only the decision and its reason are the agent's words,
and the brief labels them so. reports/night.csv gets one row per night task, added and never
edited, so a task that failed or never ran shows up here instead of going quiet.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from cold_start_usage import config
from cold_start_usage.storage import utcnow

BRIEF = config.REPO_DIR / "reports" / "brief.md"
NIGHT = config.REPO_DIR / "reports" / "night.csv"
NIGHT_FIELDS = ["logged_utc", "et_date", "task", "outcome", "note"]
TASKS = ("research", "quant", "skeptic", "coach", "brief")
OUTCOMES = ("done", "nothing to do", "blocked", "failed")
FMT = "%Y-%m-%d %H:%M:%S"


def _et(now: datetime) -> str:
    from risk.wall import et_date
    return et_date(now)


def _rows(path: Path) -> list[dict]:
    if not Path(path).exists():
        return []
    with Path(path).open(newline="") as fh:
        return list(csv.DictReader(fh))


def log(task: str, outcome: str, note: str = "", now: datetime | None = None, path: Path = NIGHT) -> dict:
    if task not in TASKS:
        raise SystemExit(f"task must be one of {', '.join(TASKS)}, not {task!r}")
    if outcome not in OUTCOMES:
        raise SystemExit(f"outcome must be one of {', '.join(OUTCOMES)}, not {outcome!r}")
    now = now or utcnow()
    row = {"logged_utc": f"{now:{FMT}}", "et_date": _et(now), "task": task, "outcome": outcome, "note": " ".join(note.split())}
    new = not Path(path).exists()
    with Path(path).open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=NIGHT_FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    return row


def _since(rows: list[dict], field: str, since: datetime) -> list[dict]:
    out = []
    for r in rows:
        try:
            if datetime.strptime(r.get(field, ""), FMT) >= since:
                out.append(r)
        except ValueError:
            continue
    return out


def gather(now: datetime, fetch=None) -> dict:
    """Every fact in the brief, from the project's files and runs. `fetch` reads GitHub's record of
    the workflow runs (lab.health.fetch_runs by default)."""
    from desk import engine
    from lab import audit, books, closing, exam, health, leads, skeptic, trials
    since = now - timedelta(hours=24)
    desk_lines: list[str] = []
    engine.status(engine.Paths(), lambda: now, desk_lines.append)
    refused = _since(_rows(engine.REFUSED), "logged_utc", since)
    exams = []
    for rule in exam.RULES:
        try:
            exams.append(exam.status(rule, now))
        except SystemExit as exc:
            exams.append({"rule": rule, "problem": str(exc)})
    paths = books.reads()
    faults = audit.read_faults(paths)[1] + audit.settlement_faults(paths)[2] + audit.ledger_faults()[1]
    edited = [p for f in (trials.TRIALS, skeptic.VERDICTS, skeptic.LESSONS, skeptic.WEEKLY, skeptic.PROMOTIONS,
                          skeptic.LEADS, *skeptic.DESK) if f.exists() for p in skeptic.append_only(f)]
    lead_rows = leads.rows()
    runs = [r for r in lead_rows if r.get("type") == "run"]
    git = subprocess.run(["git", "log", f"--since={since:%Y-%m-%d %H:%M:%S} +0000", "--format=%h %s"],
                         cwd=config.REPO_DIR, capture_output=True, text=True).stdout.splitlines()
    return {
        "now": f"{now:{FMT}}", "et_date": _et(now), "desk": desk_lines,
        "refused": dict(Counter(r["reasons"].split(":")[0] for r in refused)),
        "exams": exams,
        "trials": [{k: r[k] for k in ("trial_id", "rule", "stage", "result")} for r in _since(trials.rows(), "logged_utc", since)],
        "verdicts": [{k: r[k] for k in ("trial_id", "verdict")} for r in _since(_rows(skeptic.VERDICTS), "checked_utc", since)],
        "ideas_night": _newest_heading(config.REPO_DIR / "reports" / "ideas.md"),
        "lesson_night": _newest_heading(skeptic.LESSONS),
        "leads_added": len(_since([r for r in lead_rows if r.get("type") == "lead"], "observed_utc", since)),
        "leads_open": len(leads.open_leads()),
        "last_lead_run": ({k: runs[-1].get(k) for k in ("ended_utc", "finished", "gaps")} if runs else None),
        "night": _since(_rows(NIGHT), "logged_utc", since),
        "commits": git,
        "faults": faults, "edited": edited,
        "health": health.check(now, fetch or health.fetch_runs),
        "closing": {"night": str(_night(now)), "lines": closing.describe(str(_night(now)), closing.market_moves(_night(now)))},
    }


def _night(now: datetime):
    from cold_start_usage.schedule import et_date
    return et_date(now) - timedelta(days=1)


def _newest_heading(path: Path) -> str | None:
    if not Path(path).exists():
        return None
    dates = [line[3:].strip() for line in Path(path).read_text().splitlines() if line.startswith("## 20")]
    return max(dates) if dates else None


def render(f: dict, decision: str = "", why: str = "") -> str:
    out = [f"# Brief for {f['et_date']}", "", f"Written {f['now']} UTC from the project's files and GitHub's record of its "
           "workflow runs. Every number below comes from them.", ""]
    out += ["## The decision for Rohan", ""]
    if decision.strip():
        out += [f"The night shift's call, not a result: {' '.join(decision.split())}", ""]
        if why.strip():
            out += [f"Why: {' '.join(why.split())}", ""]
    else:
        out += ["Nothing needs you this morning.", ""]
    out += ["## Problems", ""]
    unwell = [h for h in f.get("health", []) if h["status"] in ("stale", "problem")]
    if f["faults"] or f["edited"] or unwell:
        out += [f"- {len(f['faults'])} data fault(s) in `python -m lab.audit`" + (f", first: {f['faults'][0]}" if f["faults"] else "")] if f["faults"] else []
        out += [f"- An append-only log was edited: {p}" for p in f["edited"]]
        out += [f"- {h['part'].capitalize()} is {h['status']}: {h['says']}" for h in unwell]
    else:
        out += ["None. The audit is clean, no log was edited and every part that can be checked is running."]
    out += [""]
    if f.get("health"):
        out += ["## Health", ""] + [f"- {h['part'].capitalize()}: {h['status']}. {h['says']}" for h in f["health"]] + [""]
    out += ["## The night shift", ""]
    ran = {r["task"]: r for r in f["night"]}
    for task in ("research", "quant", "skeptic", "coach"):
        r = ran.get(task)
        out.append(f"- {task.capitalize()}: {r['outcome']} at {r['logged_utc']} UTC" + (f". {r['note']}" if r["note"] else "")
                   if r else f"- {task.capitalize()}: no run logged in the last 24 hours")
    out += [""]
    out += ["## The desk", ""] + [f"- {line}" for line in f["desk"]]
    if f["refused"]:
        out.append("- Refused in the last 24 hours, by the check that refused them: " +
                   ", ".join(f"{k} {v}" for k, v in sorted(f["refused"].items())))
    out += [""]
    out += ["## Exams", ""]
    for e in f["exams"]:
        if "problem" in e:
            out.append(f"- {e['rule']}: {e['problem']}")
            continue
        out.append(f"- {e['rule']}: registered as {e['registered']}, file {'matches' if e['file_matches_registration'] else 'DOES NOT match'} "
                   f"its registration. {e['games_recorded']} games recorded since {e['exam_from']}, {e['tickets_so_far']} tickets so far; "
                   f"ends at {e['ends']}. {'Scored.' if e['scored'] else 'Not scored yet.'} {e['data_faults']} data faults."
                   + (f" {e['out_of_sync']} tickets rest on a Polymarket US price that moved during the read." if e.get("out_of_sync") else ""))
    out += [""]
    out += ["## In the last 24 hours", ""]
    out.append(f"- Trials logged: {len(f['trials'])}" + (": " + "; ".join(f"{t['trial_id']} {t['rule']} ({t['stage']}, {t['result']})" for t in f["trials"]) if f["trials"] else ""))
    v = Counter(x["verdict"] for x in f["verdicts"])
    out.append(f"- Verdicts written: {len(f['verdicts'])}" + (" (" + ", ".join(f"{k} {n}" for k, n in sorted(v.items())) + ")" if v else ""))
    out.append(f"- Newest ideas: {f['ideas_night'] or 'none'}. Newest lesson: {f['lesson_night'] or 'none'}")
    lr = f["last_lead_run"]
    out.append(f"- Reddit leads added: {f['leads_added']}, {f['leads_open']} open" +
               (f". Last run ended {lr['ended_utc']} UTC, {'finished' if lr['finished'] else 'not finished: ' + '; '.join(lr['gaps'] or [])}" if lr else ""))
    c = f.get("closing") or {}
    if c.get("lines"):
        out.append(f"- Prices from the 15-minute read to the last read before tip, {c['night']}: " + "; ".join(c["lines"]))
    out.append(f"- Commits: {len(f['commits'])}")
    out += [f"  - {c}" for c in f["commits"]]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--decision", default="")
    ap.add_argument("--why", default="")
    ap.add_argument("--log", nargs="+", metavar=("TASK", "OUTCOME"))
    a = ap.parse_args(argv)
    if a.log:
        if len(a.log) < 2:
            raise SystemExit("--log needs a task and an outcome, then an optional note")
        print(json.dumps(log(a.log[0], a.log[1], " ".join(a.log[2:]))))
        return 0
    text = render(gather(utcnow()), a.decision, a.why)
    if a.write:
        BRIEF.write_text(text)
        print(f"wrote {BRIEF.relative_to(config.REPO_DIR)}")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
