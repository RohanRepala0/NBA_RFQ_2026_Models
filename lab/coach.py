"""The Coach: one lesson a night from closed paper tickets, and one challenger on Sundays.

python -m lab.coach                    tonight's autopsy: tickets closed and trials logged since the last lesson
python -m lab.coach --lesson TEXT --evidence WHERE    add tonight's one lesson to reports/lessons.md
python -m lab.coach --week             Sunday: the week's lessons, the champion, and every rule's exam status
python -m lab.coach --promote RULE     the four promotion tests for a scored rule, logged once to promotions.csv

A lesson is a lead, not a result. It becomes a rule only as a challenger: a new file in
lab/strategies/, registered like any rule, whose exam starts the day after registration
(lab.exam.exam_start), so nothing the Coach saw can be in it. A challenger replaces the champion
only if all four tests pass:
  1. the Skeptic ACCEPTED its exam;
  2. its exam t-stat clears the luck bar the Skeptic judged it at;
  3. the t-stat of its daily gain over the champion, on the same exam games, is above 2;
  4. its worst drawdown on those games is within 1.2x the champion's.
With no champion yet, tests 3 and 4 don't apply, and a rule that passes 1 and 2 becomes the first.
Plain code: no AI calls, no order code. --promote reads settlements through lab.exam (public GETs, cached).
"""
from __future__ import annotations

import argparse
import csv
import math
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from cold_start_usage import config
from cold_start_usage.schedule import et_date
from cold_start_usage.storage import utcnow

from . import books, exam, skeptic, trials

LEDGER = config.REPO_DIR / "bets" / "ledger.csv"     # the daily job's graded paper tickets
SOURCES = [LEDGER]                                    # page 08 adds the paper engine's ticket log
LESSONS = skeptic.LESSONS
PROMOTIONS = skeptic.PROMOTIONS
PROMO_COLUMNS = ["decided_utc", "rule", "exam_trial", "champion_before", "skeptic", "t_stat", "luck_bar",
                 "gain_t", "drawdown_usd", "champion_drawdown_usd", "result", "evidence"]
MIN_GAIN_T = 2.0
DRAWDOWN_X = 1.2
MIN_SLICE = 20                    # smaller groups are printed but marked as too few to read
SETTLED = ("won", "lost", "fair price")
HEADER = ("# Lessons\n\nOne a night from the Coach, from paper tickets that have closed. A lesson is a lead, "
          "not a result: it becomes a rule only as a challenger that takes the exam. Entries are added, never "
          "edited.\n")
CURSOR = re.compile(r"<!-- coach: tickets=(\S+) trials=(\d+) verdicts=(\d+) -->")


# --- the nightly autopsy ---------------------------------------------------------------------
def closed(sources: list[Path] | None = None, after: date | None = None) -> pd.DataFrame:
    """Settled tickets from every source, after `after` (a game date, US Eastern)."""
    frames = []
    for path in sources or SOURCES:
        if path.exists():
            t = pd.read_csv(path, dtype=str, keep_default_na=False)
            t["source"] = path.name
            frames.append(t)
    if not frames:
        return pd.DataFrame()
    t = pd.concat(frames, ignore_index=True)
    t = t[t.outcome.isin(SETTLED)].copy()
    for c in ("cost", "p_blend", "p_market", "settlement_value", "pnl_suggested_usd", "suggested_stake_usd", "clv"):
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t["date"] = pd.to_datetime(t.date_et).dt.date
    if after:
        t = t[t.date > after]
    t["value"] = t.settlement_value.where(t.side == "YES", 1 - t.settlement_value)
    t["price_band"] = pd.cut(t.cost, [0, 0.35, 0.65, 1.0], labels=["under 35c", "35c to 65c", "over 65c"]).astype(str)
    t["edge_band"] = pd.cut(t.p_blend - t.cost, [-1, 0.05, 0.10, 1], labels=["under 5 pts", "5 to 10 pts", "10+ pts"]).astype(str)
    return t.reset_index(drop=True)


def _row(label: str, g: pd.DataFrame) -> dict:
    var = float((g.p_blend * (1 - g.p_blend)).sum())
    won, expected = float(g.value.sum()), float(g.p_blend.sum())
    staked = float(g.suggested_stake_usd.fillna(0).sum())
    pnl = float(g.pnl_suggested_usd.fillna(0).sum())
    clv = g.clv.dropna()
    return {"group": label, "tickets": len(g), "won": round(won, 2), "expected": round(expected, 2),
            "books": round(float(g.p_market.sum()), 2), "price": round(float(g.cost.sum()), 2),
            "z": round((won - expected) / math.sqrt(var), 2) if var > 0 else None,
            "staked": round(staked, 2), "pnl": round(pnl, 2), "yield_pct": round(100 * pnl / staked, 1) if staked else None,
            "avg_clv": round(float(clv.mean()), 3) if len(clv) else None, "few": len(g) < MIN_SLICE}


def slices(t: pd.DataFrame) -> list[dict]:
    """All tickets, then one row per stat, venue, side, checkpoint, price band and edge band.
    Three forecasts of the wins: expected (the model's p_blend), books (our no-vig sportsbook
    consensus, p_market) and price (the all-in cost paid). z is won minus expected over its
    standard deviation if the model's probabilities were right."""
    if t.empty:
        return []
    out = [_row("all", t)]
    for col in ("stat", "venue", "side", "checkpoint", "price_band", "edge_band"):
        for k, g in t.groupby(col):
            out.append(_row(f"{col.replace('_', ' ')}: {k}", g))
    return out


def edge_kept(r: dict) -> float | None:
    """(won - price) / (expected - price): how much of the model's edge over the price paid held up."""
    gap = r["expected"] - r["price"]
    return None if gap <= 0 else round((r["won"] - r["price"]) / gap, 2)


def cursor(path: Path | None = None) -> dict:
    """What the last lesson had read: tickets through a game date, and how many trials and verdicts."""
    path = path or LESSONS
    found = CURSOR.findall(path.read_text()) if path.exists() else []
    if not found:
        return {"tickets": None, "trials": 0, "verdicts": 0}
    d, n_t, n_v = found[-1]
    return {"tickets": None if d == "none" else date.fromisoformat(d), "trials": int(n_t), "verdicts": int(n_v)}


def _verdicts() -> list[dict]:
    if not skeptic.VERDICTS.exists():
        return []
    with skeptic.VERDICTS.open(newline="") as fh:
        return list(csv.DictReader(fh))


def autopsy(sources: list[Path] | None = None, lessons: Path | None = None) -> dict:
    c = cursor(lessons)
    t = closed(sources, c["tickets"])
    tr, vs = trials.rows(), _verdicts()
    return {"since": c, "tickets": t, "slices": slices(t), "new_trials": tr[c["trials"]:], "new_verdicts": vs[c["verdicts"]:],
            "through": {"tickets": max(t.date) if len(t) else c["tickets"], "trials": len(tr), "verdicts": len(vs)}}


def _fmt(v) -> str:
    return "" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:g}" if isinstance(v, float) else str(v)


def print_autopsy(a: dict) -> None:
    c = a["since"]
    print(f"Since the last lesson: tickets after {c['tickets'] or 'the start'}, trials after row {c['trials']}, "
          f"verdicts after row {c['verdicts']}.\n")
    t = a["tickets"]
    if t.empty:
        print("No paper tickets have closed since the last lesson.\n")
    else:
        print(f"{len(t)} closed tickets, games {min(t.date)} to {max(t.date)}, from {', '.join(sorted(t.source.unique()))}.")
        print(f"Groups under {MIN_SLICE} tickets are marked: too few to read.\n")
        cols = ["group", "tickets", "won", "expected", "books", "price", "z", "staked", "pnl", "yield_pct", "avg_clv"]
        print("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols))
        for r in a["slices"]:
            print("| " + " | ".join(_fmt(r[k]) + (" (too few)" if k == "group" and r["few"] else "") for k in cols) + " |")
        a0 = a["slices"][0]
        kept = edge_kept(a0)
        print(f"\nAgainst the price paid: the model expected {a0['expected']:g} wins, the price {a0['price']:g}, and "
              f"{a0['won']:g} came in. Share of the model's edge over the price that held up: "
              + ("n/a (no edge over the price)" if kept is None else f"{kept:.2f}")
              + " (1 means the model was right, 0 the price, below 0 worse than the price).\n")
    print(f"{len(a['new_trials'])} trials logged since the last lesson"
          + (": " + ", ".join(f"{r['trial_id']} {r['rule']} {r['stage']} {r['result']}" for r in a["new_trials"]) if a["new_trials"] else "."))
    print(f"{len(a['new_verdicts'])} verdicts since the last lesson"
          + (": " + ", ".join(f"{v['trial_id']} {v['verdict']}" for v in a["new_verdicts"]) if a["new_verdicts"] else "."))


def add_lesson(text: str, evidence: str, now: datetime, a: dict | None = None, path: Path | None = None) -> str:
    """Tonight's one lesson. A second one for the same night (US Eastern) is refused."""
    path = path or LESSONS
    if not text.strip() or not evidence.strip():
        raise SystemExit("a lesson needs its text and the evidence it rests on (a command's output or a file and line)")
    night = et_date(now.replace(tzinfo=None))
    body = path.read_text() if path.exists() else HEADER
    if f"\n## {night}\n" in body:
        raise SystemExit(f"there's already a lesson for {night}: one a night")
    a = a or autopsy()
    th = a["through"]
    entry = (f"\n## {night}\n\n{text.strip()}\n\nEvidence: {evidence.strip()}\n"
             f"<!-- coach: tickets={th['tickets'] or 'none'} trials={th['trials']} verdicts={th['verdicts']} -->\n")
    path.write_text(body + entry)
    return entry


# --- the champion and the promotion tests ---------------------------------------------------
def promotions(path: Path | None = None) -> list[dict]:
    path = path or PROMOTIONS
    if not path.exists():
        return []
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def champion(path: Path | None = None) -> str | None:
    """The rule the paper engine trades: the last one promoted, or none yet."""
    won = [r for r in promotions(path) if r["result"] in ("promoted", "first champion")]
    return won[-1]["rule"] if won else None


def daily(graded: pd.DataFrame, days: list[str]) -> pd.Series:
    """P&L per exam day, every day in `days` (0 where the rule found nothing)."""
    s = graded.groupby("et_date").pnl.sum() if len(graded) else pd.Series(dtype=float)
    return s.reindex(days, fill_value=0.0).astype(float)


def worst_drawdown(pnl_by_day: pd.Series) -> float:
    """The largest fall in running P&L from its high, in dollars, counting from 0."""
    eq = pnl_by_day.cumsum()
    peak = eq.cummax().clip(lower=0)
    return float((peak - eq).max()) if len(eq) else 0.0


def gain_t(ch: pd.Series, cp: pd.Series) -> float:
    d = ch - cp
    if len(d) < 2:
        return float("nan")
    sd = float(d.std(ddof=1))
    return math.inf if sd == 0 and d.mean() > 0 else float("nan") if sd == 0 else float(d.mean() / (sd / math.sqrt(len(d))))


def tests(accepted: bool, t: float, bar: float, ch: pd.Series | None = None, cp: pd.Series | None = None) -> dict:
    """The four tests. `cp` is None when there's no champion: tests 3 and 4 then don't apply."""
    out = {"skeptic": accepted, "luck_bar": t == t and t >= bar}
    if cp is None:
        out.update(gain=None, drawdown=None, gain_t=None, dd=None, champion_dd=None)
    else:
        g, dd, cdd = gain_t(ch, cp), worst_drawdown(ch), worst_drawdown(cp)
        out.update(gain=g == g and g > MIN_GAIN_T, drawdown=dd <= DRAWDOWN_X * cdd, gain_t=g, dd=dd, champion_dd=cdd)
    applicable = [v for k, v in out.items() if k in ("skeptic", "luck_bar", "gain", "drawdown") and v is not None]
    out["result"] = ("first champion" if cp is None else "promoted") if all(applicable) else "not promoted"
    return out


def _exam_row(rule: str) -> tuple[dict, int]:
    for line, r in enumerate(trials.rows(), start=2):
        if r["rule"] == rule and r["stage"] == "exam":
            return r, line
    raise SystemExit(f"{rule} has no scored exam in reports/trials.csv: promotion comes after the exam and the Skeptic")


def _graded_on(rule: str, games: list[Path]) -> pd.DataFrame:
    found = exam.run(rule, games)
    if found.empty:
        return found
    pairs = set(zip(found.yes_venue, found.yes_ticker)) | set(zip(found.no_venue, found.no_ticker))
    return exam.grade(found, exam.fetch_settlements(pairs))


def promote(rule: str, now: datetime) -> dict:
    """Run the four tests once for a scored, judged rule and log the result."""
    if any(r["rule"] == rule for r in promotions()):
        raise SystemExit(f"{rule} was already decided in reports/promotions.csv: each rule is decided once")
    row, line = _exam_row(rule)
    vs = [v for v in _verdicts() if v["trial_id"] == row["trial_id"]]
    if not vs:
        raise SystemExit(f"{row['trial_id']} has no verdict yet: the Skeptic judges before the Coach promotes")
    accepted = vs[-1]["verdict"] == "ACCEPTED" and not any(v["verdict"] == "REJECTED" for v in vs)
    t = float(row["t_stat"]) if row["t_stat"] else float("nan")
    bar = float(vs[-1]["luck_bar"])
    champ = champion()
    if champ == rule:
        raise SystemExit(f"{rule} is already the champion")
    ch = cp = None
    if champ:
        # the same games the rule's exam was scored on: its window, up to the night it was scored
        scored = et_date(datetime.strptime(row["logged_utc"], "%Y-%m-%d %H:%M:%S"))
        games = [p for p in books.one_per_game(books.reads(start=exam.exam_start(rule))) if date.fromisoformat(p.parent.name) <= scored]
        days = sorted({books.load(p)["et_date"] for p in games})
        reg = exam.registration(champ)
        if not reg or reg["code_sha256"] != trials.sha256(exam.module_path(champ)):
            raise SystemExit(f"the champion {champ}'s file doesn't match its registration")
        ch, cp = daily(_graded_on(rule, games), days), daily(_graded_on(champ, games), days)
    r = tests(accepted, t, bar, ch, cp)
    out = {"decided_utc": f"{now:%Y-%m-%d %H:%M:%S}", "rule": rule, "exam_trial": row["trial_id"], "champion_before": champ or "none",
           "skeptic": vs[-1]["verdict"] if accepted else "REJECTED", "t_stat": row["t_stat"], "luck_bar": vs[-1]["luck_bar"],
           "gain_t": "" if r["gain_t"] is None else f"{r['gain_t']:.2f}",
           "drawdown_usd": "" if r["dd"] is None else f"{r['dd']:.2f}",
           "champion_drawdown_usd": "" if r["champion_dd"] is None else f"{r['champion_dd']:.2f}",
           "result": r["result"], "evidence": f"reports/trials.csv:{line}; reports/verdicts.csv ({row['trial_id']})"}
    skeptic._append([out], PROMOTIONS, PROMO_COLUMNS)
    return out


# --- Sunday ---------------------------------------------------------------------------------
def week(now: datetime, path: Path | None = None) -> dict:
    path = path or LESSONS
    night = et_date(now.replace(tzinfo=None))
    body = path.read_text() if path.exists() else ""
    entries = re.findall(r"\n## (\d{4}-\d{2}-\d{2})\n\n(.*?)\n\nEvidence:", body, flags=re.S)
    recent = [(d, txt) for d, txt in entries if night - timedelta(days=6) <= date.fromisoformat(d) <= night]
    return {"night": night, "lessons": recent, "champion": champion(), "rules": [exam.status(r, now) for r in exam.RULES],
            "decided": promotions()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lesson", default="")
    ap.add_argument("--evidence", default="")
    ap.add_argument("--week", action="store_true")
    ap.add_argument("--promote", metavar="RULE")
    a = ap.parse_args()
    now = utcnow()
    if a.promote:
        print(promote(a.promote, now))
        return 0
    if a.week:
        w = week(now)
        n = len(w["lessons"])
        print(f"Week to {w['night']}: {n} lesson{'' if n == 1 else 's'}; champion: {w['champion'] or 'none yet'}\n")
        for d, txt in w["lessons"]:
            print(f"- {d}: {txt}")
        print()
        for s in w["rules"]:
            print(s)
        for r in w["decided"]:
            print(f"decided {r['decided_utc']}: {r['rule']} {r['result']} (champion before: {r['champion_before']})")
        return 0
    if a.lesson or a.evidence:
        print(add_lesson(a.lesson, a.evidence, now))
        return 0
    print_autopsy(autopsy())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
