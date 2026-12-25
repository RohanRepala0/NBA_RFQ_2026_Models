"""Gap-size check: do our numbers beat Kalshi more often when they disagree with it more?

Reads the replay's rung rows (data/replay/rows.pkl: Kalshi bid and ask 15 minutes before
tip, our model's P(YES) and the settlement) and the cached box scores. For each signal it
takes the side the signal favours, buys at the ask with the Kalshi fee, and groups the
bets by how far the signal was from Kalshi's midpoint. A signal worth anything wins more
often than the price says, most of all where the gap is biggest.

Signals checked: the projection model, the L10 hit rate at the rung's line, and the prop
page's own rule (top 10 overs and top 10 unders per slate by L10). The 95% ranges resample
whole slates, since rungs on one slate move together.

    python -m cold_start_usage.gapcheck            # prints markdown tables
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import config, fees
from . import propdash as pdh

ROWS = config.DATA_DIR / "replay" / "rows.pkl"
MODEL_EDGES = [0, 5, 10, 15, 101]       # points between signal and Kalshi's midpoint
HIT_EDGES = [0, 10, 20, 30, 101]        # hit rates move in steps of 10 points over 10 games
PAGE_TOP = 10
PAGE_MAX_COST = 250 / 350               # -250, the page's price floor


def rungs(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per rung (the YES row), priced 5-95 cents, with all-in costs for both sides."""
    y = rows[rows.side == "YES"].dropna(subset=["bid", "ask", "p_model"]).copy()
    y["mid"] = (y.bid + y.ask) / 2
    y = y[(y.mid >= 0.05) & (y.mid <= 0.95)].copy()
    y["cost_yes"] = [fees.all_in_cost("kalshi", a) for a in y.ask]
    y["cost_no"] = [fees.all_in_cost("kalshi", 1 - b) for b in y.bid]
    y["pg"] = y.event_id + "|" + y.player_id + "|" + y.stat
    return y


def main_rung(df: pd.DataFrame) -> pd.DataFrame:
    """The rung priced nearest 50 cents for each player, game and stat: the main line's stand-in."""
    return df.loc[(df.mid - 0.5).abs().groupby(df.pg).idxmin()]


def pick(df: pd.DataFrame, p_yes: str) -> pd.DataFrame:
    yes = df[p_yes] > df.mid
    out = pd.DataFrame({
        "date": df.date, "pg": df.pg, "side": np.where(yes, "over", "under"),
        "said": np.where(yes, df[p_yes], 1 - df[p_yes]),
        "market": np.where(yes, df.mid, 1 - df.mid),
        "cost": np.where(yes, df.cost_yes, df.cost_no),
        "won": np.where(yes, df.settle_yes, 1 - df.settle_yes),
        "gap": (df[p_yes] - df.mid).abs() * 100})
    return out


def roi(d: pd.DataFrame) -> float:
    return d.won.sum() / d.cost.sum() - 1


def slate_range(d: pd.DataFrame, n: int = 2000, seed: int = 7) -> tuple[float, float]:
    """95% range of ROI, resampling whole slates."""
    per = d.groupby("date").agg(won=("won", "sum"), cost=("cost", "sum")).to_numpy()
    rng = np.random.default_rng(seed)
    draws = per[rng.integers(0, len(per), (n, len(per)))].sum(axis=1)
    s = draws[:, 0] / draws[:, 1] - 1
    lo, hi = np.percentile(s, [2.5, 97.5])
    return float(lo), float(hi)


def by_gap(d: pd.DataFrame, edges: list[int]) -> pd.DataFrame:
    d = d.assign(bucket=pd.cut(d.gap, edges, right=False))
    out = []
    for b, g in d.groupby("bucket", observed=True):
        lo, hi = slate_range(g)
        out.append({"Gap (points)": f"{b.left:g} to {b.right:g}" if b.right < 100 else f"{b.left:g}+",
                    "Bets": len(g), "Signal said": f"{100 * g.said.mean():.1f}%",
                    "Kalshi said": f"{100 * g.market.mean():.1f}%", "Won": f"{100 * g.won.mean():.1f}%",
                    "ROI after fees": f"{100 * roi(g):+.1f}%", "95% range": f"{100 * lo:+.0f}% to {100 * hi:+.0f}%"})
    return pd.DataFrame(out)


def with_hit_rates(y: pd.DataFrame, logs: pd.DataFrame) -> pd.DataFrame:
    """L5, L10 and L20 hit rates at each rung's line, from games played before that slate;
    rungs whose player has fewer than 10 earlier games are dropped (the page's rule)."""
    logs = logs.assign(d=pd.to_datetime(logs.date).dt.date)
    y = y.assign(gd=pd.to_datetime(y.date).dt.date)
    keep, rates = [], []
    for gd, grp in y.groupby("gd"):
        hist = {pid: g for pid, g in logs[logs.d < gd].groupby("player_id")}
        for idx, r in grp.iterrows():
            g = hist.get(r.player_id)
            vals = [] if g is None else g[r.stat].dropna().tolist()[::-1]
            if len(vals) < 10:
                continue
            keep.append(idx)
            rates.append([np.mean([v > r.line for v in vals[:n]]) for n in (5, 10, 20)])
    h = y.loc[keep].copy()
    h[["hr5", "hr10", "hr20"]] = rates
    return h


def page_rule(h: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(every main-line candidate, the page's picks): both sides of each main rung priced -250 or
    better; per slate, the top 10 overs and top 10 unders by L10, then L20, then L5."""
    m = main_rung(h)
    sides = []
    for side in ("over", "under"):
        o = side == "over"
        c = m.assign(side=side,
                     h10=m.hr10 if o else 1 - m.hr10, h20=m.hr20 if o else 1 - m.hr20, h5=m.hr5 if o else 1 - m.hr5,
                     cost=m.cost_yes if o else m.cost_no, other_cost=m.cost_no if o else m.cost_yes,
                     market=m.mid if o else 1 - m.mid, won=m.settle_yes if o else 1 - m.settle_yes)
        sides.append(c[c.cost <= PAGE_MAX_COST])
    cands = pd.concat(sides)
    top = (cands.sort_values(["date", "side", "h10", "h20", "h5"], ascending=[True, True, False, False, False])
                .groupby(["date", "side"]).head(PAGE_TOP))
    return cands, top


def summary(name: str, d: pd.DataFrame, said: str | None = None) -> dict:
    lo, hi = slate_range(d)
    return {"Bets": name, "Count": len(d), "Hit rate said": f"{100 * d[said].mean():.1f}%" if said else "",
            "Kalshi said": f"{100 * d.market.mean():.1f}%", "Won": f"{100 * d.won.mean():.1f}%",
            "ROI after fees": f"{100 * roi(d):+.1f}%", "95% range": f"{100 * lo:+.0f}% to {100 * hi:+.0f}%"}


def md(df: pd.DataFrame) -> str:
    """A markdown table (no extra dependency)."""
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" if i == 0 else "---:" for i in range(len(cols))) + "|"]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


def report(rows_path: Path = ROWS) -> str:
    y = rungs(pd.read_pickle(rows_path))
    h = with_hit_rates(y, pdh.box_logs(date.max))
    cands, top = page_rule(h)
    fade = top.assign(cost=top.other_cost, won=1 - top.won, market=1 - top.market)
    slates = sorted(fade.date.unique())
    half = slates[len(slates) // 2]
    parts = [
        f"Data: {y.date.min()} to {y.date.max()}, {y.date.nunique()} slates, {len(y):,} Kalshi rungs priced 5-95c "
        f"(points, rebounds, assists), prices 15 minutes before tip. Hit-rate rows need 10 earlier games: "
        f"{len(h):,} rungs, {h.date.min()} on.",
        "### Model vs Kalshi, every rung", md(by_gap(pick(y, "p_model"), MODEL_EDGES)),
        "### Model vs Kalshi, one rung per player and game (nearest 50c)", md(by_gap(pick(main_rung(y), "p_model"), MODEL_EDGES)),
        "### L10 hit rate vs Kalshi, every rung", md(by_gap(pick(h, "hr10"), HIT_EDGES)),
        "### L10 hit rate vs Kalshi, one rung per player and game", md(by_gap(pick(main_rung(h), "hr10"), HIT_EDGES)),
        "### The prop page's rule", md(pd.DataFrame([
            summary("Every main-line candidate", cands, "h10"),
            summary("Page picks: top 10 overs + top 10 unders a slate", top, "h10"),
            summary("Page picks, overs", top[top.side == "over"], "h10"),
            summary("Page picks, unders", top[top.side == "under"], "h10")])),
        "### Lead found after looking: the other side of the page's picks", md(pd.DataFrame([
            summary("All", fade), summary("First half of slates", fade[fade.date < half]),
            summary("Second half of slates", fade[fade.date >= half])])),
    ]
    return "\n\n".join(parts) + "\n"


if __name__ == "__main__":
    sys.stdout.write(report(Path(sys.argv[1]) if len(sys.argv) > 1 else ROWS))
