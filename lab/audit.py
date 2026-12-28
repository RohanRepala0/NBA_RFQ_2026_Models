"""The exam's data, checked before anyone trusts a result on it.

    python -m lab.audit       every check on every recorded read, the settlements and the ledger

Adapted from Agent School's Leakage and Timing and Agreement Is Not Validation courses
(.claude/skills/leakage-and-timing, .claude/skills/agreement-is-not-validation). Every row is
checked, comparisons are exact, and a value that can't be read is a fault, never a pass. A clean
result is a valid result.

Reads (lab/data/exam/books/):
  one game a night   no team is in two games on one ET date, under any game name
  before tip         read strictly before tip, minutes_before_tip matching the two times, and
                     inside the window the recorder reads in
  dated right        et_date is the tip's US Eastern date and the folder's name, and the file is
                     named for its game and the minute it was read
  clean books        every ask between 0 and 1, every size above 0, every ladder cheapest first

Settlements (lab/data/exam/settlements.csv):
  once               each venue's market settles once
  a real value       0, 1, or a fair price between them for a player who didn't play
  after tip          fetched after the market's game tipped
  the ladder agrees  within a venue and across both, a player can't reach N and miss a line at
                     or below N; a no-play price on one market and 0 or 1 on another conflict

The ledger (bets/ledger.csv), which the Coach's lessons come from:
  before tip         every ticket first seen strictly before tip
  once               one row per date, ticker, side and checkpoint
"""
from __future__ import annotations

import csv
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from cold_start_usage import config
from cold_start_usage.schedule import et_date

from . import books, exam

LEDGER = config.REPO_DIR / "bets" / "ledger.csv"
FMT = "%Y-%m-%d %H:%M:%S"


def _t(text) -> datetime | None:
    s = str(text or "").strip().replace("T", " ").removesuffix("Z")
    try:
        return datetime.strptime(s, FMT)
    except ValueError:
        return None


def _num(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _ladder_faults(levels) -> int:
    bad, last = 0, None
    for lv in levels or []:
        p, n = (_num(lv[0]), _num(lv[1])) if isinstance(lv, (list, tuple)) and len(lv) == 2 else (None, None)
        if p is None or n is None or not 0 < p < 1 or not n > 0 or (last is not None and p < last):
            bad += 1
        last = p if p is not None else last
    return bad


def read_faults(paths: list[Path]) -> tuple[int, list[str]]:
    """(reads checked, faults) for recorded reads."""
    faults, teams = [], defaultdict(set)
    lo, hi = books.WINDOW_MIN
    for p in paths:
        try:
            doc = books.load(p)
            read, tip, game, day = _t(doc["read_utc"]), _t(doc["tip_utc"]), doc["game"], doc["et_date"]
        except Exception as e:                       # noqa: BLE001 - an unreadable read is a fault
            faults.append(f"{p.name}: can't be read ({type(e).__name__})")
            continue
        if read is None or tip is None:
            faults.append(f"{p.name}: read or tip time can't be read")
            continue
        mins = (tip - read).total_seconds() / 60
        if not read < tip:
            faults.append(f"{p.name}: read at {doc['read_utc']}, not before the {doc['tip_utc']} tip")
        elif not lo <= mins <= hi:
            faults.append(f"{p.name}: read {mins:.1f} minutes before tip, outside {lo} to {hi}")
        if _num(doc.get("minutes_before_tip")) is None or abs(_num(doc["minutes_before_tip"]) - mins) > 0.05 + 1e-9:
            faults.append(f"{p.name}: minutes_before_tip {doc.get('minutes_before_tip')!r}, but the times give {mins:.1f}")
        if et_date(tip).isoformat() != day:
            faults.append(f"{p.name}: et_date {day}, but it tips on {et_date(tip)} US Eastern")
        if p.parent.name != day:
            faults.append(f"{p.name}: in folder {p.parent.name}, but its et_date is {day}")
        away, _, home = str(game).partition(" @ ")
        if p.name != f"{away}-{home}_{read:%H%M}.json.gz":
            faults.append(f"{p.name}: named for something other than {game} read at {read:%H:%M}")
        for team in (away, home):
            teams[(day, team)].add(game)
        bad = sum(_ladder_faults(m.get(side)) for ms in (doc.get("venues") or {}).values() for m in ms
                  for side in ("yes", "no"))
        if bad:
            faults.append(f"{p.name}: {bad} book levels off (a price outside 0 to 1, a size of 0, or out of order)")
    for (day, team), games in sorted(teams.items()):
        if len(games) > 1:
            faults.append(f"{day}: {team} is in {len(games)} games: {', '.join(sorted(games))}")
    return len(paths), faults


def _markets(paths: list[Path]) -> dict[tuple[str, str], dict]:
    out = {}
    for p in paths:
        try:
            doc = books.load(p)
        except Exception:                            # noqa: BLE001 - read_faults reports it
            continue
        for venue, ms in (doc.get("venues") or {}).items():
            for m in ms:
                out[(venue, m["ticker"])] = {"day": doc["et_date"], "game": doc["game"], "key": m["key"],
                                            "stat": m["stat"], "threshold": m["threshold"], "tip": _t(doc["tip_utc"])}
    return out


def settlement_faults(paths: list[Path], path: Path | None = None) -> tuple[int, int, list[str]]:
    """(settlements checked, settlements of markets not in these reads, faults)."""
    path = path or exam.SETTLEMENTS
    if not Path(path).exists():
        return 0, 0, []
    with Path(path).open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    meta, faults, seen, unknown = _markets(paths), [], {}, 0
    ladders = defaultdict(list)
    for line, r in enumerate(rows, start=2):
        k = (r.get("venue"), r.get("ticker"))
        where = f"{Path(path).name}:{line}"
        if k in seen:
            faults.append(f"{where}: {k[0]} {k[1]} settled again (first at line {seen[k]})")
            continue
        seen[k] = line
        v = _num(r.get("yes_value"))
        if v is None or not 0 <= v <= 1:
            faults.append(f"{where}: yes_value {r.get('yes_value')!r} isn't 0, 1 or a price between")
            continue
        m = meta.get(k)
        if m is None:
            unknown += 1
            continue
        fetched = _t(r.get("fetched_utc"))
        if fetched is None or m["tip"] is None or not fetched > m["tip"]:
            faults.append(f"{where}: fetched at {r.get('fetched_utc')!r}, not after the {m['tip']} tip")
        ladders[(m["day"], m["game"], m["key"], m["stat"])].append((m["threshold"], v, k[0], where))
    for (day, game, key, stat), rungs in sorted(ladders.items()):
        fair = [w for _, v, _, w in rungs if 0 < v < 1]
        if fair and len(fair) < len(rungs):
            faults.append(f"{day} {game} {key} {stat}: a no-play price at {fair[0]} but 0 or 1 elsewhere")
            continue
        yes = [(n, w) for n, v, _, w in rungs if v == 1]
        no = [(n, w) for n, v, _, w in rungs if v == 0]
        if yes and no and max(yes)[0] >= min(no)[0]:
            faults.append(f"{day} {game} {key} {stat}: reached {max(yes)[0]}+ ({max(yes)[1]}) but missed "
                          f"{min(no)[0]}+ ({min(no)[1]})")
    return len(rows), unknown, faults


def ledger_faults(path: Path = LEDGER) -> tuple[int, list[str]]:
    """(tickets checked, faults) for the daily job's paper ledger."""
    if not Path(path).exists():
        return 0, []
    with Path(path).open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    faults, seen = [], {}
    for line, r in enumerate(rows, start=2):
        where = f"{Path(path).name}:{line}"
        seen_at, tip = _t(r.get("first_seen_utc")), _t(r.get("tip_utc"))
        if seen_at is None or tip is None or not seen_at < tip:
            faults.append(f"{where}: first seen {r.get('first_seen_utc')!r}, not before the {r.get('tip_utc')!r} tip")
        k = (r.get("date_et"), r.get("ticker"), r.get("side"), r.get("checkpoint"))
        if k in seen:
            faults.append(f"{where}: the same ticket as line {seen[k]} ({' '.join(map(str, k))})")
        seen.setdefault(k, line)
    return len(rows), faults


def exam_faults(start=None, root: Path | None = None, settlements: Path | None = None) -> list[str]:
    """Every fault in the reads from `start` on and in their settlements: what blocks an exam."""
    paths = books.reads(root, start=start or exam.EXAM_START)
    return read_faults(paths)[1] + settlement_faults(paths, settlements)[2]


def main() -> int:
    paths = books.reads()
    n, rf = read_faults(paths)
    s, unknown, sf = settlement_faults(paths)
    t, lf = ledger_faults()
    early = len(paths) - len(books.reads(start=exam.EXAM_START))
    print(f"Reads: {n} checked ({early} from before the exam window, not exam data), {len(rf)} faults")
    print(f"Settlements: {s} checked ({unknown} for markets not in any read), {len(sf)} faults")
    print(f"Ledger: {t} tickets checked, {len(lf)} faults")
    for f in rf + sf + lf:
        print(f"FAULT: {f}")
    if not rf + sf + lf:
        print("Clean: every check above passed on every row.")
    return 1 if rf + sf + lf else 0


if __name__ == "__main__":
    sys.exit(main())
