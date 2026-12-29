"""lab.brief: the morning brief is built from the project's files, and each night task's end is logged."""
from datetime import datetime

import pytest

from lab import brief

NOW = datetime(2026, 12, 29, 12, 11, 0)      # 7:11 am ET


def facts(**kw):
    f = {"now": "2026-12-29 12:11:00", "et_date": "2026-12-29", "desk": ["Kill file: not there"], "refused": {},
         "exams": [{"rule": "R1", "registered": "T027", "file_matches_registration": True, "games_recorded": 10,
                    "exam_from": "2026-12-26", "tickets_so_far": 0, "ends": "100 tickets or 2027-03-31", "scored": False, "data_faults": 0}],
         "trials": [], "verdicts": [], "ideas_night": "2026-12-25", "lesson_night": "2026-12-26", "leads_added": 0,
         "leads_open": 0, "last_lead_run": None, "night": [], "commits": [], "faults": [], "edited": []}
    f.update(kw)
    return f


def test_the_decision_is_labeled_as_the_night_shifts_own():
    text = brief.render(facts(), "Fix the SportsGameOdds key in the repo's secrets.", "The daily job has failed since Nov 26.")
    assert "The night shift's call, not a result: Fix the SportsGameOdds key" in text and "Why: The daily job has failed" in text
    assert "Nothing needs you this morning." in brief.render(facts())


def test_a_night_task_that_failed_or_never_ran_shows_up():
    night = [{"logged_utc": "2026-12-29 06:40:00", "task": "research", "outcome": "done", "note": "0 rules"},
             {"logged_utc": "2026-12-29 07:45:00", "task": "quant", "outcome": "failed", "note": "pip install failed"}]
    text = brief.render(facts(night=night))
    assert "- Research: done at 2026-12-29 06:40:00 UTC. 0 rules" in text
    assert "- Quant: failed at 2026-12-29 07:45:00 UTC. pip install failed" in text
    assert "- Skeptic: no run logged in the last 24 hours" in text


def test_problems_are_listed_first_after_the_decision():
    text = brief.render(facts(faults=["2026-12-28/X.json.gz: read after tip"], edited=["reports/trials.csv lost or changed rows in commit abc1234"]))
    assert text.index("## Problems") < text.index("## The night shift")
    assert "1 data fault(s)" in text and "read after tip" in text and "lost or changed rows" in text
    assert "None. The audit is clean" in brief.render(facts())


def test_a_part_that_stopped_running_is_a_problem_even_when_the_audit_is_clean():
    stale = {"part": "daily job", "status": "stale", "says": "no successful run on GitHub yet"}
    unknown = {"part": "tests", "status": "unknown", "says": "can't tell: no finished run yet"}
    text = brief.render(facts(health=[stale, unknown]))
    assert "- Daily job is stale: no successful run on GitHub yet" in text and "None. The audit" not in text
    assert "## Health" in text and "- Tests: unknown. can't tell" in text


def test_the_log_takes_known_tasks_and_outcomes_and_only_grows(tmp_path):
    f = tmp_path / "night.csv"
    r = brief.log("skeptic", "nothing to do", "  no new\ntrials ", NOW, f)
    assert (r["et_date"], r["note"]) == ("2026-12-29", "no new trials")
    first = f.read_text()
    brief.log("brief", "done", "", NOW, f)
    assert f.read_text().startswith(first) and len(brief._rows(f)) == 2
    for task, outcome, says in (("trader", "done", "task must be"), ("coach", "ok", "outcome must be")):
        with pytest.raises(SystemExit, match=says):
            brief.log(task, outcome, "", NOW, f)


def offline(workflow, success):
    raise OSError("offline in tests")


def test_the_real_project_gives_a_brief():
    text = brief.render(brief.gather(NOW, fetch=offline))
    for heading in ("## The decision for Rohan", "## Problems", "## The night shift", "## The desk", "## Exams", "## In the last 24 hours"):
        assert heading in text
    assert "R1: registered as T027" in text
