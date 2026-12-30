"""Page 10, the stress test: seven ways a prop desk breaks, each pushed through the real engine,
risk wall, venue readers or workflow schedule. Each test names the failure and checks the desk
does the safe thing: it buys nothing, buys less, or stops, and says why.

  1 a price spike        4 a scratched player      7 a thin book
  2 a stale feed         5 an API timeout
  3 duplicate tickets    6 an ET/UTC tip-time mix-up
"""
import gzip
import json
import re
import types
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import requests

from cold_start_usage import config, kalshi
from desk import engine, fills
from lab import books
from risk import wall
from tests.test_desk import FMT, G, TIP, Clock, Fake, paths, placed, read_doc, refused, run, win  # noqa: F401

ET = ZoneInfo("America/New_York")


def kalshi_leg(contracts=10, **extra):
    """A one-leg rule that buys Kalshi YES 25+ for A Player, with no price limit of its own."""
    rt = {"key": "a", "stat": "points", "player": "A Player", "contracts": contracts,
          "legs": [{"venue": "kalshi", "ticker": "K25", "side": "YES"}], **extra}
    return types.SimpleNamespace(tickets=lambda doc: [dict(rt)]), rt


def build(paths, rule, rt, source, clock, doc=None):
    doc = doc or {**read_doc(), "read_utc": f"{clock.t:{FMT}}"}
    return engine.build("RX", rule, rt, doc, "r.json.gz", engine.desk(paths)[0], source, clock, paths)


# ---- 1. a price spike ----

def test_1_a_flash_crash_in_the_rules_read_that_is_gone_at_the_wall_buys_nothing(paths):
    """R1 sees Kalshi YES 25+ crash to 10c, a pair far under its $0.99. The books read again just
    before the wall show 55c, so the pair costs over a dollar: refused, not bought at the old price."""
    clock = Clock(TIP - timedelta(minutes=15))
    crashed = read_doc()
    crashed["venues"]["kalshi"][0]["yes"] = [[0.10, 50]]
    f = Fake(clock, doc=crashed, fresh={("kalshi", "K25"): {"yes": [[0.55, 50]], "no": [[0.47, 50]]},
                                        ("polymarket_us", "P25"): {"yes": [[0.62, 50]], "no": [[0.50, 50]]}})
    code, said = run(paths, f, clock)
    assert code == 0 and not placed(paths)
    [r] = refused(paths)
    assert "can't fill one contract at or under the rule's $0.9900 limit" in r["reasons"]


def test_1_a_rule_with_no_limit_is_held_to_the_price_it_saw(paths):
    """A one-leg rule saw 10c. At the wall the ask is back at 40c: it buys nothing at 40c."""
    clock = Clock(TIP - timedelta(minutes=15))
    win(paths, "RX")
    doc = {**read_doc(), "read_utc": f"{clock.t:{FMT}}"}
    doc["venues"]["kalshi"][0]["yes"] = [[0.10, 50]]
    rule, rt = kalshi_leg()
    t, why = build(paths, rule, rt, Fake(clock, fresh={("kalshi", "K25"): {"yes": [[0.40, 50]], "no": []}}), clock, doc)
    assert why == ["engine: the books read again can't fill one contract at or under the rule's "
                   f"${fills.all_in('kalshi', 0.10, 10):.4f} limit"]


@pytest.mark.parametrize("ladder", [[[1.20, 50]], [[0.0, 50]], [[-0.3, 50]], [[0.40, -5]], []])
def test_1_a_spike_to_a_price_that_cant_be_real_is_refused_not_a_crash(paths, ladder):
    clock = Clock(TIP - timedelta(minutes=15))
    win(paths, "RX")
    rule, rt = kalshi_leg()
    t, why = build(paths, rule, rt, Fake(clock, fresh={("kalshi", "K25"): {"yes": ladder, "no": []}}), clock)
    assert why and not engine._rows(paths.tickets)


# ---- 2. a stale feed ----

class Resp:
    def __init__(self, code, body=None):
        self.status_code, self._body = code, body or {}

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


class RateLimited:
    """Kalshi's order book endpoint answering 429 `n` times, then YES 25+ at 40c for 50."""

    def __init__(self, n):
        self.n, self.calls = n, 0

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls += 1
        if self.n:
            self.n -= 1
            return Resp(429)
        return Resp(200, {"orderbooks": [{"ticker": "K25", "orderbook_fp": {"no_dollars": [["0.60", "50"]],
                                                                            "yes_dollars": [["0.38", "50"]]}}]})


@pytest.mark.parametrize("limited, placed_ok", [(0, True), (1, True), (2, False)])
def test_2_a_reread_slowed_by_kalshis_rate_limit_is_refused_once_its_price_is_a_minute_old(paths, monkeypatch, limited, placed_ok):
    """The real Kalshi reader backs off 30 s, then 60 s, on a 429. The price is stamped before the
    first GET, so after two 429s it is 90 s old at the wall, and the wall refuses it as stale."""
    clock = Clock(TIP - timedelta(minutes=15))
    monkeypatch.setattr(kalshi.time, "sleep", lambda s: setattr(clock, "t", clock.t + timedelta(seconds=s)))
    win(paths, "RX")
    rule, rt = kalshi_leg()
    t, why = build(paths, rule, rt, engine.Live(session=RateLimited(limited)), clock)
    assert t["legs"][0]["ask"] == 0.40 and t["price_read_utc"] == f"{TIP - timedelta(minutes=15):{FMT}}"
    if placed_ok:
        assert why == []
    else:
        # 30 s and 60 s of backoff, plus the reader's one-call-a-second throttle
        assert why == ["stale: the price is 92 s old; the most is 60 s"]


# ---- 3. duplicate tickets ----

def test_3_two_engines_on_two_checkouts_merged_by_git_stop_the_desk(tmp_path):
    """Two copies of the engine price the same game, and git merges both desk files. The repeated
    id stops every pass from pricing or settling until Rohan sorts it out."""
    clock = Clock(TIP - timedelta(minutes=15))
    copies = []
    for name in ("a", "b", "merged"):
        p = engine.Paths(tickets=tmp_path / name / "desk.csv", settled=tmp_path / name / "settled.csv",
                         refused=tmp_path / name / "refused.csv", reads=tmp_path / name / "reads",
                         lock=tmp_path / name / ".lock", kill=tmp_path / name / "KILL", winners=tmp_path / name / "winners.csv")
        p.winners.parent.mkdir(parents=True)
        win(p, "R1")
        copies.append(p)
    a, b, merged = copies
    assert run(a, Fake(clock), clock)[0] == 0 and run(b, Fake(clock), clock)[0] == 0
    head, row_a = a.tickets.read_text().splitlines()
    merged.tickets.write_text("\n".join([head, row_a, b.tickets.read_text().splitlines()[1]]) + "\n")
    f = Fake(clock)
    code, said = run(merged, f, clock)
    assert code == 1 and f.reads == 0 and "Nothing is priced until that's fixed." in said
    assert any(re.search(r"ticket 'R1-2026-12-28-\w+' is on the desk 2 times", s) for s in said)
    out = []
    assert engine.status(merged, clock, out.append) == 1 and any("on the desk 2 times" in s for s in out)


def test_3_a_pass_killed_right_after_it_wrote_a_ticket_never_places_it_again(paths):
    """The pass dies after writing the ticket. The next pass doesn't price the game again, and even
    with the saved read lost, the wall refuses the copy by its id."""
    clock = Clock(TIP - timedelta(minutes=15))

    def dies(line):
        if line.lstrip().startswith("placed"):
            raise KeyboardInterrupt("runner lost")

    with pytest.raises(KeyboardInterrupt):
        engine.run(Fake(clock), clock, paths, dies)
    assert len(placed(paths)) == 1
    clock.t += timedelta(minutes=2)
    f = Fake(clock)
    run(paths, f, clock)
    assert f.reads == 0 and len(placed(paths)) == 1
    for saved in paths.reads.rglob("*.json.gz"):
        saved.unlink()
    run(paths, f, clock)
    assert f.reads == 1 and len(placed(paths)) == 1
    assert "duplicate" in refused(paths)[-1]["reasons"]


# ---- 4. a scratched player ----

def test_4_a_scratch_settles_at_the_exchanges_fair_price_not_as_a_void(paths):
    """Kalshi settles a player who never plays at a fair price it sets (21c for one preseason 20+):
    the 10 YES contracts bought at 40c get 21c back, not a refund."""
    clock = Clock(TIP - timedelta(minutes=15))
    win(paths, "RX")
    rule, rt = kalshi_leg()
    t, why = build(paths, rule, rt, Fake(clock), clock)
    assert why == []
    t["placed_utc"] = f"{clock.t:{FMT}}"
    engine._append(paths.tickets, engine.TICKET_FIELDS, [t])
    clock.t = TIP + timedelta(hours=3)
    run(paths, Fake(clock, values={("kalshi", "K25"): 0.21}), clock)
    [s] = engine._rows(paths.settled)
    assert float(s["pnl_usd"]) == round(10 * 0.21 - float(t["cost_usd"]), 2) < 0


@pytest.mark.parametrize("kalshi_v, poly_v, pays", [(0.21, 0.21, 1.0), (0.21, 0.40, 0.81), (0.40, 0.21, 1.19)])
def test_4_r1s_pair_is_riskless_only_if_both_venues_settle_the_scratch_alike(paths, kalshi_v, poly_v, pays):
    """R1 buys YES on one venue and NO on the other. On a scratch Kalshi sets its own fair price and
    Polymarket US uses the last fair market price. If they differ, the pair no longer pays $1."""
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock), clock)
    [t] = placed(paths)
    clock.t = TIP + timedelta(hours=3)
    run(paths, Fake(clock, values={("kalshi", "K25"): kalshi_v, ("polymarket_us", "P25"): poly_v}), clock)
    [s] = engine._rows(paths.settled)
    assert float(s["pnl_usd"]) == round(int(t["contracts"]) * pays - float(t["cost_usd"]), 2)
    assert (float(s["pnl_usd"]) < 0) == (pays < float(t["cost_usd"]) / int(t["contracts"]))


def test_4_a_scratch_settled_on_one_venue_only_leaves_the_ticket_open(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock), clock)
    clock.t = TIP + timedelta(hours=3)
    run(paths, Fake(clock, values={("kalshi", "K25"): 0.21}), clock)
    assert not engine._rows(paths.settled) and not placed(paths)[0]["settled_utc"]


# ---- 5. an API timeout ----

class TimesOut(Fake):
    def __init__(self, clock, fail_read=0, fail_quotes=False, **kw):
        super().__init__(clock, **kw)
        self.fail_read, self.fail_quotes = fail_read, fail_quotes

    def read(self, g, tip, now):
        if self.fail_read:
            self.fail_read -= 1
            raise requests.Timeout("gateway.polymarket.us timed out")
        return super().read(g, tip, now)

    def quotes(self, pairs, clock):
        if self.fail_quotes:
            raise requests.Timeout("api.elections.kalshi.com timed out")
        return super().quotes(pairs, clock)


def test_5_a_timeout_reading_the_books_again_is_a_logged_refusal_not_a_crash(paths):
    """The read is saved before the rules run, so a crash here would leave the game marked priced
    with no ticket and no refusal on file. Instead the ticket is refused with the reason."""
    clock = Clock(TIP - timedelta(minutes=15))
    code, said = run(paths, TimesOut(clock, fail_quotes=True), clock)
    assert code == 1 and not placed(paths)
    [r] = refused(paths)
    assert r["reasons"] == "engine: couldn't read the books again: api.elections.kalshi.com timed out"
    out = []
    assert engine.status(paths, clock, out.append) == 0 and any("0 tickets placed" in s and "1 refused" in s for s in out)


def test_5_the_real_kalshi_reader_giving_up_is_a_refusal_too(paths, monkeypatch):
    clock = Clock(TIP - timedelta(minutes=15))
    monkeypatch.setattr(kalshi.time, "sleep", lambda s: setattr(clock, "t", clock.t + timedelta(seconds=s)))
    win(paths, "RX")
    rule, rt = kalshi_leg()
    t, why = build(paths, rule, rt, engine.Live(session=RateLimited(3)), clock)
    assert why == ["engine: couldn't read the books again: Kalshi /markets/orderbooks: rate limited after 3 retries"]


def test_5_a_timeout_on_the_read_leaves_the_game_for_the_next_pass_and_it_is_priced_once(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    f = TimesOut(clock, fail_read=1)
    code, said = run(paths, f, clock)
    assert code == 1 and any("couldn't read the books for OKC @ MIN" in s for s in said) and not placed(paths)
    clock.t = TIP - timedelta(minutes=6)
    assert run(paths, f, clock)[0] == 0 and len(placed(paths)) == 1
    clock.t = TIP - timedelta(minutes=5, seconds=30)
    run(paths, f, clock)
    assert f.reads == 1 and len(placed(paths)) == 1


def test_5_a_timeout_reading_results_never_stops_pricing(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock), clock)
    clock.t = TIP + timedelta(hours=3)

    class Down(Fake):
        def settlements(self, pairs):
            raise requests.Timeout("results timed out")

    code, said = run(paths, Down(clock), clock)
    assert code == 1 and any("couldn't read results to settle 1 ticket(s)" in s for s in said)
    assert not engine._rows(paths.settled)


def test_5_one_games_timeout_doesnt_cost_the_recorder_the_rest_of_its_pass(tmp_path, monkeypatch):
    """The exam's recorder reads every due game in one pass. One game's Polymarket US timeout
    must not lose the reads of the games after it."""
    now = datetime(2026, 12, 29, 0, 0)
    first, second = (date(2026, 12, 28), "CLE", "BOS"), (date(2026, 12, 28), "NOP", "TOR")
    monkeypatch.setattr(books, "listing", lambda reader: None)
    monkeypatch.setattr(books, "due_games", lambda k, now: {first: now + timedelta(minutes=30), second: now + timedelta(minutes=30)})

    def read_game(g, tip, k, reader, session, now):
        if g == first:
            raise requests.Timeout("gateway.polymarket.us timed out")
        return {"game": f"{g[1]} @ {g[2]}", "read_utc": f"{now:{FMT}}", "venues": {}}

    monkeypatch.setattr(books, "read_game", read_game)
    problems = []
    written = books.record(now, tmp_path, session=requests.Session(), problems=problems)
    assert [p.name for p in written] == ["NOP-TOR_0000.json.gz"]
    assert problems == ["couldn't read CLE @ BOS: gateway.polymarket.us timed out"]


# ---- 6. an ET/UTC tip-time mix-up ----

def test_6_a_tip_after_midnight_utc_is_on_the_previous_et_slate(paths):
    """7:10 pm ET on Dec 28 is 00:10 UTC on Dec 29. A game filed under the UTC date is refused."""
    assert wall.et_date(TIP) == "2026-12-28"
    clock = Clock(TIP - timedelta(minutes=15))
    utc_dated = {**read_doc(), "et_date": "2026-12-29"}

    class UtcDated(Fake):
        def due(self, now, window):
            return {(date(2026, 12, 29), "OKC", "MIN"): TIP} if super().due(now, window) else {}

    run(paths, UtcDated(clock, doc=utc_dated), clock)
    assert not placed(paths) and "timing" in refused(paths)[0]["reasons"]


@pytest.mark.parametrize("utc, et", [(datetime(2027, 1, 15, 3, 30), "2027-01-14"),    # 10:30 pm EST
                                     (datetime(2027, 3, 15, 2, 30), "2027-03-14"),    # 10:30 pm EDT
                                     (datetime(2027, 3, 15, 4, 30), "2027-03-15"),    # 12:30 am EDT
                                     (datetime(2027, 1, 15, 4, 30), "2027-01-14")])   # 11:30 pm EST
def test_6_the_slate_date_follows_daylight_saving_not_a_fixed_offset(utc, et):
    assert wall.et_date(utc) == et


def test_6_kalshis_tip_is_three_hours_before_its_occurrence_time_in_utc_across_the_clock_change():
    """Kalshi's occurrence time is the tip plus 3 hours, in UTC, so the clock change doesn't move it."""
    occ = datetime(2027, 3, 15, 2, 30)                     # 7:30 pm EDT tip on Mar 14
    tip = occ - kalshi.TIP_BEFORE_OCCURRENCE
    assert tip == datetime(2027, 3, 14, 23, 30)
    assert tip.replace(tzinfo=ZoneInfo("UTC")).astimezone(ET).strftime("%H:%M") == "19:30"


def _cron_values(spec: str, lo: int, hi: int) -> set[int]:
    out = set()
    for part in spec.split(","):
        rng, _, step = part.partition("/")
        a, b = (lo, hi) if rng == "*" else (int(rng.split("-")[0]), int(rng.split("-")[-1]))
        out |= set(range(a, b + 1, int(step or 1)))
    return out


def scheduled_runs(workflow: Path, day: date) -> list[datetime]:
    """Every run the workflow's schedule starts on this UTC day (minute and hour fields only)."""
    runs = []
    for cron in re.findall(r'cron:\s*"([^"]+)"', workflow.read_text()):
        minute, hour, dom, month, dow = cron.split()
        assert (dom, month, dow) == ("*", "*", "*")
        for h in _cron_values(hour, 0, 23):
            for m in _cron_values(minute, 0, 59):
                runs.append(datetime(day.year, day.month, day.day, h, m))
    return sorted(runs)


@pytest.mark.parametrize("slate", [date(2027, 1, 15), date(2027, 3, 20)])     # Eastern Standard, then Daylight
def test_6_the_desk_workflow_runs_inside_every_tips_pricing_window_before_and_after_the_clock_change(slate):
    """Tips run from noon to 10:30 pm ET. The schedule is in UTC, so noon is 17:00 UTC in January
    and 16:00 UTC after Mar 14. Any slot can start the night's chain; every tip has one 5 to 16 minutes before it, the engine's
    pricing window."""
    workflow = config.REPO_DIR / ".github" / "workflows" / "desk.yml"
    runs = scheduled_runs(workflow, slate) + scheduled_runs(workflow, slate + timedelta(days=1))
    missed = []
    t = datetime(slate.year, slate.month, slate.day, 12, 0, tzinfo=ET)
    while t <= datetime(slate.year, slate.month, slate.day, 22, 30, tzinfo=ET):
        tip = t.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
        lo, hi = engine.PRICE_WINDOW_MIN
        if not any(tip - timedelta(minutes=hi) <= r <= tip - timedelta(minutes=lo) for r in runs):
            missed.append(f"{t:%H:%M} ET")
        t += timedelta(minutes=5)
    assert missed == []


# ---- 7. a thin book ----

def test_7_a_dust_top_of_book_is_never_bought_at_its_price(paths):
    """Polymarket US tops can be dust: 0.06 of a contract at 50c. Whole contracts walk to the next
    level, and the pair is cut to what fits under R1's $0.99."""
    clock = Clock(TIP - timedelta(minutes=15))
    f = Fake(clock, fresh={("polymarket_us", "P25"): {"yes": [[0.62, 50]], "no": [[0.50, 0.06], [0.54, 2], [0.70, 100]]}})
    run(paths, f, clock)
    [t] = placed(paths)
    no = t["legs"][1]
    assert int(t["contracts"]) == 2 and no["ask"] == 0.54
    per = fills.all_in("kalshi", 0.40, 2) + fills.all_in("polymarket_us", 0.54, 2)
    assert float(t["cost_usd"]) == round(2 * per, 2) and per <= 0.99


def test_7_a_book_with_less_than_one_contract_buys_nothing(paths):
    clock = Clock(TIP - timedelta(minutes=15))
    run(paths, Fake(clock, fresh={("polymarket_us", "P25"): {"yes": [], "no": [[0.50, 0.06]]}}), clock)
    assert not placed(paths) and "can't fill one contract" in refused(paths)[0]["reasons"]


def recorded_ladders():
    root = config.REPO_DIR / "lab" / "data" / "exam" / "books"
    for f in sorted(root.glob("*/*.json.gz")):
        with gzip.open(f, "rt") as fh:
            doc = json.load(fh)
        for venue, ms in (doc.get("venues") or {}).items():
            for m in ms:
                for side in ("yes", "no"):
                    yield f.name, venue, m.get("ticker"), side, m.get(side) or []


def test_7_every_recorded_ladder_is_cheapest_first_so_a_walk_never_prices_a_fill_too_cheap():
    """fill_price walks a ladder in order. On the exam's real reads every ladder is cheapest first
    with sizes above 0, so the price it gives for n contracts always has n on offer at or under it."""
    seen = bad = 0
    for name, venue, ticker, side, ladder in recorded_ladders():
        seen += 1
        prices = [p for p, _ in ladder]
        if prices != sorted(prices) or any(s <= 0 for _, s in ladder):
            bad += 1
            continue
        for n in (1, 10):
            p = fills.fill_price(ladder, n)
            if p is not None:
                assert fills.on_offer(ladder, p) >= n - 1e-9
    assert seen > 0 and bad == 0


def test_the_stress_figures_price_r1s_pairs_as_r1_does():
    """lab.stress reports how close R1 came to its limit: it must price pairs exactly as R1 does."""
    from lab import stress
    from lab.strategies import r1_cross_venue_arb as r1
    doc = read_doc()
    [t] = r1.tickets(doc)
    at10 = r1._leg_cost("kalshi", t["yes_price"], 10, None) + r1._leg_cost("polymarket_us", t["no_price"], 10, None)
    assert stress.cheapest_pair(doc) == pytest.approx(at10) and at10 <= r1.MAX_COST
