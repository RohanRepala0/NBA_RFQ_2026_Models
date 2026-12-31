# Brief for 2026-12-31

Written 2026-12-31 12:12:36 UTC from the project's files and GitHub's record of its workflow runs. Every number below comes from them.

## The decision for Rohan

The night shift's call, not a result: Should the desk charge Polymarket US at the fee rate every read carries, 0.11, in place of 0.0695 in the playbook and config.VENUE_FEES? Yes to correct it, no to keep 0.0695.

Why: Research, Quant and the Skeptic all flag it, and it's still open from yesterday. The Skeptic can't yet tell which rate gate 3 uses, and the desk must charge each venue's actual fee (reports/night.csv, 2026-12-31 rows).

## Problems

- Daily job is stale: no successful run on GitHub yet; the last run, 2026-12-31 06:52 UTC, ended failure

## Health

- Daily job: stale. no successful run on GitHub yet; the last run, 2026-12-31 06:52 UTC, ended failure
- Desk: ok. last successful run 2026-12-31 06:53 UTC
- Tests: ok. passed on the last run, 2026-12-31 10:38 UTC
- Preflight: unknown. no preflight for 2026-12-31 yet (the desk's first pass of the day runs it)
- Night 2026-12-24: unknown. 0 games recorded, 0 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-25: unknown. 1 game recorded, 0 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-26: unknown. 8 games recorded, 7 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-27: unknown. 2 games recorded, 0 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-28: ok. 4 games recorded, 4 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-29: ok. 9 listed, 9 games recorded, 9 with a read 5 to 16 minutes before tip
- Night 2026-12-30: ok. 6 listed, 6 games recorded, 6 with a read 5 to 16 minutes before tip

## The night shift

- Research: blocked at 2026-12-31 06:39:17 UTC. Work done, 0 rules; R1 finds 0 pairs at or under $0.99 at 15 min in 30 recorded games (0 tickets, needs 100 by 2027-03-31); needs Rohan: (1) update playbook Polymarket US fee from 0.0695 to the 0.11 every read carries, (2) whether to add another public news source since Reddit has been refused four nights (R0004 unfinished); Court AI not used
- Quant: nothing to do at 2026-12-31 07:39:18 UTC. No rules in ideas.md 2026-12-31. R1 exam pending: 29 games, 0 tickets; R1 file SHA matches T027; audit 0 faults on 133 reads; 534 tests pass. All 31 Dec 30 reads carry timing_utc, 0 of 102 earlier ones do. At 0 tickets in 29 games R1 may reach 2027-03-31 with too few tickets (inference). Still open for Rohan (not new): the Polymarket US fee (0.11 vs 0.0695) and Dec 27's 2 reads.
- Skeptic: done at 2026-12-31 09:37:38 UTC. 0 new verdicts, bar 3.00, audit 0 faults on 133 reads; R1 hash matches T027, 0 tickets in 29 exam games (independent rescan agrees, cheapest pair $1.007 vs $0.99); 31 of 133 reads now carry the matched snapshot; no settlements recorded yet, needed before R1 is scored; IND@DEN Dec 27 (39.8 min) and POR@WAS Dec 26 (21.9 min) have no read near 15 min, Rohan to decide if they count; Polymarket US reads carry fee 0.11 vs 0.0695 in config.VENUE_FEES, which one gate 3 uses is unverified.
- Coach: nothing to do at 2026-12-31 10:38:21 UTC. No tickets closed since the last lesson and no new trials or verdicts since T027, so no lesson; audit clean (133 reads, 0 faults); not Sunday, so no weekly review. Nothing new needs Rohan.

## The desk

- Kill file: not there
- Bankroll $5,000.00, peak $5,000.00, 0.0% below it; sizes times 1
- 0 tickets placed, 0 settled ($+0.00), 0 open; 0 refused
- Tonight's slate (2026-12-31): $0.00 of tickets; the slate cap is $500.00
- Rules the desk trades: none yet

## Exams

- R1: registered as T027, file matches its registration. 29 games recorded since 2026-12-26, 0 tickets so far; ends at 100 tickets or 2027-03-31. Not scored yet. 0 data faults.

## In the last 24 hours

- Trials logged: 0
- Verdicts written: 0
- Newest ideas: 2026-12-31. Newest lesson: 2026-12-26
- Reddit leads added: 0, 0 open. Last run ended 2026-12-31 06:38:16 UTC, not finished: web search with reddit.com as the allowed domain was refused a fourth night (not accessible to our user agent), so no thread was read; not retried and no other route tried, as the card says
- Prices from the 15-minute read to the last read before tip, 2026-12-30: Kalshi: 448 of 1874 best asks moved (167 up, 281 down), mean -0.08c, over 6 games; Polymarket US: 195 of 2399 best asks moved (75 up, 120 down), mean -0.07c, over 6 games
- Commits: 29
  - 7243153 Night shift, coach: nothing to do on 2026-12-31
  - 14c89c8 Night shift, skeptic: night log
  - e7d9394 Night shift, quant: night log
  - cabe69a Night shift, research: night log
  - 80246e0 Research: night of 2026-12-30/31, no rules; Reddit run R0004 unfinished
  - 153515c Desk: books and paper engine, 2026-12-30 21:54 ET
  - e668e80 Desk: books and paper engine, 2026-12-30 21:53 ET
  - a115a53 Desk: books and paper engine, 2026-12-30 21:45 ET
  - 7b05748 Desk: books and paper engine, 2026-12-30 21:35 ET
  - 9644049 Desk: books and paper engine, 2026-12-30 21:25 ET
  - 7b66a73 Desk: books and paper engine, 2026-12-30 21:15 ET
  - e59526e Desk: books and paper engine, 2026-12-30 20:53 ET
  - f4b9ef3 Desk: books and paper engine, 2026-12-30 20:45 ET
  - ddea1c6 Desk: books and paper engine, 2026-12-30 20:35 ET
  - 281f45f Desk: books and paper engine, 2026-12-30 20:25 ET
  - a7d2bb7 Desk: books and paper engine, 2026-12-30 20:15 ET
  - 1fd1240 Desk: books and paper engine, 2026-12-30 19:53 ET
  - 888127a Desk: books and paper engine, 2026-12-30 19:45 ET
  - 92fbfc7 Desk: books and paper engine, 2026-12-30 19:35 ET
  - 0303461 Desk: books and paper engine, 2026-12-30 19:23 ET
  - e39ac82 Desk: books and paper engine, 2026-12-30 19:15 ET
  - 942abcb Desk: books and paper engine, 2026-12-30 19:05 ET
  - b1838e5 Desk: books and paper engine, 2026-12-30 18:53 ET
  - f416cb9 Desk: books and paper engine, 2026-12-30 18:45 ET
  - 9ae7209 Desk: books and paper engine, 2026-12-30 18:35 ET
  - 66730ac Desk: books and paper engine, 2026-12-30 18:25 ET
  - 1071e4f Desk: books and paper engine, 2026-12-30 18:15 ET
  - bbaff3c Desk: books and paper engine, 2026-12-30 16:14 ET
  - bc58abd Night shift, brief: 2026-12-30
