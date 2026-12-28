"""The Research agent's Reddit leads: one JSON line each in reports/leads.jsonl, added and never edited.

    python -m lab.leads                    the last finished run, and the leads still open
    python -m lab.leads --lead '<json>'    add one lead: checked, de-duplicated and stamped
    python -m lab.leads --run '<json>'     record one collection run, finished or not

The fields follow .claude/skills/reddit-sports-research/references/research-records.md. A lead is
a hypothesis for a rule, never an input to a price, the model or a ticket: the exam's reads hold
only the venues' books. The repo is public, so a claim is a short paraphrase and never names a
Reddit user.

A lead needs: team, claim, reddit_url, subreddit, access, published_at (or null) with
precision, phase, status, relevance and next_check. Optional: player, origin_url, verification
({"claim", "url", "checked_utc"}), related_ids, and corrects (the id of the lead it revises).
A run needs: window_start_utc, window_end_utc, communities, threads_attempted, gaps and
finished. Times are UTC, "YYYY-MM-DD HH:MM:SS". The code stamps observed_utc; nobody types it.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from cold_start_usage import config
from cold_start_usage.storage import utcnow

LEADS = config.REPO_DIR / "reports" / "leads.jsonl"
FMT = "%Y-%m-%d %H:%M:%S"
ACCESS = ("read", "partial", "blocked")
PRECISION = ("exact", "date", "unknown")
PHASE = ("pregame", "live", "postgame", "unknown")
STATUS = ("fan observation", "attributed report", "independently verified", "conflicting", "unresolved")
CLOSED = ("independently verified",)
MAX_CLAIM = 280
REDDIT = re.compile(r"^https://(www\.|old\.)?reddit\.com/r/[A-Za-z0-9_]+/")
USER = re.compile(r"(?<![A-Za-z0-9])/?u/[A-Za-z0-9_-]{3,}")
NEEDS = ("team", "claim", "reddit_url", "subreddit", "access", "published_at", "precision", "phase",
         "status", "relevance", "next_check")
RUN_NEEDS = ("window_start_utc", "window_end_utc", "communities", "threads_attempted", "gaps", "finished")


def rows(path: Path = LEADS) -> list[dict]:
    if not Path(path).exists():
        return []
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def _time(text, field: str) -> None:
    try:
        datetime.strptime(str(text), FMT)
    except ValueError:
        raise SystemExit(f"{field} must be a UTC time, YYYY-MM-DD HH:MM:SS, not {text!r}") from None


def _norm(claim: str) -> str:
    return " ".join(claim.lower().split())


def check_lead(lead: dict, earlier: list[dict]) -> None:
    missing = [k for k in NEEDS if k not in lead or (lead[k] in ("", None) and k != "published_at")]
    if missing:
        raise SystemExit(f"a lead needs {', '.join(missing)}")
    for field, allowed in (("access", ACCESS), ("precision", PRECISION), ("phase", PHASE), ("status", STATUS)):
        if lead[field] not in allowed:
            raise SystemExit(f"{field} must be one of {', '.join(allowed)}, not {lead[field]!r}")
    if not REDDIT.match(str(lead["reddit_url"])):
        raise SystemExit(f"reddit_url must be a public reddit.com/r/... link, not {lead['reddit_url']!r}")
    if len(lead["claim"]) > MAX_CLAIM:
        raise SystemExit(f"claim is {len(lead['claim'])} characters; paraphrase it in {MAX_CLAIM} or fewer")
    if any(USER.search(str(lead.get(k, ""))) for k in ("claim", "relevance", "next_check")):
        raise SystemExit("no Reddit usernames in the log: the repo is public")
    if lead["published_at"] is None:
        if lead["precision"] != "unknown":
            raise SystemExit("published_at is null, so precision must be unknown")
    elif lead["precision"] == "exact":
        _time(lead["published_at"], "published_at")
    if lead["status"] == "independently verified":
        v = lead.get("verification") or {}
        if not (v.get("claim") and v.get("url") and v.get("checked_utc")):
            raise SystemExit("an independently verified lead names the claim, the URL and the time it was checked")
        _time(v["checked_utc"], "verification checked_utc")
    originals = {r["id"] for r in earlier if r.get("type") == "lead" and not r.get("corrects")}
    if lead.get("corrects") and lead["corrects"] not in originals:
        raise SystemExit(f"corrects must name an original lead in the log, not {lead['corrects']!r}")
    for r in earlier:
        if r.get("type") == "lead" and not lead.get("corrects") and r["reddit_url"] == lead["reddit_url"] \
                and _norm(r["claim"]) == _norm(lead["claim"]):
            raise SystemExit(f"already logged as {r['id']}; a correction uses corrects")


def _append(record: dict, path: Path) -> dict:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with Path(path).open("a") as fh:
        fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    if rows(path)[-1] != record:
        raise SystemExit(f"read-back of {path} doesn't match what was written")
    return record


def add_lead(lead: dict, now: datetime | None = None, path: Path = LEADS) -> dict:
    earlier = rows(path)
    check_lead(lead, earlier)
    n = sum(r.get("type") == "lead" for r in earlier) + 1
    base = lead.get("corrects")
    rec = {**lead, "type": "lead", "id": f"L{n:04d}", "observed_utc": f"{now or utcnow():{FMT}}",
           "revision": 1 + sum(r.get("corrects") == base or r.get("id") == base for r in earlier) if base else 1}
    return _append(rec, path)


def add_run(run: dict, now: datetime | None = None, path: Path = LEADS) -> dict:
    missing = [k for k in RUN_NEEDS if k not in run]
    if missing:
        raise SystemExit(f"a run needs {', '.join(missing)}")
    _time(run["window_start_utc"], "window_start_utc")
    _time(run["window_end_utc"], "window_end_utc")
    if not run["window_start_utc"] < run["window_end_utc"]:
        raise SystemExit("a run's window must start before it ends")
    if not isinstance(run["finished"], bool):
        raise SystemExit("finished is true or false")
    earlier = rows(path)
    n = sum(r.get("type") == "run" for r in earlier) + 1
    rec = {**run, "type": "run", "id": f"R{n:04d}", "ended_utc": f"{now or utcnow():{FMT}}",
           "leads_total": sum(r.get("type") == "lead" for r in earlier)}
    return _append(rec, path)


def watermark(path: Path = LEADS) -> str | None:
    """Where the next run starts: the end of the last finished run's window."""
    done = [r for r in rows(path) if r.get("type") == "run" and r.get("finished") is True]
    return max((r["window_end_utc"] for r in done), default=None)


def open_leads(path: Path = LEADS) -> list[dict]:
    """The latest revision of each lead that isn't independently verified."""
    latest: dict[str, dict] = {}
    for r in rows(path):
        if r.get("type") == "lead":
            latest[r.get("corrects") or r["id"]] = r
    return [r for r in latest.values() if r["status"] not in CLOSED]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lead")
    ap.add_argument("--run")
    a = ap.parse_args(argv)
    if a.lead:
        print(json.dumps(add_lead(json.loads(a.lead)), ensure_ascii=False))
        return 0
    if a.run:
        print(json.dumps(add_run(json.loads(a.run)), ensure_ascii=False))
        return 0
    w = watermark()
    print(f"Last finished run ended its window at {w} UTC" if w else "No finished run yet: start with the last 24 hours")
    still = open_leads()
    print(f"{len(still)} open lead{'' if len(still) == 1 else 's'}")
    for r in still:
        print(f"- {r['id']} ({r['status']}, {r['phase']}) {r['team']}: {r['claim']} Next: {r['next_check']} {r['reddit_url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
