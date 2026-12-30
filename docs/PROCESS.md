# How the project runs

Every step from a game on tonight's slate to a graded paper ticket, and every check along the way. Nothing here places an order. The rules behind it are in [`CLAUDE.md`](../CLAUDE.md), and they win over this page.

## What runs, and when

| What | When | Started by | What it does |
|---|---|---|---|
| Daily job (`.github/workflows/nba-daily.yml`) | 19 slots a day, 15:50 to 03:50 UTC | GitHub's schedule | `cli daily`: grades past days, takes the slate, prices the model's props, logs its paper tickets to `bets/` ([`DAILY_JOB.md`](DAILY_JOB.md)). Needs the `SPORTS_ODDS_API_KEY` secret. |
| Desk (`.github/workflows/desk.yml`) | from its first start of the day until the night's last tip | the schedule, the daily job finishing, or itself | The preflight, then a pass 45, 35, 25, 15 and 7 minutes before each tip: record both venues' books, run the paper engine, commit and push. |
| Tests (`.github/workflows/tests.yml`) | every push and pull request | GitHub | Every test, offline. Fails if `winners.csv` lists anything the Skeptic didn't accept. |
| Night shift | 1:34, 2:37, 4:35, 5:37 and 7:07 am ET | five scheduled tasks on claude.ai | Research, Quant, Skeptic, Coach, then the brief ([`NIGHT_SHIFT.md`](NIGHT_SHIFT.md)). |

GitHub starts scheduled runs late or not at all, so nothing that has to happen at a set minute waits on the schedule. The desk keeps its own time once it has started (below).

## A night, step by step

### 1. The desk starts its chain (afternoon)

The first desk run of the day can come from any schedule slot from 15:05 UTC, or from the daily job finishing. `desk/loop.sh` runs for about 50 minutes:

1. **Preflight**, once a day (`python -m lab.preflight`). It reads Kalshi's points, rebounds and assists series and Polymarket US's listing for each of tonight's games. It fails the run if a venue can't be read or none of its markets parse, so a format change shows up in the afternoon instead of as an empty night. Props not posted yet is only a warning. The result is saved to `lab/data/preflight/`.
2. **The clock** (`python -m desk.clock`) reads Kalshi's listing for tip times and sets each tip's passes:
   - **15 minutes before tip, the price pass.** The engine prices on it, and the exam takes the read closest to it.
   - **45, 35, 25 and 7 minutes before**, the exam's other reads. One within 3 minutes of another pass is dropped, because each pass reads every game that's due.
   - A pass missed by up to 5 minutes runs late rather than not at all.
3. Between passes the run sleeps. When its 50 minutes are up, it starts the next run itself (`gh workflow run desk.yml`), as long as a pass is due within 9 hours. A new run takes about a minute to start, so a run never hands off within 3 minutes of a pass: it takes that pass itself, going up to 15 minutes past its time. A new run takes the newest saved read as its last pass, so it doesn't repeat one. After the night's last pass, the chain stops until the next day's first start.

If the clock can't read Kalshi, it keeps the chain going through the game hours (15:00 to 04:00 UTC) and says so.

### 2. Each pass

1. `git pull`, so a `risk/KILL` file Rohan adds stops the engine at the next pass.
2. **Record** (`python -m lab.books --record`): both venues' full books for every game 5 to 45 minutes from tip, to `lab/data/exam/books/`. These reads are the exam's data. Each game is read in this order, and each step is timed to the millisecond in the read:
   1. Kalshi's books, 100 markets a request (about 2 seconds).
   2. Straight after, Polymarket US's game listing, which carries every market's best bid and ask in one call. With Kalshi's books, this is the **matched snapshot**: both venues' prices a second or two apart.
   3. Polymarket US's full books, one market a request, paced at 15 a second, under its limit of 20 (about 12 seconds a game).

   Each game is stamped when its own read starts. A Polymarket US price in the full book that's cheaper than the snapshot showed wasn't there when Kalshi was read, and it's flagged (`lab.books.out_of_sync`). That gap is what makes a pair across the two venues look better than it was.
3. **The paper engine** (`python -m desk.engine`):
   - It settles tickets whose games tipped 2 or more hours ago, once every leg's market has a result.
   - It prices each game once, on the pass 15 minutes before tip (or the next one, down to 5 minutes, if that pass was missed), for the rules in `reports/winners.csv` whose files still match the SHA-256 they passed with. It buys at the ask, with each venue's fee, and reads the legs' books again just before the risk wall.
   - Every ticket goes through the risk wall (`risk/wall.py`, 13 checks). A ticket the wall passes goes to `reports/desk.csv`; one it refuses goes to `reports/desk_refused.csv` with its reasons.
4. **Save**: commit and push the reads, the preflight and the desk files.

Until a rule passes every gate, `winners.csv` is empty and the engine prices nothing. The recording is what matters then: it builds the exam.

### 3. The night shift (1:34 to 7:07 am ET)

Each task wakes its own claude.ai session, which pulls, does one job, logs how it ended to `reports/night.csv`, and pushes.

1. **Research** (`.claude/agents/research.md`) writes at most 5 testable rules to `reports/ideas.md`, each with its source, its reason and the costs it must beat. It hunts by `reports/playbook.md`. Reddit threads are leads only (`reports/leads.jsonl`).
2. **Quant** (`.claude/agents/quant.md`) turns each rule into one plain-Python file in `lab/strategies/`. It practises only on data from before Dec 26, logs every run to `reports/trials.csv`, and registers the exam once, with the file's SHA-256. A rule that buys one side also registers a blind control.
3. **Skeptic** (`.claude/agents/skeptic.md`) re-grades every exam from the raw reads and writes ACCEPTED, REJECTED or REGISTERED for every trial to `reports/verdicts.csv`, then rebuilds `reports/winners.csv`.
4. **Coach** (`.claude/agents/coach.md`) writes one lesson a night to `reports/lessons.md`. On Sundays it turns the week's best lesson into a challenger rule, which takes the exam like any other, and runs the promotion tests (`reports/promotions.csv`).
5. **Brief** (`python -m lab.brief --write`) writes `reports/brief.md` for 7:30 am, with the one decision it needs from Rohan.

## How a rule becomes a paper ticket

```mermaid
flowchart LR
  A[Idea in ideas.md] --> B[Rule file in lab/strategies]
  B --> C[Practice before Dec 26, logged]
  C --> D[Exam registered with SHA-256]
  D --> E[Forward exam on unseen games]
  E --> F{Skeptic's 11 gates}
  F -- REJECTED --> G[Never retaken or tweaked]
  F -- ACCEPTED --> H[winners.csv]
  H --> I[Paper engine]
  I --> J{Risk wall}
  J -- passes --> K[desk.csv]
  J -- refuses --> L[desk_refused.csv]
```

**The exam.** A rule's exam uses only games after the day it was registered, from Dec 26 on. It ends at a ticket count or a date, whichever comes first, and is scored once (`python -m lab.exam --score RULE`). Until then `python -m lab.exam` shows counts only, so nothing about the results can leak into a rule.

**The Skeptic's gates** (`lab/skeptic.py`). Every one must pass:

1. It's an exam on unseen games.
2. It reproduces from the raw reads with the Skeptic's own arithmetic.
3. Every ticket paid its full costs.
4. No read was taken after tip.
5. It has 100 or more trades.
6. Its t-stat clears the luck bar, which rises with every try ever logged and never drops below 3.0.
7. It returns more than zero after costs, with its whole 95% range above zero.
8. Both halves of the exam made money.
9. The exam's data passes `lab.audit`.
10. The evidence test: tickets on 10 or more nights, a t-stat that still clears the luck bar when each night's tickets move together, and still up without its best night.
11. Every ticket's prices were there at one moment: no leg rests on a Polymarket US price that wasn't there when Kalshi's books were read. Reads from before the matched snapshot was kept can't be checked; they're counted.

A rule that buys one side must also beat its blind control by 2c a contract (`reports/playbook.md`).

**The closing move** (`python -m lab.closing`). How prices moved between the read the desk prices on and the last read before tip, about 7 minutes before it. For the market, it shows whether 15 minutes is a good time to buy. For a rule, the exam's score records whether its buys were still the price at the last read. It comes from our own reads, and it isn't a result: a ticket bought before its price rose can still lose. The brief gives last night's.

**Promotion** (`lab/coach.py`). The last rule promoted is the champion. A challenger replaces it only if the Skeptic accepted it, its t-stat clears the bar, its daily gain over the champion has a t-stat above 2, and its worst drawdown is within 1.2 times the champion's.

**Sizing and limits.** A one-leg ticket is sized at quarter Kelly on the model's probability after pulling it toward the price (`desk/fills.py`). The wall's limits are in `risk/limits.py`. The caps are 2% of the bankroll per ticket, 4% per game and 10% per slate. New tickets stop for the day after a 2% loss, and the desk stops fully at 15% below the peak. Sizes halve at 5% below the peak and quarter at 10%.

## The checks that catch a broken night

| Check | What it catches | Where |
|---|---|---|
| Preflight | A venue that can't be read, or whose format changed so nothing parses | `lab/preflight.py`, `lab/data/preflight/` |
| Health | A job with no recent successful run, failing tests, a preflight problem, or a night with games listed but not recorded. Anything it can't read says "can't tell". | `python -m lab.health`, the brief's Problems and Health sections |
| Audit | Reads stamped after tip, duplicate games, settlements that disagree, ledger faults | `python -m lab.audit` |
| Append-only logs | A row of a log edited or deleted after it was committed | `python -m lab.skeptic`, the brief |
| The gate test | A `winners.csv` row the Skeptic didn't accept, or a winner whose file changed | `tests/test_gate.py`, on every push |
| The stress test | Seven failures the desk was pushed through | [`STRESS_TEST.md`](STRESS_TEST.md), `tests/test_stress.py` |
| Kill file | Rohan adds `risk/KILL` to stop the engine, and deletes it to restart | `risk/wall.py` |

## Commands

```bash
python -m pytest -q                    # every test, offline
python -m lab.preflight                # today's venue check
python -m lab.health                   # is every part running?
python -m desk.clock --wait            # seconds until the next pass
python -m lab.closing                  # how prices moved from the 15-minute read to the last one
python -m lab.books --record           # record the books due now
python -m desk.engine --status         # bankroll, tickets, today's room
python -m risk.wall                    # today's limits
python -m lab.exam                     # every trial and each exam's status (counts only)
python -m lab.skeptic                  # the verdict every trial would get (writes nothing)
python -m lab.audit                    # data checks on every read and settlement
python -m lab.brief                    # the morning brief
```

To start the desk by hand: on GitHub, Actions, "Desk books and paper engine", Run workflow. It starts the chain for the rest of the day.

## What needs Rohan

- **The daily job's key.** It hasn't had a successful run on GitHub. Its runs fail asking for the `SPORTS_ODDS_API_KEY` secret (`python -m lab.health`). Adding the secret is in [`DAILY_JOB.md`](DAILY_JOB.md).
- **A reliable starter for the desk.** The chain needs one run to start each afternoon, and GitHub's schedule doesn't always give one. The options, each needing his OK, are in [`EDGE_MACHINE.md`](EDGE_MACHINE.md).
- **Anything in `HANDOFF.md` section 12** and the hard rules in `CLAUDE.md`: spending money, a new data source, venue or market, and anything touching trading or accounts.
