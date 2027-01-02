# Brief for 2027-01-02

Written 2027-01-02 12:12:45 UTC from the project's files and GitHub's record of its workflow runs. Every number below comes from them.

## The decision for Rohan

The night shift's call, not a result: Should the playbook, VENUES.md and config.VENUE_FEES charge Polymarket US at 0.11, the fee rate every read carries, in place of 0.0695? Yes to correct them, no to keep 0.0695.

Why: Research, Quant and the Skeptic have flagged it every night since 2026-12-30. Gate 3 already uses the read's 0.11 (lab/skeptic.py:143-144,170), so the desk's files disagree with its own exam, and the desk must charge each venue's actual fee (reports/night.csv, 2027-01-02 rows). Also still open: yesterday's question on the recorder's late start; Jan 1 was recorded in full, 6 of 6 games.

## Problems

- Daily job is stale: no successful run on GitHub yet; the last run, 2027-01-02 06:48 UTC, ended failure
- Night 2026-12-31 is stale: 8 listed, 4 games recorded, 4 with a read 5 to 16 minutes before tip; missing: DEN @ MIN, LAC @ CLE, MIL @ ATL, ORL @ IND

## Health

- Daily job: stale. no successful run on GitHub yet; the last run, 2027-01-02 06:48 UTC, ended failure
- Desk: ok. last successful run 2027-01-02 06:49 UTC
- Tests: ok. passed on the last run, 2027-01-02 10:38 UTC
- Preflight: unknown. no preflight for 2027-01-02 yet (the desk's first pass of the day runs it)
- Night 2026-12-26: unknown. 8 games recorded, 7 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-27: unknown. 2 games recorded, 0 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-28: ok. 4 games recorded, 4 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-29: ok. 9 listed, 9 games recorded, 9 with a read 5 to 16 minutes before tip
- Night 2026-12-30: ok. 6 listed, 6 games recorded, 6 with a read 5 to 16 minutes before tip
- Night 2026-12-31: stale. 8 listed, 4 games recorded, 4 with a read 5 to 16 minutes before tip; missing: DEN @ MIN, LAC @ CLE, MIL @ ATL, ORL @ IND
- Night 2027-01-01: ok. 6 listed, 6 games recorded, 6 with a read 5 to 16 minutes before tip

## The night shift

- Research: blocked at 2027-01-02 06:38:22 UTC. Work done, 0 rules; 0 of 30,572 recorded pairs at or under $1.00 in 39 exam games (R1 has 0 tickets, needs 100 by 2027-03-31); Jan 1 recorded in full; needs Rohan: (1) playbook and VENUES.md Polymarket US fee 0.0695 vs 0.11 in every read, (2) another public news source since Reddit refused six nights (R0006 unfinished); Court AI unavailable
- Quant: nothing to do at 2027-01-02 07:38:42 UTC. No rules in ideas.md 2027-01-02. R1 exam pending: 39 games, 0 tickets; R1 file SHA matches T027; audit 0 faults on 180 reads; 534 tests pass. Still open (not new): Polymarket US fee 0.11 vs 0.0695. R1 may end with too few tickets (inference).
- Skeptic: done at 2027-01-02 09:37:16 UTC. 0 new verdicts, bar 3.00, audit 0 faults on 180 reads; R1 hash matches T027, 0 tickets in 39 exam games (independent rescan: cheapest pair $1.007 at read fee, $1.006 at config fee, vs $0.99); no new registrations; no desk tickets. Still open for Rohan: Polymarket US fee 0.11 in reads vs 0.0695 in config; POR@WAS Dec 26 (21.9 min) and IND@DEN Dec 27 (39.8 min) have no read near 15 min; no settlements recorded yet.
- Coach: nothing to do at 2027-01-02 10:38:16 UTC. No tickets closed since the last lesson and no new trials or verdicts since T027, so no lesson; audit clean (180 reads, 0 faults); R1 exam: 39 games, 0 tickets, not scored; not Sunday, so no weekly review. Nothing new needs Rohan.

## The desk

- Kill file: not there
- Bankroll $5,000.00, peak $5,000.00, 0.0% below it; sizes times 1
- 0 tickets placed, 0 settled ($+0.00), 0 open; 0 refused
- Tonight's slate (2027-01-02): $0.00 of tickets; the slate cap is $500.00
- Rules the desk trades: none yet

## Exams

- R1: registered as T027, file matches its registration. 39 games recorded since 2026-12-26, 0 tickets so far; ends at 100 tickets or 2027-03-31. Not scored yet. 0 data faults.

## In the last 24 hours

- Trials logged: 0
- Verdicts written: 0
- Newest ideas: 2027-01-02. Newest lesson: 2026-12-26
- Reddit leads added: 0, 0 open. Last run ended 2027-01-02 06:37:21 UTC, not finished: web search with reddit.com as the allowed domain was refused a sixth night (not accessible to our user agent), so no thread was read; not retried and no other route tried, as the card says
- Prices from the 15-minute read to the last read before tip, 2027-01-01: Kalshi: 436 of 1742 best asks moved (162 up, 274 down), mean -0.08c, over 6 games; Polymarket US: 294 of 2245 best asks moved (98 up, 196 down), mean -0.11c, over 6 games
- Commits: 25
  - 4dcfdb8 Night shift, coach: nothing to do on 2027-01-02
  - 0fd22d4 Night shift, skeptic: night log
  - 8b0b9e4 Night shift, quant: night log
  - 14e4ee9 Night shift, research: night log
  - 40bc122 Night shift, research: 2027-01-02, no rules; Reddit run R0006 unfinished
  - a5cb9e2 Desk: books and paper engine, 2027-01-01 21:24 ET
  - f6bc541 Desk: books and paper engine, 2027-01-01 21:23 ET
  - 3c35971 Desk: books and paper engine, 2027-01-01 21:15 ET
  - d8dc2a9 Desk: books and paper engine, 2027-01-01 21:05 ET
  - 56dca22 Desk: books and paper engine, 2027-01-01 20:55 ET
  - a77e048 Desk: books and paper engine, 2027-01-01 20:45 ET
  - 94a7016 Desk: books and paper engine, 2027-01-01 20:23 ET
  - f2f77f8 Desk: books and paper engine, 2027-01-01 20:15 ET
  - c30f514 Desk: books and paper engine, 2027-01-01 20:05 ET
  - 1f4a3be Desk: books and paper engine, 2027-01-01 19:53 ET
  - b71e5d4 Desk: books and paper engine, 2027-01-01 19:45 ET
  - c72cde5 Desk: books and paper engine, 2027-01-01 19:35 ET
  - 4545a1f Desk: books and paper engine, 2027-01-01 19:23 ET
  - 98268a2 Desk: books and paper engine, 2027-01-01 19:15 ET
  - 9c59504 Desk: books and paper engine, 2027-01-01 19:05 ET
  - 1067573 Desk: books and paper engine, 2027-01-01 18:55 ET
  - ea95d58 Desk: books and paper engine, 2027-01-01 18:45 ET
  - 35ae7ef Desk: books and paper engine, 2027-01-01 16:53 ET
  - 0642524 Desk: books and paper engine, 2027-01-01 16:45 ET
  - 3913081 Desk: books and paper engine, 2027-01-01 16:40 ET
