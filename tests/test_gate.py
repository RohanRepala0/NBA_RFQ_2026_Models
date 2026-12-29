"""The promotion gate, enforced on every push (edge-machine's test_promotion_gate, adapted).

The paper engine trades only what reports/winners.csv lists. A rule gets there only through the
Skeptic's ACCEPTED verdict, so this fails the tests workflow if the committed file says anything
else: a row added by hand, a winner whose file changed after it passed, or one whose exam ran on
a file other than the one it registered.
"""
import csv
import hashlib

from cold_start_usage import config
from lab import skeptic, trials


def committed() -> list[dict]:
    with skeptic.WINNERS.open(newline="") as fh:
        return list(csv.DictReader(fh))


def test_winners_lists_exactly_the_accepted_exams():
    keep = ("rule", "trial_id", "code", "code_sha256")
    assert [{k: r[k] for k in keep} for r in committed()] == [{k: r[k] for k in keep} for r in skeptic.expected_winners()]


def test_every_winner_still_has_the_file_it_passed_with():
    for r in committed():
        f = config.REPO_DIR / r["code"]
        assert f.exists() and hashlib.sha256(f.read_bytes()).hexdigest() == r["code_sha256"], r["rule"]


def test_every_winner_took_its_exam_on_the_file_it_registered():
    rows = trials.rows()
    for r in committed():
        registered = [t for t in rows if t["rule"] == r["rule"] and t["stage"] == "exam-registered"]
        assert registered and registered[-1]["code_sha256"] == r["code_sha256"], r["rule"]
