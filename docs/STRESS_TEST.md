# Stress test and final check

The desk was pushed through seven failures. Each one is a test in [`tests/test_stress.py`](../tests/test_stress.py) that runs the real engine, risk wall, Kalshi reader, book recorder or workflow schedule. Only the venues are faked.

```
python -m pytest tests/test_stress.py
python -m lab.stress        # the thin-book and R1 figures below, from the exam's own reads
```

Three failures found bugs, and they're fixed here. Each fix was undone in turn to check that its test fails without it. The other four failures already did the safe thing, which is to buy nothing, buy less, or stop and say why.

The prompt's seven failures were written for a crypto desk, so they're adapted to props. A flash crash becomes a price spike, a missed stop becomes a scratched player, and a partial fill becomes a thin book. The prompt's go-live ladder is left out: the desk has no go-live step (CLAUDE.md, hard rule 1).

## The seven failures

### 1. A price spike

**What was done.**
- R1's read shows Kalshi YES 25+ crashed to 10c, but by the time the books are read again before the wall it's back at 55c.
- A one-leg rule sees 10c, and the second read shows 40c.
- Asks come back at 1.20, 0 and −0.30, with a negative size, or as an empty book.

**What happened.** Nothing was bought, no pass crashed, and each refusal was logged with its reason. R1's reason was "the books read again can't fill one contract at or under the rule's $0.9900 limit". The one-leg rule was held to the price it saw, so it wouldn't pay 40c for what looked like 10c.

**Fix.** None needed. The engine reads the books again before every ticket and fills only at or under the rule's own limit ([`desk/engine.py`](../desk/engine.py), `build`).

### 2. A stale feed

**What was done.** The real Kalshi reader was used, with Kalshi answering 429 (rate limited) once, then twice. The reader backs off 30 s after the first 429 and 60 s after the second.

**What happened.**
- After one 429, the ticket was placed.
- After two, the price was 92 s old at the wall, and the wall refused it: "stale: the price is 92 s old; the most is 60 s".

The price is stamped before the first request, so a slow read counts as an old one.

**Fix.** None needed.

### 3. Duplicate tickets

**Two engines on two checkouts.** Each engine placed the same ticket, and git merged both rows into one desk file. Every later pass then stopped pricing and settling. It exits 1 with "Nothing is priced until that's fixed.", and `python -m desk.engine --status` shows the repeated id. That's the safe failure, but undoing it means removing a row from an append-only table, which is Rohan's call. The workflow's `concurrency: desk-books` keeps two GitHub runs from overlapping, so this needs a second copy of the engine running somewhere else.

**A pass killed right after it wrote a ticket.** The next pass didn't price the game again. With the saved read deleted too, the wall refused the copy as a duplicate.

**Fix.** None needed.

### 4. A scratched player (the voided prop)

A player who never takes the court isn't a void on either venue. Kalshi settles the market at a fair price it sets (21c for one preseason 20+), and Polymarket US uses the last fair market price.

**What happened.**
- A YES ticket bought at 40c settled at 21c, a loss and not a refund.
- R1's pair pays $1 only if both venues settle the scratch at the same price:

  | Kalshi settles at | Polymarket US at | the pair pays |
  |---|---|---|
  | 21c | 21c | $1.00 |
  | 21c | 40c | $0.81, under its cost |
  | 40c | 21c | $1.19 |

- A ticket with one leg settled and the other not stays open.

**Fix.** None in code. It's a risk of R1 as written, listed below.

### 5. An API timeout

**The second read before the wall times out. This was a bug, now fixed.** The engine saves the read before the rules run, so the game counts as priced. A timeout at this step crashed the pass. The game was then never priced again, its tickets were lost, and no refusal was on file. Now the ticket is refused with "engine: couldn't read the books again: …", and the pass exits 1, so the workflow run shows it ([`desk/engine.py:259`](../desk/engine.py#L259), [`:383`](../desk/engine.py#L383)). The real Kalshi reader giving up after 3 retries gets the same refusal.

**The first read times out.** Nothing is saved, and the next pass inside the window prices the game once.

**Reading results times out.** Pricing goes on, and the tickets wait for the next pass to settle.

**The recorder: one game's timeout cost the rest of the pass. This was a bug, now fixed.** `python -m lab.books --record` reads every due game in turn, and one game's timeout stopped the games after it from being read. Now that game is logged as a PROBLEM, the rest are read, and the step exits 1 ([`lab/books.py:92`](../lab/books.py#L92)).

### 6. An ET/UTC tip-time mix-up

**The slate date.**
- A 7:10 pm ET tip is 00:10 UTC the next day. The wall takes the slate date from Eastern time, and a read filed under the UTC date was refused by the timing check.
- The slate date stays right on both sides of the clock change on 2027-03-14.
- Kalshi's tip is its occurrence time minus 3 hours, in UTC, so the clock change doesn't move it.

**The workflow schedule missed the earliest tips after the clock change. This was a bug, now fixed.** GitHub's schedule is in UTC. A noon ET tip is 17:00 UTC in winter but 16:00 UTC from Mar 14, and the schedule started at 16:05. Noon and 12:05 pm EDT tips had no run 5 to 20 minutes before them. The schedule now starts at 15:05 UTC ([`.github/workflows/desk.yml:14`](../.github/workflows/desk.yml#L14)). The test checks every five minutes from noon to 10:30 pm ET, on a winter date and on Mar 20.

### 7. A thin book

**What was done.** Polymarket US's best NO ask was dust: 0.06 of a contract at 50c, then 2 at 54c and 100 at 70c.

**What happened.**
- R1 bought the 2 whole contracts on offer at 54c or less, and never bought at the dust price. A third would have cost 70c, which takes the pair over its $0.99.
- A book with less than one contract bought nothing, and the refusal was logged.
- On every read the exam has recorded, each ladder is cheapest first with sizes above zero, so walking a ladder never prices a fill below what's on offer.

**How thin the exam's books are** (`python -m lab.stress`, 57 reads of 14 games from 2026-12-26):

| Venue | Ask ladders | Empty | Under one contract at the best price |
|---|---|---|---|
| Kalshi | 16,746 | 45 | 98 |
| Polymarket US | 22,082 | 233 | 11,405 |

**Fix.** None needed.

## Final check

Each page's live state when page 10 was built. Rerun the commands to see it now.

| Page | Check | Result |
|---|---|---|
| 02 | `.claude/settings.json` | four deny rules: `.env`, `.env.*`, `secrets/`, editing `risk/` |
| 03 | `python -m lab.leads` | 0 open leads; no night-shift run yet |
| 04 | `python -m lab.audit` | 58 reads, 0 settlements and 79 ledger tickets checked, 0 faults |
| 04 | `python -m lab.exam` | R1 (T027) file matches its registration; 14 games recorded, 0 tickets, not scored |
| 05 | `python -m lab.skeptic` | 26 tries logged, luck bar 3.00, 0 new verdicts |
| 06 | `python -m lab.coach` | no paper tickets closed, so no lesson |
| 07 | `python -m risk.wall` | ticket cap $100, game cap $200, slate cap $500, day stop at a $100 loss, full stop at a $4,250 bankroll; no kill file |
| 08 | `python -m desk.engine --status` | 0 tickets placed, 0 refused; no rule to trade |
| 09 | `python -m lab.brief` | "Nothing needs you this morning"; no night task has logged a run yet |
| 10 | `python -m pytest` | 444 passed, 34 of them the stress test |

## WHY THIS COULD FAIL

1. **No rule has passed, so the desk has never traded.** `reports/winners.csv` is empty, and the one rule in the exam, R1, has found 0 tickets in 14 games. Its cheapest pair at 10 contracts, fees included, has been $1.01 against its $0.99 limit, with a median of $1.016 across reads (`python -m lab.stress`). Its exam ends at 100 tickets or 2027-03-31, so it may end on the date with too few tickets to judge.

2. **Every try makes the next one harder to pass.** 26 tries are logged, and the luck bar is a t-stat of 3.00 (`python -m lab.skeptic`). That's by design, but a desk that hunts for long enough can still find a rule that passes by luck.

3. **GitHub's schedule is late and unproven.** The workflow's only scheduled run so far started at 05:16 UTC, when the schedule has no slot. The nearest slot before it was 03:55 UTC, 81 minutes earlier. The engine's window was 15 minutes then (5 to 20 before tip). A run that late misses it, and the recorder's 40-minute window (5 to 45) too. The desk now keeps its own clock and doesn't wait on the schedule ([`PROCESS.md`](PROCESS.md)). The exam's first nights were recorded mostly by runs started from a chat session, not by the schedule.

4. **A failed push loses a run.** The workflow commits reads and tickets, then pushes with 3 tries. If all 3 fail, that run's reads and paper tickets go with the runner. The next run prices the game again from a newer read.

5. **The daily job has failed since Nov 26.** None of its 109 runs since then has succeeded. The latest one, at 04:13 UTC on Dec 29, couldn't find `SPORTS_ODDS_API_KEY`. R1 reads only the two venues' books, but any rule built on the model or the consensus has no fresh input until Rohan fixes the repo secret. The brief reads only the project's files, so it says "Problems: None" while that job is red.

6. **A scratch can break R1's lock.** As failure 4 shows, a pair pays $0.81 when the venues settle a scratched player at 21c and 40c.

7. **Paper fills assume the book is real and stays.** A paper ticket fills in full at the asks it read. On Polymarket US, 11,405 of 22,082 recorded ladders had less than one contract at the best price, so the price a ticket would really get can be worse. Queue position, other buyers, rejected orders and fee changes are untested, because nothing is ever ordered.

8. **A read isn't one moment.** One game's read makes many requests over seconds, on both venues. The read is stamped before the first one, so a cross-venue pair can join two prices from different moments.

9. **The tip time is an estimate.** The tip is Kalshi's occurrence time minus 3 hours (`cold_start_usage/kalshi.py`). If a game moves after listing, or Kalshi's offset changes, the desk prices at the wrong time.

10. **The agents are language models following written rules.** The deny rules stop Claude's file tools, not shell commands, so they're a guard rail, not a vault. A night agent could edit a file it shouldn't. What catches it is after the fact: the engine trades only files whose SHA-256 matches their exam, and every change shows in git history.

11. **The night sessions grow.** Each night task wakes the same session every run, so its history, cost and run time grow. Point a task at a new session when it gets slow ([`docs/NIGHT_SHIFT.md`](NIGHT_SHIFT.md)).

12. **The tests fake the venues.** The stress test runs the real code against fake venues. A real API can fail in ways not tested here, such as a changed response format. `python -m lab.audit` checks every recorded row before the exam scores it, so bad data stops a score rather than skewing it.
