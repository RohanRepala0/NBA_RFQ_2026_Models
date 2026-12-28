"""lab.audit: each test plants one fault in made-up exam data and checks it's caught, next to a
clean control that must raise no false alarm."""
import csv
import gzip
import json
from datetime import datetime, timedelta

import pytest

from lab import audit

TIP = datetime(2027, 1, 10, 0, 30)               # 7:30 PM ET on Jan 9
DAY = "2027-01-09"


def market(ticker, threshold, key="p1", stat="points", yes=((0.50, 10),), no=((0.48, 10),)):
    return {"key": key, "player": key.upper(), "stat": stat, "threshold": threshold, "ticker": ticker,
            "fee_rate": None, "yes": [list(x) for x in yes], "no": [list(x) for x in no]}


def write_read(root, game="IND @ UTA", tip=TIP, before=15.0, day=DAY, folder=None, name=None, mbt=None,
               venues=None, read=None):
    read = read or tip - timedelta(minutes=before)
    away, _, home = game.partition(" @ ")
    doc = {"read_utc": f"{read:%Y-%m-%d %H:%M:%S}", "tip_utc": f"{tip:%Y-%m-%d %H:%M:%S}",
           "minutes_before_tip": round((tip - read).total_seconds() / 60, 1) if mbt is None else mbt,
           "game": game, "et_date": day,
           "venues": venues if venues is not None else {
               "kalshi": [market(f"K-{away}-20", 20), market(f"K-{away}-25", 25)],
               "polymarket_us": [market(f"P-{away}-20", 20), market(f"P-{away}-25", 25)]}}
    p = root / (folder or day) / (name or f"{away}-{home}_{read:%H%M}.json.gz")
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, "wt") as fh:
        json.dump(doc, fh)
    return p


def write_settlements(path, rows):
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["venue", "ticker", "yes_value", "fetched_utc"])
        w.writeheader()
        w.writerows([{"venue": v, "ticker": t, "yes_value": x, "fetched_utc": f} for v, t, x, f in rows])
    return path


AFTER = "2027-01-10 06:00:00"


def reads(root):
    return sorted(root.glob("*/*.json.gz"))


def test_clean_data_raises_no_false_alarm(tmp_path):
    for before in (5.0, 15.0, 45.0):                 # the window's edges are inside it
        write_read(tmp_path, before=before)
        write_read(tmp_path, game="DET @ CHI", tip=TIP + timedelta(minutes=30), before=before)
    s = write_settlements(tmp_path / "s.csv", [("kalshi", "K-IND-20", 1, AFTER), ("kalshi", "K-IND-25", 0, AFTER),
                                               ("polymarket_us", "P-IND-20", 1, AFTER), ("polymarket_us", "P-IND-25", 0, AFTER),
                                               ("kalshi", "K-DET-20", 0.62, AFTER), ("kalshi", "K-DET-25", 0.31, AFTER)])
    assert audit.read_faults(reads(tmp_path)) == (6, [])
    assert audit.settlement_faults(reads(tmp_path), s) == (6, 0, [])


@pytest.mark.parametrize("kw, says", [
    ({"before": 0}, "not before"), ({"before": -3}, "not before"),
    ({"before": 4.9}, "outside"), ({"before": 45.1}, "outside"),
    ({"mbt": 25.0}, "minutes_before_tip"),
    ({"day": "2027-01-10"}, "tips on 2027-01-09"),               # dated in UTC
    ({"folder": "2027-01-08"}, "in folder"),
    ({"name": "IND-UTA_0000.json.gz"}, "named for"),
    ({"venues": {"kalshi": [market("K", 20, yes=((1.0, 5),))]}}, "book levels off"),
    ({"venues": {"kalshi": [market("K", 20, yes=((0.5, 0),))]}}, "book levels off"),
    ({"venues": {"kalshi": [market("K", 20, yes=((0.6, 5), (0.5, 5)))]}}, "book levels off"),
])
def test_each_read_fault_is_caught(tmp_path, kw, says):
    write_read(tmp_path, **kw)
    n, faults = audit.read_faults(reads(tmp_path))
    assert n == 1 and len(faults) == 1 and says in faults[0], faults


def test_a_team_in_two_games_on_one_night_is_a_duplicate(tmp_path):
    write_read(tmp_path, game="PHX @ DAL")
    write_read(tmp_path, game="PHO @ DAL", tip=TIP + timedelta(minutes=2))   # a copy with a shifted tip
    faults = audit.read_faults(reads(tmp_path))[1]
    assert faults == [f"{DAY}: DAL is in 2 games: PHO @ DAL, PHX @ DAL"]


def test_an_unreadable_read_is_a_fault(tmp_path):
    p = tmp_path / DAY / "IND-UTA_0015.json.gz"
    p.parent.mkdir()
    p.write_bytes(b"not gzip")
    assert "can't be read" in audit.read_faults([p])[1][0]


@pytest.mark.parametrize("rows, says", [
    ([("kalshi", "K-IND-20", 1, AFTER), ("kalshi", "K-IND-20", 1, AFTER)], "settled again"),
    ([("kalshi", "K-IND-20", 2, AFTER)], "isn't 0, 1"),
    ([("kalshi", "K-IND-20", "yes", AFTER)], "isn't 0, 1"),
    ([("kalshi", "K-IND-20", 1, "2027-01-10 00:30:00")], "not after"),          # at tip
    ([("kalshi", "K-IND-20", 1, "")], "not after"),
    ([("kalshi", "K-IND-25", 1, AFTER), ("kalshi", "K-IND-20", 0, AFTER)], "reached 25+"),
    ([("kalshi", "K-IND-25", 1, AFTER), ("polymarket_us", "P-IND-25", 0, AFTER)], "reached 25+"),
    ([("kalshi", "K-IND-20", 0.5, AFTER), ("polymarket_us", "P-IND-20", 1, AFTER)], "no-play"),
])
def test_each_settlement_fault_is_caught(tmp_path, rows, says):
    write_read(tmp_path)
    faults = audit.settlement_faults(reads(tmp_path), write_settlements(tmp_path / "s.csv", rows))[2]
    assert len(faults) == 1 and says in faults[0], faults


def test_a_settlement_for_a_market_never_read_is_counted_not_judged(tmp_path):
    write_read(tmp_path)
    s = write_settlements(tmp_path / "s.csv", [("kalshi", "K-OTHER", 1, AFTER)])
    assert audit.settlement_faults(reads(tmp_path), s) == (1, 1, [])


def test_the_ledger_must_be_logged_before_tip_once(tmp_path):
    f = tmp_path / "ledger.csv"
    cols = ["date_et", "ticker", "side", "checkpoint", "first_seen_utc", "tip_utc"]
    good = ["2026-10-20", "T1", "YES", "t-15m", "2026-10-20T18:45:00Z", "2026-10-20T19:00:00Z"]
    rows = [good, ["2026-10-20", "T2", "YES", "t-15m", "2026-10-20T19:00:00Z", "2026-10-20T19:00:00Z"],
            good, ["2026-10-20", "T3", "NO", "t-15m", "", "2026-10-20T19:00:00Z"]]
    with f.open("w", newline="") as fh:
        csv.writer(fh).writerows([cols, *rows])
    n, faults = audit.ledger_faults(f)
    assert n == 4 and [x.split(":")[1] for x in faults] == ["3", "4", "5"]
    assert "not before" in faults[0] and "same ticket as line 2" in faults[1] and "not before" in faults[2]


def test_exam_faults_cover_reads_and_settlements_from_the_start(tmp_path):
    write_read(tmp_path, before=0)                    # a fault, but before the start
    write_read(tmp_path, game="DET @ CHI", tip=TIP + timedelta(days=2), day="2027-01-11")
    s = write_settlements(tmp_path / "s.csv", [("kalshi", "K-DET-25", 1, "2027-01-12 06:00:00"),
                                               ("kalshi", "K-DET-20", 0, "2027-01-12 06:00:00")])
    from datetime import date
    assert len(audit.exam_faults(date(2027, 1, 9), tmp_path, s)) == 2
    assert audit.exam_faults(date(2027, 1, 11), tmp_path, s) == [audit.settlement_faults(
        audit.books.reads(tmp_path, start=date(2027, 1, 11)), s)[2][0]]


def test_an_exam_on_faulty_data_is_not_scored_so_it_isnt_spent(tmp_path, monkeypatch):
    from lab import books, exam, trials
    monkeypatch.setattr(trials, "TRIALS", tmp_path / "trials.csv")
    monkeypatch.setattr(books, "BOOKS_DIR", tmp_path / "books")
    trials.append({"logged_utc": "2026-12-25 20:00:00", "rule": "R1", "stage": "exam-registered",
                   "code_sha256": trials.sha256(exam.module_path("R1"))}, trials.TRIALS)
    write_read(tmp_path / "books", before=0)          # read at tip
    assert exam.status("R1", datetime(2027, 4, 1))["data_faults"] == 1
    with pytest.raises(SystemExit, match="1 fault, so it isn't scored"):
        exam.score("R1", datetime(2027, 4, 1))       # the exam window is over
    assert not exam.already_scored("R1")             # nothing was logged, so the one try isn't used up
