"""WS1 liquidity report: reports/liquidity_<date>.md and charts/depth_vs_time.png."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import pandas as pd

from .config import CHARTS_DIR, CHECKPOINTS_H, DB_PATH, REPORTS_DIR
from .hl_client import utcnow

ET = ZoneInfo("America/New_York")

# Oct 29, 2026 baseline (handoff section 10), outcome-0 side.
BASELINE = {"median_spread_c": 0.27, "median_ask_1c": 917.0, "games": 5}

# Findings withdrawn by a later RETRACTION row in data/findings.csv (matched on their text).
WITHDRAWN = ["returned at most 10 groups even with limit 25"]

BUCKETS = [(48, 1e9, "48h+"), (24, 48, "24-48h"), (6, 24, "6-24h"), (2, 6, "2-6h"),
           (0.5, 2, "30m-2h"), (0, 0.5, "under 30m")]
# How far from a checkpoint a snapshot may be and still count for it (hours).
CP_TOLERANCE_H = {"T-24h": 0.5, "T-6h": 0.25, "T-2h": 0.17, "T-30m": 0.09, "T-5m": 0.04}


def _bucket(h: float) -> str | None:
    for lo, hi, name in BUCKETS:
        if lo <= h < hi:
            return name
    return None


def _usd(x) -> str:
    return "–" if x is None or pd.isna(x) else f"${x:,.0f}"


def _c(x, nd=2) -> str:
    return "–" if x is None or pd.isna(x) else f"{x:.{nd}f}¢"


def _walk(slip, fill, target) -> str:
    if slip is None or pd.isna(slip):
        return "nothing within 3¢"
    if fill < target - 1e-6:
        return f"only {_usd(fill)} fills"
    return f"{slip:+.2f}¢"


def load(con) -> tuple[pd.DataFrame, pd.DataFrame]:
    m = con.execute("""
        SELECT * FROM book_metrics WHERE outcome_id = '0' ORDER BY ts""").df()
    mk = con.execute("""
        SELECT market_id, outcome_id, arg_max(name, ts) AS name, arg_max(title, ts) AS title,
               arg_max(kind, ts) AS kind, arg_max(tip_utc, ts) AS tip_utc,
               arg_max(counted_play, ts) AS counted_play
        FROM markets GROUP BY market_id, outcome_id""").df()
    return m, mk


def mirror_check(con) -> pd.DataFrame:
    """For each game with an outcome-1 pull, compare it with the nearest outcome-0 book."""
    rows = con.execute("""
        WITH o1 AS (SELECT market_id, ts FROM book_metrics WHERE outcome_id = '1'),
             o0 AS (SELECT market_id, ts FROM book_metrics WHERE outcome_id = '0')
        SELECT o1.market_id, o1.ts AS ts1, arg_min(o0.ts, abs(epoch(o0.ts) - epoch(o1.ts))) AS ts0
        FROM o1 JOIN o0 USING (market_id) GROUP BY o1.market_id, o1.ts""").df()
    out = []
    for r in rows.itertuples():
        l0 = con.execute("SELECT side, price_c, contracts FROM book_levels WHERE market_id=? AND outcome_id='0' AND ts=?",
                         [r.market_id, r.ts0]).df()
        l1 = con.execute("SELECT side, price_c, contracts FROM book_levels WHERE market_id=? AND outcome_id='1' AND ts=?",
                         [r.market_id, r.ts1]).df()
        a0 = {(round(p, 4), c) for p, c in l0[l0.side == "ask"][["price_c", "contracts"]].itertuples(index=False)}
        b1 = {(round(100 - p, 4), c) for p, c in l1[l1.side == "bid"][["price_c", "contracts"]].itertuples(index=False)}
        b0 = {(round(p, 4), c) for p, c in l0[l0.side == "bid"][["price_c", "contracts"]].itertuples(index=False)}
        a1 = {(round(100 - p, 4), c) for p, c in l1[l1.side == "ask"][["price_c", "contracts"]].itertuples(index=False)}
        both = a0 | b0
        same = len(a0 & b1) + len(b0 & a1)
        out.append({"market_id": r.market_id, "gap_s": abs((r.ts1 - r.ts0).total_seconds()),
                    "levels": len(both), "matching": same, "share": same / len(both) if both else None})
    return pd.DataFrame(out)


def concentration(con, latest: pd.DataFrame) -> dict:
    """Orders within 1c of mid, and the largest single level's share of $ within 3c (ask side)."""
    out = {}
    for r in latest.itertuples():
        if pd.isna(r.mid):
            continue
        lv = con.execute("""SELECT side, price_c, contracts, n_orders FROM book_levels
                            WHERE market_id=? AND outcome_id='0' AND ts=?""", [r.market_id, r.ts]).df()
        lv["usd"] = lv.price_c / 100 * lv.contracts
        near1 = lv[(lv.price_c - r.mid).abs() <= 1.0]
        ask3 = lv[(lv.side == "ask") & ((lv.price_c - r.mid).abs() <= 3.0)]
        out[r.market_id] = {
            "orders_1c": int(near1.n_orders.fillna(0).sum()),
            "top_level_share_ask3": float(ask3.usd.max() / ask3.usd.sum()) if len(ask3) else None,
        }
    return out


def _side_names() -> dict:
    """(market_id, outcome_id) -> side label, from the newest raw outcomeMeta."""
    import gzip
    import json

    from .config import RAW_DIR
    from .inventory import nba_games
    files = sorted((RAW_DIR / "hl").glob("*_outcomeMeta.json*"), key=lambda p: p.name[:16])
    if not files:
        return {}
    opener = gzip.open if files[-1].suffix == ".gz" else open
    with opener(files[-1], "rt") as fh:
        meta = json.load(fh)
    return {(s.market_id, s.outcome_id): s.name for s in nba_games(meta)}


def checkpoint_table(games: pd.DataFrame, m: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for g in games.itertuples():
        snaps = m[m.market_id == g.market_id]
        row = {"market_id": g.market_id}
        for cp, h in CHECKPOINTS_H.items():
            near = snaps[(snaps.hours_to_tip - h).abs() <= CP_TOLERANCE_H[cp]]
            if len(near):
                s = near.iloc[(near.hours_to_tip - h).abs().argmin()]
                row[cp] = f"{_usd(s.ask_1c)} / {_c(s.spread)}"
            else:
                row[cp] = "–"
        rows.append(row)
    return pd.DataFrame(rows)


def chart(m: pd.DataFrame, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    g = m[(m.kind == "nba_game") & m.hours_to_tip.notna() & m.mid.notna() & (m.hours_to_tip > 0)].copy()
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=200)
    fig.patch.set_facecolor("#ffffff")
    for _, s in g.groupby("market_id"):
        s = s.sort_values("hours_to_tip")
        ax.plot(s.hours_to_tip, s.ask_1c, color="#c8c8c8", lw=1, zorder=1, marker="o", ms=2)
    g["bucket"] = g.hours_to_tip.map(_bucket)
    med = (g.groupby("bucket").agg(ask_1c=("ask_1c", "median"), n=("market_id", "nunique"),
                                   h=("hours_to_tip", "median"))
           .reindex([b for _, _, b in BUCKETS]).dropna())
    xs = list(med.h)  # each median sits at its bucket's median hours-to-tip
    ax.plot(xs, med.ask_1c, color="#257de0", lw=2, marker="o", ms=8, zorder=3,
            markeredgecolor="#ffffff", markeredgewidth=2)
    for x, (b, r) in zip(xs, med.iterrows()):
        n = int(r.n)
        ax.annotate(f"${r.ask_1c:,.0f}\n{n} game{'s' if n != 1 else ''}", (x, r.ask_1c),
                    textcoords="offset points", xytext=(0, 10), ha="center", fontsize=8, color="#191919")
    ax.axhline(BASELINE["median_ask_1c"], color="#666666", lw=1, ls=(0, (4, 3)), zorder=2)
    ax.annotate(f"Oct 29 baseline median ${BASELINE['median_ask_1c']:,.0f}", (58, BASELINE["median_ask_1c"]),
                textcoords="offset points", xytext=(2, 4), ha="left", fontsize=8, color="#666666")
    ax.set_xscale("log")
    ax.set_xlim(60, 0.07)
    ticks = [48, 24, 12, 6, 2, 1, 0.5, 5 / 60 * 1.0001]
    ax.set_xticks(ticks)
    ax.set_xticklabels(["48h", "24h", "12h", "6h", "2h", "1h", "30m", "5m"])
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("${x:,.0f}"))
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#d9d9d9")
    ax.tick_params(colors="#666666", labelsize=8)
    ax.grid(axis="y", color="#eeeeee", lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Hours to scheduled tip (log scale)", fontsize=9, color="#666666")
    first, last = m.ts.min(), m.ts.max()
    fig.text(0.012, 0.965, "Liquid NBA game books: ask-side $ within 1¢ of mid, by hours to tip",
             fontsize=11, color="#191919", ha="left", va="top")
    fig.text(0.012, 0.915, f"Blue: median by time bucket. Gray: one line per game (outcome 0, first-listed team). "
                           f"Public Hyperliquid books, {first:%b %d %H:%M}–{last:%b %d %H:%M} UTC.",
             fontsize=7.5, color="#666666", ha="left", va="top")
    fig.tight_layout(rect=(0, 0, 1, 0.89))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def write_liquidity_report(date: str | None = None) -> str:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    con.execute("SET TimeZone='UTC'")
    m, mk = load(con)
    now = utcnow()
    date = date or now.astimezone(ET).strftime("%Y-%m-%d")
    names = mk[mk.outcome_id == "0"].set_index("market_id")
    m = m.merge(names[["title", "name", "tip_utc", "counted_play"]], left_on="market_id", right_index=True, how="left")
    side_names = _side_names()

    latest = m.sort_values("ts").groupby("market_id").tail(1)
    games = latest[latest.kind == "nba_game"].sort_values(["tip_utc", "market_id"])
    conc = concentration(con, games)
    mirror = mirror_check(con)

    L = []
    L.append(f"# Liquid NBA liquidity audit: {date}")
    L.append("")
    L.append(f"Generated {now:%Y-%m-%d %H:%M} UTC from {m.ts.nunique()} book snapshots "
             f"({m.ts.min():%b %d %H:%M}–{m.ts.max():%b %d %H:%M} UTC). Source: Hyperliquid's public `l2Book` "
             "for each HIP-4 outcome (the same books Co-Invest's `show_prediction_orderbook` shows; checked "
             "on market 54724). Prices in cents per $1 contract. Metric definitions: handoff section 5 "
             "(depth and fills count only levels within 3¢ of mid; slippage = average fill minus mid, so it "
             "includes half the spread). Paper mode was on; no orders were placed.")
    L.append("")

    # Headline numbers
    snap_games = games[games.mid.notna()]
    med_spread = snap_games.spread.median()
    med_ask1 = snap_games.ask_1c.median()
    full1k = int((snap_games.fill_1000 >= 999.99).sum())
    full2500 = int((snap_games.fill_2500 >= 2499.99).sum())
    L.append("## Headline (latest snapshot of each game)")
    L.append("")
    L.append(f"- **{len(games)} NBA games** listed with tip in the next 72 hours. Settlement rule on every one: "
             + ", ".join(f"\"{r}\" ({n})" for r, n in games.counted_play.value_counts().items())
             + ". Source: Hyperliquid's public `outcomeMeta`; no Co-Invest tool shows it.")
    L.append(f"- **Median spread {med_spread:.3f}¢** (Oct 29 baseline: {BASELINE['median_spread_c']:.2f}¢). "
             f"**Median ask depth within 1¢ {_usd(med_ask1)}** (baseline: {_usd(BASELINE['median_ask_1c'])}).")
    L.append(f"- A $1,000 market buy of outcome 0 fills within 3¢ of mid on **{full1k} of {len(snap_games)}** games; "
             f"$2,500 fills on **{full2500} of {len(snap_games)}**.")
    L.append("")

    # Per-game table
    L.append("## Per game (latest snapshot)")
    L.append("")
    L.append("| Game | Tip (ET) | Hrs to tip | Outcome 0 price | Spread | Ask $ ≤1¢ | Bid $ ≤1¢ | $500 buy | $1,000 buy | $2,500 buy | $1,000 buy, other side | Orders ≤1¢ | Biggest level, share of ask $ ≤3¢ |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for g in games.itertuples():
        t = pd.Timestamp(g.tip_utc).tz_convert(ET)
        other = side_names.get((g.market_id, "1"), "other side")
        cc = conc.get(g.market_id, {})
        share = cc.get("top_level_share_ask3")
        L.append(f"| {g.title.replace('NBA: ', '')} ({g.market_id}) | {t:%a %-I:%M %p} | {g.hours_to_tip:.1f} | "
                 f"{g.name} {_c(g.mid, 1)} | {_c(g.spread, 3)} | {_usd(g.ask_1c)} | {_usd(g.bid_1c)} | "
                 f"{_walk(g.slip_500, g.fill_500, 500)} | {_walk(g.slip_1000, g.fill_1000, 1000)} | "
                 f"{_walk(g.slip_2500, g.fill_2500, 2500)} | {other} {_walk(g.o1_slip_1000, g.o1_fill_1000, 1000)} | "
                 f"{cc.get('orders_1c', '–')} | {'–' if share is None else f'{share:.0%}'} |")
    L.append("")

    # By hours to tip
    gm = m[(m.kind == "nba_game") & m.mid.notna()].copy()
    gm["bucket"] = gm.hours_to_tip.map(_bucket)
    agg = gm.groupby("bucket").agg(snapshots=("ts", "count"), games=("market_id", "nunique"),
                                   median_spread=("spread", "median"), median_ask_1c=("ask_1c", "median"),
                                   median_bid_1c=("bid_1c", "median"), median_ask_3c=("ask_3c", "median"),
                                   median_slip_1000=("slip_1000", "median"))
    agg = agg.reindex([b for _, _, b in BUCKETS]).dropna(how="all")
    L.append("## By hours to tip (all snapshots so far)")
    L.append("")
    L.append("| Hours to tip | Snapshots | Games | Median spread | Median ask $ ≤1¢ | Median bid $ ≤1¢ | Median ask $ ≤3¢ | Median $1,000 buy slippage |")
    L.append("|---|---|---|---|---|---|---|---|")
    for b, r in agg.iterrows():
        L.append(f"| {b} | {int(r.snapshots)} | {int(r.games)} | {_c(r.median_spread, 3)} | {_usd(r.median_ask_1c)} | "
                 f"{_usd(r.median_bid_1c)} | {_usd(r.median_ask_3c)} | {_c(r.median_slip_1000)} |")
    L.append("")

    # Checkpoints
    cpt = checkpoint_table(games, m)
    L.append("## Checkpoints (ask $ within 1¢ / spread)")
    L.append("")
    L.append("| Game | " + " | ".join(CHECKPOINTS_H) + " |")
    L.append("|---|" + "---|" * len(CHECKPOINTS_H))
    for g, r in zip(games.itertuples(), cpt.to_dict("records")):
        L.append(f"| {g.title.replace('NBA: ', '')} | " + " | ".join(r[cp] for cp in CHECKPOINTS_H) + " |")
    L.append("")
    L.append("A dash means the checkpoint hasn't happened yet or came before the first snapshot. T-5m is the close.")
    L.append("")

    # Comparison markets
    other = latest[latest.kind.isin(["nba_champion", "other_sport"])].sort_values(["kind", "market_id"])
    if len(other):
        L.append("## Comparison markets (latest snapshot)")
        L.append("")
        L.append("| Market | Price | Spread | Ask $ ≤1¢ | Bid $ ≤1¢ | $1,000 buy | Hrs to start |")
        L.append("|---|---|---|---|---|---|---|")
        for r in other.itertuples():
            L.append(f"| {r.title} ({r.market_id}) | {_c(r.mid, 1)} | {_c(r.spread, 3)} | {_usd(r.ask_1c)} | {_usd(r.bid_1c)} | "
                     f"{_walk(r.slip_1000, r.fill_1000, 1000)} | {'–' if pd.isna(r.hours_to_tip) else f'{r.hours_to_tip:.1f}'} |")
        L.append("")

    # By sport / market type (latest snapshot of every market in the database)
    allm = con.execute("""
        WITH mk AS (SELECT market_id, outcome_id, arg_max(kind, ts) AS kd, arg_max(competition, ts) AS comp
                    FROM markets GROUP BY 1, 2)
        SELECT b.*, mk.kd, mk.comp FROM book_metrics b JOIN mk USING (market_id, outcome_id)
        WHERE b.outcome_id = '0'
        QUALIFY row_number() OVER (PARTITION BY b.market_id ORDER BY b.ts DESC) = 1""").df()
    if len(allm):
        def label(r):
            if r.kd == "nba_game": return "NBA game"
            if r.kd == "nba_champion": return "NBA champion (future)"
            if r.kd == "other_sport": return f"{r.comp.split(':')[0]} game"
            if r.kd == "soccer_3way": return f"{r.comp} match (each 3-way outcome)"
            if r.kd == "future": return f"{r.comp} (future)"
            return r.kd
        allm["group"] = allm.apply(label, axis=1)
        allm["both1k"] = (allm.fill_1000 >= 999.99) & (allm.o1_fill_1000 >= 999.99)
        bys = allm.groupby("group").agg(books=("market_id", "count"), h=("hours_to_tip", "median"),
                                        spread=("spread", "median"), a1=("ask_1c", "median"), b1=("bid_1c", "median"),
                                        a3=("ask_3c", "median"), b3=("bid_3c", "median"), both1k=("both1k", "sum"),
                                        ts=("ts", "max")).sort_values("a3", ascending=False)
        L.append("## By sport and market type (latest snapshot of each market)")
        L.append("")
        L.append("| Market type | Books | Median hrs to start | Median spread | Median ask $ ≤1¢ | Median bid $ ≤1¢ | Median ask $ ≤3¢ | Median bid $ ≤3¢ | $1,000 fills both sides | Snapshot |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        for g, r in bys.iterrows():
            L.append(f"| {g} | {int(r.books)} | {'–' if pd.isna(r.h) else f'{r.h:.0f}'} | {_c(r.spread, 3)} | {_usd(r.a1)} | "
                     f"{_usd(r.b1)} | {_usd(r.a3)} | {_usd(r.b3)} | {int(r.both1k)} of {int(r.books)} | {r.ts:%b %d %H:%M}Z |")
        L.append("")
        L.append("Futures and soccer outcomes are Yes/No books, so \"both sides\" means Yes and No. 24h volume per game "
                 "(Co-Invest `volume_24h`, Dec 4 ~20:12Z): NFL median ~$661k, NBA median ~$58k.")
        L.append("")

    # Oct 29 baseline
    L.append("## Against the Oct 29 baseline")
    L.append("")
    L.append(f"| | Oct 29 ({BASELINE['games']} games, ~7–10 days out) | {date} ({len(snap_games)} games, latest snapshot) |")
    L.append("|---|---|---|")
    L.append(f"| Median spread | {BASELINE['median_spread_c']:.2f}¢ | {med_spread:.3f}¢ |")
    L.append(f"| Median ask $ within 1¢ | {_usd(BASELINE['median_ask_1c'])} | {_usd(med_ask1)} |")
    L.append("")

    if len(mirror):
        good = mirror[mirror.share >= 0.9]
        L.append("## Mirror check (outcome 1 vs outcome 0)")
        L.append("")
        close = mirror[mirror.gap_s <= 10]
        good_close = close[close.share >= 0.9]
        L.append(f"Outcome 1 was pulled {len(mirror)} times. When it was pulled within 10 s of outcome 0 "
                 f"({len(close)} pulls), {len(good_close)} showed at least 90% of outcome 0's levels at 100 − price with "
                 f"the same size; with longer gaps the book had moved ({len(good)} of {len(mirror)} overall). "
                 "Every mismatch inspected on Dec 4 was an order that moved between the two pulls (e.g. 56987's "
                 "top two asks re-priced by 0.002¢ within 2 s; in 56983 two orders merged at one price). "
                 "It is one book seen from both sides, so outcome 0 alone describes a game's market.")
        L.append("")

    from .store import read_findings
    f = read_findings()
    f = f[f.workstream == "WS1"]
    corrections = f[f.finding.str.startswith("RETRACTION")]
    active = f[~f.finding.str.startswith("RETRACTION")
               & ~f.finding.apply(lambda t: any(w in t for w in WITHDRAWN))]
    if len(active):
        L.append("## Findings logged so far (WS1)")
        L.append("")
        for r in active.itertuples():
            L.append(f"- **{r.finding}** Evidence: `{r.evidence_path}`. Suggested fix: {r.suggested_fix}")
        L.append("")
    if len(corrections):
        L.append("### Corrections")
        L.append("")
        for r in corrections.itertuples():
            L.append(f"- {r.ts}: {r.finding}")
        L.append("")

    path = REPORTS_DIR / f"liquidity_{date}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n")
    chart(m, CHARTS_DIR / "depth_vs_time.png")
    con.close()
    return str(path)
