# Ideas

Written by the Research agent (`.claude/agents/research.md`): at most 5 rules a night, each one the Quant can code without asking. Entries are added, never edited. A later night can drop an idea in a new entry.

## Already tried

These count toward the luck bar and are not sent again under any name. The Quant logs each one in `trials.csv` on page 04.

| Idea | Tested on | Result after fees |
|---|---|---|
| Model gap vs Kalshi | Nov 1 to Dec 8; Dec 10 to 23 | Where the gap was 15+ points, the model said 71% and those won 46%: −10.5% ([GAP_CHECK](../docs/GAP_CHECK.md)) |
| L10 hit rate vs Kalshi | Nov 7 to Dec 8 | The bigger the gap, the bigger the loss: −10.7% at 30+ |
| The prop page's top 10 | Nov 1 to Dec 8; Dec 10 to 23 | −13.7%; −5.5% |
| The other side of the page's picks | Dec 10 to 23, unseen | −3.8% (found after looking at Nov 1 to Dec 8) |
| Model plus sportsbook consensus (the live paper tickets) | Oct 20 on | 79 tickets, −25.5%, closing line value −0.5c ([SEASON](../bets/SEASON.md)) |
| Price-bucket calibration on Kalshi (the long-shot bias) | 2025-26 | −8.9% at 15 minutes before tip ([BACKTEST](../docs/BACKTEST.md)) |
| Ladder fit on Kalshi, taking the ask | 2025-26 | −3.1% to −5.1% |
| Ladder fit as resting limit orders, 60 minutes before tip | 2025-26 | +4.8%, range −2.6% to +11.4%; never scored on its holdout (see "Held for Rohan") |
| Ladder arbitrage on Kalshi | 2025-26 | Never fired |
| Teammate vacuum | 2025-26 | 3 fills, too few to judge |
| Reversion, 1-minute moves | 2025-26 | −21.0% |
| Momentum, 1-minute moves | 2025-26 | +2.6%, range −14% to +17% |

## 2026-12-25

**Data read:** 2026-12-25 23:56 UTC, about an hour before OKC @ MIN tipped, with DEN @ GSW also still pre-tip. Kalshi's public market list and order books (series KXNBAPTS, KXNBAREB, KXNBAAST), and Polymarket US's gateway events and books, via `python -m cold_start_usage.crossvenue`. Rows were saved to `reports/crossvenue_2026-12-25_2355.csv`.

| | Kalshi | Polymarket US |
|---|---:|---:|
| Markets | 287 | 391 |
| Two-sided | 286 | 383 |
| Median spread | 1c | 1c |
| Fee per contract at 50c | 1.8c | 1.7c |

287 lines were listed on both venues.

### R1. Cross-venue arbitrage

- **Rule:** 15 minutes before tip, for every player and stat listed on both venues, buy YES N+ on one venue and NO M+ (M at least N) on the other when the two prices to fill 10 contracts, fees included, add up to $0.99 or less. That locks in at least 1c. Size: the most contracts both books fill at those prices, up to the 2% cap.
- **Reason:** the two venues are separate order books, and few traders quote both, so a move on one isn't always matched on the other. The pair pays at least $1 whatever the player does, so it needs no forecast.
- **Data:** at top-of-book, 2 of 1,736 pairs cost under $1: Brandon Williams 20+ points, 2.9c locked in, and Kris Dunn 15+ points, 0.4c. Both were dust: the Polymarket US asks behind them were for 0.06 of a contract. At 10 contracts, 0 of 1,705 pairs cost under $1, and the cheapest cost $1.015.
- **Costs to beat:** both fees, about 1.7c to 1.8c each at 50c and less near the tails. They're already inside the prices the rule checks.
- **Risk:** a player who doesn't play. The venues settle him at fair prices they set separately, so the pair can pay a little under $1.
- **Test:** the project has no Polymarket US price history, so this can't be backtested; the exam is forward, at every 15-minutes-before-tip read from Dec 26 on. Tonight suggests it's rare, and at zero a slate it never reaches 100 trades and fails that gate. The daily job's decision log (in the Actions cache) should hold both venues' top quotes at every checkpoint since Oct 20. That gives an upper bound on how often it could fire; the Quant checks it on page 04.

### Dropped tonight

- **Buying on one venue below the other venue's midpoint** (directional). At 10 contracts, 16 of 1,139 checks had an all-in ask below the other venue's midpoint, the best by 1.6c, none by 2c. A 2c edge would need about 5,600 trades to pass.
- **Ladder arbitrage within one venue.** 0 tonight on Kalshi and 0 on Polymarket US. It also never fired on Kalshi all last season.
- **The long-shot bias on Polymarket US.** The two venues priced the same lines within 1c to 2c tonight, and the Kalshi version lost 8.9% last season.
- **Court AI's minutes read vs our own.** It would fire for a few players a night, so it would need an edge of 10c or more a contract to pass, against a price that has taken in every signal tested so far.

### Held for Rohan

- **Ladder fit as resting limit orders, 60 minutes before tip.** It made +4.8% last season (range −2.6% to +11.4%), and its holdout (April to June 2026) is still sealed. It falls outside answers 2 and 3: it prices an hour before tip and rests an order one tick over the bid instead of taking the ask. On paper that means simulating resting fills from the trade history, still with no order code.
