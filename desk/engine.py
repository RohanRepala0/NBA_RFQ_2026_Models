"""The paper engine: the winning rules' tickets, priced at the asks and passed through the risk wall.

    python -m desk.engine            settle what has finished, then price the games due now
    python -m desk.engine --status   the bankroll, the tickets and today's room

Paper only. It reads public order books with GETs, through the same code the exam's recorder
uses (lab/books.py), and writes rows to files. It sends nothing to any venue, holds no key and
has no order code.

Each pass:
  1. Settle. A ticket whose game tipped 2 or more hours ago is settled once every leg's market
     has a result: P&L is the contracts times what the legs pay, minus the cost.
  2. Price. Nothing is read if risk/KILL exists or no rule is in reports/winners.csv, and a rule
     is traded only while its file has the SHA-256 it passed with. Each game is priced once, on
     the first pass 5 to 16 minutes before tip: desk/clock.py times one at 15 (Rohan: 15 minutes
     before tip). Both venues' books are read, the read is saved to desk/data/reads/, and every
     winning rule runs on it.
  3. Each of a rule's tickets: its legs are priced from that read. A leg that names no venue
     takes whichever ask is cheaper after its venue's fee. Just before the wall, the legs'
     books are read again. The ticket is cut to the room the wall allows and to what those
     books offer, and never past the rule's own price limit per contract, fees included (its
     max_cost or MAX_COST; for a rule with neither, the price it saw). If that second read
     fails, the ticket is refused with the error. Then risk.wall.check: a placed ticket goes to
     reports/desk.csv, a refused one to reports/desk_refused.csv with every reason.

A restart can't place a ticket twice. A lock lets one pass run at a time. A game with a saved
read isn't priced again. A ticket's id comes from its rule, slate, game, player and stat, so the
wall refuses a copy. And a desk file with a repeated id stops all pricing until it's fixed.

A rule's tickets(read) returns dicts with key, stat and player, and either R1's pair fields
(yes_ and no_ venue and ticker) or legs, each a side with a venue and ticker or a threshold.
The size is the rule's own contracts at the read's prices, or, with p_model and kept, quarter
Kelly for a one-leg ticket (desk.fills.kelly_usd).
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import hashlib
import importlib
import json
import os
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from types import ModuleType

from cold_start_usage import config
from cold_start_usage.storage import utcnow
from lab import books
from risk import limits as L
from risk import wall

from . import fills

TICKETS = config.REPO_DIR / "reports" / "desk.csv"
SETTLED = config.REPO_DIR / "reports" / "desk_settled.csv"
REFUSED = config.REPO_DIR / "reports" / "desk_refused.csv"
READS = Path(__file__).resolve().parent / "data" / "reads"
LOCK = Path(__file__).resolve().parent / ".lock"
PRICE_WINDOW_MIN = (5, 16)      # inside the wall's 5 to 45: priced once, on desk/clock.py's pass 15 minutes
                                # before tip, or the next pass if that one was missed
SETTLE_AFTER = timedelta(hours=2)
FMT = "%Y-%m-%d %H:%M:%S"

TICKET_FIELDS = ["id", "rule", "et_date", "game", "player", "key", "stat", "tip_utc", "price_read_utc",
                 "placed_utc", "read_file", "legs", "contracts", "cost_usd", "sized_usd"]
SETTLED_FIELDS = ["id", "pnl_usd", "settled_utc", "values"]
REFUSED_FIELDS = ["logged_utc", "id", "rule", "et_date", "game", "player", "stat", "reasons", "ticket"]


@dataclass
class Paths:
    tickets: Path = TICKETS
    settled: Path = SETTLED
    refused: Path = REFUSED
    reads: Path = READS
    lock: Path = LOCK
    kill: Path = L.KILL
    winners: Path = L.WINNERS


# ---- files: every table here is only ever appended to ----

def _rows(path: Path) -> list[dict]:
    if not Path(path).exists():
        return []
    with Path(path).open(newline="") as fh:
        return list(csv.DictReader(fh))


def _cell(v) -> str:
    return "" if v is None else v if isinstance(v, str) else json.dumps(v) if isinstance(v, (list, dict)) else str(v)


def _append(path: Path, fields: list[str], rows: list[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists() or path.stat().st_size == 0
    want = [{k: _cell(r.get(k)) for k in fields} for r in rows]
    with path.open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        if new:
            w.writeheader()
        w.writerows(want)
        fh.flush()
        os.fsync(fh.fileno())
    if _rows(path)[-len(want):] != want:
        raise SystemExit(f"read-back of {path} doesn't match what was written")


def desk(paths: Paths) -> tuple[list[dict], list[str]]:
    """The placed tickets, oldest first, each with pnl_usd and settled_utc once it has settled,
    and every problem that stops pricing."""
    tickets, settled = _rows(paths.tickets), _rows(paths.settled)
    problems = []
    for i, n in Counter(t.get("id") for t in tickets).items():
        if n > 1:
            problems.append(f"ticket {i!r} is on the desk {n} times")
    ids, done = {t.get("id") for t in tickets}, {}
    for s in settled:
        if s.get("id") not in ids:
            problems.append(f"a settlement names ticket {s.get('id')!r}, which isn't on the desk")
        elif s["id"] in done:
            problems.append(f"ticket {s['id']!r} is settled twice")
        done[s.get("id")] = s
    rows = []
    for t in tickets:
        s = done.get(t.get("id"), {})
        try:
            legs = json.loads(t.get("legs") or "")
        except ValueError:
            legs = None
        if not isinstance(legs, list) or not legs:
            problems.append(f"ticket {t.get('id')!r} has legs that can't be read")
        rows.append({**t, "legs": legs, "pnl_usd": s.get("pnl_usd", ""), "settled_utc": s.get("settled_utc", "")})
    return rows, problems + wall.standing(rows)["problems"]


def winning_rules(path: Path) -> tuple[list[tuple[str, ModuleType]], list[str]]:
    """The rules in winners.csv whose files still have the SHA-256 they passed with."""
    from lab import exam
    rules, problems = {}, []
    for row in _rows(path):
        rule = row.get("rule")
        if rule not in exam.RULES:
            problems.append(f"{rule} is in winners.csv, but lab.exam doesn't know its file, so it isn't traded")
            continue
        f = exam.module_path(rule)
        sha = hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else ""
        if sha != row.get("code_sha256"):
            rules.pop(rule, None)
            problems.append(f"{rule}'s file doesn't have the SHA-256 it passed with, so it isn't traded")
            continue
        rules[rule] = importlib.import_module(exam.RULES[rule]["module"])
    return sorted(rules.items()), problems


def ticket_id(rule: str, et_date: str, game: str, key: str, stat: str) -> str:
    who = json.dumps([rule, et_date, game, key, stat])
    return f"{rule}-{et_date}-{hashlib.sha256(who.encode()).hexdigest()[:10]}"


def read_path(paths: Paths, doc: dict) -> Path:
    away, home = doc["game"].split(" @ ")
    read = datetime.strptime(doc["read_utc"], FMT)
    return paths.reads / doc["et_date"] / f"{away}-{home}_{read:%H%M%S}.json.gz"


def priced(paths: Paths, g: tuple) -> bool:
    d, away, home = g
    return any((paths.reads / d.isoformat()).glob(f"{away}-{home}_*.json.gz"))


# ---- one ticket ----

def _legs(rt: dict, doc: dict) -> tuple[list[dict], str | None]:
    """The rule ticket's legs, each with its venue, ticker, side, fee rate and ask ladder."""
    if "legs" in rt:
        specs = rt["legs"]
    elif "yes_ticker" in rt:
        specs = [{"venue": rt.get("yes_venue"), "ticker": rt.get("yes_ticker"), "side": "YES"},
                 {"venue": rt.get("no_venue"), "ticker": rt.get("no_ticker"), "side": "NO"}]
    else:
        return [], "the rule's ticket has no legs"
    legs = []
    for s in specs or []:
        side = s.get("side")
        if side not in L.SIDES:
            return [], f"a leg's side is {side!r}, not YES or NO"
        venue, ticker = s.get("venue"), s.get("ticker")
        if not venue:
            best = fills.better_ask(doc, rt.get("key"), rt.get("stat"), s.get("threshold"), side,
                                    rt.get("contracts") or fills.COMPARE_AT)
            if not best:
                return [], f"neither venue can fill {side} {s.get('threshold')}+ {rt.get('stat')} for {rt.get('player')}"
            venue, ticker = best["venue"], best["ticker"]
        m = fills.market(doc, venue, ticker)
        if m is None:
            return [], f"{venue} {ticker} isn't in the read"
        legs.append({"venue": venue, "ticker": ticker, "side": side, "threshold": m.get("threshold"),
                     "fee_rate": m.get("fee_rate"), "ladder": m.get(side.lower()) or []})
    return (legs, None) if legs else ([], "the rule's ticket has no legs")


def _price(legs: list[dict], n: int) -> list[tuple[float, float]] | None:
    """Each leg's (worst ask, all-in cost per contract) for n contracts, or None if a book can't fill n."""
    out = []
    for g in legs:
        p = fills.fill_price(g["ladder"], n)
        if p is None or not 0 < p < 1:
            return None
        out.append((p, round(fills.all_in(g["venue"], p, n, g["fee_rate"]), 6)))
    return out


def _fit(legs: list[dict], upto: int, room: float, dearest: float) -> tuple[int, list | None]:
    """The most whole contracts, up to `upto`, that every book fills at no more than `dearest` per
    contract, fees included, and that cost no more than `room`."""
    for n in range(int(upto), 0, -1):
        q = _price(legs, n)
        if q is not None and sum(a for _, a in q) <= dearest + 1e-9 and round(n * sum(a for _, a in q), 2) <= room + 1e-6:
            return n, q
    return 0, None


def build(rule: str, module, rt: dict, doc: dict, read_file: str, rows: list[dict], source, clock, paths: Paths) -> tuple[dict, list[str]]:
    """One rule ticket as a desk ticket, and every reason it can't be placed (empty: place it)."""
    t = {"rule": rule, "et_date": doc["et_date"], "game": doc["game"], "player": rt.get("player", ""),
         "key": rt.get("key", ""), "stat": rt.get("stat", ""), "tip_utc": doc["tip_utc"], "read_file": read_file}
    t["id"] = ticket_id(rule, t["et_date"], t["game"], t["key"], t["stat"])
    legs, why = _legs(rt, doc)
    if why:
        return t, [f"engine: {why}"]
    if not rt.get("contracts") and "p_model" not in rt:
        return t, ["engine: the rule's ticket gives no size: contracts, or p_model and kept"]
    at = int(rt.get("contracts") or fills.COMPARE_AT)
    if at < 1:
        return t, [f"engine: the rule asks for {rt.get('contracts')!r} contracts, less than one whole contract"]
    q = _price(legs, at)
    if q is None:
        return t, [f"engine: the rule's own read can't fill its {at} contracts"]
    own = sum(a for _, a in q)
    limit = rt.get("max_cost", getattr(module, "MAX_COST", None))
    dearest = float(limit) if limit is not None else own
    if own > dearest + 1e-9:
        return t, [f"engine: the rule's own read costs ${own:.4f} a contract, over its ${dearest:.4f} limit"]
    if "p_model" in rt:
        if len(legs) != 1:
            return t, ["engine: quarter Kelly sizes one-leg tickets only"]
        t["sized_usd"] = round(fills.kelly_usd(float(rt["p_model"]), own, wall.standing(rows)["equity"], rt.get("kept")), 2)
        if t["sized_usd"] <= 0:
            return t, ["engine: quarter Kelly sizes it at $0, with no edge left once the model is pulled toward the price"]
        upto = int(min(sum(s for _, s in g["ladder"]) for g in legs))
    else:
        t["sized_usd"] = round(at * own, 2)
        upto = at
    try:
        read_at, fresh_books = source.quotes([(g["venue"], g["ticker"]) for g in legs], clock)
    except Exception as exc:              # a timeout here is a refusal on file, never a lost game
        return t, [f"engine: couldn't read the books again: {exc}"]
    fresh = [{**g, "ladder": (fresh_books.get((g["venue"], g["ticker"])) or {}).get(g["side"].lower()) or []} for g in legs]
    room = wall.room_usd(t, rows)
    n, q = _fit(fresh, upto, room, dearest)
    engine_why = []
    if n == 0:
        n, q = 1, _price(fresh, 1)
        if q is None or sum(a for _, a in q) > dearest + 1e-9:
            engine_why.append(f"engine: the books read again can't fill one contract at or under the rule's ${dearest:.4f} limit")
        else:
            engine_why.append(f"engine: ${room:,.2f} of room buys no whole contract at ${sum(a for _, a in q):.4f}")
    t["price_read_utc"] = f"{read_at:{FMT}}"
    t["legs"] = [{"venue": g["venue"], "ticker": g["ticker"], "side": g["side"], "threshold": g["threshold"],
                  "action": "buy", "ask": a[0], "price": a[1]} for g, a in zip(fresh, q or [(None, None)] * len(fresh))]
    t["contracts"] = n if q else 0
    t["cost_usd"] = round(n * sum(a for _, a in q), 2) if q else 0.0
    if engine_why and q is None:
        return t, engine_why
    return t, wall.check(t, rows, clock(), paths.kill, paths.winners) + engine_why


# ---- settling ----

def _when(x) -> datetime | None:
    try:
        return datetime.strptime(str(x), FMT)
    except ValueError:
        return None


def settle(rows: list[dict], source, clock, paths: Paths, out) -> bool:
    """Settle every open ticket whose markets have all settled. False if the results can't be read."""
    now = clock()
    due = [t for t in rows if not t.get("settled_utc") and (tip := _when(t.get("tip_utc"))) and now >= tip + SETTLE_AFTER
           and isinstance(t.get("legs"), list)]
    if not due:
        return True
    try:
        values = source.settlements({(g["venue"], g["ticker"]) for t in due for g in t["legs"]})
    except Exception as exc:                                   # a venue being down never stops pricing
        out(f"PROBLEM: couldn't read results to settle {len(due)} ticket(s): {exc}")
        return False
    new = []
    for t in due:
        vs = [values.get((g["venue"], g["ticker"])) for g in t["legs"]]
        if any(v is None for v in vs):
            continue
        pays = sum(v if g["side"] == "YES" else 1 - v for g, v in zip(t["legs"], vs))
        new.append({"id": t["id"], "pnl_usd": round(int(float(t["contracts"])) * pays - float(t["cost_usd"]), 2),
                    "settled_utc": f"{now:{FMT}}", "values": vs})
    if new:
        _append(paths.settled, SETTLED_FIELDS, new)
        out(f"Settled {len(new)} ticket(s): ${sum(r['pnl_usd'] for r in new):+,.2f}")
    return True


# ---- a pass ----

def run(source, clock=utcnow, paths: Paths | None = None, out=print) -> int:
    """One pass: settle, then price what's due. 0 if nothing went wrong, else 1."""
    paths = paths or Paths()
    paths.lock.parent.mkdir(parents=True, exist_ok=True)
    with open(paths.lock, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            out("Another pass of the engine is running, so this one stops.")
            return 0
        return _pass(source, clock, paths, out)


def _pass(source, clock, paths: Paths, out) -> int:
    rows, problems = desk(paths)
    ok = settle(rows, source, clock, paths, out) if not problems else True
    rows, problems = desk(paths)
    for p in problems:
        out(f"PROBLEM: {p}")
    if problems:
        out("Nothing is priced until that's fixed.")
        return 1
    if paths.kill.exists():
        out("risk/KILL is there, so the desk is stopped and nothing is priced.")
        return 0 if ok else 1
    rules, rule_problems = winning_rules(paths.winners)
    for p in rule_problems:
        out(f"PROBLEM: {p}")
    ok = ok and not rule_problems
    if not rules:
        out("No rule has passed every gate, so there is nothing to trade.")
        return 0 if ok else 1
    try:
        due = source.due(clock(), PRICE_WINDOW_MIN)
    except Exception as exc:
        out(f"PROBLEM: couldn't list the games: {exc}")
        return 1
    lo, hi = PRICE_WINDOW_MIN
    for g, tip in sorted(due.items()):
        start = clock()
        if priced(paths, g) or not lo <= (tip - start).total_seconds() / 60 <= hi:
            continue
        try:
            doc = source.read(g, tip, start)
        except Exception as exc:
            out(f"PROBLEM: couldn't read the books for {g[1]} @ {g[2]}: {exc}")
            ok = False
            continue
        f = books.save(doc, read_path(paths, doc))
        name = str(f.relative_to(config.REPO_DIR)) if f.is_relative_to(config.REPO_DIR) else f.name
        for rule, module in rules:
            try:
                found = module.tickets(doc)
            except Exception as exc:
                out(f"PROBLEM: {rule} failed on {doc['game']}: {exc}")
                ok = False
                continue
            placed = 0
            for rt in found:
                t, why = build(rule, module, rt, doc, name, rows, source, clock, paths)
                if why:
                    _append(paths.refused, REFUSED_FIELDS, [{**t, "logged_utc": f"{clock():{FMT}}", "reasons": "; ".join(why), "ticket": t}])
                    out(f"  refused {t['player']} {t['stat']}: {'; '.join(why)}")
                    ok = ok and not any(w.startswith("engine: couldn't read the books again") for w in why)
                    continue
                t["placed_utc"] = f"{clock():{FMT}}"
                _append(paths.tickets, TICKET_FIELDS, [t])
                rows.append({**t, "pnl_usd": "", "settled_utc": ""})
                placed += 1
                out(f"  placed {t['player']} {t['stat']}: {t['contracts']} at ${t['cost_usd'] / t['contracts']:.4f}, ${t['cost_usd']:,.2f}")
            out(f"{doc['game']}, {doc['minutes_before_tip']} minutes before tip: {rule} found {len(found)}, placed {placed}")
    return 0 if ok else 1


def _usd(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def status(paths: Paths | None = None, clock=utcnow, out=print) -> int:
    paths = paths or Paths()
    rows, problems = desk(paths)
    s, today = wall.standing(rows), wall.et_date(clock())
    eq, cut = s["equity"], s["cut"]
    done = [r for r in rows if r.get("settled_utc")]
    pnl = sum(_usd(r.get("pnl_usd")) for r in done)
    slate = sum(_usd(r.get("cost_usd")) for r in rows if r.get("et_date") == today)
    rules, rule_problems = winning_rules(paths.winners)
    out(f"Kill file: {'there, the desk is stopped' if paths.kill.exists() else 'not there'}")
    out(f"Bankroll ${eq:,.2f}, peak ${s['peak']:,.2f}, {s['below_peak']:.1%} below it; sizes times {cut:g}")
    out(f"{len(rows)} ticket{'' if len(rows) == 1 else 's'} placed, {len(done)} settled (${pnl:+,.2f}), "
        f"{len(rows) - len(done)} open; {len(_rows(paths.refused))} refused")
    out(f"Tonight's slate ({today}): ${slate:,.2f} of tickets; the slate cap is ${cut * L.SLATE_PCT * eq:,.2f}")
    out(f"Rules the desk trades: {', '.join(r for r, _ in rules) or 'none yet'}")
    for p in problems + rule_problems:
        out(f"PROBLEM: {p}")
    return 1 if problems or rule_problems else 0


class Live:
    """The venues, read with public GETs through the exam recorder's own code. No key."""

    def __init__(self, session=None):
        import requests

        from cold_start_usage import kalshi
        self.session = session or requests.Session()
        self.reader = kalshi.KalshiReader(self.session)
        self.k = None

    def due(self, now: datetime, window) -> dict:
        self.k = books.listing(self.reader)
        return books.due_games(self.k, now, window)

    def read(self, g, tip: datetime, now: datetime) -> dict:
        return books.read_game(g, tip, self.k, self.reader, self.session, now)

    def quotes(self, pairs: list[tuple[str, str]], clock) -> tuple[datetime, dict]:
        """The ask ladders of just these markets, stamped before the first GET."""
        from cold_start_usage import polymarket_us
        stamp, out = clock(), {}
        kalshi_tickers = [t for v, t in pairs if v == "kalshi"]
        if kalshi_tickers:
            for t, b in self.reader.orderbooks(kalshi_tickers).items():
                out[("kalshi", t)] = {"yes": books._ladder(b.get("YES")), "no": books._ladder(b.get("NO"))}
        for v, t in pairs:
            if v == polymarket_us.VENUE:
                b = polymarket_us.book(t, self.session)
                out[(v, t)] = {"yes": books._ladder(b.get("YES")), "no": books._ladder(b.get("NO"))}
        return stamp, out

    def settlements(self, pairs: set[tuple[str, str]]) -> dict:
        from lab import exam
        have = exam.fetch_settlements(set(pairs))
        return {p: have[p] for p in pairs if p in have}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args(argv)
    return status() if a.status else run(Live())


if __name__ == "__main__":
    sys.exit(main())
