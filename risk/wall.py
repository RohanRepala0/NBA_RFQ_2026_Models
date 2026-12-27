"""The risk wall: a paper ticket is placed only if it passes every check here.

Plain Python with no network, no clock of its own and no randomness. The paper engine (page 08)
hands it the ticket, the desk's tickets so far (oldest first) and the time, and gets back every
reason it refuses. An empty list means the ticket passes. Anything the wall can't read counts
as a refusal, never a pass.

    python -m risk.wall [desk.csv]     the bankroll, the drawdown cut and today's limits

The checks:
  kill        risk/KILL exists. Rohan stops the desk by adding it, and restarts it by deleting it.
  full stop   the bankroll has ever been 15% below its peak. Only Rohan restarts the desk.
  day stop    the ticket's slate has already lost 2% of that day's starting bankroll.
  rule        the rule isn't in reports/winners.csv.
  market      a stat other than points, rebounds or assists, or a venue other than Kalshi or
              Polymarket US.
  max loss    props have no stop order, so the cost must be the whole loss: buys only, each leg
              priced between 0 and 1 with fees, a whole number of contracts, and a cost equal to
              contracts times the price.
  stale       the ask was read more than 60 seconds ago, or in the future.
  timing      not 5 to 45 minutes before tip, or a slate date that isn't the tip's US Eastern date.
  duplicate   the ticket's id is already on the desk, so a restart can't place it twice.
  size        over 2% of the bankroll, or over what the rule asked for, after the drawdown cut:
              half from 5% below the peak, a quarter from 10%.
  fat finger  the rule asked for over 3 times its normal size: the median of its last 20 asks.
  game cap    the game's tickets would cost over 4% of the bankroll, after the cut.
  slate cap   the slate's tickets would cost over 10% of the bankroll, after the cut.

A ticket is a dict: id, rule, et_date (the slate, YYYY-MM-DD), game, stat, tip_utc,
price_read_utc (both "YYYY-MM-DD HH:MM:SS" in UTC), legs (each with venue, side, action and
price, the all-in cost of one contract), contracts, cost_usd and sized_usd (what the rule asked
for before the wall). A desk ticket adds pnl_usd and settled_utc once it has settled.
"""
from __future__ import annotations

import csv
import math
import statistics
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from risk import limits as L

EPS = 1e-6


def _num(x) -> float | None:
    if isinstance(x, bool):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _time(x) -> datetime | None:
    """A UTC time as a naive datetime, from a datetime or "YYYY-MM-DD HH:MM:SS"."""
    if isinstance(x, datetime):
        return x.astimezone(timezone.utc).replace(tzinfo=None) if x.tzinfo else x
    try:
        return datetime.strptime(str(x), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _open(x) -> bool:
    return x is None or (isinstance(x, str) and not x.strip())


def et_date(utc: datetime) -> str:
    return utc.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(L.ET)).date().isoformat()


def standing(desk: list[dict], start: float = L.START_BANKROLL_USD) -> dict:
    """The bankroll after every settled ticket, in settlement order, its peak, how far below the
    peak it is now and at its worst, and the drawdown cut on sizes (0 once the full stop hits)."""
    problems, done = [], []
    for d in desk:
        if _open(d.get("pnl_usd")):
            continue
        pnl, when = _num(d.get("pnl_usd")), _time(d.get("settled_utc"))
        if pnl is None or when is None:
            problems.append(f"desk ticket {d.get('id')!r} has a P&L or settlement time that can't be read")
            continue
        done.append((when, pnl))
    equity = peak = start
    worst, worst_at = 0.0, None
    for when, pnl in sorted(done, key=lambda x: x[0]):
        equity += pnl
        peak = max(peak, equity)
        if (peak - equity) / peak > worst:
            worst, worst_at = (peak - equity) / peak, when
    now = (peak - equity) / peak
    cut = 0.0 if worst >= L.HALT_PCT - EPS else 0.25 if now >= L.QUARTER_AT - EPS else 0.5 if now >= L.HALVE_AT - EPS else 1.0
    for d in desk:
        if _num(d.get("cost_usd")) is None:
            problems.append(f"desk ticket {d.get('id')!r} has a cost that can't be read")
    return {"equity": equity, "peak": peak, "below_peak": now, "worst": worst, "worst_at": worst_at,
            "cut": cut, "problems": problems}


def winners(path: Path = L.WINNERS) -> set[str]:
    if not Path(path).exists():
        return set()
    with Path(path).open(newline="") as fh:
        return {r["rule"] for r in csv.DictReader(fh) if r.get("rule")}


@dataclass
class Context:
    desk: list[dict]
    now: datetime
    s: dict
    kill: Path
    winners: set[str]


def _cost(t) -> float | None:
    return _num(t.get("cost_usd"))


def _same(c: Context, t: dict, *keys) -> float:
    return sum(_num(d.get("cost_usd")) or 0.0 for d in c.desk if all(d.get(k) == t.get(k) for k in keys))


def check_kill(t, c):
    if c.kill.exists():
        return "risk/KILL is there: the desk is stopped until Rohan deletes it"


def check_full_stop(t, c):
    if c.s["worst"] >= L.HALT_PCT - EPS:
        return (f"full stop: the bankroll fell {c.s['worst']:.1%} below its peak at {c.s['worst_at']} UTC, "
                f"past the {L.HALT_PCT:.0%} limit. Only Rohan restarts the desk")


def check_day_stop(t, c):
    day = t.get("et_date")
    pnl = sum(_num(d.get("pnl_usd")) or 0.0 for d in c.desk if d.get("et_date") == day and not _open(d.get("pnl_usd")))
    limit = L.DAY_STOP_PCT * (c.s["equity"] - pnl)
    if -pnl >= limit - EPS:
        return (f"day stop: the {day} slate has lost ${-pnl:,.2f}, and the limit is ${limit:,.2f}, "
                f"{L.DAY_STOP_PCT:.0%} of the day's starting bankroll")


def check_rule(t, c):
    if t.get("rule") not in c.winners:
        return f"rule {t.get('rule')!r} isn't in reports/winners.csv: the desk trades only rules that passed every gate"


def check_market(t, c):
    if t.get("stat") not in L.STATS:
        return f"stat {t.get('stat')!r}: the desk trades only points, rebounds and assists"
    for leg in t.get("legs") or []:
        if not isinstance(leg, dict) or leg.get("venue") not in L.VENUES:
            return f"venue {leg.get('venue') if isinstance(leg, dict) else leg!r}: the desk trades only on Kalshi and Polymarket US"


def check_max_loss(t, c):
    legs = t.get("legs")
    if not isinstance(legs, list) or not legs:
        return "the ticket has no legs"
    n = _num(t.get("contracts"))
    if n is None or n < 1 or not n.is_integer():
        return f"contracts must be a whole number, 1 or more, not {t.get('contracts')!r}"
    price = 0.0
    for leg in legs:
        if not isinstance(leg, dict) or leg.get("action") != "buy":
            return "buys only: a leg that sells can lose more than the ticket costs"
        if leg.get("side") not in L.SIDES:
            return f"side {leg.get('side')!r}: a leg buys YES or NO"
        p = _num(leg.get("price"))
        if p is None or not 0 < p < 1:
            return f"a leg's price must be between 0 and 1 with fees, per contract, not {leg.get('price')!r}"
        price += p
    cost = _cost(t)
    if cost is None or abs(cost - n * price) > 0.01:
        return (f"cost {t.get('cost_usd')!r} isn't {n:.0f} contracts at ${price:.4f} (${n * price:,.2f}): "
                "the cost must be the whole loss")


def check_stale(t, c):
    read = _time(t.get("price_read_utc"))
    if read is None:
        return "the ticket has no time for its price read"
    age = (c.now - read).total_seconds()
    if age < 0:
        return f"the price was read {-age:.0f} s in the future: the clocks or time zones disagree"
    if age > L.MAX_PRICE_AGE_S:
        return f"the price is {age:.0f} s old; the most is {L.MAX_PRICE_AGE_S} s"


def check_timing(t, c):
    tip = _time(t.get("tip_utc"))
    if tip is None:
        return "the ticket has no tip time"
    before = (tip - c.now).total_seconds() / 60
    lo, hi = L.PLACE_WINDOW_MIN
    if not lo <= before <= hi:
        return f"{before:.1f} minutes before tip: tickets go in {lo} to {hi} minutes before"
    if et_date(tip) != t.get("et_date"):
        return f"slate {t.get('et_date')!r}, but the game tips on {et_date(tip)} US Eastern: a time zone slip"


def check_duplicate(t, c):
    if not t.get("id"):
        return "the ticket has no id"
    if any(d.get("id") == t.get("id") for d in c.desk):
        return f"ticket {t.get('id')!r} is already on the desk"


def check_size(t, c):
    cost, asked = _cost(t), _num(t.get("sized_usd"))
    if cost is None:
        return None                                  # max loss reports it
    if asked is None or asked <= 0:
        return f"the rule's own size {t.get('sized_usd')!r} can't be read, so the drawdown cut can't be applied"
    cap = L.TICKET_PCT * c.s["equity"]
    most = c.s["cut"] * min(asked, cap)
    if cost > most + EPS:
        return (f"${cost:,.2f} is over the ${most:,.2f} allowed: the smaller of the rule's ${asked:,.2f} and "
                f"{L.TICKET_PCT:.0%} of the ${c.s['equity']:,.2f} bankroll, times {c.s['cut']:g} for the drawdown")


def check_fat_finger(t, c):
    asked = _num(t.get("sized_usd"))
    if asked is None:
        return None                                  # size reports it
    earlier = [_num(d.get("sized_usd")) for d in c.desk if d.get("rule") == t.get("rule")][-L.NORMAL_OF_LAST:]
    earlier = [x for x in earlier if x is not None]
    if len(earlier) < L.NORMAL_NEEDS:
        return None
    normal = statistics.median(earlier)
    if asked > L.FAT_FINGER_X * normal + EPS:
        return (f"rule {t.get('rule')} asked for ${asked:,.2f}, over {L.FAT_FINGER_X:g} times its normal "
                f"${normal:,.2f} (the median of its last {len(earlier)} asks)")


def check_game_cap(t, c):
    cost = _cost(t)
    if cost is None:
        return None
    used, cap = _same(c, t, "et_date", "game"), c.s["cut"] * L.GAME_PCT * c.s["equity"]
    if used + cost > cap + EPS:
        return f"{t.get('game')} would have ${used + cost:,.2f} of tickets; the game cap is ${cap:,.2f}"


def check_slate_cap(t, c):
    cost = _cost(t)
    if cost is None:
        return None
    used, cap = _same(c, t, "et_date"), c.s["cut"] * L.SLATE_PCT * c.s["equity"]
    if used + cost > cap + EPS:
        return f"the {t.get('et_date')} slate would have ${used + cost:,.2f} of tickets; the slate cap is ${cap:,.2f}"


CHECKS = {"kill": check_kill, "full stop": check_full_stop, "day stop": check_day_stop, "rule": check_rule,
          "market": check_market, "max loss": check_max_loss, "stale": check_stale, "timing": check_timing,
          "duplicate": check_duplicate, "size": check_size, "fat finger": check_fat_finger,
          "game cap": check_game_cap, "slate cap": check_slate_cap}


def _context(desk, now, kill, winners_path, start) -> Context:
    desk = list(desk or [])
    return Context(desk, _time(now), standing(desk, start), Path(kill), winners(winners_path))


def check(ticket: dict, desk: list[dict], now: datetime, kill: Path = L.KILL,
          winners_path: Path = L.WINNERS, start: float = L.START_BANKROLL_USD) -> list[str]:
    """Every reason the wall refuses `ticket`, as "check: reason". Empty means it passes."""
    if not isinstance(ticket, dict):
        return ["max loss: the ticket can't be read"]
    if _time(now) is None:
        return ["stale: no time to check the ticket against"]
    c = _context(desk, now, kill, winners_path, start)
    why = [f"desk: {p}" for p in c.s["problems"]]
    for name, fn in CHECKS.items():
        r = fn(ticket, c)
        if r:
            why.append(f"{name}: {r}")
    return why


def room_usd(ticket: dict, desk: list[dict], start: float = L.START_BANKROLL_USD) -> float:
    """The most this ticket may cost: what the engine sizes to before calling check()."""
    s = standing(list(desk or []), start)
    c = Context(list(desk or []), datetime.min, s, L.KILL, set())
    asked = _num(ticket.get("sized_usd")) or 0.0
    game = s["cut"] * L.GAME_PCT * s["equity"] - _same(c, ticket, "et_date", "game")
    slate = s["cut"] * L.SLATE_PCT * s["equity"] - _same(c, ticket, "et_date")
    return max(0.0, min(s["cut"] * min(asked, L.TICKET_PCT * s["equity"]), game, slate))


def read_desk(path: Path) -> list[dict]:
    with Path(path).open(newline="") as fh:
        return list(csv.DictReader(fh))


def main(argv=None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    desk = read_desk(Path(argv[0])) if argv else []
    s = standing(desk)
    eq, cut = s["equity"], s["cut"]
    print(f"Kill file: {'there, the desk is stopped' if L.KILL.exists() else 'not there'}")
    print(f"Bankroll ${eq:,.2f}, peak ${s['peak']:,.2f}, {s['below_peak']:.1%} below it "
          f"(worst {s['worst']:.1%}); sizes times {cut:g}")
    print(f"Ticket cap ${cut * L.TICKET_PCT * eq:,.2f}, game cap ${cut * L.GAME_PCT * eq:,.2f}, "
          f"slate cap ${cut * L.SLATE_PCT * eq:,.2f}; a slate that loses ${L.DAY_STOP_PCT * eq:,.2f} stops for "
          f"the day; full stop at a ${(1 - L.HALT_PCT) * s['peak']:,.2f} bankroll")
    for p in s["problems"]:
        print(f"PROBLEM: {p}")
    print(f"Rules the desk may trade: {', '.join(sorted(winners())) or 'none yet'}")


if __name__ == "__main__":
    main()
