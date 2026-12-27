"""The risk wall: one clean ticket passes, and each test tries to get a bad one past a check."""
import ast
import itertools
import math
from datetime import datetime, timezone
from pathlib import Path

import pytest

from cold_start_usage import config
from lab import books
from risk import limits as L
from risk import wall

NOW = datetime(2027, 1, 10, 0, 15, 0)          # 7:15 PM ET on Jan 9
TIP = "2027-01-10 00:30:00"                     # 7:30 PM ET on Jan 9
DAY = "2027-01-09"
_ids = itertools.count()


def ticket(**kw):
    t = {"id": "R1:2027-01-09:IND-UTA:p1:points", "rule": "R1", "et_date": DAY, "game": "IND @ UTA",
         "stat": "points", "tip_utc": TIP, "price_read_utc": "2027-01-10 00:14:30",
         "legs": [{"venue": "kalshi", "side": "YES", "action": "buy", "price": 0.52},
                  {"venue": "polymarket_us", "side": "NO", "action": "buy", "price": 0.46}],
         "contracts": 50, "cost_usd": 49.0, "sized_usd": 60.0}
    t.update(kw)
    return t


def at(n, price=0.98, **kw):
    """The base ticket at n contracts."""
    return ticket(contracts=n, cost_usd=round(n * price, 2), **kw)


def settled(pnl, when="2027-01-05 05:00:00", et_date="2027-01-04", cost=50.0, rule="R1", game="A @ B"):
    return {"id": f"s{next(_ids)}", "rule": rule, "et_date": et_date, "game": game, "cost_usd": cost,
            "sized_usd": cost, "pnl_usd": pnl, "settled_utc": when}


def placed(cost, game="IND @ UTA", et_date=DAY, rule="R1"):
    return {"id": f"p{next(_ids)}", "rule": rule, "et_date": et_date, "game": game, "cost_usd": cost,
            "sized_usd": cost, "pnl_usd": "", "settled_utc": ""}


@pytest.fixture
def run(tmp_path):
    winners = tmp_path / "winners.csv"
    winners.write_text("rule,trial_id\nR1,T099\n")
    kill = tmp_path / "KILL"

    def go(t=None, desk=(), now=NOW):
        return wall.check(ticket() if t is None else t, list(desk), now, kill=kill, winners_path=winners)
    go.kill, go.winners = kill, winners
    return go


def refused(reasons, check):
    return any(r.startswith(check + ":") for r in reasons)


def test_a_clean_ticket_passes(run):
    assert run() == []
    assert run(now=NOW.replace(tzinfo=timezone.utc)) == []
    assert run(now="2027-01-10 00:15:00") == []


def test_nothing_passes_by_leaving_things_out(run):
    assert {r.split(":")[0] for r in run({})} == {"rule", "market", "max loss", "stale", "timing", "duplicate"}
    assert run("a ticket") == ["max loss: the ticket can't be read"]
    assert refused(run(now=None), "stale")


def test_the_kill_file_stops_everything(run):
    run.kill.write_text("")
    assert refused(run(), "kill")
    run.kill.unlink()
    run.kill.mkdir()                                  # a folder by that name counts too
    assert refused(run(), "kill")
    run.kill.rmdir()
    assert run() == []


def test_the_full_stop_is_measured_from_the_peak_and_holds_after_a_recovery(run):
    hit = [settled(-750.0)]
    assert refused(run(desk=hit), "full stop")
    assert refused(run(desk=hit + [settled(800.0, when="2027-01-06 05:00:00", et_date="2027-01-05")]), "full stop")
    near = [settled(-749.0)]
    assert not refused(run(desk=near), "full stop") and wall.standing(near)["cut"] == 0.25
    up_then_down = [settled(1000.0), settled(-900.0, when="2027-01-06 05:00:00", et_date="2027-01-05")]
    assert wall.standing(up_then_down)["equity"] == 5100.0      # still above the start
    assert refused(run(desk=up_then_down), "full stop")
    out_of_order = [settled(-900.0, when="2027-01-06 05:00:00"), settled(1000.0)]
    assert refused(run(desk=out_of_order), "full stop")       # settlement time decides the order


def test_the_day_stop_counts_the_tickets_slate_net(run):
    assert refused(run(desk=[settled(-100.0, et_date=DAY)]), "day stop")
    assert run(desk=[settled(-99.99, et_date=DAY)]) == []
    assert run(desk=[settled(40.0, et_date=DAY), settled(-139.99, et_date=DAY)]) == []
    assert refused(run(desk=[settled(40.0, et_date=DAY), settled(-140.0, et_date=DAY)]), "day stop")
    assert not refused(run(desk=[settled(-100.0, et_date="2027-01-08")]), "day stop")
    assert not refused(run(desk=[placed(49.0, game="X @ Y")]), "day stop")   # open tickets haven't lost yet


def test_only_rules_in_winners_trade(run):
    for rule in ("R2", "r1", "R1 ", None):
        assert refused(run(ticket(rule=rule)), "rule")
    run.winners.unlink()
    assert refused(run(), "rule")


def test_only_the_three_stats_on_the_two_venues(run):
    assert refused(run(ticket(stat="threes")), "market")
    for venue in ("polymarket_intl", "novig", None):
        legs = [{"venue": venue, "side": "YES", "action": "buy", "price": 0.49}]
        assert refused(run(ticket(legs=legs, contracts=10, cost_usd=4.9)), "market")


@pytest.mark.parametrize("change", [
    {"legs": []}, {"legs": None}, {"legs": "kalshi"},
    {"legs": [{"venue": "kalshi", "side": "YES", "action": "sell", "price": 0.98}]},
    {"legs": [{"venue": "kalshi", "side": "YES", "price": 0.98}]},
    {"legs": [{"venue": "kalshi", "side": "OVER", "action": "buy", "price": 0.98}]},
    *({"legs": [{"venue": "kalshi", "side": "YES", "action": "buy", "price": p}]}
      for p in (0, 1, 1.2, -0.1, math.nan, math.inf, "0.98x", None, True)),
    {"contracts": 0}, {"contracts": -50}, {"contracts": 50.5}, {"contracts": True}, {"contracts": "fifty"},
    {"cost_usd": 0.49},                    # cents written as dollars
    {"cost_usd": 4900.0},                  # dollars written as cents
    {"cost_usd": None}, {"cost_usd": math.nan},
])
def test_the_cost_must_be_the_whole_loss(run, change):
    t = ticket(**change)
    if "legs" in change and isinstance(change["legs"], list) and change["legs"]:
        t["cost_usd"] = 49.0               # 50 contracts at 0.98, so only the leg is wrong
    assert refused(run(t), "max loss")


def test_the_price_must_be_under_a_minute_old_and_not_from_the_future(run):
    assert refused(run(ticket(price_read_utc="2027-01-10 00:13:59")), "stale")
    assert run(ticket(price_read_utc="2027-01-10 00:14:00")) == []
    assert refused(run(ticket(price_read_utc="2027-01-10 00:15:01")), "stale")
    assert refused(run(ticket(price_read_utc="2027-01-09 19:14:30")), "stale")   # an ET clock read as UTC
    assert refused(run(ticket(price_read_utc=None)), "stale")


def test_tickets_go_in_5_to_45_minutes_before_tip_on_the_right_slate(run):
    def before(minutes):
        now = datetime(2027, 1, 10, 0, 30) - __import__("datetime").timedelta(minutes=minutes)
        return run(ticket(price_read_utc=f"{now:%Y-%m-%d %H:%M:%S}"), now=now)
    assert before(5) == [] and before(45) == []
    for m in (4.9, 45.1, 0, -1, -120):
        assert refused(before(m), "timing")
    assert refused(run(ticket(tip_utc="2027-01-09 19:30:00")), "timing")    # tip written in ET
    assert refused(run(ticket(et_date="2027-01-10")), "timing")             # slate dated in UTC
    assert refused(run(ticket(tip_utc=None)), "timing")


def test_a_restart_cant_place_a_ticket_twice(run):
    assert refused(run(desk=[placed(49.0, game="X @ Y") | {"id": ticket()["id"]}]), "duplicate")
    assert refused(run(ticket(id="")), "duplicate")


def test_size_is_capped_at_2pct_and_cut_by_the_drawdown(run):
    assert run(at(102, sized_usd=150.0)) == []                      # $99.96
    assert refused(run(at(103, sized_usd=150.0)), "size")           # $100.94
    assert refused(run(ticket(sized_usd=40.0)), "size")             # more than the rule asked
    assert refused(run(ticket(sized_usd=None)), "size")
    down5 = [settled(-260.0)]                                       # 5.2% below the peak: half
    assert refused(run(desk=down5), "size")
    assert run(at(30), desk=down5) == []                            # $29.40 under half of $60
    down10 = [settled(-520.0)]                                      # 10.4% below: a quarter
    assert run(at(15), desk=down10) == [] and refused(run(at(16), desk=down10), "size")
    up = [settled(1000.0)]                                          # the cap follows the bankroll: $120
    assert run(at(122, sized_usd=150.0), desk=up) == []
    assert refused(run(at(123, sized_usd=150.0), desk=up), "size")


def test_a_rule_asking_over_3x_its_normal_size_is_refused(run):
    five = [settled(0.0, cost=20.0, et_date=f"2027-01-0{d}") for d in range(1, 6)]
    assert refused(run(at(50, sized_usd=61.0), desk=five), "fat finger")
    assert run(at(50, sized_usd=60.0), desk=five) == []
    assert run(at(50, sized_usd=61.0), desk=five[:4]) == []         # no normal size yet
    others = [settled(0.0, cost=20.0, rule="R7", et_date=f"2027-01-0{d}") for d in range(1, 6)]
    assert run(at(50, sized_usd=61.0), desk=others) == []           # another rule's normal doesn't count
    old_small = [settled(0.0, cost=5.0) for _ in range(10)]
    recent = [settled(0.0, cost=50.0) for _ in range(20)]
    assert run(at(50, sized_usd=60.0), desk=old_small + recent) == []   # only the last 20 count


def test_the_game_cap(run):
    assert refused(run(desk=[placed(160.0)]), "game cap")           # $209 on the game
    assert run(at(40), desk=[placed(160.0)]) == []                  # $199.20
    assert run(desk=[placed(160.0, et_date="2027-01-08")]) == []    # the same teams another night
    assert refused(run(at(20), desk=[settled(-260.0), placed(80.0)]), "game cap")   # cut to $94.80


def test_the_slate_cap(run):
    others = [placed(92.0, game=f"G{i} @ H{i}") for i in range(5)]  # $460 on other games
    assert refused(run(desk=others), "slate cap")
    assert run(at(40), desk=others) == []                           # $499.20
    assert run(desk=[placed(92.0, game=f"G{i} @ H{i}", et_date="2027-01-08") for i in range(5)]) == []


def test_room_is_what_the_engine_sizes_to(run):
    desks = [[], [placed(160.0)], [placed(92.0, game=f"G{i} @ H{i}") for i in range(5)],
             [settled(-260.0)], [settled(-520.0), placed(30.0)], [settled(1000.0)]]
    for desk in desks:
        t = ticket(sized_usd=150.0)
        n = math.floor(wall.room_usd(t, desk) / 0.98)
        assert n >= 1 and run(at(n, sized_usd=150.0), desk=desk) == [], desk
        assert refused(run(at(n + 1, sized_usd=150.0), desk=desk), "size") or \
            any(refused(run(at(n + 1, sized_usd=150.0), desk=desk), k) for k in ("game cap", "slate cap"))
    assert wall.room_usd(ticket(), [settled(-750.0)]) == 0.0


def test_a_desk_it_cant_read_refuses_everything(run):
    for bad in ({"pnl_usd": "lost"}, {"settled_utc": ""}, {"cost_usd": "fifty"}):
        d = settled(-10.0) | bad
        assert refused(run(desk=[d]), "desk")


def test_the_limits_are_the_ones_rohan_set():
    s = L.START_BANKROLL_USD
    assert (s * L.TICKET_PCT, s * L.GAME_PCT, s * L.SLATE_PCT) == (100.0, 200.0, 500.0)
    assert (s * L.DAY_STOP_PCT, s * L.HALT_PCT) == (100.0, 750.0)
    assert (L.HALVE_AT, L.QUARTER_AT, L.FAT_FINGER_X, L.MAX_PRICE_AGE_S) == (0.05, 0.10, 3.0, 60)
    assert L.PLACE_WINDOW_MIN == books.WINDOW_MIN
    assert L.STATS == config.STATS and L.VENUES == config.ACTIONABLE_VENUES
    assert L.KILL == Path(wall.__file__).parent / "KILL" and not L.KILL.exists()


def test_the_wall_uses_only_the_standard_library():
    allowed = {"__future__", "csv", "math", "statistics", "sys", "dataclasses", "datetime", "pathlib",
               "zoneinfo", "risk"}
    for f in Path(wall.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.Import):
                roots = {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                roots = {(node.module or "").split(".")[0]}
            else:
                continue
            assert roots <= allowed, (f.name, roots)
