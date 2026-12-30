"""When prices are read: each game stamped on its own, both venues inside one matched snapshot,
a pair that existed only across the read gap rejected, and the closing move from our own reads."""
import gzip
import json
from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from cold_start_usage import kalshi, polymarket_us
from lab import books, closing, exam, skeptic

TIP = datetime(2026, 12, 30, 0, 0)
S = timedelta(seconds=1)


def km(ticker, title, floor):
    return {"ticker": ticker, "event_ticker": ticker.rsplit("-", 2)[0], "title": title, "floor_strike": floor,
            "strike_type": "greater", "status": "active", "yes_bid_dollars": "0.4000", "yes_ask_dollars": "0.4200",
            "no_bid_dollars": "0.5800", "no_ask_dollars": "0.6000", "yes_ask_size_fp": "50.00", "yes_bid_size_fp": "50.00",
            "volume_fp": "10.00", "occurrence_datetime": "2026-12-30T00:00:00Z"}


K = kalshi.parse_markets([km("KXNBAPTS-26DEC29CHIATL-ATLTYOUNG11-25", "Trae Young: 25+ points", 24.5)])
GAME = (date(2026, 12, 29), "CHI", "ATL")


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        self.t += S
        return self.t


def test_the_matched_snapshot_is_read_first_and_every_part_is_timed(monkeypatch):
    calls = []

    class Reader:
        def orderbooks(self, tickers):
            calls.append("kalshi books")
            return {t: {"YES": [(0.40, 50)], "NO": [(0.62, 50)]} for t in tickers}

    def find_game(*a):
        calls.append("polymarket listing")
        return {"markets": []}

    def book(t, session):
        calls.append("polymarket book")
        return {"YES": [(0.61, 20)], "NO": [(0.55, 20)]}

    pm = pd.DataFrame({"ticker": ["p25"], "key": [K.key.iloc[0]], "player": ["Trae Young"], "stat": ["points"],
                       "threshold": [25], "parse_error": [None], "yes_ask": [0.61], "no_ask": [0.57], "fee_rate": [0.0695]})
    monkeypatch.setattr(books.polymarket_us, "find_game", find_game)
    monkeypatch.setattr(books.polymarket_us, "prop_markets", lambda ev: pm)
    monkeypatch.setattr(books.polymarket_us, "book", book)
    doc = books.read_game(GAME, TIP, K, Reader(), object(), TIP - timedelta(minutes=15), clock=Clock(TIP - timedelta(minutes=15)))
    assert calls == ["kalshi books", "polymarket listing", "polymarket book"]
    assert doc["timing_utc"] == {"kalshi_books": ["2026-12-29 23:45:01.000", "2026-12-29 23:45:02.000"],
                                 "polymarket_top": ["2026-12-29 23:45:02.000", "2026-12-29 23:45:03.000"],
                                 "polymarket_books": ["2026-12-29 23:45:03.000", "2026-12-29 23:45:04.000"]}
    [p] = doc["venues"]["polymarket_us"]
    assert p["top"] == {"yes": 0.61, "no": 0.57} and "top" not in doc["venues"]["kalshi"][0]
    assert books.out_of_sync(doc, "polymarket_us", "p25", "no") is True       # 55c in the book, 57c at the snapshot
    assert books.out_of_sync(doc, "polymarket_us", "p25", "yes") is False
    assert books.PM_PER_S < 20                                                # under Polymarket US's limit


def read(minutes, kalshi_no=0.62, pm_no=0.55, pm_top_no=0.55, snapshot=True, d="2026-12-29", game="CHI @ ATL"):
    stamp = TIP - timedelta(minutes=minutes)
    pm = {"key": "trae young", "player": "Trae Young", "stat": "points", "threshold": 25, "ticker": "p25",
          "fee_rate": 0.0695, "yes": [[0.61, 20]], "no": [[pm_no, 20]]}
    if snapshot:
        pm["top"] = {"yes": 0.61, "no": pm_top_no}
    doc = {"read_utc": f"{stamp:%Y-%m-%d %H:%M:%S}", "tip_utc": f"{TIP:%Y-%m-%d %H:%M:%S}", "minutes_before_tip": minutes,
           "game": game, "et_date": d,
           "venues": {"kalshi": [{"key": "trae young", "player": "Trae Young", "stat": "points", "threshold": 25,
                                  "ticker": "k25", "fee_rate": None, "yes": [[0.40, 50]], "no": [[kalshi_no, 50]]}],
                      "polymarket_us": [pm]}}
    if snapshot:
        doc["timing_utc"] = {"kalshi_books": ["a", "b"], "polymarket_top": ["b", "c"], "polymarket_books": ["c", "d"]}
    return doc


def test_out_of_sync_needs_a_snapshot_and_only_flags_a_cheaper_price_than_it_showed():
    assert books.out_of_sync(read(15, pm_no=0.50, pm_top_no=0.55), "polymarket_us", "p25", "no") is True
    assert books.out_of_sync(read(15, pm_no=0.58, pm_top_no=0.55), "polymarket_us", "p25", "no") is False   # worse: no gain
    assert books.out_of_sync(read(15, pm_no=0.50, pm_top_no=None), "polymarket_us", "p25", "no") is True    # no ask then
    assert books.out_of_sync(read(15, pm_no=0.50, snapshot=False), "polymarket_us", "p25", "no") is None    # older reads
    assert books.out_of_sync(read(15), "kalshi", "k25", "yes") is False
    assert books.ticket_legs({"yes_venue": "kalshi", "yes_ticker": "k25", "no_venue": "polymarket_us",
                              "no_ticker": "p25"}) == [("kalshi", "k25", "yes"), ("polymarket_us", "p25", "no")]


def test_record_stamps_each_game_when_its_own_read_starts(tmp_path, monkeypatch):
    seen = []

    def read_game(g, tip, k, reader, session, now):
        seen.append(now)
        return {"read_utc": f"{now:%Y-%m-%d %H:%M:%S}", "game": f"{g[1]} @ {g[2]}"}

    monkeypatch.setattr(books, "listing", lambda reader: K)
    monkeypatch.setattr(books, "due_games", lambda k, now: {GAME: TIP, (GAME[0], "LAC", "IND"): TIP})
    monkeypatch.setattr(books, "read_game", read_game)
    # The pass starts at 23:44:30; the first game's read at 23:44:31, the second's 30 seconds later.
    stamps = iter([datetime(2026, 12, 29, 23, 44, 30), datetime(2026, 12, 29, 23, 44, 31, 400000),
                   datetime(2026, 12, 29, 23, 45, 1, 700000)])
    written = books.record(root=tmp_path, session=object(), clock=lambda: next(stamps))
    assert seen == [datetime(2026, 12, 29, 23, 44, 31), datetime(2026, 12, 29, 23, 45, 1)]
    assert [p.name for p in written] == ["CHI-ATL_2344.json.gz", "LAC-IND_2345.json.gz"]


def test_a_pass_reads_the_games_it_prices_first(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(books, "listing", lambda reader: K)
    now = TIP - timedelta(minutes=15)
    monkeypatch.setattr(books, "due_games", lambda k, now: {(GAME[0], "LAC", "IND"): TIP + timedelta(minutes=30),
                                                            (GAME[0], "MIA", "DAL"): TIP - timedelta(minutes=8),
                                                            GAME: TIP})
    monkeypatch.setattr(books, "read_game", lambda g, *a: seen.append(g[1]) or {"game": g[1]})
    books.record(now, tmp_path, session=object())
    assert seen == ["CHI", "MIA", "LAC"]          # 15 minutes out, then 7, then 45


def write(root, doc):
    away, home = doc["game"].split(" @ ")
    out = root / doc["et_date"] / f"{away}-{home}_{int(doc['minutes_before_tip']):04d}.json.gz"
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt") as fh:
        json.dump(doc, fh)
    return out


@pytest.fixture
def exam_books(tmp_path, monkeypatch):
    monkeypatch.setattr(books, "BOOKS_DIR", tmp_path / "books")
    monkeypatch.setattr(exam, "SETTLEMENTS", tmp_path / "settlements.csv")
    return tmp_path / "books"


def test_the_skeptic_rejects_a_pair_that_existed_only_across_the_read_gap(exam_books):
    # 40c YES on Kalshi + 50c NO on Polymarket US is a pair under 99c, but at the snapshot the NO was 60c.
    write(exam_books, read(15, pm_no=0.50, pm_top_no=0.60))
    r = skeptic.regrade("R1")
    assert len(r["out_of_sync"]) == 1 and r["no_snapshot"] == 0
    ok = {"trades": 120, "roi_pct": 2.5, "cost_errors": [], "after_tip": [], "nights": 12, "t_by_night": 3.5,
          "without_best_night_pct": 1.2}
    row = {"stage": "exam", "trades": "120", "t_stat": "3.4", "roi_after_costs": "+2.1%", "range_95": "+0.8% to +3.5%",
           "halves": "+1.9% / +2.3%"}
    assert skeptic.gates(row, 3.0, {**ok, "out_of_sync": r["out_of_sync"]}) == [
        f"1 tickets rest on a Polymarket US price that wasn't there when Kalshi's books were read, e.g. {r['out_of_sync'][0]}"]
    assert skeptic.gates(row, 3.0, {**ok, "out_of_sync": []}) == []
    s = exam.status("R1", datetime(2026, 12, 30, 12, 0))
    assert s["out_of_sync"] == 1 and s["tickets_so_far"] == 1


def test_a_pair_in_a_read_without_a_snapshot_is_counted_not_rejected(exam_books):
    write(exam_books, read(15, pm_no=0.50, snapshot=False))
    r = skeptic.regrade("R1")
    assert r["out_of_sync"] == [] and r["no_snapshot"] == 1
    assert exam.status("R1", datetime(2026, 12, 30, 12, 0))["no_snapshot"] == 1


def test_the_closing_move_compares_the_15_minute_read_with_the_last_one(tmp_path):
    for m, k_no, pm_no in ((25, 0.60, 0.55), (15, 0.62, 0.55), (7, 0.65, 0.53)):
        write(tmp_path, read(m, kalshi_no=k_no, pm_no=pm_no, pm_top_no=pm_no))
    moves = closing.market_moves("2026-12-29", tmp_path)
    assert moves["kalshi"] == {"asks": 2, "moved": 1, "up": 1, "down": 0, "games": 1, "mean_c": 1.5}
    assert moves["polymarket_us"] == {"asks": 2, "moved": 1, "up": 0, "down": 1, "games": 1, "mean_c": -1.0}
    t = {"et_date": "2026-12-29", "game": "CHI @ ATL", "read_file": "CHI-ATL_0015.json.gz", "yes_venue": "kalshi",
         "yes_ticker": "k25", "yes_price": 0.40, "no_venue": "polymarket_us", "no_ticker": "p25", "no_price": 0.55}
    assert closing.ticket_moves([t], books.reads(tmp_path)) == [pytest.approx(-2.0)]       # the NO got 2c cheaper after
    assert closing.describe("2026-12-29", moves)[0] == "Kalshi: 1 of 2 best asks moved (1 up, 0 down), mean +1.50c, over 1 games"
