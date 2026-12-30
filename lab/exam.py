"""The exam: each registered rule runs once on games it has never seen, costs included.

python -m lab.exam              every trial so far, then each rule's exam status (counts only)
python -m lab.exam --score R1   score R1's exam once, after its registered end

Before its end, the status shows how many games were recorded and how many tickets the rule
found, never their results, so nothing about the exam can leak into a rule. A rule's file must
match the SHA-256 in its exam registration, and an exam is scored once: a second --score is
refused, and so is a changed file.
"""
from __future__ import annotations

import argparse
import csv
import importlib
import math
import random
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from cold_start_usage import config
from cold_start_usage.schedule import et_date
from cold_start_usage.storage import utcnow

from . import books, trials

EXAM_START = date(2026, 12, 26)
RULES = {"R1": {"module": "lab.strategies.r1_cross_venue_arb", "end_tickets": 100, "end_date": date(2027, 3, 31),
                "practice": "none: the desk can reach no Polymarket US price history, and the rule has no setting to tune"}}
SETTLEMENTS = Path(__file__).resolve().parent / "data" / "exam" / "settlements.csv"


def module_path(rule: str) -> Path:
    return config.REPO_DIR / (RULES[rule]["module"].replace(".", "/") + ".py")


def registration(rule: str, path: Path | None = None) -> dict | None:
    regs = [r for r in trials.rows(path) if r["rule"] == rule and r["stage"] == "exam-registered"]
    return regs[-1] if regs else None


def exam_start(rule: str, path: Path | None = None) -> date:
    """The first game date of a rule's exam: the day after its registration (US Eastern), never before
    EXAM_START. Read from the registration row, which can't be edited, so a rule is examined only on
    games that were unplayed when it was written: nothing a practice run, a graded ticket or a
    lesson showed can be in its exam. R1, registered on Dec 25, starts on Dec 26."""
    reg = registration(rule, path)
    if not reg:
        return EXAM_START
    try:
        logged = datetime.strptime(reg["logged_utc"], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        raise SystemExit(f"{rule}'s registration {reg['trial_id']} has no time logged, so its exam has no start") from None
    return max(EXAM_START, et_date(logged) + timedelta(days=1))


def already_scored(rule: str, path: Path | None = None) -> bool:
    return any(r["rule"] == rule and r["stage"] == "exam" for r in trials.rows(path))


def run(rule: str, paths: list[Path]) -> pd.DataFrame:
    """The rule's tickets on each game's read closest to 15 minutes before tip."""
    mod = importlib.import_module(RULES[rule]["module"])
    rows = []
    for p in books.one_per_game(paths):
        doc = books.load(p)
        for t in mod.tickets(doc):
            sync = [books.out_of_sync(doc, *leg) for leg in books.ticket_legs(t)]
            rows.append({**t, "et_date": doc["et_date"], "game": doc["game"], "read_utc": doc["read_utc"],
                         "minutes_before_tip": doc["minutes_before_tip"], "read_file": p.name,
                         "out_of_sync": True if True in sync else (None if None in sync else False)})
    return pd.DataFrame(rows)


def _cached_settlements() -> dict[tuple[str, str], float]:
    if not SETTLEMENTS.exists():
        return {}
    with SETTLEMENTS.open(newline="") as fh:
        return {(r["venue"], r["ticker"]): float(r["yes_value"]) for r in csv.DictReader(fh)}


def fetch_settlements(pairs: set[tuple[str, str]]) -> dict[tuple[str, str], float]:
    """YES settlement values (1, 0 or a fair price), cached append-only in settlements.csv."""
    import requests

    from cold_start_usage import kalshi, polymarket_us
    have = _cached_settlements()
    session = requests.Session()
    reader = kalshi.KalshiReader(session)
    new = []
    for venue, ticker in sorted(pairs - set(have)):
        value = None
        if venue == "kalshi":
            m = reader.market(ticker)
            if m.get("status") in ("finalized", "settled", "determined"):
                value = {"yes": 1.0, "no": 0.0}.get(m.get("result"))
                if value is None and m.get("settlement_value_dollars") not in (None, ""):
                    value = float(m["settlement_value_dollars"])
        elif venue == polymarket_us.VENUE:
            value = polymarket_us.settlement(ticker, session)
        if value is not None:
            have[(venue, ticker)] = value
            new.append({"venue": venue, "ticker": ticker, "yes_value": value, "fetched_utc": f"{utcnow():%Y-%m-%d %H:%M:%S}"})
    if new:
        first = not SETTLEMENTS.exists()
        with SETTLEMENTS.open("a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["venue", "ticker", "yes_value", "fetched_utc"])
            if first:
                w.writeheader()
            w.writerows(new)
    return have


def grade(tickets: pd.DataFrame, values: dict[tuple[str, str], float]) -> pd.DataFrame:
    """P&L per ticket after costs. Tickets whose legs haven't settled are left out and counted."""
    df = tickets.copy()
    df["yes_value"] = pd.to_numeric(pd.Series([values.get((v, t)) for v, t in zip(df.yes_venue, df.yes_ticker)],
                                              index=df.index, dtype="object"), errors="coerce")
    df["no_market_yes_value"] = pd.to_numeric(pd.Series([values.get((v, t)) for v, t in zip(df.no_venue, df.no_ticker)],
                                                        index=df.index, dtype="object"), errors="coerce")
    df = df.dropna(subset=["yes_value", "no_market_yes_value"])
    df["payoff"] = df.yes_value + (1 - df.no_market_yes_value)
    df["pnl"] = (df.contracts * (df.payoff - df.cost_per_pair)).round(2)
    df["ret"] = (df.payoff - df.cost_per_pair) / df.cost_per_pair
    return df.sort_values(["read_utc", "player", "stat"], ignore_index=True)


def roi(df: pd.DataFrame) -> float:
    return float(df.pnl.sum() / df.staked.sum()) if len(df) and df.staked.sum() else float("nan")


def stats(df: pd.DataFrame, draws: int = 2000, seed: int = 7) -> dict:
    n = len(df)
    out = {"trades": n, "staked": round(float(df.staked.sum()), 2), "pnl": round(float(df.pnl.sum()), 2), "roi": roi(df)}
    sd = float(df.ret.std(ddof=1)) if n > 1 else float("nan")
    out["t_stat"] = (math.inf if sd == 0 else float(df.ret.mean() / (sd / math.sqrt(n)))) if n > 1 else float("nan")
    half = n // 2
    out["halves"] = (roi(df.iloc[:half]), roi(df.iloc[half:]))
    slates = sorted(df.et_date.unique())
    rng = random.Random(seed)
    by = {d: g for d, g in df.groupby("et_date")}
    sims = []
    for _ in range(draws if len(slates) > 1 else 0):
        pick = pd.concat([by[rng.choice(slates)] for _ in slates])
        sims.append(roi(pick))
    sims.sort()
    out["range_95"] = (sims[int(0.025 * len(sims))], sims[int(0.975 * len(sims)) - 1]) if sims else (float("nan"),) * 2
    return out


def _pct(x: float) -> str:
    return "" if x != x else f"{100 * x:+.1f}%"


def status(rule: str, now: datetime) -> dict:
    reg = registration(rule)
    spec = RULES[rule]
    path = module_path(rule)
    games = books.one_per_game(books.reads(start=exam_start(rule)))
    found = run(rule, games) if games else pd.DataFrame()
    ended = len(found) >= spec["end_tickets"] or now.date() > spec["end_date"]
    return {"rule": rule, "practice": spec.get("practice", ""), "registered": reg["trial_id"] if reg else None,
            "file_matches_registration": bool(reg) and reg["code_sha256"] == trials.sha256(path),
            "exam_from": str(exam_start(rule)), "games_recorded": len(games), "tickets_so_far": len(found),
            "ends": f"{spec['end_tickets']} tickets or {spec['end_date']}", "ended": ended,
            "out_of_sync": int((found.out_of_sync == True).sum()) if len(found) else 0,   # noqa: E712
            "no_snapshot": int(found.out_of_sync.isna().sum()) if len(found) else 0,
            "scored": already_scored(rule), "data_faults": len(_audit().read_faults(books.reads(start=exam_start(rule)))[1])}


def _audit():
    from . import audit                      # lab.audit imports this module
    return audit


def _clean_or_stop(rule: str, faults: list[str]) -> None:
    if faults:
        raise SystemExit(f"{rule}'s exam data has {len(faults)} fault{'s' if len(faults) > 1 else ''}, so it isn't "
                         f"scored: an exam is taken once. Tell Rohan, and see python -m lab.audit. First: {faults[0]}")


def score(rule: str, now: datetime) -> dict:
    s = status(rule, now)
    if not s["registered"]:
        raise SystemExit(f"{rule} has no exam registration in reports/trials.csv")
    if not s["file_matches_registration"]:
        raise SystemExit(f"{module_path(rule).name} changed since its registration: that's a new rule and a new trial")
    if s["scored"]:
        raise SystemExit(f"{rule}'s exam was already scored; an exam is never retaken")
    if not s["ended"]:
        raise SystemExit(f"{rule}'s exam ends at {s['ends']}; it has {s['tickets_so_far']} tickets so far")
    _clean_or_stop(rule, _audit().read_faults(books.reads(start=exam_start(rule)))[1])
    found = run(rule, books.one_per_game(books.reads(start=exam_start(rule))))
    pairs = set(zip(found.yes_venue, found.yes_ticker)) | set(zip(found.no_venue, found.no_ticker))
    values = fetch_settlements(pairs)
    _clean_or_stop(rule, _audit().exam_faults(exam_start(rule)))
    graded = grade(found, values)
    st = stats(graded)
    lo, hi = st["range_95"]
    row = trials.append({
        "logged_utc": f"{now:%Y-%m-%d %H:%M:%S}", "rule": rule, "variant": "as registered", "stage": "exam",
        "data": f"{s['games_recorded']} games from {s['exam_from']}, read closest to 15 minutes before tip",
        "trades": st["trades"], "roi_after_costs": _pct(st["roi"]), "range_95": f"{_pct(lo)} to {_pct(hi)}",
        "t_stat": "inf" if st["t_stat"] == math.inf else f"{st['t_stat']:.2f}",
        "halves": f"{_pct(st['halves'][0])} / {_pct(st['halves'][1])}",
        "result": "scored; verdict is the Skeptic's", "code": str(module_path(rule).relative_to(config.REPO_DIR)),
        "code_sha256": trials.sha256(module_path(rule)),
        "notes": score_notes(found, graded, books.reads(start=exam_start(rule)))})
    return row


def score_notes(found: pd.DataFrame, graded: pd.DataFrame, paths: list[Path]) -> str:
    """Unsettled tickets left out, tickets on out-of-sync prices, and the closing move (lab.closing)."""
    from . import closing
    notes = []
    if len(found) > len(graded):
        notes.append(f"{len(found) - len(graded)} tickets not yet settled were left out")
    if len(found) and (found.out_of_sync == True).any():   # noqa: E712
        notes.append(f"{int((found.out_of_sync == True).sum())} tickets on a Polymarket US price that moved during the read")  # noqa: E712
    moves = closing.ticket_moves(found.to_dict("records"), paths) if len(found) else []
    if moves:
        notes.append(f"closing move {sum(moves) / len(moves):+.2f}c a contract over {len(moves)} tickets with a later read")
    return "; ".join(notes)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--score", metavar="RULE")
    a = ap.parse_args()
    now = utcnow()
    if a.score:
        print(score(a.score, now))
        return 0
    rows = trials.rows()
    print(f"{len(rows)} trials so far\n")
    print("| id | rule | variant | stage | trades | after costs | 95% range | result |")
    print("|---|---|---|---|---:|---:|---|---|")
    for r in rows:
        print(f"| {r['trial_id']} | {r['rule']} | {r['variant']} | {r['stage']} | {r['trades']} | "
              f"{r['roi_after_costs']} | {r['range_95']} | {r['result']} |")
    print()
    for rule in RULES:
        print(status(rule, now))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
