# NBA replay, Oct 20 to Oct 28: a check against the paper record

The same replay run on dates the live job did cover, to see how far a rebuilt-afterwards backtest sits from what was logged before tip. A backtest, kept apart from `bets/`.

**Coverage:** 9 game days, 68 games, 185 players, 9,420 Kalshi contracts (points, rebounds, assists) priced 15 minutes before tip.

## 1. Projection accuracy: the model against Kalshi's own price

Each player's Kalshi ladder 15 minutes before tip implies a mean; the model's projection was made from box scores before that date. Mean absolute error against what the player actually did (players who played).

| Stat | Player-games | Model MAE | Kalshi MAE | Blend MAE (20% model) | Model closer | Model bias | Signal in the disagreement |
|---|---|---|---|---|---|---|---|
| Points | 713 | 5.33 | 5.04 | 5.04 | 45% | +0.53 | +0.02 |
| Rebounds | 681 | 2.14 | 2.11 | 2.11 | 48% | -0.02 | +0.07 |
| Assists | 594 | 1.65 | 1.54 | 1.55 | 40% | +0.23 | +0.00 |

*Signal in the disagreement*: the correlation between how far the model sat from Kalshi and how far the player then landed from Kalshi, in the same direction. Zero means the model's disagreement carried no information the price didn't already have.

Every two-sided rung (spread 10c or less, mid 3-97%), as a probability of YES. Lower is better.

| Forecast | Rungs | Brier | Log loss |
|---|---|---|---|
| Kalshi mid | 7,123 | 0.1601 | 0.4874 |
| Model | 7,123 | 0.1688 | 0.5176 |
| Blend (20% model) | 7,123 | 0.1607 | 0.4911 |

## 2. The live rules, with Kalshi standing in for the sportsbooks

The live job's rules unchanged (decision.py): the blend must clear the fee-adjusted ask by at least 4pp (6pp rebounds), the market's own fair price must not be below the ask, tail rungs are skipped, quarter Kelly with the 0.5% / 1.5% / 3% caps on a $5,000 bankroll. The market here is the Kalshi ladder's implied mean, since the books' pre-game lines can't be rebuilt.

| Stat | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 35 | 24 (23.6) | $820 | +$110.42 | +13.5% | -0.9c |
| assists | 3 | 2 (2.0) | $74.26 | +$23.74 | +32.0% | +0.2c |
| points | 32 | 22 (21.6) | $745 | +$86.68 | +11.6% | -1.0c |

| Week | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 35 | 24 (23.6) | $820 | +$110.42 | +13.5% | -0.9c |
| Oct 19-25 | 23 | 15 (15.3) | $546 | +$56.05 | +10.3% | -1.0c |
| Oct 26-Nov 1 | 12 | 9 (8.4) | $274 | +$54.37 | +19.9% | -0.6c |

95% interval for the yield, resampling whole game days: -1% to +29%.

| Date | Game | Contract | Ask | Contracts | Stake | Model | Kalshi | Result | P&L |
|---|---|---|---|---|---|---|---|---|---|
| 2026-10-21 | CHI @ TOR | Matas Buzelis 15+ YES | 56c | 43 | $24.83 | 18.6 | 16.0 | won | +$18.17 |
| 2026-10-21 | UTA @ MEM | Jaylen Wells 10+ YES | 56c | 43 | $24.83 | 12.9 | 10.6 | won | +$18.17 |
| 2026-10-21 | UTA @ MEM | Ty Jerome 15+ YES | 75c | 32 | $24.42 | 23.4 | 20.3 | won | +$7.58 |
| 2026-10-21 | IND @ NOP | Jarace Walker 10+ YES | 45c | 53 | $24.77 | 12.0 | 9.2 | lost | -$24.77 |
| 2026-10-21 | DAL @ HOU | Naji Marshall 15+ NO | 70c | 34 | $24.30 | 8.7 | 11.4 | lost | -$24.30 |
| 2026-10-21 | DAL @ HOU | Tari Eason 10+ YES | 48c | 50 | $24.88 | 12.4 | 9.6 | lost | -$24.88 |
| 2026-10-21 | GSW @ LAL | Luka Dončić 25+ NO | 15c | 10 | $1.59 | 32.8 | 32.8 | lost | -$1.59 |
| 2026-10-22 | CLE @ PHI | James Harden 15+ YES | 69c | 35 | $24.68 | 22.4 | 18.4 | won | +$10.32 |
| 2026-10-23 | CHI @ MIL | Tre Jones 10+ YES | 48c | 50 | $24.88 | 12.6 | 9.6 | won | +$25.12 |
| 2026-10-23 | MIN @ ORL | LaMelo Ball 15+ YES | 73c | 33 | $24.55 | 24.0 | 19.7 | lost | -$24.55 |
| 2026-10-23 | MIN @ ORL | Rudy Gobert 10+ YES | 49c | 49 | $24.87 | 12.4 | 9.6 | won | +$24.13 |
| 2026-10-23 | POR @ SAC | De'Andre Hunter 10+ YES | 61c | 39 | $24.44 | 14.3 | 11.4 | lost | -$24.44 |
| 2026-10-23 | POR @ SAC | Zach LaVine 15+ YES | 72c | 34 | $24.96 | 23.6 | 19.4 | won | +$9.04 |
| 2026-10-24 | MIA @ CHA | Dennis Schröder 10+ YES | 67c | 36 | $24.68 | 12.6 | 14.3 | won | +$11.32 |
| 2026-10-24 | MIA @ CHA | Giannis Antetokounmpo 6+ AST NO | 42c | 57 | $24.92 | 4.7 | 6.1 | won | +$32.08 |
| 2026-10-24 | MIA @ CHA | Grayson Allen 10+ YES | 74c | 33 | $24.87 | 17.0 | 14.3 | won | +$8.13 |
| 2026-10-24 | MIL @ PHI | Anfernee Simons 10+ YES | 56c | 43 | $24.83 | 12.8 | 10.6 | lost | -$24.83 |
| 2026-10-24 | MIL @ PHI | Ryan Rollins 10+ YES | 72c | 34 | $24.96 | 13.6 | 14.3 | won | +$9.04 |
| 2026-10-24 | WAS @ CHI | Matas Buzelis 10+ YES | 74c | 33 | $24.87 | 16.0 | 14.5 | won | +$8.13 |
| 2026-10-25 | LAL @ UTA | Darryn Peterson 4+ AST NO | 58c | 41 | $24.48 | 2.1 | 3.2 | won | +$16.52 |
| 2026-10-25 | IND @ BKN | Ivica Zubac 10+ YES | 74c | 33 | $24.87 | 10.9 | 14.6 | lost | -$24.87 |
| 2026-10-25 | LAC @ OKC | Keaton Wagler 10+ YES | 54c | 44 | $24.53 | 12.9 | 10.4 | won | +$19.47 |
| 2026-10-25 | DET @ PHI | Duncan Robinson 10+ YES | 64c | 38 | $24.94 | 14.8 | 12.2 | won | +$13.06 |
| 2026-10-26 | MIN @ CLE | Ayo Dosunmu 2+ AST YES | 79c | 31 | $24.86 | 4.6 | 3.4 | lost | -$24.86 |
| 2026-10-26 | MIN @ CLE | Jaden McDaniels 15+ YES | 52c | 46 | $24.73 | 17.8 | 15.2 | lost | -$24.73 |
| 2026-10-26 | MIN @ CLE | Jonathan Kuminga 10+ YES | 61c | 39 | $24.44 | 14.0 | 11.4 | won | +$14.56 |
| 2026-10-26 | CHI @ BOS | Matas Buzelis 10+ YES | 74c | 33 | $24.87 | 17.1 | 14.5 | won | +$8.13 |
| 2026-10-26 | CHI @ BOS | Norman Powell 15+ YES | 67c | 36 | $24.68 | 22.0 | 18.3 | won | +$11.32 |
| 2026-10-26 | ATL @ HOU | Reed Sheppard 10+ YES | 45c | 53 | $24.77 | 11.9 | 10.6 | won | +$28.23 |
| 2026-10-26 | GSW @ DEN | DeMar DeRozan 10+ YES | 72c | 2 | $1.47 | 16.0 | 13.5 | won | +$0.53 |
| 2026-10-27 | POR @ LAL | Jrue Holiday 10+ YES | 56c | 43 | $24.83 | 13.6 | 10.7 | won | +$18.17 |
| 2026-10-28 | CHA @ DET | Daniss Jenkins 10+ YES | 45c | 53 | $24.77 | 11.2 | 9.2 | won | +$28.23 |
| 2026-10-28 | SAS @ UTA | Darryn Peterson 10+ YES | 71c | 34 | $24.64 | 11.7 | 14.6 | won | +$9.36 |
| 2026-10-28 | OKC @ DAL | Jared McCain 15+ YES | 59c | 41 | $24.89 | 10.4 | 17.2 | lost | -$24.89 |
| 2026-10-28 | OKC @ DAL | Kyrie Irving 25+ NO | 69c | 35 | $24.68 | 16.9 | 20.4 | won | +$10.32 |

## 3. The model alone against Kalshi's asks

What the projection would have bought with no market anchor: its own probability at least the live edge above the all-in ask, one pick per player and stat, same sizing caps. The live rules refuse these ("model-only value"); this measures whether that refusal was right.

| Stat | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 89 | 33 (46.1) | $1,350 | -$65.74 | -4.9% | -1.7c |
| assists | 23 | 10 (10.5) | $229 | +$26.56 | +11.6% | -1.8c |
| points | 42 | 15 (23.7) | $697 | -$109.10 | -15.7% | -1.6c |
| rebounds | 24 | 8 (11.9) | $423 | +$16.80 | +4.0% | -1.8c |

| Model edge | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 89 | 33 (46.1) | $1,350 | -$65.74 | -4.9% | -1.7c |
| 4-6pp | 1 | 1 (0.4) | $0.34 | +$0.66 | +194.1% | +0.0c |
| 6-9pp | 10 | 3 (3.5) | $27.35 | -$23.35 | -85.4% | -1.5c |
| 9-12pp | 29 | 10 (14.4) | $328 | +$2.75 | +0.8% | -2.0c |
| 12-15pp | 49 | 19 (27.8) | $994 | -$45.80 | -4.6% | -1.6c |

| Week | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 89 | 33 (46.1) | $1,350 | -$65.74 | -4.9% | -1.7c |
| Oct 19-25 | 59 | 25 (28.5) | $900 | +$183.17 | +20.4% | -1.6c |
| Oct 26-Nov 1 | 30 | 8 (17.6) | $450 | -$248.91 | -55.3% | -1.8c |

95% interval for the yield, resampling whole game days: -42% to +37%.

## Check against the live paper record

These dates have a real paper record in `bets/ledger.csv`, logged before tip with the sportsbooks' consensus as the anchor and the hand-built rotations of the day (which the replay also uses).

| | Tickets | Won (expected) | Staked | P&L | Yield |
|---|---|---|---|---|---|
| Live paper record | 55 | 23 (31.1) | $1,028 | -$263.80 | -25.7% |
| Replay, live rules on Kalshi | 35 | 24 (23.6) | $820 | +$110.42 | +13.5% |
| Replay, model alone | 89 | 33 (46.1) | $1,350 | -$65.74 | -4.9% |

3 of the replay's 35 live-rule tickets are contracts the live job also ticketed (same contract and side; 55 live contracts in all).

## Method and limits

- **Rebuilt after the fact.** Projections use only box scores from earlier dates; Kalshi prices are the last 1-minute candle at or before tip - 15m; results are Kalshi's settlements (a player who never checked in settles at Kalshi's fair price).
- **Who played is known.** A rotation player missing from the game's box score is treated as out, as the injury report would have said by T-15m. Nothing else from the game is read.
- **No sportsbook consensus.** SportsGameOdds overwrites finished games' per-book quotes with in-game ones; only its own blended close survives, which this project doesn't use.
- **Not the live strategy.** With Kalshi's own ladder as the anchor, the same rules pick mostly different contracts from the ones the live job picked with the sportsbooks. `docs/REPLAY_OCTOBER.md` puts the two side by side on dates with a live record.
- **Fills are assumed.** Candles carry prices, not depth: each ticket assumes its size was available at the top ask. Stakes are at most $25; the live tickets in October found a median of 166 contracts at or under their limit.
- **Correlated sample.** Bets on one slate share news and minutes; treat these as a few dozen independent days, not hundreds of independent bets.

Reproduce: `python -m cold_start_usage.cli replay --start 2026-10-20 --end 2026-10-28`. Tickets, decision rows and the accuracy table are written under `data/replay/` (git-ignored).
