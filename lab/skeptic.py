"""The Skeptic's gates, as plain code. It rejects by default.

python -m lab.skeptic            show the verdict every trial would get, write nothing
python -m lab.skeptic --write    append the new verdicts to reports/verdicts.csv, rebuild winners.csv
python -m lab.skeptic --reject T027 --reason "..." --evidence "file:line"
                                 record a rejection the code doesn't check for itself

Gates, every one of which must pass:
  1. it is an exam on unseen games, not practice or an older test
  2. it reproduces: re-graded here from the raw reads with independent arithmetic, the trade count
     matches and the return after costs is within 1 percentage point of the logged one
  3. every ticket paid its costs: each leg's price plus the venue's fee, recomputed
  4. no ticket used the future: every read was taken before tip
  5. 100 or more trades
  6. a t-stat at or above the luck bar, raised for every try ever logged and never below 3.0
  7. it beats not betting: return after costs above zero, with its whole 95% range above zero
  8. both halves of the exam made money
  9. the exam's data still passes lab.audit: reads stamped before tip, no duplicate games,
     settlements that agree with each other (lab.exam won't score data that fails it)
 10. the evidence test (from edge-machine's false-discovery check), on the re-run: tickets on
     10 or more separate nights; the t-stat still clears the luck bar when each night's tickets
     are allowed to move together (one night's players share a slate, a scratch, a rule's bad
     read); and the exam is still up without its single best night
 11. every ticket's prices were there at one moment: no leg rests on a Polymarket US price
     cheaper than the read's matched snapshot (lab.books.out_of_sync), the gap that makes a pair
     across the venues look better than it was. Reads from before the snapshot was kept can't
     be checked, and the re-run counts them.

Verdicts go to reports/verdicts.csv, one row per trial, added and never edited. An exam
registration gets REGISTERED: it's a promise to take the exam, not a result. winners.csv is
rebuilt from the ACCEPTED verdicts and lists nothing else.
"""
from __future__ import annotations

import argparse
import csv
import importlib
import math
import re
import subprocess
from pathlib import Path
from statistics import NormalDist

from cold_start_usage import config, fees
from cold_start_usage.storage import utcnow

from . import audit, books, exam, trials

FLOOR = 3.0                      # Harvey, Liu and Zhu's bar for a new factor; never lowered
EULER_GAMMA = 0.5772156649
MIN_TRADES = 100
MIN_NIGHTS = 10                  # separate nights: tickets on one night move together
REPRODUCE_PP = 1.0               # percentage points of return a re-run may differ by
VERDICTS = config.REPO_DIR / "reports" / "verdicts.csv"
WINNERS = config.REPO_DIR / "reports" / "winners.csv"
LESSONS = config.REPO_DIR / "reports" / "lessons.md"          # the Coach's logs: only ever added to
PROMOTIONS = config.REPO_DIR / "reports" / "promotions.csv"
WEEKLY = config.REPO_DIR / "reports" / "weekly.md"
LEADS = config.REPO_DIR / "reports" / "leads.jsonl"
DESK = [config.REPO_DIR / "reports" / f for f in ("desk.csv", "desk_settled.csv", "desk_refused.csv", "night.csv")]
VERDICT_COLUMNS = ["trial_id", "checked_utc", "verdict", "reasons", "evidence", "tries_counted", "luck_bar"]
WINNER_COLUMNS = ["rule", "trial_id", "checked_utc", "code", "code_sha256", "trades", "roi_after_costs", "t_stat", "luck_bar"]


def luck_bar(tries: int) -> float:
    """The best t-stat that many worthless tries would show by luck alone (the expected maximum of
    that many standard normals), or 3.0 if that is higher. Luck alone reaches 2.53 at 100 tries,
    3.26 at 1,000 and 3.86 at 10,000, so the bar is 3.0, 3.26 and 3.86."""
    if tries < 2:
        return FLOOR
    z = NormalDist().inv_cdf
    best_fake = (1 - EULER_GAMMA) * z(1 - 1 / tries) + EULER_GAMMA * z(1 - 1 / (tries * math.e))
    return max(FLOOR, best_fake)


def tries(rows: list[dict]) -> int:
    """Every test ever logged. A registration is a promise, not a test, so it isn't counted."""
    return sum(1 for r in rows if r["stage"] != "exam-registered")


def pct(text: str) -> float | None:
    m = re.search(r"([+-]?\d+(?:\.\d+)?)%", (text or "").replace("\u2212", "-"))
    return None if not m else float(m.group(1))


def span(text: str) -> tuple[float, float] | None:
    vals = re.findall(r"([+-]?\d+(?:\.\d+)?)%", (text or "").replace("\u2212", "-"))
    return None if len(vals) != 2 else (float(vals[0]), float(vals[1]))


def number(text: str) -> float | None:
    text = (text or "").strip()
    if text in ("inf", "+inf"):
        return math.inf
    try:
        return float(text)
    except ValueError:
        return None


def evidence(tickets: list[tuple[str, float, float, float]]) -> dict:
    """The evidence test's numbers from (night, return per $1, P&L, staked) for each ticket.

    t_by_night is the mean return over the larger of two errors: the plain one, and one that lets
    each night's tickets move together (cluster-robust, with the small-sample correction G / (G - 1)).
    without_best_night_pct is the return once the night with the biggest P&L is taken out."""
    n = len(tickets)
    nights = sorted({t[0] for t in tickets})
    out = {"nights": len(nights), "t_by_night": None, "without_best_night_pct": None}
    if n < 2:
        return out
    mean = sum(t[1] for t in tickets) / n
    plain = math.sqrt(sum((t[1] - mean) ** 2 for t in tickets) / (n - 1) / n)
    by: dict[str, list] = {}
    for t in tickets:
        by.setdefault(t[0], []).append(t)
    g = len(by)
    clustered = (math.sqrt(sum(sum(x[1] - mean for x in rows) ** 2 for rows in by.values()) * g / (g - 1)) / n
                 if g > 1 else math.inf)
    err = max(plain, clustered)
    out["t_by_night"] = (math.inf if mean > 0 else 0.0) if err == 0 else mean / err
    if g > 1:
        best = max(by, key=lambda d: sum(x[2] for x in by[d]))
        rest = [x for d, rows in by.items() if d != best for x in rows]
        staked = sum(x[3] for x in rest)
        out["without_best_night_pct"] = 100 * sum(x[2] for x in rest) / staked if staked else None
    return out


def regrade(rule: str) -> dict:
    """The exam again from the raw reads, with arithmetic that doesn't use lab.exam's grader."""
    mod = importlib.import_module(exam.RULES[rule]["module"])
    values = exam._cached_settlements()
    out = {"trades": 0, "staked": 0.0, "pnl": 0.0, "unsettled": 0, "cost_errors": [], "after_tip": [],
           "out_of_sync": [], "no_snapshot": 0}
    each = []
    for path in books.one_per_game(books.reads(start=exam.exam_start(rule))):
        doc = books.load(path)
        if not doc["minutes_before_tip"] > 0 or not doc["read_utc"] < doc["tip_utc"]:
            out["after_tip"].append(path.name)
        for t in mod.tickets(doc):
            n = t["contracts"]
            legs = (fees.all_in_cost(t["yes_venue"], t["yes_price"], contracts=n, rate=_rate(doc, t["yes_venue"], t["yes_ticker"])) +
                    fees.all_in_cost(t["no_venue"], t["no_price"], contracts=n, rate=_rate(doc, t["no_venue"], t["no_ticker"])))
            if not legs > t["yes_price"] + t["no_price"] or abs(legs - t["cost_per_pair"]) > 1e-4:
                out["cost_errors"].append(f"{path.name} {t['player']} {t['stat']}")
            sync = [books.out_of_sync(doc, *leg) for leg in books.ticket_legs(t)]
            if any(x is True for x in sync):
                out["out_of_sync"].append(f"{path.name} {t['player']} {t['stat']}")
            elif any(x is None for x in sync):
                out["no_snapshot"] += 1
            yes = values.get((t["yes_venue"], t["yes_ticker"]))
            no_market_yes = values.get((t["no_venue"], t["no_ticker"]))
            if yes is None or no_market_yes is None:
                out["unsettled"] += 1
                continue
            out["trades"] += 1
            out["staked"] += n * legs
            out["pnl"] += n * (yes + 1 - no_market_yes - legs)
            each.append((doc["et_date"], (yes + 1 - no_market_yes - legs) / legs, n * (yes + 1 - no_market_yes - legs), n * legs))
    out["roi_pct"] = 100 * out["pnl"] / out["staked"] if out["staked"] else None
    out.update(evidence(each))
    out["data_faults"] = audit.exam_faults(exam.exam_start(rule))
    return out


def _rate(doc: dict, venue: str, ticker: str):
    for m in doc["venues"].get(venue, []):
        if m["ticker"] == ticker:
            return m.get("fee_rate")
    return None


def gates(row: dict, bar: float, rerun: dict | None = None) -> list[str]:
    """Every gate this trial fails, in order. An empty list means it passed them all."""
    fails = []
    if row["stage"] != "exam":
        fails.append(f"not an exam on unseen games (stage: {row['stage']})")
    if rerun is not None:
        logged = pct(row["roi_after_costs"])
        if rerun["trades"] != int(number(row["trades"]) or 0):
            fails.append(f"doesn't reproduce: {rerun['trades']} trades on re-run, {row['trades']} logged")
        elif rerun["roi_pct"] is None or logged is None or abs(rerun["roi_pct"] - logged) >= REPRODUCE_PP:
            fails.append(f"doesn't reproduce: {rerun['roi_pct']}% on re-run, {row['roi_after_costs']} logged")
        if rerun["cost_errors"]:
            fails.append(f"{len(rerun['cost_errors'])} tickets without their full costs, e.g. {rerun['cost_errors'][0]}")
        if rerun["after_tip"]:
            fails.append(f"{len(rerun['after_tip'])} reads taken at or after tip, e.g. {rerun['after_tip'][0]}")
        if rerun.get("out_of_sync"):
            fails.append(f"{len(rerun['out_of_sync'])} tickets rest on a Polymarket US price that wasn't there when "
                         f"Kalshi's books were read, e.g. {rerun['out_of_sync'][0]}")
        if rerun.get("data_faults"):
            fails.append(f"{len(rerun['data_faults'])} faults in the exam's data since it was scored "
                         f"(python -m lab.audit), e.g. {rerun['data_faults'][0]}")
    n = number(row["trades"])
    if n is None or n < MIN_TRADES:
        count = "no trades" if n is None else f"{int(n)} trade{'' if n == 1 else 's'}"
        fails.append(f"{count}, under {MIN_TRADES}")
    t = number(row["t_stat"])
    if t is None:
        fails.append("no t-stat on record, so it can't clear the luck bar")
    elif t < bar:
        fails.append(f"t-stat {t:.2f}, under the luck bar of {bar:.2f}")
    r, rng = pct(row["roi_after_costs"]), span(row["range_95"])
    if r is None or r <= 0:
        fails.append(f"doesn't beat not betting ({row['roi_after_costs'] or 'no return on record'})")
    elif rng is None or rng[0] <= 0:
        fails.append(f"95% range reaches zero or below ({row['range_95'] or 'none on record'})")
    halves = span(row["halves"])
    if halves is None or min(halves) <= 0:
        fails.append(f"the two halves didn't both make money ({row['halves'] or 'no halves on record'})")
    if rerun is not None and "nights" in rerun:
        if rerun["nights"] < MIN_NIGHTS:
            fails.append(f"tickets on {rerun['nights']} separate night{'' if rerun['nights'] == 1 else 's'}, under {MIN_NIGHTS}")
        tn = rerun["t_by_night"]
        if tn is None or tn < bar:
            fails.append("no t-stat by night on the re-run" if tn is None else
                         f"t-stat {tn:.2f} once each night's tickets move together, under the luck bar of {bar:.2f}")
        wb = rerun["without_best_night_pct"]
        if wb is None or wb <= 0:
            fails.append("not up without its best night" + ("" if wb is None else f" ({wb:+.1f}%)"))
    return fails


def verdict(row: dict, line: int, bar: float, rerun: dict | None = None) -> dict:
    where = f"reports/trials.csv:{line}"
    if row["stage"] == "exam-registered":
        return {"verdict": "REGISTERED", "reasons": "an exam registration, not a result", "evidence": where}
    fails = gates(row, bar, rerun)
    if row["stage"] == "exam" and row["code"]:
        where += f"; {row['code']}"
    return {"verdict": "REJECTED" if fails else "ACCEPTED", "reasons": "; ".join(fails) or "passed every gate",
            "evidence": where}


def append_only(path: Path) -> list[str]:
    """Problems with a file that should only ever grow: each committed version must start with the
    one before it, and the working copy must start with the last commit."""
    rel = str(path.relative_to(config.REPO_DIR))
    try:
        shas = subprocess.run(["git", "log", "--format=%H", "--reverse", "--", rel], cwd=config.REPO_DIR,
                              capture_output=True, text=True, check=True).stdout.split()
    except (OSError, subprocess.CalledProcessError) as exc:
        return [f"can't read the git history of {rel}: {exc}"]
    problems, before = [], ""
    for sha in shas:
        now = subprocess.run(["git", "show", f"{sha}:{rel}"], cwd=config.REPO_DIR, capture_output=True, text=True).stdout
        if not now.startswith(before):
            problems.append(f"{rel} lost or changed rows in commit {sha[:7]}")
        before = now
    if path.exists() and not path.read_text().startswith(before):
        problems.append(f"{rel} has uncommitted edits to earlier rows")
    return problems


def judged(path: Path | None = None) -> set[str]:
    path = path or VERDICTS
    if not path.exists():
        return set()
    with path.open(newline="") as fh:
        return {r["trial_id"] for r in csv.DictReader(fh)}


def _append(rows: list[dict], path: Path, columns: list[str]) -> None:
    if not rows:
        return
    first = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=columns)
        if first:
            w.writeheader()
        w.writerows(rows)


def review(write: bool = False) -> list[dict]:
    """A verdict for every trial that doesn't have one yet."""
    rows = trials.rows()
    bar, counted = luck_bar(tries(rows)), tries(rows)
    done = judged()
    now = f"{utcnow():%Y-%m-%d %H:%M:%S}"
    new = []
    for line, row in enumerate(rows, start=2):                    # line 1 is the header
        if row["trial_id"] in done:
            continue
        rerun = regrade(row["rule"]) if row["stage"] == "exam" and row["rule"] in exam.RULES else None
        v = verdict(row, line, bar, rerun)
        new.append({"trial_id": row["trial_id"], "checked_utc": now, **v, "tries_counted": counted,
                    "luck_bar": f"{bar:.2f}"})
    if write:
        _append(new, VERDICTS, VERDICT_COLUMNS)
        rebuild_winners()
    return new


def reject(trial_id: str, reason: str, evidence: str) -> dict:
    """A rejection the gates don't check for: the agent's own finding, with where it saw it."""
    rows = trials.rows()
    if trial_id not in {r["trial_id"] for r in rows}:
        raise SystemExit(f"no trial {trial_id} in reports/trials.csv")
    if not reason.strip() or not evidence.strip():
        raise SystemExit("a rejection needs a reason and the file and line it rests on")
    row = {"trial_id": trial_id, "checked_utc": f"{utcnow():%Y-%m-%d %H:%M:%S}", "verdict": "REJECTED",
           "reasons": reason.strip(), "evidence": evidence.strip(), "tries_counted": tries(rows),
           "luck_bar": f"{luck_bar(tries(rows)):.2f}"}
    _append([row], VERDICTS, VERDICT_COLUMNS)
    rebuild_winners()
    return row


def rebuild_winners() -> list[dict]:
    """winners.csv from the verdicts: a trial is a winner if its last verdict is ACCEPTED."""
    out = expected_winners()
    with WINNERS.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=WINNER_COLUMNS)
        w.writeheader()
        w.writerows(out)
    return out


def expected_winners() -> list[dict]:
    """The rows winners.csv must hold: every trial whose last verdict is ACCEPTED, and nothing else
    (tests/test_gate.py holds the committed file to this)."""
    last: dict[str, dict] = {}
    if VERDICTS.exists():
        with VERDICTS.open(newline="") as fh:
            for v in csv.DictReader(fh):
                last[v["trial_id"]] = v
    by_id = {r["trial_id"]: r for r in trials.rows()}
    out = []
    for tid, v in sorted(last.items()):
        r = by_id.get(tid)
        if v["verdict"] == "ACCEPTED" and r and r["stage"] == "exam":
            out.append({"rule": r["rule"], "trial_id": tid, "checked_utc": v["checked_utc"], "code": r["code"],
                        "code_sha256": r["code_sha256"], "trades": r["trades"], "roi_after_costs": r["roi_after_costs"],
                        "t_stat": r["t_stat"], "luck_bar": v["luck_bar"]})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--reject", metavar="TRIAL")
    ap.add_argument("--reason", default="")
    ap.add_argument("--evidence", default="")
    a = ap.parse_args()
    if a.reject:
        print(reject(a.reject, a.reason, a.evidence))
        return 0
    rows = trials.rows()
    print(f"{tries(rows)} tries logged; luck bar {luck_bar(tries(rows)):.2f}")
    for p in [q for f in (trials.TRIALS, VERDICTS, LESSONS, WEEKLY, PROMOTIONS, LEADS, *DESK) if f.exists() for q in append_only(f)]:
        print(f"PROBLEM: {p}")
    new = review(write=a.write)
    for v in new:
        print(f"{v['trial_id']} {v['verdict']}: {v['reasons']} ({v['evidence']})")
    print(f"{len(new)} new verdicts{' written' if a.write else ' (dry run; --write to record them)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
