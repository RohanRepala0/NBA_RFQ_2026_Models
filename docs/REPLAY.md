# NBA replay, Nov 1 to Nov 22

A backtest of the projection model on the dates the live job missed. Nothing here was logged before the games: it is rebuilt afterwards from SportsGameOdds box scores and Kalshi's public price history, and it is kept apart from the paper record in `bets/`.

**Coverage:** 21 game days, 160 games, 286 players, 26,171 Kalshi contracts (points, rebounds, assists) priced 15 minutes before tip.

## 1. Projection accuracy: the model against Kalshi's own price

Each player's Kalshi ladder 15 minutes before tip implies a mean; the model's projection was made from box scores before that date. Mean absolute error against what the player actually did (players who played).

| Stat | Player-games | Model MAE | Kalshi MAE | Blend MAE (20% model) | Model closer | Model bias |
|---|---|---|---|---|---|---|
| Points | 2,099 | 5.19 | 4.91 | 4.91 | 45% | -0.76 |
| Rebounds | 2,028 | 2.06 | 1.97 | 1.97 | 49% | -0.23 |
| Assists | 1,709 | 1.64 | 1.61 | 1.60 | 50% | -0.28 |

Every two-sided rung (spread 10c or less, mid 3-97%), as a probability of YES. Lower is better.

| Forecast | Rungs | Brier | Log loss |
|---|---|---|---|
| Kalshi mid | 20,778 | 0.1591 | 0.4856 |
| Model | 20,778 | 0.1703 | 0.5266 |
| Blend (20% model) | 20,778 | 0.1603 | 0.4924 |

## 2. The live rules, with Kalshi standing in for the sportsbooks

The live job's rules unchanged (decision.py): the blend must clear the fee-adjusted ask by at least 4pp (6pp rebounds), the market's own fair price must not be below the ask, tail rungs are skipped, quarter Kelly with the 0.5% / 1.5% / 3% caps on a $5,000 bankroll. The market here is the Kalshi ladder's implied mean, since the books' pre-game lines can't be rebuilt.

| Stat | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 71 | 49 (51.7) | $1,701 | +$13.09 | +0.8% | -1.0c |
| assists | 11 | 6 (6.7) | $272 | -$6.03 | -2.2% | -0.8c |
| points | 56 | 41 (42.2) | $1,330 | +$26.83 | +2.0% | -0.9c |
| rebounds | 4 | 2 (2.7) | $98.71 | -$7.71 | -7.8% | -2.2c |

| Week | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 71 | 49 (51.7) | $1,701 | +$13.09 | +0.8% | -1.0c |
| Oct 26-Nov 1 | 1 | 1 (0.7) | $24.68 | +$15.32 | +62.1% | +2.5c |
| Nov 2-8 | 25 | 14 (17.5) | $594 | -$109.75 | -18.5% | -1.2c |
| Nov 9-15 | 15 | 13 (10.8) | $368 | +$124.07 | +33.7% | -1.9c |
| Nov 16-22 | 30 | 21 (22.7) | $715 | -$16.55 | -2.3% | -0.4c |

95% interval for the yield, resampling whole game days: -16% to +20%.

| Date | Game | Contract | Ask | Contracts | Stake | Model | Kalshi | Result | P&L |
|---|---|---|---|---|---|---|---|---|---|
| 2026-11-01 | TOR @ LAL | Collin Murray-Boyles 8+ REB NO | 60c | 40 | $24.68 | 4.5 | 6.6 | won | +$15.32 |
| 2026-11-02 | ATL @ IND | Aaron Wiggins 10+ YES | 70c | 34 | $24.30 | 14.1 | 14.8 | lost | -$24.30 |
| 2026-11-02 | ATL @ IND | Onyeka Okongwu 10+ REB NO | 54c | 44 | $24.53 | 7.3 | 9.1 | lost | -$24.53 |
| 2026-11-02 | MIL @ MIN | Jaden McDaniels 15+ YES | 68c | 35 | $24.34 | 19.4 | 18.9 | lost | -$24.34 |
| 2026-11-02 | MIL @ MIN | Ryan Rollins 10+ YES | 65c | 37 | $24.64 | 13.3 | 12.5 | won | +$12.36 |
| 2026-11-02 | SAC @ DAL | Precious Achiuwa 10+ YES | 62c | 39 | $24.83 | 15.7 | 12.2 | lost | -$24.83 |
| 2026-11-02 | POR @ DEN | Scoot Henderson 4+ AST NO | 61c | 39 | $24.44 | 2.2 | 3.1 | won | +$14.56 |
| 2026-11-04 | ATL @ WAS | Dyson Daniels 6+ AST NO | 50c | 48 | $24.84 | 3.9 | 5.6 | lost | -$24.84 |
| 2026-11-04 | CHI @ NYK | Matas Buzelis 15+ YES | 40c | 59 | $24.60 | 16.9 | 13.9 | lost | -$24.60 |
| 2026-11-04 | MIL @ BOS | Brayden Burries 15+ NO | 67c | 36 | $24.68 | 9.7 | 11.7 | won | +$11.32 |
| 2026-11-04 | MIL @ BOS | Payton Pritchard 15+ YES | 69c | 35 | $24.68 | 14.2 | 19.4 | lost | -$24.68 |
| 2026-11-04 | CLE @ OKC | Jared McCain 10+ YES | 69c | 35 | $24.68 | 12.8 | 13.6 | lost | -$24.68 |
| 2026-11-05 | ORL @ PHX | Oso Ighodaro 6+ REB NO | 47c | 51 | $24.86 | 4.2 | 5.8 | won | +$26.14 |
| 2026-11-05 | MIA @ GSW | Klay Thompson 10+ YES | 63c | 38 | $24.57 | 13.5 | 11.9 | won | +$13.43 |
| 2026-11-06 | WAS @ ATL | Dyson Daniels 6+ AST NO | 47c | 51 | $24.86 | 4.1 | 5.7 | lost | -$24.86 |
| 2026-11-06 | MIN @ NOP | LaMelo Ball 30+ NO | 81c | 30 | $24.63 | 18.5 | 22.0 | won | +$5.37 |
| 2026-11-06 | TOR @ MIL | RJ Barrett 6+ AST NO | 59c | 41 | $24.89 | 3.8 | 5.0 | won | +$16.11 |
| 2026-11-07 | BKN @ ATL | Nolan Traore 10+ YES | 61c | 39 | $24.44 | 14.0 | 11.4 | won | +$14.56 |
| 2026-11-07 | BKN @ ATL | Onyeka Okongwu 10+ YES | 72c | 34 | $24.96 | 16.2 | 13.5 | won | +$9.04 |
| 2026-11-08 | PHI @ CHI | Matas Buzelis 10+ YES | 73c | 33 | $24.55 | 15.4 | 14.2 | won | +$8.45 |
| 2026-11-08 | LAL @ DET | Quentin Grimes 4+ AST NO | 61c | 39 | $24.44 | 2.3 | 3.1 | lost | -$24.44 |
| 2026-11-08 | LAL @ DET | Sandro Mamukelashvili 15+ NO | 76c | 32 | $24.73 | 8.1 | 10.5 | won | +$7.27 |
| 2026-11-08 | UTA @ MIN | Terrence Shannon Jr. 15+ NO | 71c | 34 | $24.64 | 8.5 | 11.2 | won | +$9.36 |
| 2026-11-08 | MIA @ SAC | Darius Acuff Jr. 8+ AST NO | 56c | 43 | $24.83 | 5.1 | 7.1 | lost | -$24.83 |
| 2026-11-08 | MIA @ SAC | Davion Mitchell 10+ YES | 70c | 3 | $2.15 | 14.0 | 13.5 | won | +$0.85 |
| 2026-11-08 | MIA @ SAC | Klay Thompson 10+ YES | 65c | 37 | $24.64 | 14.4 | 12.2 | won | +$12.36 |
| 2026-11-09 | LAL @ ATL | Aaron Wiggins 10+ YES | 70c | 34 | $24.30 | 14.0 | 13.6 | won | +$9.70 |
| 2026-11-09 | MEM @ TOR | RJ Barrett 25+ NO | 43c | 55 | $24.60 | 21.3 | 25.4 | won | +$30.40 |
| 2026-11-09 | DEN @ HOU | Marcus Smart 4+ AST NO | 77c | 31 | $24.26 | 1.9 | 2.1 | won | +$6.74 |
| 2026-11-10 | MIA @ UTA | Darryn Peterson 6+ AST NO | 48c | 50 | $24.88 | 4.2 | 5.7 | won | +$25.12 |
| 2026-11-10 | MIA @ UTA | Klay Thompson 10+ YES | 73c | 33 | $24.55 | 15.4 | 13.9 | won | +$8.45 |
| 2026-11-10 | ORL @ SAC | Keegan Murray 15+ NO | 83c | 29 | $24.36 | 6.4 | 9.4 | won | +$4.64 |
| 2026-11-11 | WAS @ IND | Andrew Nembhard 8+ AST NO | 46c | 52 | $24.83 | 6.5 | 7.7 | lost | -$24.83 |
| 2026-11-11 | CLE @ NYK | Meleek Thomas 15+ NO | 80c | 30 | $24.34 | 7.7 | 9.6 | won | +$5.66 |
| 2026-11-12 | DET @ WAS | Kyshawn George 10+ YES | 75c | 32 | $24.42 | 16.0 | 14.4 | won | +$7.58 |
| 2026-11-13 | UTA @ HOU | Ace Bailey 15+ YES | 44c | 54 | $24.70 | 16.2 | 14.2 | won | +$29.30 |
| 2026-11-13 | UTA @ HOU | Brice Sensabaugh 5+ YES | 77c | 31 | $24.26 | 9.6 | 8.7 | won | +$6.74 |
| 2026-11-14 | DAL @ CLE | Zaccharie Risacher 5+ YES | 63c | 38 | $24.57 | 8.3 | 6.2 | won | +$13.43 |
| 2026-11-14 | BKN @ MEM | Danny Wolf 15+ NO | 73c | 33 | $24.55 | 8.3 | 10.6 | won | +$8.45 |
| 2026-11-15 | IND @ PHI | Aaron Nesmith 15+ NO | 57c | 42 | $24.67 | 11.1 | 12.8 | won | +$17.33 |
| 2026-11-15 | HOU @ WAS | Deandre Ayton 2+ REB YES | 71c | 34 | $24.64 | 3.6 | 3.4 | lost | -$24.64 |
| 2026-11-16 | PHI @ BKN | Anfernee Simons 15+ NO | 75c | 32 | $24.42 | 9.0 | 10.4 | won | +$7.58 |
| 2026-11-16 | POR @ MIN | Bones Hyland 15+ NO | 74c | 33 | $24.87 | 10.0 | 10.3 | won | +$8.13 |
| 2026-11-17 | NYK @ TOR | Miles McBride 5+ YES | 68c | 35 | $24.34 | 8.2 | 6.8 | lost | -$24.34 |
| 2026-11-17 | POR @ MIN | Damian Lillard 15+ YES | 81c | 30 | $24.63 | 17.4 | 23.2 | won | +$5.37 |
| 2026-11-17 | DET @ SAS | Javonte Green 10+ NO | 68c | 35 | $24.34 | 5.3 | 7.3 | won | +$10.66 |
| 2026-11-17 | UTA @ LAC | Max Strus 15+ NO | 79c | 31 | $24.86 | 7.7 | 9.8 | won | +$6.14 |
| 2026-11-17 | CHA @ LAL | Coby White 10+ YES | 77c | 31 | $24.26 | 9.8 | 15.4 | won | +$6.74 |
| 2026-11-17 | CHA @ LAL | Luka Dončić 30+ NO | 21c | 112 | $24.83 | 30.8 | 37.3 | lost | -$24.83 |
| 2026-11-18 | MEM @ CLE | Mario Hezonja 15+ NO | 78c | 31 | $24.56 | 7.7 | 10.3 | lost | -$24.56 |
| 2026-11-18 | MEM @ CLE | Zach Edey 15+ NO | 80c | 30 | $24.34 | 8.5 | 9.7 | won | +$5.66 |
| 2026-11-18 | MIL @ MIA | Klay Thompson 10+ YES | 74c | 33 | $24.87 | 16.9 | 13.9 | won | +$8.13 |
| 2026-11-18 | HOU @ IND | Reed Sheppard 5+ YES | 72c | 34 | $24.96 | 9.0 | 7.5 | won | +$9.04 |
| 2026-11-18 | PHI @ ORL | Kentavious Caldwell-Pope 10+ NO | 71c | 2 | $1.45 | 5.2 | 6.7 | won | +$0.55 |
| 2026-11-18 | PHI @ ORL | LeBron James 8+ AST NO | 50c | 48 | $24.84 | 5.8 | 7.5 | won | +$23.16 |
| 2026-11-18 | PHI @ ORL | VJ Edgecombe 10+ YES | 73c | 33 | $24.55 | 13.0 | 15.0 | won | +$8.45 |
| 2026-11-19 | NYK @ MIN | Bones Hyland 5+ YES | 77c | 31 | $24.26 | 10.0 | 8.7 | won | +$6.74 |
| 2026-11-20 | CHA @ ATL | Jalen Johnson 8+ AST NO | 42c | 57 | $24.92 | 6.1 | 8.1 | won | +$32.08 |
| 2026-11-20 | IND @ CLE | Quenton Jackson 5+ YES | 73c | 33 | $24.55 | 9.8 | 7.5 | lost | -$24.55 |
| 2026-11-20 | PHX @ UTA | Brice Sensabaugh 10+ YES | 63c | 38 | $24.57 | 14.3 | 11.7 | won | +$13.43 |
| 2026-11-20 | PHX @ UTA | Collin Gillespie 15+ NO | 79c | 31 | $24.86 | 9.4 | 9.5 | lost | -$24.86 |
| 2026-11-20 | SAC @ LAL | Keegan Murray 15+ NO | 73c | 33 | $24.55 | 8.4 | 11.0 | won | +$8.45 |
| 2026-11-20 | HOU @ DEN | DeMar DeRozan 15+ NO | 78c | 31 | $24.56 | 8.7 | 10.0 | lost | -$24.56 |
| 2026-11-21 | MIL @ PHI | Ryan Rollins 15+ NO | 69c | 35 | $24.68 | 9.3 | 11.5 | won | +$10.32 |
| 2026-11-21 | MEM @ MIN | Trey Lyles 5+ YES | 60c | 40 | $24.68 | 7.3 | 5.8 | lost | -$24.68 |
| 2026-11-22 | OKC @ MIA | Jared McCain 15+ YES | 69c | 35 | $24.68 | 14.8 | 19.7 | won | +$10.32 |
| 2026-11-22 | DEN @ CHI | Buddy Hield 15+ NO | 68c | 35 | $24.34 | 9.7 | 11.5 | lost | -$24.34 |
| 2026-11-22 | DAL @ UTA | Brice Sensabaugh 10+ YES | 68c | 35 | $24.34 | 15.0 | 12.8 | won | +$10.66 |
| 2026-11-22 | IND @ NYK | Josh Hart 15+ NO | 80c | 30 | $24.34 | 7.1 | 9.5 | won | +$5.66 |
| 2026-11-22 | BOS @ GSW | Charles Bassey 5+ YES | 75c | 32 | $24.42 | 10.5 | 8.0 | won | +$7.58 |
| 2026-11-22 | BOS @ GSW | Luka Garza 10+ NO | 69c | 35 | $24.68 | 5.9 | 7.1 | lost | -$24.68 |

## 3. The model alone against Kalshi's asks

What the projection would have bought with no market anchor: its own probability at least the live edge above the all-in ask, one pick per player and stat, same sizing caps. The live rules refuse these ("model-only value"); this measures whether that refusal was right.

| Stat | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 198 | 92 (120.4) | $3,149 | -$495.83 | -15.7% | -0.6c |
| assists | 54 | 24 (32.3) | $850 | -$128.15 | -15.1% | -0.8c |
| points | 78 | 43 (49.4) | $1,347 | -$114.79 | -8.5% | -0.8c |
| rebounds | 66 | 25 (38.6) | $952 | -$252.89 | -26.6% | -0.3c |

| Model edge | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 198 | 92 (120.4) | $3,149 | -$495.83 | -15.7% | -0.6c |
| 4-6pp | 6 | 2 (1.9) | $75.01 | -$33.01 | -44.0% | -1.0c |
| 6-9pp | 13 | 4 (5.0) | $4.38 | -$0.38 | -8.7% | +0.0c |
| 9-12pp | 41 | 18 (21.4) | $433 | +$59.49 | +13.8% | -0.8c |
| 12-15pp | 138 | 68 (92.1) | $2,637 | -$521.93 | -19.8% | -0.6c |

| Week | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 198 | 92 (120.4) | $3,149 | -$495.83 | -15.7% | -0.6c |
| Oct 26-Nov 1 | 9 | 3 (4.7) | $150 | -$72.81 | -48.6% | -1.7c |
| Nov 2-8 | 55 | 23 (32.9) | $900 | -$269.67 | -30.0% | -0.7c |
| Nov 9-15 | 66 | 33 (41.0) | $1,050 | +$25.38 | +2.4% | -0.9c |
| Nov 16-22 | 68 | 33 (41.7) | $1,050 | -$178.73 | -17.0% | -0.0c |

95% interval for the yield, resampling whole game days: -31% to +0%.

## Method and limits

- **Rebuilt after the fact.** Projections use only box scores from earlier dates; Kalshi prices are the last 1-minute candle at or before tip - 15m; results are Kalshi's settlements (a player who never checked in settles at Kalshi's fair price).
- **Who played is known.** A rotation player missing from the game's box score is treated as out, as the injury report would have said by T-15m. Nothing else from the game is read.
- **No sportsbook consensus.** SportsGameOdds overwrites finished games' per-book quotes with in-game ones; only its own blended close survives, which this project doesn't use.
- **Fills are assumed.** Candles carry prices, not depth: each ticket assumes its size was available at the top ask. Stakes are at most $25; the live tickets in October found a median of 166 contracts at or under their limit.
- **Correlated sample.** Bets on one slate share news and minutes; treat these as a few dozen independent days, not hundreds of independent bets.

Reproduce: `python -m cold_start_usage.cli replay --start 2026-11-01 --end 2026-11-22`. Tickets, decision rows and the accuracy table are written under `data/replay/` (git-ignored).
