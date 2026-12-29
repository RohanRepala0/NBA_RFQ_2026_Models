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

## 2026-12-29

Courses read: `lab-house-rules`, `hindsight-labels`, `reddit-sports-research`. This entry describes books before tip and sends no rule; it uses no outcome.

**Data read:**

- Live books, `python -m cold_start_usage.crossvenue`, read at 2026-12-29 06:45:13 UTC (books 06:47:18), saved to `reports/crossvenue_2026-12-29_0645.csv`. The first try at 06:35:16 UTC was rate-limited by Kalshi's `/markets/orderbooks`. These are tonight's seven games (BKN @ POR, CHI @ ATL, HOU @ LAL, MIA @ DAL, MIL @ OKC, ORL @ CHA, SAS @ MEM) about 16 hours before tip, not at the rule's time. Kalshi listed 812 markets (811 two-sided) and Polymarket US 1,005 (989), with a median top spread of 4c on each and 727 lines on both. At 10 contracts, 0 of 4,052 cross-venue pairs cost under $1 (the cheapest was $1.014) and 0 ladder pairs on either venue did. 18 of 2,898 checks had an all-in ask below the other venue's midpoint, 1 by 2c or more and none by 5c. VERIFIED (that file and the run's printout).
- The exam's recorded books, `lab/data/exam/books/` (58 reads; `python -m lab.audit`: 0 faults), each stamped with `read_utc`. VERIFIED.
  - Read 12 to 20 minutes before tip, on the 12 games that have one (Dec 26 to 28): to fill 10 contracts, YES ask plus NO ask came to a median of 2.0c over $1 on Kalshi (1,712 markets, 67% at 2c or less) and 4.0c on Polymarket US (2,082 markets, 18% at 2c or less). With both fees, a round trip costs a median of 4.4c and 7.4c.
  - Drift from the read 36 to 44 minutes before tip to the one 12 to 20 minutes before, on the 10 games with both: 57 of 1,406 Kalshi midpoints moved 3c or more (41 player-stats, about 4 a game), 16 moved 5c or more and 2 moved 10c or more. On Polymarket US the counts were 64, 19 and 2 of 1,799.
  - Computed with a scratch script over those files (not committed); SHA-256 of the 58 files' hashes: `10f7af15272faf35772d50e6b55bf33c94737d69e62217ade85bf059ee92e9f0`.
- Paper record, `bets/SEASON.md`: 79 tickets, −25.5%, closing line value −0.5c. Nothing has settled since Oct 31. VERIFIED.
- Papers, both read 2026-12-29 about 06:40 UTC:
  - [Bürgi, Deng and Whelan, "Makers and Takers", CESifo WP 12122, 2026-01-27](https://www.ifo.de/en/cesifo/publications/2026/working-paper/makers-and-takers-economics-kalshi-prediction-market): Kalshi prices get more accurate near close; low-priced contracts win far less often than break-even, and high-priced ones earn small positive returns. VERIFIED for the summary page; the return figures are only in the PDF, which wasn't read.
  - [Moshrefi, arXiv 2607.14430, 2026-07-15](https://arxiv.org/abs/2607.14430): single-contract prices are well calibrated mid-life, and the curve turns step-like only in the last ten minutes before settlement. VERIFIED (abstract page).
- Injury news: a web search at about 06:39 UTC found no official report for 2026-12-29, only last season's PDFs and a [DK Network page for 2026-12-27](https://dknetwork.draftkings.com/2026/12/27/victor-wembanyama-headlines-todays-nba-injury-report-sunday-12-27-26/). PARTIAL; no rule uses it.
- Court AI: its tools weren't reachable from this session. BLOCKED.
- Reddit: web search with reddit.com as the allowed domain was refused again. Logged as unfinished run R0002 in `reports/leads.jsonl`, with 0 threads and 0 leads. Its window end (06:50:00 UTC) is two minutes later than the time it was stamped (06:47:58), so it really ended at 06:47:58. The file is append-only, so this note stands in for an edit. BLOCKED.

**Rules tonight: none.** No candidate beat both its costs and the luck bar on data we have or will have, without being one that's already been tried.

### Dropped tonight

- **Momentum at our timing:** buy in the direction of the 40-to-15-minute drift. About 4 player-stats a game move 3c or more. The edge would have to be at least 5c, net of a 2c Kalshi spread and a 1.8c fee, to pass in about 900 trades. That's roughly 225 games, more if rungs of the same player are counted as one. It's also the 1-minute momentum idea (T024, failed) under a new clock, and lab-house-rules rule 5 says not to retry a failed idea with a new measure.
- **Reversion at our timing:** the same counts, and it's T023 (−21.0%) under a new clock.
- **Stale venue:** buy the venue that didn't follow the other's move. This is T025 (buying below the other venue's midpoint) with a condition added. Tonight 1 of 2,898 checks was 2c or more under and none was 5c.
- **Low rebound rungs (2+) on Kalshi:** at 06:41 UTC four of the top five gaps were rebounds 2+, the best 7.3c (`reports/crossvenue_2026-12-29_0641.csv`). By 06:45 UTC nothing was 5c under. That's T025 again, 16 hours before tip, not at the rule's time.
- **Long-shot and favourite bias from the two papers:** this is T013 (−8.9% at 15 minutes before tip) and the Polymarket US version dropped on Dec 25. Moshrefi's last-ten-minutes effect is about time to settlement, which for a prop comes after the game, not 15 minutes before tip.
- **Markets Polymarket US lists inside the last 45 minutes:** their count rises toward tip, e.g. CHA @ ATL went from 166 at 44.2 minutes to 181 at 8.3. There's no reason to pick a side, and at about 10 a game they would need an edge of 10c or more.
- **Reddit role-change leads:** Reddit couldn't be read (R0002).

### Held for Rohan

- Nothing new. The "Makers and Takers" summary, that posting offers does better than taking them, is in line with the idea already held (ladder fit as resting limit orders, T018). It falls outside answer 3, which has every ticket take the ask.

### For the Quant and the brief (not rules)

- Dec 27 has only two recorded reads (OKC @ HOU at 18.9 minutes and IND @ DEN at 39.8), one each. The DK Network page above suggests more games were played that day. If so, R1's exam has no read near 15 minutes for most of that slate. PARTIAL: the number of games on Dec 27 wasn't checked.
- At the rule's time, Polymarket US's 10-contract spread (median 4.0c) is about twice Kalshi's (2.0c). The "better ask after fees" fill will usually be Kalshi's.
