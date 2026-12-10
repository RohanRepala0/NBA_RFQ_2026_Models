# NBA replay, Oct 20 to Oct 31: a check against the paper record

The same replay run on dates the live job did cover, to see how far a rebuilt-afterwards backtest sits from what was logged before tip. A backtest, kept apart from `bets/`.

**Coverage:** 12 game days, 88 games, 186 players, 12,291 Kalshi contracts (points, rebounds, assists) priced 15 minutes before tip.

## 1. Projection accuracy: the model against Kalshi's own price

Each player's Kalshi ladder 15 minutes before tip implies a mean; the model's projection was made from box scores before that date. Mean absolute error against what the player actually did (players who played).

| Stat | Player-games | Model MAE | Kalshi MAE | Blend MAE (20% model) | Model closer | Model bias | Signal in the disagreement |
|---|---|---|---|---|---|---|---|
| Points | 931 | 5.54 | 5.24 | 5.25 | 45% | +0.53 | +0.00 |
| Rebounds | 901 | 2.05 | 2.02 | 2.01 | 48% | -0.01 | +0.04 |
| Assists | 794 | 1.64 | 1.56 | 1.56 | 42% | +0.18 | -0.00 |

*Signal in the disagreement*: the correlation between how far the model sat from Kalshi and how far the player then landed from Kalshi, in the same direction. Zero means the model's disagreement carried no information the price didn't already have.

Every two-sided rung (spread 10c or less, mid 3-97%), as a probability of YES. Lower is better.

| Forecast | Rungs | Brier | Log loss |
|---|---|---|---|
| Kalshi mid | 9,436 | 0.1603 | 0.4886 |
| Model | 9,436 | 0.1690 | 0.5191 |
| Blend (20% model) | 9,436 | 0.1613 | 0.4940 |

## 2. The live rules, with Kalshi standing in for the sportsbooks

The live job's rules unchanged (decision.py): the blend must clear the fee-adjusted ask by at least 4pp (6pp rebounds), the market's own fair price must not be below the ask, tail rungs are skipped, quarter Kelly with the 0.5% / 1.5% / 3% caps on a $5,000 bankroll. The market here is the Kalshi ladder's implied mean, since the books' pre-game lines can't be rebuilt.

| Stat | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 41 | 26 (27.9) | $967 | +$29.56 | +3.1% | -0.7c |
| assists | 5 | 2 (3.1) | $124 | -$25.86 | -20.9% | +1.1c |
| points | 36 | 24 (24.8) | $844 | +$55.42 | +6.6% | -0.9c |

| Week | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 41 | 26 (27.9) | $967 | +$29.56 | +3.1% | -0.7c |
| Oct 19-25 | 23 | 15 (15.3) | $546 | +$56.05 | +10.3% | -1.0c |
| Oct 26-Nov 1 | 18 | 11 (12.7) | $421 | -$26.49 | -6.3% | -0.2c |

95% interval for the yield, resampling whole game days: -17% to +20%.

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
| 2026-10-30 | CHA @ WAS | Grayson Allen 10+ YES | 76c | 32 | $24.73 | 16.2 | 14.8 | lost | -$24.73 |
| 2026-10-30 | CHI @ BOS | Matas Buzelis 10+ YES | 73c | 33 | $24.55 | 16.3 | 14.0 | won | +$8.45 |
| 2026-10-30 | CHI @ BOS | Norman Powell 15+ YES | 70c | 34 | $24.30 | 22.9 | 19.2 | won | +$9.70 |
| 2026-10-30 | IND @ MIA | Aaron Nesmith 10+ YES | 69c | 35 | $24.68 | 13.1 | 13.8 | lost | -$24.68 |
| 2026-10-30 | IND @ MIA | Giannis Antetokounmpo 6+ AST NO | 41c | 58 | $24.77 | 4.8 | 6.1 | lost | -$24.77 |
| 2026-10-31 | ATL @ NOP | Jeremiah Fears 6+ AST NO | 62c | 39 | $24.83 | 4.0 | 4.7 | lost | -$24.83 |

## 3. The model alone against Kalshi's asks

What the projection would have bought with no market anchor: its own probability at least the live edge above the all-in ask, one pick per player and stat, same sizing caps. The live rules refuse these ("model-only value"); this measures whether that refusal was right.

| Stat | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 117 | 45 (62.4) | $1,799 | -$132.40 | -7.4% | -1.7c |
| assists | 28 | 11 (13.1) | $256 | +$2.06 | +0.8% | -1.9c |
| points | 59 | 25 (34.4) | $1,020 | -$109.08 | -10.7% | -1.4c |
| rebounds | 30 | 9 (14.9) | $523 | -$25.38 | -4.8% | -2.0c |

| Model edge | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 117 | 45 (62.4) | $1,799 | -$132.40 | -7.4% | -1.7c |
| 4-6pp | 3 | 2 (1.1) | $0.92 | +$1.08 | +117.4% | -1.3c |
| 6-9pp | 10 | 3 (3.5) | $27.35 | -$23.35 | -85.4% | -1.5c |
| 9-12pp | 39 | 14 (19.9) | $405 | +$31.61 | +7.8% | -2.1c |
| 12-15pp | 65 | 26 (37.9) | $1,366 | -$141.74 | -10.4% | -1.5c |

| Week | Tickets | Won (expected) | Staked | P&L | Yield | CLV |
|---|---|---|---|---|---|---|
| All | 117 | 45 (62.4) | $1,799 | -$132.40 | -7.4% | -1.7c |
| Oct 19-25 | 59 | 25 (28.5) | $900 | +$183.17 | +20.4% | -1.6c |
| Oct 26-Nov 1 | 58 | 20 (33.9) | $900 | -$315.57 | -35.1% | -1.7c |

95% interval for the yield, resampling whole game days: -36% to +25%.

## Check against the live paper record

These dates have a real paper record in `bets/ledger.csv`, logged before tip with the sportsbooks' consensus as the anchor and the hand-built rotations of the day (which the replay also uses).

| | Tickets | Won (expected) | Staked | P&L | Yield |
|---|---|---|---|---|---|
| Live paper record | 79 | 35 (45.2) | $1,419 | -$362.44 | -25.5% |
| Replay, live rules on Kalshi | 41 | 26 (27.9) | $967 | +$29.56 | +3.1% |
| Replay, model alone | 117 | 45 (62.4) | $1,799 | -$132.40 | -7.4% |

3 of the replay's 41 live-rule tickets are contracts the live job also ticketed (same contract and side; 79 live contracts in all).

## Method and limits

- **Rebuilt after the fact.** Projections use only box scores from earlier dates; Kalshi prices are the last 1-minute candle at or before tip - 15m; results are Kalshi's settlements (a player who never checked in settles at Kalshi's fair price).
- **Who played is known.** A rotation player missing from the game's box score is treated as out, as the injury report would have said by T-15m. Nothing else from the game is read.
- **No sportsbook consensus.** SportsGameOdds overwrites finished games' per-book quotes with in-game ones; only its own blended close survives, which this project doesn't use.
- **Not the live strategy.** With Kalshi's own ladder as the anchor, the same rules pick mostly different contracts from the ones the live job picked with the sportsbooks. `docs/REPLAY_OCTOBER.md` puts the two side by side on dates with a live record.
- **Fills are assumed.** Candles carry prices, not depth: each ticket assumes its size was available at the top ask. Stakes are at most $25; the live tickets in October found a median of 166 contracts at or under their limit.
- **Correlated sample.** Bets on one slate share news and minutes; treat these as a few dozen independent days, not hundreds of independent bets.

Reproduce: `python -m cold_start_usage.cli replay --start 2026-10-20 --end 2026-10-31`. Tickets, decision rows and the accuracy table are written under `data/replay/` (git-ignored).
