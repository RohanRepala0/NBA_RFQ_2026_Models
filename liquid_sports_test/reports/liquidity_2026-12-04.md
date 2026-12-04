# Liquid NBA liquidity audit: 2026-12-04

Generated 2026-12-04 19:55 UTC from 31 book snapshots (Dec 04 19:49–Dec 04 19:53 UTC). Source: Hyperliquid's public `l2Book` for each HIP-4 outcome (the same books Co-Invest's `show_prediction_orderbook` shows; checked on market 54724). Prices in cents per $1 contract. Metric definitions: handoff section 5 (depth and fills count only levels within 3¢ of mid; slippage = average fill minus mid, so it includes half the spread). Paper mode was on; no orders were placed.

## Headline (latest snapshot of each game)

- **11 NBA games** listed with tip in the next 72 hours. Settlement rule on every one: "the full game including overtime" (11). Source: Hyperliquid's public `outcomeMeta`; no Co-Invest tool shows it.
- **Median spread 0.101¢** (Oct 29 baseline: 0.27¢). **Median ask depth within 1¢ $1,387** (baseline: $917).
- A $1,000 market buy of outcome 0 fills within 3¢ of mid on **9 of 11** games; $2,500 fills on **5 of 11**.

## Per game (latest snapshot)

| Game | Tip (ET) | Hrs to tip | Outcome 0 price | Spread | Ask $ ≤1¢ | Bid $ ≤1¢ | $500 buy | $1,000 buy | $2,500 buy | $1,000 buy, other side | Orders ≤1¢ | Biggest level, share of ask $ ≤3¢ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Atlanta Hawks vs Philadelphia 76ers (54724) | Fri 7:00 PM | 4.1 | ATL 49.1¢ | 0.261¢ | $718 | $1,004 | +0.41¢ | +0.78¢ | +1.20¢ | PHI +0.55¢ | 28 | 86% |
| Dallas Mavericks vs San Antonio Spurs (54725) | Fri 9:30 PM | 6.6 | DAL 25.7¢ | 0.052¢ | $1,240 | $1,787 | +0.25¢ | +0.48¢ | +0.88¢ | SAS +0.06¢ | 39 | 58% |
| Detroit Pistons vs Boston Celtics (56977) | Sat 7:30 PM | 28.6 | DET 42.0¢ | 0.002¢ | $1,387 | $1,145 | +0.15¢ | +0.35¢ | only $1,482 fills | BOS +0.15¢ | 20 | 35% |
| Portland Trail Blazers vs Memphis Grizzlies (56978) | Sat 10:00 PM | 31.1 | POR 64.7¢ | 0.010¢ | $3,320 | $1,742 | +0.06¢ | +0.13¢ | +0.26¢ | MEM only $964 fills | 24 | 26% |
| Houston Rockets vs Phoenix Suns (56980) | Sun 3:30 PM | 48.6 | HOU 78.1¢ | 5.530¢ | $0 | $0 | only $445 fills | only $445 fills | only $445 fills | PHX only $46 fills | 0 | 85% |
| Utah Jazz vs Milwaukee Bucks (56981) | Sun 5:00 PM | 50.1 | UTA 52.8¢ | 0.298¢ | $1,418 | $1,237 | +0.19¢ | +0.24¢ | only $1,418 fills | MIL +0.27¢ | 21 | 26% |
| New York Knicks vs Washington Wizards (56982) | Sun 6:00 PM | 51.1 | NYK 76.4¢ | 0.008¢ | $3,031 | $1,127 | +0.03¢ | +0.06¢ | +0.16¢ | WAS only $355 fills | 19 | 22% |
| Cleveland Cavaliers vs Orlando Magic (56983) | Sun 6:00 PM | 51.1 | CLE 52.7¢ | 0.363¢ | $623 | $745 | +0.22¢ | only $623 fills | only $623 fills | ORL only $804 fills | 14 | 36% |
| Minnesota Timberwolves vs Los Angeles Clippers (56984) | Sun 7:00 PM | 52.1 | MIN 71.9¢ | 0.698¢ | $1,690 | $899 | +0.35¢ | +0.38¢ | only $1,690 fills | LAC only $359 fills | 15 | 31% |
| Oklahoma City Thunder vs Los Angeles Lakers (56986) | Sun 7:00 PM | 52.1 | OKC 41.5¢ | 0.002¢ | $1,024 | $1,284 | +0.10¢ | +0.24¢ | only $1,024 fills | LAL +0.07¢ | 19 | 29% |
| Denver Nuggets vs Sacramento Kings (56987) | Sun 9:00 PM | 54.1 | DEN 82.5¢ | 0.101¢ | $3,147 | $1,402 | +0.05¢ | +0.12¢ | +0.22¢ | SAC only $303 fills | 17 | 31% |

## By hours to tip (all snapshots so far)

| Hours to tip | Snapshots | Games | Median spread | Median ask $ ≤1¢ | Median bid $ ≤1¢ | Median ask $ ≤3¢ | Median $1,000 buy slippage |
|---|---|---|---|---|---|---|---|
| 48h+ | 14 | 7 | 0.318¢ | $1,422 | $1,103 | $1,422 | 0.24¢ |
| 24-48h | 4 | 2 | 0.010¢ | $2,357 | $1,443 | $2,523 | 0.24¢ |
| 6-24h | 2 | 1 | 0.030¢ | $1,278 | $1,865 | $3,125 | 0.47¢ |
| 2-6h | 2 | 1 | 0.261¢ | $751 | $1,042 | $5,931 | 0.71¢ |

## Checkpoints (ask $ within 1¢ / spread)

| Game | T-24h | T-6h | T-2h | T-30m | T-5m |
|---|---|---|---|---|---|
| Atlanta Hawks vs Philadelphia 76ers | – | – | – | – | – |
| Dallas Mavericks vs San Antonio Spurs | – | – | – | – | – |
| Detroit Pistons vs Boston Celtics | – | – | – | – | – |
| Portland Trail Blazers vs Memphis Grizzlies | – | – | – | – | – |
| Houston Rockets vs Phoenix Suns | – | – | – | – | – |
| Utah Jazz vs Milwaukee Bucks | – | – | – | – | – |
| New York Knicks vs Washington Wizards | – | – | – | – | – |
| Cleveland Cavaliers vs Orlando Magic | – | – | – | – | – |
| Minnesota Timberwolves vs Los Angeles Clippers | – | – | – | – | – |
| Oklahoma City Thunder vs Los Angeles Lakers | – | – | – | – | – |
| Denver Nuggets vs Sacramento Kings | – | – | – | – | – |

A dash means the checkpoint hasn't happened yet or came before the first snapshot. T-5m is the close.

## Comparison markets (latest snapshot)

| Market | Price | Spread | Ask $ ≤1¢ | Bid $ ≤1¢ | $1,000 buy | Hrs to start |
|---|---|---|---|---|---|---|
| NBA champion 2026/2027: Oklahoma City Thunder (11492) | 9.0¢ | 0.025¢ | $206 | $2,330 | only $683 fills | – |
| NBA champion 2026/2027: San Antonio Spurs (11493) | 24.4¢ | 0.001¢ | $799 | $1,216 | only $825 fills | – |
| NBA champion 2026/2027: New York Knicks (11494) | 6.6¢ | 0.351¢ | $204 | $187 | only $273 fills | – |
| NBA champion 2026/2027: Philadelphia 76ers (11495) | 10.9¢ | 0.150¢ | $336 | $619 | only $420 fills | – |
| NBA champion 2026/2027: Minnesota Timberwolves (11496) | 8.0¢ | 0.189¢ | $195 | $282 | only $250 fills | – |
| NBA champion 2026/2027: Boston Celtics (11497) | 8.1¢ | 0.117¢ | $140 | $1,929 | only $606 fills | – |
| NBA champion 2026/2027: Miami Heat (11498) | 4.1¢ | 0.401¢ | $92 | $135 | only $92 fills | – |
| NBA champion 2026/2027: Cleveland Cavaliers (11499) | 1.8¢ | 0.240¢ | $30 | $50 | only $30 fills | – |
| NFL: Cleveland Browns vs Cincinnati Bengals (53179) | 23.7¢ | 0.015¢ | $903 | $1,682 | +0.42¢ | 46.2 |

## Against the Oct 29 baseline

| | Oct 29 (5 games, ~7–10 days out) | 2026-12-04 (11 games, latest snapshot) |
|---|---|---|
| Median spread | 0.27¢ | 0.101¢ |
| Median ask $ within 1¢ | $917 | $1,387 |

## Mirror check (outcome 1 vs outcome 0)

Outcome 1 was pulled 22 times. When it was pulled within 10 s of outcome 0 (11 pulls), 8 showed at least 90% of outcome 0's levels at 100 − price with the same size; with longer gaps the book had moved (12 of 22 overall). Every mismatch inspected on Dec 4 was an order that moved between the two pulls (e.g. 56987's top two asks re-priced by 0.002¢ within 2 s; in 56983 two orders merged at one price). It is one book seen from both sides, so outcome 0 alone describes a game's market.

## Findings logged so far (WS1)

- **Co-Invest search found 9 of the 11 NBA games listed for the next 72 hours. HOU vs PHX (56980) and OKC vs LAL (56986) were not returned by 'NBA', team names, short names or the exact title; 'Lakers' returned three La Liga matches. Both books are live, and show_prediction_orderbook serves 56986 by ID.** Evidence: `data/raw/coinvest/20261204T194500Z_search_prediction_markets_log.md`. Suggested fix: Index every listed HIP-4 game for search, and match team nicknames and abbreviations (LAL, Lakers) before fuzzy matches.
- **search_prediction_markets returned at most 10 groups even with limit 25, so a full-slate query can't list a whole NBA night plus the futures market.** Evidence: `data/raw/coinvest/20261204T194500Z_search_prediction_markets_log.md`. Suggested fix: Honor limit up to 25 groups, or page with a cursor.
- **Co-Invest's ends_at is the resolution deadline (tip + 90 days), e.g. ATL vs PHI ends_at 2027-03-05T00:00Z for a 2026-12-05T00:00Z tip. No Co-Invest field gives tip time, so 'games tonight' and time-to-tip can't be answered from the tools.** Evidence: `data/raw/hl/20261204T194100Z_outcomeMeta.json (scheduledStart, resolutionDeadline)`. Suggested fix: Return scheduledStart as starts_at and label the deadline resolves_by.
- **Liquid lists every NBA game on the schedule for Fri Dec 4 to Sun Dec 6: 11 of 11 games per CourtAI's slate (2, 2 and 7), each listed 2+ days ahead; Dec 7 games were already listed on Dec 4. In every market the first-listed team (outcome 0) is the home team.** Evidence: `data/raw/courtai/20261204T195800Z_get_slate_summary.md; data/raw/hl/20261204T194100Z_outcomeMeta.json`. Suggested fix: None needed for coverage. Label home/away in titles ('PHI @ ATL') so users don't have to infer it from order.

