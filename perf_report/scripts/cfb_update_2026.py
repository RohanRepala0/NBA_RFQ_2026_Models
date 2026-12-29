"""CFB 2026 refresh: the full regular season (weeks 1-15) and every signal posted before kickoff.

Run after cfb_export.py has been re-run on a rebuilt CFB database (data/cfb/PROVENANCE.md):

    CFB_REPO=/path/to/CollegeFootballRatings2026 python perf_report/scripts/cfb_update_2026.py
    -> perf_report/data/cfb/update_2026.json, perf_report/data/cfb/live_graded_2026.csv

Walk-forward 2026: the headline rule (totals at SP+'s early number, EV >= +2% at -110), every regular-season week
with finals, model fit on 2021-2025 only (games_2022_2026.csv, season 2026). Same metrics as cfb_metrics.py.

Posted before kickoff (live): weeks 7 and 8 as committed on the CFB repo's default branch, and week 12 as posted
on Nov 17, 2026 (perf_report/data/cfb/2026/week-12/bets.csv, pushed 2026-11-18 06:57 UTC on the CFB repo's
`claude/weeks-09-12-2026` branch, before every listed kickoff). Each is graded here from the final scores in the CFB
repo's week ratings.csv, at the posted number and price. CLV = closing consensus total (CFBD, from the export) minus
the posted line, in the bet's favour (totals only).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cfb_metrics import load_games, record_block  # noqa: E402
from paths import CFB_REPO, DATA  # noqa: E402
from stats_util import mean_ci, wilson  # noqa: E402

CFB = DATA / "cfb"


def payout(price: float) -> float:
    return 100 / -price if price < 0 else price / 100


def grade(r) -> str:
    if r.market == "total":
        final = r.home_points + r.away_points
        if final == r.line:
            return "push"
        return "win" if (final > r.line) == (r.side == "over") else "loss"
    margin = r.home_points - r.away_points                      # spread: line is the picked side's spread
    signed = margin if r.side == "home" else -margin
    if signed + r.line == 0:
        return "push"
    return "win" if signed + r.line > 0 else "loss"


def main() -> None:
    g = load_games()
    g["wk"] = g.season.astype(str) + "-" + g.week.astype(str).str.zfill(2)
    wf = g[g.signal & (g.season == 2026)]
    out = {"walkforward_2026_regular_season": record_block(wf, "2026 regular season, walk-forward (fit on 2021-2025)"),
           "weeks": sorted(wf.week.unique().tolist())}

    parts = []
    for w, src in ((7, CFB_REPO / "2026/week-07/bets.csv"), (8, CFB_REPO / "2026/week-08/bets.csv"),
                   (12, CFB / "2026/week-12/bets.csv")):
        b = pd.read_csv(src)
        b = b[b.status == "posted"].copy()
        rt = pd.read_csv(CFB_REPO / f"2026/week-{w:02d}/ratings.csv")[["game_id", "home_points", "away_points"]]
        b = b.merge(rt, on="game_id", how="left").assign(source=str(src))
        parts.append(b)
    live = pd.concat(parts, ignore_index=True)
    live = live[live.home_points.notna()].copy()
    live["result_regraded"] = [grade(r) for r in live.itertuples()]
    live["units_regraded"] = [{"win": payout(r.price), "push": 0.0, "loss": -1.0}[r.result_regraded]
                              for r in live.itertuples()]
    close = g[g.season == 2026].drop_duplicates("game_id").set_index("game_id").close_total
    live["close_total"] = live.game_id.map(close)
    tot = live.market == "total"
    live.loc[tot, "clv_points"] = np.where(live[tot].side == "over", live[tot].close_total - live[tot].line,
                                           live[tot].line - live[tot].close_total)
    # where a week file already carries a result, the regrade must agree with it
    had = live.result.isin(["win", "loss", "push"]) if "result" in live else pd.Series(False, index=live.index)
    mismatch = int((had & (live.result != live.result_regraded)).sum())
    w = int((live.result_regraded == "win").sum())
    l = int((live.result_regraded == "loss").sum())
    p = int((live.result_regraded == "push").sum())
    clv = live.dropna(subset=["clv_points"])
    out["posted_before_kickoff_regular_season"] = {
        "weeks": sorted(live.week.unique().tolist()), "signals": len(live), "record": f"{w}-{l}-{p}",
        "win_rate_ex_push": wilson(w, w + l), "units": float(live.units_regraded.sum()),
        "roi_per_unit": mean_ci(live.units_regraded),
        "totals_with_close": len(clv), "clv_points": mean_ci(clv.clv_points),
        "beat_close": wilson(float((clv.clv_points > 0).sum()), len(clv)),
        "by_week": {int(k): {"signals": len(d), "record": "-".join(str(int((d.result_regraded == x).sum()))
                                                                  for x in ("win", "loss", "push")),
                             "units": float(d.units_regraded.sum())} for k, d in live.groupby("week")},
        "regrade_mismatches_vs_week_files": mismatch,
    }
    live.to_csv(CFB / "live_graded_2026.csv", index=False)
    (CFB / "update_2026.json").write_text(json.dumps(out, indent=1, default=float))
    b = out["walkforward_2026_regular_season"]
    print("walk-forward", b["signals"], b["record"], f"{b['units']:+.2f}u", f"clv {b['clv_points']['value']:+.2f}")
    lv = out["posted_before_kickoff_regular_season"]
    print("live", lv["signals"], lv["record"], f"{lv['units']:+.2f}u", "mismatches", mismatch, lv["by_week"])


if __name__ == "__main__":
    main()
