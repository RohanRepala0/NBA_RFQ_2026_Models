"""reports/trials.csv: every test run, pass or fail. Rows are only ever added."""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path

from cold_start_usage import config

TRIALS = config.REPO_DIR / "reports" / "trials.csv"
COLUMNS = ["trial_id", "logged_utc", "rule", "variant", "stage", "data", "trades", "roi_after_costs",
           "range_95", "t_stat", "halves", "result", "code", "code_sha256", "notes"]
STAGES = {"before-desk", "research-check", "practice", "exam-registered", "exam"}


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rows(path: Path | None = None) -> list[dict]:
    path = path or TRIALS
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def append(row: dict, path: Path | None = None) -> dict:
    """Add one row with the next trial id. Unknown columns or stages are refused."""
    path = path or TRIALS
    extra = set(row) - set(COLUMNS)
    if extra:
        raise ValueError(f"unknown trial columns: {sorted(extra)}")
    if row.get("stage") not in STAGES:
        raise ValueError(f"stage must be one of {sorted(STAGES)}")
    have = rows(path)
    row = {c: row.get(c, "") for c in COLUMNS}
    row["trial_id"] = f"T{len(have) + 1:03d}"
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        if new:
            w.writeheader()
        w.writerow(row)
    return row


def count(path: Path | None = None) -> int:
    """Every try so far, the number the Skeptic's luck bar is raised for."""
    return len(rows(path))
