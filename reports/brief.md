# Brief for 2026-12-30

Written 2026-12-30 12:12:44 UTC from the project's files and GitHub's record of its workflow runs. Every number below comes from them.

## The decision for Rohan

The night shift's call, not a result: Should the desk charge Polymarket US at the fee rate its reads carry, 0.11, in place of 0.0695 in the playbook, VENUES.md and config.VENUE_FEES? Yes to correct it, no to keep 0.0695.

Why: The Research agent found every Polymarket US exam read carries fee rate 0.11 (2.8c at 50c), and the desk must charge each venue's actual fee. Changing it needs your OK (reports/night.csv, Research row 2026-12-30).

## Problems

- Daily job is stale: no successful run on GitHub yet; the last run, 2026-12-30 06:51 UTC, ended failure

## Health

- Daily job: stale. no successful run on GitHub yet; the last run, 2026-12-30 06:51 UTC, ended failure
- Desk: ok. last successful run 2026-12-30 06:52 UTC
- Tests: ok. passed on the last run, 2026-12-30 10:38 UTC
- Preflight: unknown. no preflight for 2026-12-30 yet (the desk's first pass of the day runs it)
- Night 2026-12-23: unknown. 0 games recorded, 0 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-24: unknown. 0 games recorded, 0 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-25: unknown. 1 game recorded, 0 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-26: unknown. 8 games recorded, 7 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-27: unknown. 2 games recorded, 0 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-28: ok. 4 games recorded, 4 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-29: ok. 9 listed, 9 games recorded, 9 with a read 5 to 16 minutes before tip

## The night shift

- Research: done at 2026-12-30 06:40:09 UTC. 0 rules; 5 candidates dropped; Dec 27 has 2 exam reads of about 12 games because no recorder ran that day (Dec 28 and 29 complete); every Polymarket US read carries fee rate 0.11 (2.8c at 50c) against 0.0695 in the playbook, VENUES.md and config.VENUE_FEES, which needs Rohan's OK to correct; Reddit refused again (R0003); Court AI not available
- Quant: nothing to do at 2026-12-30 07:38:44 UTC. No rules in ideas.md 2026-12-30. R1 exam pending: 23 games recorded, 0 tickets, 0 settlements; R1 file SHA matches T027; audit 0 faults on 102 reads; 534 tests pass. Still open for Rohan (not new): R1's Dec 26 games, Dec 27's 2 reads, and the Polymarket US fee (0.11 recorded vs 0.0695 in config).
- Skeptic: done at 2026-12-30 09:38:59 UTC. 0 new verdicts, bar 3.00, audit 0 faults; R1 0 tickets in 23 exam games. Last night's timing finding is withdrawn: with full git history, GitHub's push log has R1's file (hash matches T027) arriving at 2026-12-26 00:18 UTC, before the first exam tip. New finding: 0 of 104 exam reads carry the matched snapshot (timing_utc), including 3 HOU@LAL reads after recorder change bacc567, so gate 11 can't check them yet; confirm tonight's reads carry it.
- Coach: nothing to do at 2026-12-30 10:38:10 UTC. No tickets closed since the last lesson and no new trials or verdicts since T027, so no lesson; audit clean (102 reads, 0 faults); not Sunday, so no weekly review. Nothing new needs Rohan; earlier rows' open items stand.

## The desk

- Kill file: not there
- Bankroll $5,000.00, peak $5,000.00, 0.0% below it; sizes times 1
- 0 tickets placed, 0 settled ($+0.00), 0 open; 0 refused
- Tonight's slate (2026-12-30): $0.00 of tickets; the slate cap is $500.00
- Rules the desk trades: none yet

## Exams

- R1: registered as T027, file matches its registration. 23 games recorded since 2026-12-26, 0 tickets so far; ends at 100 tickets or 2027-03-31. Not scored yet. 0 data faults.

## In the last 24 hours

- Trials logged: 0
- Verdicts written: 0
- Newest ideas: 2026-12-30. Newest lesson: 2026-12-26
- Reddit leads added: 0, 0 open. Last run ended 2026-12-30 06:37:08 UTC, not finished: web search with reddit.com as the allowed domain was refused a third night (not accessible to our user agent), so no thread was read; not retried and no other route tried, as the card says
- Prices from the 15-minute read to the last read before tip, 2026-12-29: Kalshi: 764 of 2681 best asks moved (367 up, 397 down), mean -0.10c, over 9 games; Polymarket US: 380 of 3510 best asks moved (127 up, 253 down), mean -0.10c, over 9 games
- Commits: 30
  - 8929f2a Night shift, coach: nothing to do on 2026-12-30
  - 8c06ecc Night shift, skeptic: night log
  - a92152e Night shift, quant: night log
  - 88ded53 Night shift, research: night log
  - 017433f Night shift, research: 0 rules; Dec 27 had 2 exam reads of about 12 games; Polymarket US reads carry fee 0.11
  - 758b2b4 Merge branch 'claude/beautiful-newton-8x7xet' of https://github.com/RohanRepala0/NBA_RFQ_2026_Models into claude/beautiful-newton-8x7xet
  - 8e4c6d2 Desk: books and paper engine, 2026-12-29 22:23 ET
  - 512e361 Desk: books and paper engine, 2026-12-29 22:13 ET
  - f6000b0 Desk: books and paper engine, 2026-12-29 22:03 ET
  - bacc567 Desk: price at 15 minutes, stamp each read, read both venues together
  - 3bf113e Desk: books and paper engine, 2026-12-29 21:53 ET
  - 6b9db71 Desk: books and paper engine, 2026-12-29 21:43 ET
  - 8a95bdc Desk: books and paper engine, 2026-12-29 21:33 ET
  - 0e8787f Desk: books and paper engine, 2026-12-29 21:23 ET
  - f13b270 Desk: books and paper engine, 2026-12-29 21:15 ET
  - 9a13450 Desk: books and paper engine, 2026-12-29 19:53 ET
  - 912639c Desk: books and paper engine, 2026-12-29 19:42 ET
  - 0492f34 Desk: books and paper engine, 2026-12-29 19:36 ET
  - 0e938d3 Desk: books and paper engine, 2026-12-29 19:26 ET
  - d314eb0 Desk: books and paper engine, 2026-12-29 19:15 ET
  - 247a728 Desk: books and paper engine, 2026-12-29 18:52 ET
  - 883eba7 Desk: books and paper engine, 2026-12-29 18:46 ET
  - 131a1fc Desk: books and paper engine, 2026-12-29 18:36 ET
  - e823464 Desk: books and paper engine, 2026-12-29 18:26 ET
  - 1d9e21e Desk: books and paper engine, 2026-12-29 18:15 ET
  - e7dda30 Desk: books and paper engine, 2026-12-29 12:07 ET
  - e157251 Decision: R1's exam takes the evidence test too
  - 054f18a Docs: how the project runs, and what we took from edge-machine
  - 2cb670a Desk keeps its own clock; preflight, health, evidence test, tests workflow
  - f9e361a Decision: R1's exam counts its Dec 26 games
