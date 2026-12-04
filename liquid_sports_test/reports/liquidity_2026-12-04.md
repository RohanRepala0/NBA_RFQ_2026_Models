# Liquid NBA liquidity audit: 2026-12-04

Generated 2026-12-04 20:12 UTC from 109 book snapshots (Dec 04 19:49–Dec 04 20:09 UTC). Source: Hyperliquid's public `l2Book` for each HIP-4 outcome (the same books Co-Invest's `show_prediction_orderbook` shows; checked on market 54724). Prices in cents per $1 contract. Metric definitions: handoff section 5 (depth and fills count only levels within 3¢ of mid; slippage = average fill minus mid, so it includes half the spread). Paper mode was on; no orders were placed.

## Headline (latest snapshot of each game)

- **11 NBA games** listed with tip in the next 72 hours. Settlement rule on every one: "the full game including overtime" (11). Source: Hyperliquid's public `outcomeMeta`; no Co-Invest tool shows it.
- **Median spread 0.036¢** (Oct 29 baseline: 0.27¢). **Median ask depth within 1¢ $693** (baseline: $917).
- A $1,000 market buy of outcome 0 fills within 3¢ of mid on **7 of 11** games; $2,500 fills on **2 of 11**.

## Per game (latest snapshot)

| Game | Tip (ET) | Hrs to tip | Outcome 0 price | Spread | Ask $ ≤1¢ | Bid $ ≤1¢ | $500 buy | $1,000 buy | $2,500 buy | $1,000 buy, other side | Orders ≤1¢ | Biggest level, share of ask $ ≤3¢ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Atlanta Hawks vs Philadelphia 76ers (54724) | Fri 7:00 PM | 4.0 | ATL 49.0¢ | 0.036¢ | $495 | $884 | +0.52¢ | +0.98¢ | +1.35¢ | PHI +0.50¢ | 27 | 88% |
| Dallas Mavericks vs San Antonio Spurs (54725) | Fri 9:30 PM | 6.5 | DAL 25.8¢ | 0.092¢ | $566 | $586 | +0.26¢ | +0.62¢ | only $2,398 fills | SAS +0.21¢ | 29 | 75% |
| Detroit Pistons vs Boston Celtics (56977) | Sat 7:30 PM | 28.5 | DET 42.0¢ | 0.001¢ | $473 | $766 | +0.23¢ | only $568 fills | only $568 fills | BOS +0.30¢ | 15 | 26% |
| Portland Trail Blazers vs Memphis Grizzlies (56978) | Sat 10:00 PM | 31.0 | POR 64.7¢ | 0.003¢ | $816 | $460 | +0.35¢ | +0.73¢ | only $1,060 fills | MEM only $253 fills | 14 | 36% |
| Houston Rockets vs Phoenix Suns (56980) | Sun 3:30 PM | 48.5 | HOU 77.9¢ | 5.271¢ | $0 | $0 | only $382 fills | only $382 fills | only $382 fills | PHX only $46 fills | 0 | 98% |
| Utah Jazz vs Milwaukee Bucks (56981) | Sun 5:00 PM | 50.0 | UTA 52.8¢ | 0.220¢ | $1,497 | $1,249 | +0.14¢ | +0.20¢ | only $1,497 fills | MIL +0.26¢ | 22 | 25% |
| New York Knicks vs Washington Wizards (56982) | Sun 6:00 PM | 51.0 | NYK 76.4¢ | 0.006¢ | $2,418 | $1,040 | +0.03¢ | +0.09¢ | only $2,418 fills | WAS only $328 fills | 17 | 27% |
| Cleveland Cavaliers vs Orlando Magic (56983) | Sun 6:00 PM | 51.0 | CLE 52.7¢ | 0.215¢ | $623 | $745 | +0.14¢ | only $623 fills | only $623 fills | ORL only $802 fills | 14 | 36% |
| Minnesota Timberwolves vs Los Angeles Clippers (56984) | Sun 7:00 PM | 52.0 | MIN 71.9¢ | 0.626¢ | $1,688 | $899 | +0.31¢ | +0.38¢ | only $1,688 fills | LAC only $359 fills | 15 | 31% |
| Oklahoma City Thunder vs Los Angeles Lakers (56986) | Sun 7:00 PM | 52.0 | OKC 41.5¢ | 0.001¢ | $693 | $928 | +0.18¢ | only $693 fills | only $693 fills | LAL +0.10¢ | 18 | 21% |
| Denver Nuggets vs Sacramento Kings (56987) | Sun 9:00 PM | 54.0 | DEN 82.6¢ | 0.001¢ | $4,572 | $4,094 | +0.00¢ | +0.01¢ | +0.12¢ | SAC only $864 fills | 18 | 39% |

## By hours to tip (all snapshots so far)

| Hours to tip | Snapshots | Games | Median spread | Median ask $ ≤1¢ | Median bid $ ≤1¢ | Median ask $ ≤3¢ | Median $1,000 buy slippage |
|---|---|---|---|---|---|---|---|
| 48h+ | 21 | 7 | 0.220¢ | $1,427 | $1,040 | $1,427 | 0.24¢ |
| 24-48h | 6 | 2 | 0.007¢ | $1,391 | $1,083 | $1,438 | 0.34¢ |
| 6-24h | 3 | 1 | 0.052¢ | $1,240 | $1,787 | $3,087 | 0.48¢ |
| 2-6h | 3 | 1 | 0.261¢ | $718 | $1,004 | $5,898 | 0.78¢ |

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
| NFL: Cleveland Browns vs Cincinnati Bengals (53179) | 24.1¢ | 0.147¢ | $2,048 | $2,329 | +0.52¢ | 45.9 |
| NFL: Chicago Bears vs Jacksonville Jaguars (53180) | 60.8¢ | 0.065¢ | $521 | $2,257 | +0.87¢ | 45.9 |
| NFL: New York Giants vs San Francisco 49ers (53181) | 26.3¢ | 0.011¢ | $1,436 | $3,146 | +0.13¢ | 45.9 |
| NFL: Atlanta Falcons vs Detroit Lions (53183) | 25.9¢ | 0.013¢ | $1,074 | $2,079 | +0.32¢ | 45.9 |
| NFL: Tampa Bay Buccaneers vs Los Angeles Chargers (53184) | 72.8¢ | 0.011¢ | $10,655 | $4,627 | +0.01¢ | 45.9 |
| NFL: Tennessee Titans vs Washington Commanders (53185) | 34.4¢ | 0.059¢ | $1,563 | $3,280 | +0.15¢ | 45.9 |
| NFL: New Orleans Saints vs Green Bay Packers (53186) | 28.1¢ | 0.120¢ | $846 | $6,853 | +0.51¢ | 45.9 |
| NFL: Arizona Cardinals vs Philadelphia Eagles (53187) | 33.9¢ | 0.001¢ | $1,097 | $6,624 | +0.25¢ | 49.0 |
| NFL: Denver Broncos vs Miami Dolphins (53189) | 91.7¢ | 0.118¢ | $18,982 | $4,434 | +0.06¢ | 49.0 |
| NFL: New England Patriots vs Buffalo Bills (53191) | 19.8¢ | 0.028¢ | $313 | $788 | +0.78¢ | 49.3 |
| NFL: Minnesota Vikings vs Carolina Panthers (53194) | 74.0¢ | 0.012¢ | $5,303 | $8,242 | +0.01¢ | 49.3 |
| NFL: Pittsburgh Steelers vs Houston Texans (53196) | 45.9¢ | 0.140¢ | $1,204 | $5,964 | +0.48¢ | 53.2 |
| NFL: Seattle Seahawks vs Dallas Cowboys (53200) | 72.4¢ | 0.012¢ | $8,559 | $4,114 | +0.03¢ | 77.1 |
| CS2: PGL Major Singapore S3: Nemiga vs Legacy (58758) | 57.7¢ | 0.087¢ | $4,375 | $3,293 | +0.11¢ | 9.9 |
| CS2: PGL Major Singapore S3: Ninjas in Pyjamas vs Vitality (58759) | 20.6¢ | 0.298¢ | $362 | $371 | +0.97¢ | 9.9 |
| CS2: PGL Major Singapore S3: 1win vs MOUZ (58761) | 20.7¢ | 0.366¢ | $349 | $578 | only $554 fills | 12.4 |
| CS2: PGL Major Singapore S3: Natus Vincere vs BETBOOM (58762) | 65.3¢ | 0.395¢ | $1,312 | $1,279 | +0.32¢ | 12.4 |
| CS2: PGL Major Singapore S3: Aurora vs Falcons (58763) | 39.0¢ | 0.025¢ | $2,269 | $3,256 | +0.13¢ | 14.9 |
| CS2: PGL Major Singapore S3: G2 vs Spirit (58767) | 27.1¢ | 0.256¢ | $495 | $769 | only $495 fills | 14.9 |

## By sport and market type (latest snapshot of each market)

| Market type | Books | Median hrs to start | Median spread | Median ask $ ≤1¢ | Median bid $ ≤1¢ | Median ask $ ≤3¢ | Median bid $ ≤3¢ | $1,000 fills both sides | Snapshot |
|---|---|---|---|---|---|---|---|---|---|
| NFL game | 13 | 46 | 0.028¢ | $1,436 | $4,114 | $4,219 | $6,958 | 12 of 13 | Dec 04 20:07Z |
| English Premier League match (each 3-way outcome) | 30 | 20 | 0.141¢ | $1,272 | $2,415 | $1,682 | $2,666 | 24 of 30 | Dec 04 20:09Z |
| CS2 game | 6 | 12 | 0.277¢ | $903 | $1,024 | $1,614 | $1,069 | 3 of 6 | Dec 04 20:07Z |
| NBA game | 11 | 50 | 0.036¢ | $693 | $884 | $1,497 | $928 | 3 of 11 | Dec 04 20:00Z |
| UEFA Champions League (future) | 6 | – | 0.263¢ | $153 | $263 | $382 | $383 | 0 of 6 | Dec 04 20:08Z |
| NBA champion (future) | 8 | – | 0.170¢ | $199 | $450 | $347 | $471 | 0 of 8 | Dec 04 19:49Z |
| USA National Football League (NFL) (future) | 6 | – | 0.117¢ | $55 | $108 | $59 | $108 | 1 of 6 | Dec 04 20:08Z |
| English Premier League (future) | 6 | – | 0.782¢ | $40 | $71 | $46 | $95 | 1 of 6 | Dec 04 20:08Z |

Futures and soccer outcomes are Yes/No books, so "both sides" means Yes and No. 24h volume per game (Co-Invest `volume_24h`, Dec 4 ~20:12Z): NFL median ~$661k, NBA median ~$58k.

## Against the Oct 29 baseline

| | Oct 29 (5 games, ~7–10 days out) | 2026-12-04 (11 games, latest snapshot) |
|---|---|---|
| Median spread | 0.27¢ | 0.036¢ |
| Median ask $ within 1¢ | $917 | $693 |

## Mirror check (outcome 1 vs outcome 0)

Outcome 1 was pulled 22 times. When it was pulled within 10 s of outcome 0 (11 pulls), 8 showed at least 90% of outcome 0's levels at 100 − price with the same size; with longer gaps the book had moved (12 of 22 overall). Every mismatch inspected on Dec 4 was an order that moved between the two pulls (e.g. 56987's top two asks re-priced by 0.002¢ within 2 s; in 56983 two orders merged at one price). It is one book seen from both sides, so outcome 0 alone describes a game's market.

## Findings logged so far (WS1)

- **Co-Invest search found 9 of the 11 NBA games listed for the next 72 hours. HOU vs PHX (56980) and OKC vs LAL (56986) were not returned by 'NBA', team names, short names or the exact title; 'Lakers' returned three La Liga matches. Both books are live, and show_prediction_orderbook serves 56986 by ID.** Evidence: `data/raw/coinvest/20261204T194500Z_search_prediction_markets_log.md`. Suggested fix: Index every listed HIP-4 game for search, and match team nicknames and abbreviations (LAL, Lakers) before fuzzy matches.
- **Co-Invest's ends_at is the resolution deadline (tip + 90 days), e.g. ATL vs PHI ends_at 2027-03-05T00:00Z for a 2026-12-05T00:00Z tip. No Co-Invest field gives tip time, so 'games tonight' and time-to-tip can't be answered from the tools.** Evidence: `data/raw/hl/20261204T194100Z_outcomeMeta.json (scheduledStart, resolutionDeadline)`. Suggested fix: Return scheduledStart as starts_at and label the deadline resolves_by.
- **Liquid lists every NBA game on the schedule for Fri Dec 4 to Sun Dec 6: 11 of 11 games per CourtAI's slate (2, 2 and 7), each listed 2+ days ahead; Dec 7 games were already listed on Dec 4. In every market the first-listed team (outcome 0) is the home team.** Evidence: `data/raw/courtai/20261204T195800Z_get_slate_summary.md; data/raw/hl/20261204T194100Z_outcomeMeta.json`. Suggested fix: None needed for coverage. Label home/away in titles ('PHI @ ATL') so users don't have to infer it from order.
- **NFL game books are deeper and busier than NBA at the same horizon (~2 days out, one snapshot each). Median $ within 3c of mid: NFL ask $4,219 / bid $6,958 vs NBA ask $1,497 / bid $928. A $1,000 buy fills within 3c on both sides in 12 of 13 NFL games vs 3 of 11 NBA games. Median 24h volume per game: NFL ~$661k vs NBA ~$58k (Co-Invest volume_24h).** Evidence: `data/raw/hl/20261204T200709Z_sweep_compare_sports.jsonl; data/raw/coinvest/20261204T194500Z_search_prediction_markets_log.md`. Suggested fix: Recruit NBA market makers for the 1-3 days before tip; NFL shows the depth this venue can carry.
- **Liquid's HIP-4 catalog on Dec 4 (323 outcomes): sports game winners (15 NBA, 13 NFL, 6 CS2), 23 European soccer 3-way matches, 4 season futures (NBA, NFL, EPL, UCL), about 150 crypto/stock price markets, and one Fed rate decision. No awards (MVP returns nothing), no player props, no politics or culture markets.** Evidence: `data/raw/hl/20261204T194908Z_outcomeMeta.json.gz; data/raw/coinvest/20261204T194500Z_search_prediction_markets_log.md`. Suggested fix: Awards and player props are natural next sports listings; player props match the usage-model work.

### Corrections

- 2026-12-04T20:15:00Z: RETRACTION of the 19:50Z finding 'search returned at most 10 groups': an NFL search at 20:12Z returned 14 groups with limit 25. The NBA query returned 10 because only 10 NBA groups are indexed; the two missing games are an index gap, not a result cap.

