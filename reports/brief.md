# Brief for 2027-01-01

Written 2027-01-01 12:12:37 UTC from the project's files and GitHub's record of its workflow runs. Every number below comes from them.

## The decision for Rohan

The night shift's call, not a result: Should the desk's recorder be fixed so it starts in time for early tips? It missed 4 of Dec 31's 8 games (DEN @ MIN, LAC @ CLE, MIL @ ATL, ORL @ IND), which tipped before its first commit at 21:20 UTC. Yes to fix it, no to leave it.

Why: Missed games are lost exam data for R1, and the fix touches desk/ or desk.yml, which needs your OK (Health above; reports/night.csv, Research and Quant rows 2027-01-01). The Polymarket US fee is still open too, but the Skeptic has now verified that gate 3 already charges the 0.11 the reads carry (lab/skeptic.py:143-144,170).

## Problems

- Daily job is stale: no successful run on GitHub yet; the last run, 2027-01-01 07:16 UTC, ended failure
- Night 2026-12-31 is stale: 8 listed, 4 games recorded, 4 with a read 5 to 16 minutes before tip; missing: DEN @ MIN, LAC @ CLE, MIL @ ATL, ORL @ IND

## Health

- Daily job: stale. no successful run on GitHub yet; the last run, 2027-01-01 07:16 UTC, ended failure
- Desk: ok. last successful run 2027-01-01 07:17 UTC
- Tests: ok. passed on the last run, 2027-01-01 10:38 UTC
- Preflight: unknown. no preflight for 2027-01-01 yet (the desk's first pass of the day runs it)
- Night 2026-12-25: unknown. 1 game recorded, 0 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-26: unknown. 8 games recorded, 7 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-27: unknown. 2 games recorded, 0 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-28: ok. 4 games recorded, 4 with a read 5 to 16 minutes before tip; no preflight, so how many games were listed can't be told
- Night 2026-12-29: ok. 9 listed, 9 games recorded, 9 with a read 5 to 16 minutes before tip
- Night 2026-12-30: ok. 6 listed, 6 games recorded, 6 with a read 5 to 16 minutes before tip
- Night 2026-12-31: stale. 8 listed, 4 games recorded, 4 with a read 5 to 16 minutes before tip; missing: DEN @ MIN, LAC @ CLE, MIL @ ATL, ORL @ IND

## The night shift

- Research: blocked at 2027-01-01 06:37:56 UTC. Work done, 0 rules; R1 still 0 tickets in 33 exam games (0 pairs at or under $0.99); recorder missed 4 early Dec 31 games (LAC@CLE, MIL@ATL, ORL@IND, DEN@MIN tipped before the desk's first commit at 21:20 UTC); needs Rohan: (1) playbook Polymarket US fee 0.0695 vs 0.11 in every read, (2) another public news source since Reddit refused five nights (R0005 unfinished), (3) the Dec 31 recorder gap; Court AI unavailable
- Quant: nothing to do at 2027-01-01 07:38:40 UTC. No rules in ideas.md 2027-01-01. R1 exam pending: 33 games, 0 tickets; R1 file SHA matches T027; audit 0 faults on 152 reads; 534 tests pass. Research reports 4 of Dec 31's games missed because the recorder started late; fixing that touches desk/ or desk.yml and needs Rohan. Still open (not new): the Polymarket US fee (0.11 vs 0.0695). R1 may end with too few tickets (inference).
- Skeptic: done at 2027-01-01 09:37:31 UTC. 0 new verdicts, bar 3.00, audit 0 faults on 152 reads; R1 hash matches T027, 0 tickets in 33 exam games (independent rescan: cheapest pair $1.007, $1.006 at the config fee, vs $0.99). Now verified: gate 3 uses the read's Polymarket US fee (0.11, lab/skeptic.py:143-144,170), not config's 0.0695; which rate is right is Rohan's call. Still open: POR@WAS Dec 26 (21.9 min) and IND@DEN Dec 27 (39.8 min) have no read near 15 min; no settlements recorded yet.
- Coach: nothing to do at 2027-01-01 10:38:08 UTC. No tickets closed since the last lesson and no new trials or verdicts since T027, so no lesson; audit clean (152 reads, 0 faults); R1 exam: 33 games, 0 tickets, not scored; not Sunday, so no weekly review. Nothing new needs Rohan.

## The desk

- Kill file: not there
- Bankroll $5,000.00, peak $5,000.00, 0.0% below it; sizes times 1
- 0 tickets placed, 0 settled ($+0.00), 0 open; 0 refused
- Tonight's slate (2027-01-01): $0.00 of tickets; the slate cap is $500.00
- Rules the desk trades: none yet

## Exams

- R1: registered as T027, file matches its registration. 33 games recorded since 2026-12-26, 0 tickets so far; ends at 100 tickets or 2027-03-31. Not scored yet. 0 data faults.

## In the last 24 hours

- Trials logged: 0
- Verdicts written: 0
- Newest ideas: 2027-01-01. Newest lesson: 2026-12-26
- Reddit leads added: 0, 0 open. Last run ended 2027-01-01 06:37:01 UTC, not finished: web search with reddit.com as the allowed domain was refused a fifth night (not accessible to our user agent), so no thread was read; not retried and no other route tried, as the card says
- Prices from the 15-minute read to the last read before tip, 2026-12-31: Kalshi: 252 of 795 best asks moved (84 up, 168 down), mean -0.18c, over 3 games; Polymarket US: 133 of 1074 best asks moved (53 up, 80 down), mean -0.16c, over 3 games
- Commits: 21
  - 3a6ef86 Night shift, coach: nothing to do on 2027-01-01
  - ec4d3ca Night shift, skeptic: night log
  - 1fe54f6 Night shift, quant: night log
  - b0f7512 Night shift, research: night log
  - 9095b04 Research: night of 2026-12-31/2027-01-01, no rules; Reddit run R0005 unfinished
  - c1f7858 Desk: books and paper engine, 2026-12-31 20:45 ET
  - 7cb3240 Desk: books and paper engine, 2026-12-31 20:35 ET
  - dfab1f5 Desk: books and paper engine, 2026-12-31 20:25 ET
  - 7c24012 Desk: books and paper engine, 2026-12-31 20:15 ET
  - 80de176 Desk: books and paper engine, 2026-12-31 19:53 ET
  - 8effef4 Desk: books and paper engine, 2026-12-31 19:45 ET
  - ed1a959 Desk: books and paper engine, 2026-12-31 19:35 ET
  - d55de30 Desk: books and paper engine, 2026-12-31 19:25 ET
  - a66cc2c Desk: books and paper engine, 2026-12-31 19:15 ET
  - e54276b Desk: books and paper engine, 2026-12-31 17:53 ET
  - 356c713 Desk: books and paper engine, 2026-12-31 17:45 ET
  - 9d06f7a Desk: books and paper engine, 2026-12-31 17:35 ET
  - 7056ee0 Desk: books and paper engine, 2026-12-31 17:25 ET
  - e73b176 Desk: books and paper engine, 2026-12-31 17:15 ET
  - e05ddea Desk: books and paper engine, 2026-12-31 16:20 ET
  - 574b508 Night shift, brief: 2026-12-31
