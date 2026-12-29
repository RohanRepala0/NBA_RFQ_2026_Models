"""lab/health.py: a part that stopped running shows up as stale, and one that can't be read says so."""
from datetime import date, datetime

from lab import books, health, preflight

NOW = datetime(2026, 12, 29, 12, 0)


def run(created, conclusion="success"):
    return {"created_at": f"{created:%Y-%m-%dT%H:%M:%SZ}", "conclusion": conclusion}


def fetcher(table):
    def fetch(workflow, success):
        ok, last = table.get(workflow, ([], []))
        return ok if success else last
    return fetch


def by_part(lines):
    return {x["part"]: x for x in lines}


def test_a_job_that_never_succeeded_or_stopped_succeeding_is_stale():
    lines = by_part(health.workflow_lines(NOW, fetcher({
        "nba-daily.yml": ([], [run(datetime(2026, 12, 29, 7, 25), "failure")]),
        "desk.yml": ([run(datetime(2026, 12, 27, 5, 0))], [run(datetime(2026, 12, 27, 5, 0))]),
        "tests.yml": ([run(datetime(2026, 12, 29, 6, 0))], [run(datetime(2026, 12, 29, 6, 0))]),
    })))
    assert lines["daily job"] == {"part": "daily job", "status": "stale",
                                  "says": "no successful run on GitHub yet; the last run, 2026-12-29 07:25 UTC, ended failure"}
    assert lines["desk"]["status"] == "stale" and "over the 30-hour limit" in lines["desk"]["says"]
    assert lines["tests"]["status"] == "ok"


def test_failing_tests_are_a_problem_and_an_unreadable_record_is_unknown():
    lines = by_part(health.workflow_lines(NOW, fetcher({"tests.yml": ([], [run(NOW, "failure")])})))
    assert lines["tests"]["status"] == "problem" and lines["tests"]["says"].endswith("ended failure")

    def down(workflow, success):
        raise OSError("no network")

    assert {x["status"] for x in health.workflow_lines(NOW, down)} == {"unknown"}


def read(root, d, game, minutes):
    away, home = game.split(" @ ")
    doc = {"et_date": d.isoformat(), "game": game, "minutes_before_tip": minutes, "venues": {}}
    books.save(doc, root / d.isoformat() / f"{away}-{home}_{int(minutes):04d}.json.gz")


def test_a_night_with_listed_games_the_exam_missed_is_stale(tmp_path):
    reads, pf = tmp_path / "reads", tmp_path / "pf"
    d = date(2026, 12, 27)
    read(reads, d, "IND @ DEN", 14.0)
    preflight.save({"et_date": d.isoformat(), "games": [{"game": "IND @ DEN", "on_both": 3}, {"game": "MIA @ NYK", "on_both": 2}],
                    "problems": [], "warnings": []}, pf)
    lines = by_part(health.night_lines(NOW, reads, pf))
    assert lines["night 2026-12-27"] == {"part": "night 2026-12-27", "status": "stale",
                                         "says": "2 listed, 1 game recorded, 1 with a read 5 to 20 minutes before tip; missing: MIA @ NYK"}
    assert lines["night 2026-12-28"]["status"] == "unknown"           # nothing recorded and no preflight: can't tell


def test_a_preflight_problem_shows_and_no_preflight_is_unknown(tmp_path):
    assert health.preflight_line(NOW, tmp_path)["status"] == "unknown"
    preflight.save({"et_date": "2026-12-29", "games": [], "problems": ["Kalshi KXNBAREB can't be read: HTTP 404"], "warnings": []}, tmp_path)
    line = health.preflight_line(NOW, tmp_path)
    assert line == {"part": "preflight", "status": "problem", "says": "2026-12-29: Kalshi KXNBAREB can't be read: HTTP 404"}
