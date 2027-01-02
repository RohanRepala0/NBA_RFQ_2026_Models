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

## 2026-12-30

Courses read: `lab-house-rules`, `hindsight-labels`, `reddit-sports-research`. This entry describes books before tip and sends no rule. It uses no outcome and no player label.

**Data read:**

- Live books, `python -m cold_start_usage.crossvenue`, read at 2026-12-30 06:35:36 UTC (books 06:35:47), saved to `reports/crossvenue_2026-12-30_0635.csv`, and used within a few minutes of the read. Tonight's board had two games, NOP @ DET and NYK @ UTA, many hours before tip, not at the rule's time. Kalshi listed 98 markets (98 two-sided) with a median top spread of 2c. Polymarket US listed 296 (291) at 5c. 95 lines were on both. At 10 contracts, 0 of 548 cross-venue pairs cost under $1 (the cheapest was $1.023) and 0 ladder pairs on either venue did. 0 of 379 checks had an all-in ask at or below the other venue's midpoint. VERIFIED (the run's printout).
- The exam's recorded books, `lab/data/exam/books/` (102 reads, 24 games, Dec 25 to 29). `python -m lab.audit` found 0 faults. SHA-256 of the 102 files' SHA-256 digests in path order: `4f61d4235d588cd031c0bb86430bbac16dab6449f07db183ac7b465f771634d8`. Computed at 2026-12-30 06:37 UTC with a scratch script that isn't committed. It uses R1's own `fill_price` and `fees.all_in_cost` at each market's recorded fee rate. VERIFIED.
  - For each game it took the read nearest 15 minutes before tip, and 21 of the 24 fall within 12 to 20 minutes. Across those reads, 0 pairs cost $0.99 or less (R1's limit), 0 cost $1.00 or less, and 1 cost $1.01 or less (GSW @ PHX, Dec 28, $1.010). Same-line pairs (6,657) cost a median of $1.061.
  - Directional: 11 of 13,474 checks had an all-in 10-contract ask 2c or more below the other venue's midpoint, and 2 were 5c or more.
  - Fees: all 4,640 Polymarket US market rows in the 102 reads carry `fee_rate` 0.11, from the gateway's `feeCoefficient`, in the first read (2026-12-26 00:16 UTC) and the last (2026-12-30 00:52 UTC). At 10 contracts and 50c that is 2.8c a contract (`fees.fee_per_contract`), not the 1.7c at 0.0695 that the playbook, `docs/VENUES.md`, `config.VENUE_FEES` and crossvenue's "fee at 50c" line give. R1 and crossvenue's pair and gap checks already charge the per-market rate. VERIFIED. The 1.7c Polymarket US figure in the 2026-12-25 entry is SUPERSEDED by this for costs. A secondhand web summary of a CFTC filing describes volume tiers from 0.095 to 0.0695 (rg.org, blocked with a 403, so it wasn't read). How 0.11 relates to those tiers is UNVERIFIED.
- Dec 27's exam reads (last night's open question): legz.com.au lists 12 games for 2026-12-27 ([page](https://www.legz.com.au/nba/matches?date=2026-12-27), read 2026-12-30 about 06:38 UTC, no times shown). It is a third-party site, so this is PARTIAL. The exam holds reads for 2 of them: OKC @ HOU at 18.9 minutes and IND @ DEN at 39.8. Both came from the daily job's commits b7c2667 and 5be2272 (VERIFIED, git log). The "Exam reads" recorder's last commit was 2026-12-27 03:23 UTC, which is still the Dec 26 slate, and `.github/workflows/desk.yml` first appears at 2026-12-28 23:48 UTC. So nothing recorded the Dec 27 slate except those two daily-job reads (VERIFIED, git log). The same site lists 4 games for Dec 28 and 9 for Dec 29, and the exam has all of them (PARTIAL, same source). Books can't be recorded after tip, so the 10 missing Dec 27 games can't be filled in.
- Paper record, `bets/SEASON.md`: 79 tickets, -25.5%, closing line value -0.5c, unchanged since Oct 31. `python -m desk.engine --status`: 0 tickets, no rules traded. VERIFIED.
- Injury news: a web search at about 06:36 UTC found no official report for 2026-12-30, only the [NBA.com 2026-27 injury page](https://www.nba.com/players/injury-report) with undated rows. No rule uses it. PARTIAL.
- Papers: a search at about 06:36 UTC found no new study of player-prop gaps between Kalshi and Polymarket. arXiv 2603.03136 (2026-03-03) turned out to be about the 2024 election market, and isn't relevant. VERIFIED (abstract page).
- Court AI: its tools weren't available to this agent. BLOCKED.
- Reddit: web search with reddit.com as the allowed domain was refused a third night. Logged as unfinished run R0003 in `reports/leads.jsonl`, with 0 threads and 0 leads. Not retried. BLOCKED.

**Rules tonight: none.** No candidate beats its costs and the luck bar without repeating a tried idea.

### Dropped tonight

- **Directional gap at the rule's time on the recorded reads:** 2 of 13,474 checks were 5c or more under the other venue's midpoint, across 24 games. That's T025, now at 15 minutes, and at about 2 a month it never nears the 900 trades a 5c edge needs.
- **R1 at a looser limit ($1.00 or $1.01):** this would change a registered rule while its exam runs. CLAUDE.md hard rule 3 and lab-house-rules rule 5 forbid that. At $1.00 it locks in nothing, and only 1 pair in 24 games came in at $1.01 or less.
- **Always taking Kalshi because Polymarket US costs more:** at 2.8c against 1.8c at 50c, plus a wider spread, Kalshi's ask usually wins after fees. That's how a ticket fills under answer 3, not a source of edge.
- **Settlement gaps for players who don't play** (Kalshi's fair price against Polymarket US's last fair market price): the exam has 0 settlements, no direction can be stated beforehand, and the rule would fire only on players scratched after the read, which the project has no count of. Without a direction or a count, it can't be written so it could fail.
- **Reddit role-change leads:** Reddit couldn't be read (R0003).

### Held for Rohan

- Nothing new outside his answers.

### For the Quant and the brief (not rules)

- **Polymarket US fee:** every read since Dec 25 carries 0.11. The playbook's cost lines and `docs/VENUES.md` say 0.0695. Changing the playbook needs Rohan's OK. Worth a check: whether the daily job's `decision.py` charges the per-market rate or `config.VENUE_FEES`. That wasn't checked tonight (UNVERIFIED).
- **Dec 27:** R1's exam has 1 usable read (OKC @ HOU, 18.9 minutes) of about 12 games. The gap comes from the recorder not running, not from R1. Dec 28 and 29 look complete.

## 2026-12-31

Courses read: `lab-house-rules`, `hindsight-labels`, `reddit-sports-research`. This entry describes books before tip and sends no rule. It uses no outcome and no player label.

**Data read:**

- Live books, `python -m cold_start_usage.crossvenue`, three runs. The first (06:34:55 to 06:35:20 UTC) saved `reports/crossvenue_2026-12-31_0634.csv` but its summary header was cut off in the session's output. The second (06:35 UTC) was started by mistake and wrote `reports/crossvenue_2026-12-31_0635.csv`. The third, read at 2026-12-31 06:36:40 UTC (books 06:37:00), wrote `reports/crossvenue_2026-12-31_0636.csv` and is the one quoted here. All three are public GETs and the files are git-ignored. The board had two games, MIL @ ATL and SAS @ CHA, many hours before tip, not at the rule's time. Kalshi listed 258 markets (257 two-sided) with a median top spread of 2c. Polymarket US listed 338 (334) at 4c. 255 lines were on both. At 10 contracts, 0 of 1,447 cross-venue pairs cost under $1 (the cheapest was $1.013, Tobias Harris assists 6+), and 0 ladder pairs on either venue did. 4 of 1,014 checks had an all-in ask at or below the other venue's midpoint, 0 by 2c. The first two files agree: 0 pairs under $1, cheapest $1.013, best gap 1.9c. VERIFIED (the run's printout and the CSVs).
- The exam's recorded books, `lab/data/exam/books/` (133 reads, 30 games, Dec 25 to 30). `python -m lab.audit`: 0 faults, 0 settlements (they are fetched when an exam is graded, `lab/exam.py` `fetch_settlements`). SHA-256 of the 133 files' SHA-256 digests in path order: `d536d9240ab2dac3a607db20cf6e50ec3f79fc26a1da7367c084a5b31e96b38a`. Computed at 2026-12-31 06:37 UTC with a scratch script that isn't committed. It uses R1's own `fill_price` and `_leg_cost` (`fees.all_in_cost` at each market's recorded fee rate). VERIFIED.
  - For each game it took the read nearest 15 minutes before tip, and 27 of the 30 fall within 12 to 20 minutes. Across those 30 reads, 23,813 pairs were checked. 0 cost $0.99 or less (R1's limit), 0 cost $1.00 or less, and 1 cost $1.01 or less (the same GSW @ PHX pair from Dec 28, $1.010). The median per-game cheapest pair cost $1.0175.
  - The Dec 30 slate: 6 games recorded (BOS @ CHI, HOU @ GSW, NOP @ DET, NYK @ UTA, PHI @ PHX and WAS @ TOR), each with a read 14.6 to 14.9 minutes before tip. Their cheapest pairs cost $1.014 to $1.023. Whether 6 was the whole slate wasn't checked (UNVERIFIED).
- Paper record, `bets/SEASON.md`: 79 tickets, -25.5%, closing line value -0.5c, unchanged since Oct 31. `python -m desk.engine --status`: 0 tickets, no rules traded, bankroll $5,000.00. VERIFIED.
- Injury news: a web search at about 06:37 UTC found no report dated 2026-12-31, only the undated [NBA.com 2026-27 injury page](https://www.nba.com/players/injury-report) and stale ESPN rows. No rule uses it. PARTIAL.
- Papers: a search at about 06:37 UTC returned a UC thesis on Polymarket NBA markets ([eScholarship](https://escholarship.org/uc/item/67x6v3qd)). The search summary says single-market mispricings there resolve in a median of about 3.6 seconds and that props carry most NBA volume. Neither the PDF (compressed) nor the record page could be read, so the figures are UNVERIFIED and no rule uses them. If true, they agree with R1's empty record: gaps close far faster than a read every 10 minutes can see.
- Court AI: its tools weren't used by this agent. BLOCKED.
- Reddit: web search with reddit.com as the allowed domain was refused a fourth night. Logged as unfinished run R0004 in `reports/leads.jsonl`, with 0 threads and 0 leads. Not retried. BLOCKED.

**Rules tonight: none.** No candidate beats its costs and the luck bar without repeating a tried idea.

### Dropped tonight

- **Directional gap on tonight's live board:** 0 of 1,014 checks were 2c or more under the other venue's midpoint. That's T025.
- **R1 at a looser limit, or with smaller fills:** this would change a registered rule while its exam runs (CLAUDE.md hard rule 3, lab-house-rules rule 5). Across 30 games no pair at 10 contracts came in at $1.00 or less.
- **Buying the cheaper side of the two venues' 10-contract spread:** both venues' YES-plus-NO asks sit above $1 on every line, so taking either venue's ask has a known cost of half that round trip plus the fee and no direction. It's the price level any blind pick pays, not an edge.
- **Reddit role-change leads:** Reddit couldn't be read (R0004).

### Held for Rohan

- Nothing new outside his answers.

### For the Quant and the brief (not rules)

- **R1's pace:** 0 tickets in 30 recorded games (27 read within 12 to 20 minutes of tip). Its exam needs 100 tickets by 2027-03-31. At tonight's pace it ends at the date with too few, and lab-house-rules rule 6 makes that verdict TOO FEW. It can't be loosened. VERIFIED for the count. The forecast is an inference.
- **Reddit has been refused four nights in a row** (R0001 to R0004). The card's only allowed route is web search and fetch. Unless Rohan wants a different public source for availability and role news, which would be a new data source and needs his OK, this step will keep logging empty runs.
- **The Polymarket US fee (0.11 in every recorded read, against 0.0695 in the playbook)** from the Dec 30 entry is still open. All 6,265 Polymarket US market rows in the Dec 30 reads carry `fee_rate` 0.11, while the live printout's "fee at 50c" line still shows 1.7c (0.0695). VERIFIED (those reads and tonight's printout).

## 2027-01-01

Courses read: `lab-house-rules`, `hindsight-labels`, `reddit-sports-research`. This entry describes the books before tip and sends no rule. It uses no outcome and no player label, so there was no hindsight-label check to run.

**Data read:**

- Live books, `python -m cold_start_usage.crossvenue`, one run, 2027-01-01 06:35:02 to 06:35:24 UTC. It saved `reports/crossvenue_2027-01-01_0635.csv` (git-ignored), which was used about 1 to 2 minutes after the read. The session cut off the top of the printout, so the market counts per venue weren't seen, and the run wasn't repeated. From the file: 22 players, many hours before tip, not at the rule's time. At 10 contracts, 0 of the file's 1,322 cross-venue pairs cost under $1 (the cheapest was $1.023, Fred VanVleet assists 2+, YES on Polymarket US and NO on Kalshi). 0 ladder pairs on either venue did. 9 of 936 checks had an all-in ask at or below the other venue's midpoint, and 0 were 2c or more below it (best 1.4c). VERIFIED (that file and the printout's tail).
- The exam's recorded books, `lab/data/exam/books/` (152 reads; `python -m lab.audit` found 0 faults, with 1 read from before the exam window). There are 33 exam games from Dec 26 to 31. SHA-256 of the 152 files' SHA-256 digests in path order: `9159c5071d61aa4de10af225659fc20a73544a901b17ac6033e0a9fb25945313`. Computed at 2027-01-01 06:36 UTC with a scratch script that isn't committed. It uses R1's own `fill_price`, `_leg_cost` and `tickets`. VERIFIED.
  - For each game it took the read nearest 15 minutes before tip, and 31 of the 33 fall within 12 to 20 minutes. Across those 33 reads it checked 25,889 pairs. 0 cost $0.99 or less (R1's limit), 0 cost $1.00 or less, and 1 cost $1.01 or less (the same GSW @ PHX pair from Dec 28). `tickets()` returned 0. The median per-game cheapest pair cost $1.018.
  - Dec 31: 4 games recorded (BKN @ SAC, LAL @ NOP, MIA @ OKC, NYK @ PHX), read 14.6 to 14.9 minutes before tip. Their cheapest pairs cost $1.015 to $1.019.
  - All 3,430 Polymarket US market rows in the Dec 31 reads carry `fee_rate` 0.11. VERIFIED.
- **Recorder gap on Dec 31:** `lab/data/preflight/2026-12-31.json` (checked 21:20:00 UTC) lists 8 games. Four of them tipped before the desk's first commit of the day, at 21:20:04 UTC: LAC @ CLE, MIL @ ATL and ORL @ IND at 20:00 UTC, and DEN @ MIN at 21:00 UTC. None of the four has an exam read. `git log` shows no commit between 12:12 and 21:20 UTC, although `.github/workflows/desk.yml` schedules passes from 15:05 UTC. VERIFIED for the files and commits. Whether a run started and failed without committing wasn't checked (UNVERIFIED). Books can't be recorded after tip, so those four games are lost to R1's exam.
- Paper record, `bets/SEASON.md`: 79 tickets, -25.5%, closing line value -0.5c, unchanged since Oct 31. `python -m desk.engine --status`: 0 tickets, no rules traded, bankroll $5,000.00, no kill file. VERIFIED.
- Injury news: a web search at about 06:36 UTC found no official report dated 2027-01-01. It found only last season's PDFs dated 2026-01-01 (for example [the 4:45 PM report](https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-01-01_04_45PM.pdf)) and the undated [NBA.com 2026-27 injury page](https://www.nba.com/players/injury-report). No rule uses it. PARTIAL.
- Papers: [Cheng, Yang and Zou, "Arbitrage Analysis in Polymarket NBA Markets", arXiv 2605.00864, submitted 2026-04-22](https://arxiv.org/abs/2605.00864), abstract read 2027-01-01 about 06:37 UTC. It covers game markets, not player props, from order book snapshots of 173 games. Single-market arbitrage was "exceedingly rare" (7 executable in-game episodes), and those mispricings lasted a median of 3.6 seconds. Combinatorial arbitrage had 290 episodes, mostly in the last minutes of live play, with a median return of 101 basis points, and 76.9% of them were held to about 14.8 shares by depth. The abstract doesn't say whether that is after fees. VERIFIED (abstract page). This is the source of the 3.6-second figure that the 2026-12-31 entry left UNVERIFIED (the UC thesis looks like the same work). That figure is now VERIFIED for game markets only.
- Court AI: its tools weren't available to this agent. BLOCKED.
- Reddit: web search with reddit.com as the allowed domain was refused a fifth night. Logged as unfinished run R0005 in `reports/leads.jsonl`, with 0 threads and 0 leads. Not retried. BLOCKED.

**Rules tonight: none.** No candidate beats its costs and the luck bar without repeating a tried idea.

### Dropped tonight

- **Directional gap on tonight's live board:** 0 of 936 checks were 2c or more below the other venue's midpoint (best 1.4c). That's T025. A 2c edge would need about 5,600 trades.
- **Cross-venue pairs on props at the rule's time, at any limit:** 0 of 25,889 recorded pairs cost $1.00 or less. The paper above says single-market gaps close in seconds, even on game markets, which are deeper than props. R1 already covers this idea, and it can't be loosened while its exam runs (CLAUDE.md hard rule 3, lab-house-rules rule 5).
- **Reddit role-change leads:** Reddit couldn't be read (R0005).

### Held for Rohan

- **Combinatorial arbitrage late in live play** (from arXiv 2605.00864). It falls outside answer 1 (game markets, not player props) and answer 2 (in-game, not 15 minutes before tip). It would also need Polymarket order book history the project doesn't have. It's noted here only because it's the one place that paper found repeatable gaps.

### For the Quant and the brief (not rules)

- **The recorder missed Dec 31's four early games** (above). New Year's Day and weekend slates often start in the afternoon ET. If the first pass keeps starting after 21:00 UTC, R1's exam keeps losing games. It's an operations issue, not a rule change. Fixing it touches `desk/` or the workflow, so it's for the Quant or Rohan, not this agent.
- **R1's pace:** 0 tickets in 33 recorded games. Its exam needs 100 tickets by 2027-03-31, so it is on course to end TOO FEW. VERIFIED for the count. The forecast is an inference.
- **Still open:** the Polymarket US fee (0.11 in every recorded read, against 0.0695 in the playbook), and Reddit refused five nights in a row (R0001 to R0005). Both need Rohan. A different public source for availability news would be a new data source.

## 2027-01-02

Courses read: `lab-house-rules`, `hindsight-labels`, `reddit-sports-research`. This entry describes the books before tip and sends no rule. It uses no outcome and no player label, so there was no hindsight-label check to run.

**Data read:**

- Live books, `python -m cold_start_usage.crossvenue`, one run, 2027-01-02 06:34:57 to 06:35:55 UTC. It saved `reports/crossvenue_2027-01-02_0634.csv` (git-ignored), which was used 1 to 2 minutes after the read. The session cut off the top of the printout again, so the per-venue market counts and the game list weren't seen, and the run wasn't repeated. From the file: 84 players, many hours before tip, not at the rule's time. At 10 contracts, 0 of 4,586 cross-venue pairs cost under $1 (the cheapest was $1.013, several assists 6+ pairs with YES on Kalshi and NO on Polymarket US). 0 ladder pairs on either venue did. 53 of 3,235 checks had an all-in ask at or below the other venue's midpoint, 2 were 2c or more below it (best 3.0c, Buddy Hield assists 6+, Kalshi YES at 7.5c), and 0 were 5c or more below it. VERIFIED (that file and the printout's tail).
- The exam's recorded books, `lab/data/exam/books/` (180 reads; `python -m lab.audit`: 0 faults, with 1 read from before the exam window, and 0 settlements). There are 39 exam games from Dec 26 to Jan 1. SHA-256 of the 180 files' SHA-256 digests in path order: `4d0a66475e6193b7e8fa628b04e9123ba029c1e0968dba6b62ece28eece09e6d`. Computed at 2027-01-02 06:36 UTC with a scratch script that isn't committed. It uses R1's own `fill_price`, `_leg_cost` and `tickets`. VERIFIED.
  - For each game it took the read nearest 15 minutes before tip, and 37 of the 39 fall within 12 to 20 minutes. Across those 39 reads it checked 30,572 pairs. 0 cost $0.99 or less (R1's limit), 0 cost $1.00 or less, and 1 cost $1.01 or less (the same GSW @ PHX pair from Dec 28). `tickets()` returned 0. The median per-game cheapest pair cost $1.018.
  - Jan 1: 6 games recorded (SAS @ WAS, LAC @ TOR, ORL @ DET, PHI @ MIL, DAL @ HOU, BOS @ UTA), each read 14.7 to 14.9 minutes before tip. Their cheapest pairs cost $1.015 to $1.023. `lab/data/preflight/2027-01-01.json` (checked 21:40:04 UTC) lists the same 6 games, so none of the games it lists was missed. Whether the preflight's list was the whole slate wasn't checked (UNVERIFIED).
  - All 5,412 Polymarket US market rows in the Jan 1 reads carry `fee_rate` 0.11. VERIFIED.
- Paper record, `bets/SEASON.md`: 79 tickets, -25.5%, closing line value -0.5c, unchanged since Oct 31. `python -m desk.engine --status`: 0 tickets, no rules traded, bankroll $5,000.00, no kill file. VERIFIED.
- Injury news: a web search at about 06:36 UTC found no report dated 2027-01-02, only the undated [NBA.com 2026-27 injury page](https://www.nba.com/players/injury-report) and undated ESPN tables. No rule uses it. PARTIAL.
- Papers: a search at about 06:36 UTC found no study of player-prop pricing across Kalshi and Polymarket. It returned arXiv 2605.00864 and 2607.14430 again (both covered on earlier nights). Two new ones couldn't be read: a GWU working paper ([2026-001](https://www2.gwu.edu/~forcpgm/2026-001.pdf), the PDF rendered blank) and [Kalshi's own calibration paper](https://kalshi.com/research/kalshi-research-calibration.pdf) (HTTP 429). Not retried. BLOCKED.
- Court AI: its tools weren't available to this agent. BLOCKED.
- Reddit: web search with reddit.com as the allowed domain was refused a sixth night. Logged as unfinished run R0006 in `reports/leads.jsonl`, with 0 threads and 0 leads. Not retried. BLOCKED.

**Rules tonight: none.** No candidate beats its costs and the luck bar without repeating a tried idea.

### Dropped tonight

- **Directional gap on tonight's live board:** 2 of 3,235 checks were 2c or more below the other venue's midpoint, 0 were 5c or more, and the best (3.0c) is a long shot near 7c. That's T025 and, in the tail, T013. On a contract near 50c a 3c edge would need about 2,500 trades, and a long shot's payoff swings more than that, so at about 2 a slate it never gets there.
- **Cross-venue pairs at the rule's time, at any limit:** 0 of 30,572 recorded pairs cost $1.00 or less across 39 games. R1 already covers this, and it can't be loosened while its exam runs (CLAUDE.md hard rule 3, lab-house-rules rule 5).
- **Reddit role-change leads:** Reddit couldn't be read (R0006).

### Held for Rohan

- Nothing new outside his answers.

### For the Quant and the brief (not rules)

- **R1's pace:** 0 tickets in 39 recorded games. Its exam needs 100 tickets by 2027-03-31, so it's on course to end TOO FEW. VERIFIED for the count. The forecast is an inference.
- **Jan 1 was recorded in full,** unlike Dec 31: every preflight game has a read within 15 minutes of tip. VERIFIED.
- **Preflight warnings:** Polymarket US had 27 of 189 props for SAS @ WAS and 13 of 133 for LAC @ TOR that didn't parse, for example with status `MARKET_STATUS_CLOSED` (`lab/data/preflight/2027-01-01.json`). Why they were closed wasn't checked (UNVERIFIED). If they're players ruled out, the pairs R1 can check shrink on those nights.
- **Still open:** the Polymarket US fee (0.11 in every recorded read, against 0.0695 in the playbook), and Reddit refused six nights in a row (R0001 to R0006). Both need Rohan. A different public source for availability news would be a new data source.
