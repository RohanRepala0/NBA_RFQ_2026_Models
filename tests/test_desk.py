"""desk.engine: paper tickets only, at the asks, inside the risk wall, once each."""
import copy
import fcntl
import gzip
import json
import re
import types
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from desk import engine, fills
from lab import audit, books, exam, trials
from risk import wall

TIP = datetime(2026, 12, 29, 0, 10, 0)         # 7:10 pm ET on Dec 28
G = (date(2026, 12, 28), "OKC", "MIN")
FMT = "%Y-%m-%d %H:%M:%S"


def market(ticker, yes, no, threshold=25, key="a"):
    return {"key": key, "player": "A Player", "stat": "points", "threshold": threshold, "ticker": ticker,
            "fee_rate": None, "yes": yes, "no": no}


def read_doc():
    """YES 25+ at 40c on Kalshi and NO 25+ at 50c on Polymarket US: about 93c a pair with fees."""
    return {"tip_utc": f"{TIP:{FMT}}", "game": "OKC @ MIN", "et_date": "2026-12-28",
            "venues": {"kalshi": [market("K25", [[0.40, 50]], [[0.62, 50]])],
                       "polymarket_us": [market("P25", [[0.62, 50]], [[0.50, 50]])]}}


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


class Fake:
    """The venues, faked. `fresh` overrides the books read again just before the wall."""

    def __init__(self, clock, doc=None, fresh=None, values=None, slow_quote_s=0):
        self.clock, self.doc, self.fresh, self.values = clock, doc or read_doc(), fresh or {}, values or {}
        self.slow_quote_s, self.reads, self.quoted, self.asked = slow_quote_s, 0, [], []

    def due(self, now, window):
        lo, hi = (now + timedelta(minutes=m) for m in window)
        return {G: TIP} if lo <= TIP <= hi else {}

    def read(self, g, tip, now):
        self.reads += 1
        return {**copy.deepcopy(self.doc), "read_utc": f"{now:{FMT}}", "minutes_before_tip": round((tip - now).total_seconds() / 60, 1)}

    def quotes(self, pairs, clock):
        stamp = clock()
        self.clock.t += timedelta(seconds=self.slow_quote_s)
        self.quoted.append(pairs)
        have = {(v, m["ticker"]): {"yes": m["yes"], "no": m["no"]} for v, ms in self.doc["venues"].items() for m in ms}
        return stamp, {p: self.fresh.get(p, have.get(p)) for p in pairs}

    def settlements(self, pairs):
        self.asked.append(pairs)
        return {p: self.values[p] for p in pairs if p in self.values}


@pytest.fixture
def paths(tmp_path):
    p = engine.Paths(tickets=tmp_path / "desk.csv", settled=tmp_path / "desk_settled.csv", refused=tmp_path / "desk_refused.csv",
                     reads=tmp_path / "reads", lock=tmp_path / ".lock", kill=tmp_path / "KILL", winners=tmp_path / "winners.csv")
    win(p, "R1")
    return p


def win(p, rule, sha=None):
    sha = sha or (trials.sha256(exam.module_path(rule)) if rule in exam.RULES else "0" * 64)
    p.winners.write_text("rule,trial_id,checked_utc,code,code_sha256,trades,roi_after_costs,t_stat,luck_bar\n"
                         f"{rule},T999,2027-04-01 12:00:00,x.py,{sha},100,0.05,4.0,3.0\n")


def run(paths, source, clock):
    said = []
    code = engine.run(source, clock, paths, said.append)
    return code, said


def placed(paths):
    return engine.desk(paths)[0]


def refused(paths):
    return engine._rows(paths.refused)


def test_r1_is_placed_at_the_asks_with_fees_inside_the_wall(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    code, said = run(paths, Fake(clock), clock)
    [t] = placed(paths)
    assert code == 0 and not refused(paths)
    assert [(g["venue"], g["ticker"], g["side"], g["ask"]) for g in t["legs"]] == \
        [("kalshi", "K25", "YES", 0.4), ("polymarket_us", "P25", "NO", 0.5)]
    per = fills.all_in("kalshi", 0.40, 50) + fills.all_in("polymarket_us", 0.50, 50)
    assert int(t["contracts"]) == 50 and float(t["cost_usd"]) == round(50 * per, 2) and 0.93 < per < 0.94
    assert t["price_read_utc"] == f"{clock.t:{FMT}}" and t["id"] == engine.ticket_id("R1", "2026-12-28", "OKC @ MIN", "a", "points")
    assert wall.check({**t, "id": "new"}, [], clock.t, paths.kill, paths.winners) == []
    saved = list((paths.reads / "2026-12-28").glob("OKC-MIN_*.json.gz"))
    assert len(saved) == 1 and books.load(saved[0])["venues"] == read_doc()["venues"]


def test_nothing_is_read_without_a_winning_rule_or_with_the_kill_file(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    paths.winners.write_text("rule,trial_id,checked_utc,code,code_sha256,trades,roi_after_costs,t_stat,luck_bar\n")
    f = Fake(clock)
    assert run(paths, f, clock) == (0, ["No rule has passed every gate, so there is nothing to trade."]) and f.reads == 0
    win(paths, "R1")
    paths.kill.touch()
    assert run(paths, f, clock)[0] == 0 and f.reads == 0 and not placed(paths)


def test_a_rule_whose_file_changed_since_it_passed_isnt_traded(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    win(paths, "R1", sha="0" * 64)
    f = Fake(clock)
    code, said = run(paths, f, clock)
    assert code == 1 and f.reads == 0 and any("SHA-256" in s for s in said)


def test_a_game_is_priced_once_near_15_minutes_before_tip(paths):
    clock = Clock(TIP - timedelta(minutes=30))
    f = Fake(clock)
    run(paths, f, clock)
    assert f.reads == 0                                    # 30 minutes out: too early
    clock.t = TIP - timedelta(minutes=12)
    run(paths, f, clock)
    clock.t += timedelta(minutes=3)
    run(paths, f, clock)
    assert f.reads == 1 and len(placed(paths)) == 1


def test_a_restart_never_places_a_second_copy(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock), clock)
    for p in (paths.reads / "2026-12-28").glob("*"):       # even with the marker gone, the id is already on the desk
        p.unlink()
    clock.t += timedelta(minutes=1)
    run(paths, Fake(clock), clock)
    assert len(placed(paths)) == 1
    [r] = refused(paths)
    assert r["reasons"].startswith("duplicate: ticket")


def test_a_repeated_id_on_the_desk_stops_all_pricing(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock), clock)
    lines = paths.tickets.read_text().splitlines()
    paths.tickets.write_text("\n".join(lines + lines[1:]) + "\n")    # as if two machines each placed it
    for p in (paths.reads / "2026-12-28").glob("*"):
        p.unlink()
    f = Fake(clock)
    code, said = run(paths, f, clock)
    assert code == 1 and f.reads == 0 and "is on the desk 2 times" in said[0]


def test_one_pass_at_a_time(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    f = Fake(clock)
    with open(paths.lock, "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert run(paths, f, clock) == (0, ["Another pass of the engine is running, so this one stops."])
    assert f.reads == 0


def test_never_more_than_the_book_offers_when_read_again(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    # 12 left at 50c, then 58c, which would put the pair over R1's $0.99
    run(paths, Fake(clock, fresh={("polymarket_us", "P25"): {"yes": [[0.62, 50]], "no": [[0.50, 12], [0.58, 100]]}}), clock)
    [t] = placed(paths)
    assert int(t["contracts"]) == 12 and t["legs"][1]["ask"] == 0.5


def test_a_deeper_level_is_used_only_inside_the_rules_limit(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock, fresh={("polymarket_us", "P25"): {"yes": [[0.62, 50]], "no": [[0.50, 12], [0.55, 100]]}}), clock)
    [t] = placed(paths)
    per = sum(g["price"] for g in t["legs"])
    assert t["legs"][1]["ask"] == 0.55 and per <= 0.99 and float(t["cost_usd"]) <= float(t["sized_usd"])


def test_a_price_that_jumps_past_the_rules_limit_is_refused(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock, fresh={("polymarket_us", "P25"): {"yes": [[0.40, 50]], "no": [[0.60, 50]]}}), clock)
    assert not placed(paths)
    [r] = refused(paths)
    assert "can't fill one contract at or under the rule's $0.9900 limit" in r["reasons"]


def test_a_price_read_more_than_60_seconds_before_the_wall_is_refused(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock, slow_quote_s=61), clock)
    assert not placed(paths) and refused(paths)[0]["reasons"].startswith("stale: the price is 61 s old")


def test_the_caps_cut_a_ticket_to_the_room_left(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    engine._append(paths.tickets, engine.TICKET_FIELDS, [{
        "id": "R1-earlier", "rule": "R1", "et_date": "2026-12-28", "game": "OKC @ MIN", "player": "B", "key": "b",
        "stat": "points", "tip_utc": f"{TIP:{FMT}}", "legs": [{"venue": "kalshi", "ticker": "KB", "side": "YES"}],
        "contracts": 200, "cost_usd": 180.0, "sized_usd": 180.0}])
    run(paths, Fake(clock), clock)
    t = placed(paths)[-1]
    assert t["id"] != "R1-earlier" and float(t["cost_usd"]) <= 20.0 and int(t["contracts"]) == 21
    assert sum(g["price"] for g in t["legs"]) <= 0.99


def test_a_full_game_is_refused_with_the_cap_named(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    engine._append(paths.tickets, engine.TICKET_FIELDS, [{
        "id": "R1-earlier", "rule": "R1", "et_date": "2026-12-28", "game": "OKC @ MIN", "player": "B", "key": "b",
        "stat": "points", "tip_utc": f"{TIP:{FMT}}", "legs": [{"venue": "kalshi", "ticker": "KB", "side": "YES"}],
        "contracts": 200, "cost_usd": 200.0, "sized_usd": 200.0}])
    run(paths, Fake(clock), clock)
    [r] = refused(paths)
    assert "game cap: OKC @ MIN would have" in r["reasons"] and "buys no whole contract" in r["reasons"]


def test_a_slate_that_lost_its_2_percent_stops_for_the_day(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    engine._append(paths.tickets, engine.TICKET_FIELDS, [{
        "id": "R1-lost", "rule": "R1", "et_date": "2026-12-28", "game": "BOS @ NYK", "player": "B", "key": "b",
        "stat": "points", "tip_utc": "2026-12-28 17:00:00", "legs": [{"venue": "kalshi", "ticker": "KB", "side": "YES"}],
        "contracts": 100, "cost_usd": 100.0, "sized_usd": 100.0}])
    engine._append(paths.settled, engine.SETTLED_FIELDS, [{"id": "R1-lost", "pnl_usd": -100.0, "settled_utc": "2026-12-28 21:00:00", "values": [0]}])
    run(paths, Fake(clock), clock)
    assert len(placed(paths)) == 1 and refused(paths)[0]["reasons"].startswith("day stop:")


def test_settled_once_with_what_the_legs_pay(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock), clock)
    cost = float(placed(paths)[0]["cost_usd"])
    clock.t = TIP + timedelta(hours=1)
    f = Fake(clock, values={("kalshi", "K25"): 1.0, ("polymarket_us", "P25"): 1.0})
    run(paths, f, clock)
    assert f.asked == [] and not engine._rows(paths.settled)           # too soon after tip
    clock.t = TIP + timedelta(hours=3)
    f = Fake(clock, values={("kalshi", "K25"): 1.0})
    run(paths, f, clock)
    assert not engine._rows(paths.settled)                             # one leg still open
    f = Fake(clock, values={("kalshi", "K25"): 1.0, ("polymarket_us", "P25"): 1.0})
    run(paths, f, clock)
    run(paths, f, clock)
    [s] = engine._rows(paths.settled)
    assert float(s["pnl_usd"]) == round(50 * 1.0 - cost, 2) > 0         # YES paid 1, NO paid 0
    assert wall.standing(placed(paths))["equity"] == pytest.approx(5000 + float(s["pnl_usd"]))


def test_settling_goes_on_while_the_kill_file_stops_pricing(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock), clock)
    paths.kill.touch()
    clock.t = TIP + timedelta(hours=3)
    run(paths, Fake(clock, values={("kalshi", "K25"): 0.0, ("polymarket_us", "P25"): 0.0}), clock)
    [s] = engine._rows(paths.settled)
    assert float(s["pnl_usd"]) == round(50 * 1.0 - float(placed(paths)[0]["cost_usd"]), 2)


def one_leg_rule(**rt):
    return types.SimpleNamespace(tickets=lambda doc: [{"key": "a", "stat": "points", "player": "A Player",
                                                         "legs": [{"side": "YES", "threshold": 25}], **rt}])


def test_a_leg_with_no_venue_takes_the_cheaper_ask_after_fees_and_kelly_sizes_it(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    win(paths, "RX")
    doc = {**read_doc(), "read_utc": f"{clock.t:{FMT}}"}
    doc["venues"]["polymarket_us"][0]["yes"] = [[0.39, 50]]
    # 39c on Polymarket US against 40c on Kalshi, but which is cheaper after fees at 10 contracts:
    want = min(("kalshi", "K25", 0.40), ("polymarket_us", "P25", 0.39), key=lambda x: fills.all_in(x[0], x[2], 10))
    rule = one_leg_rule(p_model=0.60, kept=0.5)
    t, why = engine.build("RX", rule, rule.tickets(doc)[0], doc, "r.json.gz", [], Fake(clock, doc=doc), clock, paths)
    assert why == [] and (t["legs"][0]["venue"], t["legs"][0]["ticker"]) == want[:2]
    own = fills.all_in(want[0], want[2], 10)
    assert t["sized_usd"] == round(fills.kelly_usd(0.60, own, 5000, 0.5), 2) > 100        # Kelly asks for more ...
    assert float(t["cost_usd"]) <= 100                                                     # ... the 2% cap gives less


def test_kelly_with_nothing_kept_bets_nothing(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    win(paths, "RX")
    doc = {**read_doc(), "read_utc": f"{clock.t:{FMT}}"}
    t, why = engine.build("RX", one_leg_rule(), one_leg_rule(p_model=0.9, kept=0).tickets(doc)[0], doc, "r", [], Fake(clock), clock, paths)
    assert why == ["engine: quarter Kelly sizes it at $0, with no edge left once the model is pulled toward the price"]
    assert fills.kelly_usd(0.30, 0.42, 5000, 1.0) == 0                  # a model below the price never buys


def test_a_ticket_with_no_size_or_legs_is_refused(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    doc = {**read_doc(), "read_utc": f"{clock.t:{FMT}}"}
    for rt, says in (({"key": "a", "stat": "points", "legs": [{"side": "YES", "threshold": 25}]}, "gives no size"),
                     ({"key": "a", "stat": "points", "contracts": 10}, "has no legs"),
                     ({"key": "a", "stat": "points", "contracts": 0.5, "legs": [{"side": "YES", "threshold": 25}]}, "less than one whole"),
                     ({"key": "a", "stat": "points", "contracts": 10, "legs": [{"side": "BUY", "threshold": 25}]}, "side is 'BUY'"),
                     ({"key": "a", "stat": "points", "contracts": 10, "legs": [{"side": "YES", "threshold": 99}]}, "neither venue")):
        assert says in engine.build("RX", one_leg_rule(), rt, doc, "r", [], Fake(clock), clock, paths)[1][0]


def test_the_engine_has_no_order_code_and_reads_only_the_public_gateway():
    src = "\n".join(p.read_text() for p in Path(engine.__file__).parent.glob("*.py"))
    for bad in (r"\.post\(", r"\.put\(", r"\.delete\(", r"\.patch\(", r"/orders", r"/portfolio", r"api\.polymarket\.us",
                r"create_order", r"place_order", r"API_KEY", r"Authorization"):
        assert not re.search(bad, src), bad


def test_the_engine_reads_books_with_the_recorders_own_code(tmp_path, monkeypatch):
    k = pd.DataFrame({"event_ticker": ["KXNBAPTS-26DEC28OKCMIN"], "ticker": ["K25"], "tip_est": [pd.Timestamp(TIP)],
                      "key": ["a"], "player": ["A Player"], "stat": ["points"], "threshold": [25.0], "parse_error": [None], "fee_rate": [None]})
    pm = pd.DataFrame({"ticker": ["P25"], "key": ["a"], "player": ["A Player"], "stat": ["points"], "threshold": [25.0], "parse_error": [None]})

    class Reader:
        def orderbooks(self, t):
            return {"K25": {"YES": [(0.40, 50)], "NO": [(0.62, 50)]}}

    monkeypatch.setattr(books.polymarket_us, "find_game", lambda *a: {"id": 1})
    monkeypatch.setattr(books.polymarket_us, "prop_markets", lambda ev: pm)
    monkeypatch.setattr(books.polymarket_us, "book", lambda t, s: {"YES": [(0.62, 50)], "NO": [(0.50, 50)]})
    now = TIP - timedelta(minutes=15)
    live = engine.Live(session=object())
    live.reader, live.k = Reader(), k
    doc = live.read(G, TIP, now)
    assert doc["venues"]["kalshi"][0]["yes"] == [[0.4, 50.0]] and doc["venues"]["polymarket_us"][0]["no"] == [[0.5, 50.0]]
    f = books.save(doc, books.path_for(G, now, tmp_path))
    assert audit.read_faults([f]) == (1, [])
    stamp, q = live.quotes([("kalshi", "K25"), ("polymarket_us", "P25")], lambda: now)
    assert stamp == now and q[("polymarket_us", "P25")]["no"] == [[0.5, 50.0]]


def test_status_reads_the_desk(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock), clock)
    said = []
    assert engine.status(paths, clock, said.append) == 0
    assert said[2].startswith("1 ticket placed, 0 settled ($+0.00), 1 open; 0 refused") and said[-1] == "Rules the desk trades: R1"


def test_tickets_placed_in_one_pass_count_against_the_caps_for_the_next(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    doc = read_doc()
    doc["venues"] = {"kalshi": [market(f"K{p}", [[0.40, 100]], [[0.62, 100]], key=p) for p in "abc"],
                     "polymarket_us": [market(f"P{p}", [[0.62, 100]], [[0.50, 100]], key=p) for p in "abc"]}
    run(paths, Fake(clock, doc=doc), clock)
    costs = [float(t["cost_usd"]) for t in placed(paths)]
    assert len(costs) == 3 and costs[0] == costs[1] > 90                 # about $93 each: the $100 ticket cap
    assert sum(costs) <= 200 and costs[2] < 20                           # the third gets what's left of the $200 game cap
