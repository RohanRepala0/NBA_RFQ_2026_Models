"""Cross-venue scan: the same player, stat and line on Kalshi and Polymarket US.

Read-only: public GETs through the existing readers (Kalshi's market list, Polymarket US's
gateway events), no key, no SportsGameOdds objects. Written for the trading desk's Research
agent. For one moment in time it measures:

- what each venue charges to trade: markets listed, how many are two-sided, the median spread,
  and the fee on a 10-contract order;
- price gaps: one venue's ask, fee included, below the other venue's midpoint;
- both-venue arbitrage: YES N+ on one venue plus NO M+ (M >= N) on the other for under $1
  after both fees. It pays at least $1 whatever the player does, except that the venues settle
  a player who never plays at different fair prices.

Run: python -m cold_start_usage.crossvenue
Every ask is the price to fill 10 contracts from the order book, not the top quote.
It prints a JSON summary and saves the matched rows to reports/crossvenue_<date>_<HHMM>.csv.
"""
from __future__ import annotations

import json
from datetime import date, datetime

import pandas as pd

from . import config, fees, kalshi, polymarket_us
from .storage import utcnow

PAIR = ["key", "stat"]
SIDES = ("YES", "NO")


def game_of(event_ticker: str) -> tuple[date, str, str] | None:
    """KXNBAPTS-26DEC25OKCMIN -> (2026-12-25, 'OKC', 'MIN')."""
    parts = (event_ticker or "").split("-")
    if len(parts) < 2 or len(parts[1]) != 13:
        return None
    code = parts[1]
    try:
        d = date(2000 + int(code[:2]), kalshi.MONTHS.index(code[2:5]) + 1, int(code[5:7]))
    except ValueError:
        return None
    return d, code[7:10], code[10:13]


def two_sided(df: pd.DataFrame) -> pd.Series:
    return df.yes_bid.gt(0) & df.yes_ask.lt(1) & df.yes_bid.notna() & df.yes_ask.notna()


def venue_summary(df: pd.DataFrame, venue: str) -> dict:
    ok = two_sided(df)
    spread = (df.yes_ask - df.yes_bid)[ok]
    out = {"venue": venue, "markets": int(len(df)), "two_sided": int(ok.sum()),
           "median_spread_c": None if spread.empty else round(100 * float(spread.median()), 1)}
    if "volume" in df and df.volume.notna().any():
        out["median_volume"] = float(df.volume.median())
    return out


def cost(venue: str, price: float | None, rate: float | None = None) -> float | None:
    """Price plus fee per contract on a 10-contract taker order; None if there is no offer."""
    if price is None or pd.isna(price) or not 0 < price < 1:
        return None
    return fees.all_in_cost(venue, float(price), rate=None if rate is None or pd.isna(rate) else float(rate))


def _sides(df: pd.DataFrame, venue: str) -> pd.DataFrame:
    rate = df["fee_rate"] if "fee_rate" in df else pd.Series(None, index=df.index)
    return pd.DataFrame({
        "key": df.key, "stat": df.stat, "player": df.player, "threshold": df.threshold.astype(float),
        "venue": venue, "ticker": df.ticker,
        "yes_bid": df.yes_bid, "yes_ask": df.yes_ask, "two_sided": two_sided(df),
        "yes_cost": [cost(venue, p, r) for p, r in zip(df.yes_ask, rate)],
        "no_cost": [cost(venue, p, r) for p, r in zip(df.no_ask, rate)],
    })


def arbitrage(k: pd.DataFrame, p: pd.DataFrame) -> pd.DataFrame:
    """Every YES N+ on one venue with NO M+ (M >= N) on the other, cheapest first."""
    a, b = _sides(k, "kalshi"), _sides(p, polymarket_us.VENUE)
    rows = []
    for yes, no in ((a, b), (b, a)):
        m = yes.merge(no, on=PAIR, suffixes=("_yes", "_no"))
        m = m[m.threshold_no >= m.threshold_yes].dropna(subset=["yes_cost_yes", "no_cost_no"])
        for r in m.itertuples(index=False):
            total = r.yes_cost_yes + r.no_cost_no
            rows.append({"player": r.player_yes, "stat": r.stat,
                         "yes": f"{r.venue_yes} {int(r.threshold_yes)}+", "no": f"{r.venue_no} {int(r.threshold_no)}+",
                         "cost": round(total, 4), "edge_c": round(100 * (1 - total), 2)})
    cols = ["player", "stat", "yes", "no", "cost", "edge_c"]
    return pd.DataFrame(rows, columns=cols).sort_values("cost", ignore_index=True)


def ladder_arbitrage(df: pd.DataFrame, venue: str) -> pd.DataFrame:
    """Within one venue: YES N+ plus NO M+ (M > N) on the same player and stat for under $1."""
    s = _sides(df, venue)
    m = s.merge(s, on=PAIR, suffixes=("_yes", "_no"))
    m = m[m.threshold_no > m.threshold_yes].dropna(subset=["yes_cost_yes", "no_cost_no"])
    out = pd.DataFrame({"player": m.player_yes, "stat": m.stat,
                        "yes": [f"{venue} {int(t)}+" for t in m.threshold_yes],
                        "no": [f"{venue} {int(t)}+" for t in m.threshold_no],
                        "cost": (m.yes_cost_yes + m.no_cost_no).round(4)})
    out["edge_c"] = (100 * (1 - out.cost)).round(2)
    return out.sort_values("cost", ignore_index=True)


def gaps(k: pd.DataFrame, p: pd.DataFrame) -> pd.DataFrame:
    """Same line on both venues: how far one venue's all-in ask sits below the other's midpoint,
    for each side. gap_c > 0 means the buy costs less than the other venue's price."""
    a, b = _sides(k, "kalshi"), _sides(p, polymarket_us.VENUE)
    m = a.merge(b, on=PAIR + ["threshold"], suffixes=("_k", "_p"))
    rows = []
    for r in m.itertuples(index=False):
        for buy, ref in (("k", "p"), ("p", "k")):
            if not getattr(r, f"two_sided_{ref}"):
                continue
            mid = (getattr(r, f"yes_bid_{ref}") + getattr(r, f"yes_ask_{ref}")) / 2
            for side, fair in (("YES", mid), ("NO", 1 - mid)):
                paid = getattr(r, f"{side.lower()}_cost_{buy}")
                if paid is None or pd.isna(paid):
                    continue
                rows.append({"player": r.player_k, "stat": r.stat, "threshold": int(r.threshold),
                             "buy": getattr(r, f"venue_{buy}"), "side": side,
                             "paid": round(paid, 4), "other_mid": round(fair, 4),
                             "gap_c": round(100 * (fair - paid), 2)})
    cols = ["player", "stat", "threshold", "buy", "side", "paid", "other_mid", "gap_c"]
    return pd.DataFrame(rows, columns=cols).sort_values("gap_c", ascending=False, ignore_index=True)


def summary(k: pd.DataFrame, p: pd.DataFrame, read_at: dict) -> dict:
    arb, gap = arbitrage(k, p), gaps(k, p)
    same = k.merge(p, on=PAIR + ["threshold"]).shape[0]
    return {
        "read_at_utc": read_at,
        "sources": {"kalshi": f"{kalshi.BASE}/markets (series {', '.join(config.KALSHI_SERIES[s] for s in config.STATS)})",
                    "polymarket_us": f"{polymarket_us.GATEWAY}/v1/events/slug/<game>"},
        "venues": [venue_summary(k, "kalshi"), venue_summary(p, polymarket_us.VENUE)],
        "fee_per_contract_at_50c": {v: round(fees.all_in_cost(v, 0.5) - 0.5, 4) for v in ("kalshi", polymarket_us.VENUE)},
        "same_line_on_both": int(same),
        "gaps_checked": int(len(gap)),
        "gaps_at_least": {f"{c}c": int((gap.gap_c >= c).sum()) for c in (0, 2, 5)},
        "arb_pairs_checked": int(len(arb)),
        "arb_under_1_dollar": int((arb.cost < 1).sum()),
        "best_arb": arb.head(3).to_dict("records"),
        "within_venue_arb_under_1_dollar": {v: int((ladder_arbitrage(df, v).cost < 1).sum())
                                           for v, df in (("kalshi", k), (polymarket_us.VENUE, p))},
        "best_gaps": gap.head(5).to_dict("records"),
    }


def fill_price(levels: list[tuple[float, float]] | None, contracts: float) -> float | None:
    """The worst price paid to fill `contracts`, walking an ask ladder (cheapest first); None if
    the book can't fill them. A top-of-book quote for a fraction of a contract is not a price."""
    got = 0.0
    for price, size in levels or []:
        got += size
        if got >= contracts - 1e-9:
            return price
    return None


def at_size(df: pd.DataFrame, books: dict, contracts: float) -> pd.DataFrame:
    """Replace each row's YES and NO asks with the price to fill `contracts` from its book."""
    out = df.copy()
    out["yes_ask_top"], out["no_ask_top"] = df.yes_ask, df.no_ask
    out["yes_ask"] = [fill_price(books.get(t, {}).get("YES"), contracts) for t in df.ticker]
    out["no_ask"] = [fill_price(books.get(t, {}).get("NO"), contracts) for t in df.ticker]
    return out


def read_live(now: datetime, contracts: float = config.PLANNED_CONTRACTS) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Tonight's open player points, rebounds and assists markets on both venues."""
    import requests

    from .schedule import et_date
    session = requests.Session()
    reader = kalshi.KalshiReader(session)
    raw = []
    for stat in config.STATS:
        raw += reader.open_markets(config.KALSHI_SERIES[stat])
    k_at = utcnow()
    k = kalshi.parse_markets(raw)
    k = k[k.parse_error.isna() & k.stat.isin(config.STATS)]
    today = et_date(now)
    games = {g for g in map(game_of, k.event_ticker.dropna().unique()) if g and g[0] == today}
    k = k[k.event_ticker.map(lambda e: game_of(e) in games)]
    # pre-tip only: a game in progress has in-game prices, which say nothing about the pre-tip rule
    k = k[k.tip_est.notna() & (k.tip_est > now)]
    games = {g for g in games if g in set(k.event_ticker.map(game_of))}
    parts = []
    for d, away, home in sorted(games):
        ev = polymarket_us.find_game(away, home, d, session)
        if ev:
            parts.append(polymarket_us.prop_markets(ev))
    p_at = utcnow()
    p = pd.concat(parts, ignore_index=True) if parts else polymarket_us.prop_markets({})
    p = p[p.parse_error.isna() & p.threshold.notna() & p.tip.notna() & (p.tip > now)]
    k = at_size(k, reader.orderbooks(list(k.ticker)), contracts)
    p = at_size(p, {t: polymarket_us.book(t, session) for t in p.ticker}, contracts)
    books_at = utcnow()
    read_at = {"kalshi": f"{k_at:%Y-%m-%d %H:%M:%S}", "polymarket_us": f"{p_at:%Y-%m-%d %H:%M:%S}",
               "books": f"{books_at:%Y-%m-%d %H:%M:%S}", "priced_at_contracts": contracts,
               "games": [f"{a} @ {h}" for _, a, h in sorted(games)]}
    return k.reset_index(drop=True), p.reset_index(drop=True), read_at


def main() -> int:
    now = utcnow()
    k, p, read_at = read_live(now)
    out = summary(k, p, read_at)
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = config.REPORTS_DIR / f"crossvenue_{now:%Y-%m-%d_%H%M}.csv"
    pd.concat([gaps(k, p).assign(kind="gap"), arbitrage(k, p).assign(kind="arb")], ignore_index=True).to_csv(path, index=False)
    out["rows_file"] = str(path.relative_to(config.REPO_DIR))
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
