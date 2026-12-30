# What we took from edge-machine

[edge-machine](https://github.com/aliu2298/edge-machine) is a public, paper-tracked research desk for prediction markets. One of its boards prices Kalshi NBA player props, the same market as ours. Rohan asked to build our infrastructure like it. This page says what we took, what we left and why, and what needs his OK.

Its repository has no license, so we took ideas only. None of its code is in this project. Its numbers are its own and aren't repeated here (hard rule 7).

## What it gets right

Three habits run through everything it does:

1. **A rule earns its place, it's never given one.** A rule starts in a sandbox. It moves to production only through a promotion gate, which is a test that runs on every pull request, so it can't be skipped by editing a file.
2. **Nothing runs on GitHub's schedule alone.** Its notes found that GitHub's cron starts only a few of its scheduled runs. An always-on server is the real clock, with a watchdog that restarts any job that went quiet.
3. **A signal that can't be read says so.** Its control center marks each area healthy, stale, waiting or needing attention. A missing input never reads as fine.

Our desk already had the first habit: the exam on unseen games, the Skeptic's gates, the audit with planted faults, append-only logs. It lacked the other two, and that showed. The daily job hasn't had a successful run on GitHub, the desk workflow's schedule started almost none of its slots, and the brief still said "Problems: None".

## What we built

| edge-machine | Ours | File |
|---|---|---|
| An always-on server keeps time; a watchdog restarts stale jobs | The desk keeps its own clock. Once any run starts, it makes a pass 45, 35, 25, 15 and 7 minutes before each tip, prices on the one at 15, saves after every pass, and starts the next run itself, never just before a pass, until the night's last pass. The schedule and the daily job finishing are only ways to start it. | `desk/clock.py`, `desk/loop.sh`, `.github/workflows/desk.yml` |
| Lane preflight: a series that's gone fails the run, one with no markets is a warning, markets our fetch drops fail | Once a day, both venues still list tonight's props and our code parses them. Unreadable or unparseable fails; not posted yet is a warning. | `lab/preflight.py` |
| Control center: each area healthy, stale, waiting or attention | Each part is ok, stale, a problem or "can't tell": the daily job, the desk, the tests, today's preflight, and each of the last 7 nights (games listed against games recorded). It goes in the brief's Problems section. | `lab/health.py`, `lab/brief.py` |
| The false-discovery check: enough bets and outcomes, up in both halves, still up without the best outcome, a score clustered by outcome | The Skeptic's tenth gate, the evidence test. Tickets on 10 or more nights, a t-stat that still clears the luck bar when each night's tickets move together, and still up without the best night. It's computed in the Skeptic's own re-grade from the raw reads. | `lab/skeptic.py` |
| The promotion gate test, run on every pull request | `winners.csv` must hold exactly the Skeptic's ACCEPTED exams, and each winner's file must still match the SHA-256 it registered and passed with. The tests workflow runs every test on every push. | `tests/test_gate.py`, `.github/workflows/tests.yml` |
| A blind control on every board: a seeded random pick from the same game at nearly the same price | A rule that buys one side registers a blind control with its exam and must beat it by 2c a contract after costs. A pair that covers every outcome, like R1, is still judged against zero. | `reports/playbook.md`, the Quant and Skeptic cards |
| Closing prices, to check each buy against | The closing move, from our own reads: how each price moved between the 15-minute read and the last read before tip, for the market (in the brief) and for a rule's tickets (in its exam score) | `lab/closing.py` |
| Its research write-ups | Five lessons for the Research agent, in words only | `reports/playbook.md` |

The evidence test is stricter than the gates were. It applies to every exam not yet scored, R1's included, and it can only reject more. It's logged in `reports/decisions.md`.

## Our own timing, fixed after the first chained night

The first night the desk kept its own clock showed three problems in how it read prices. None needed anything from edge-machine:

- **Half the games were priced off 15 minutes.** A run handoff restarted the 10-minute rhythm, so three games were read for pricing at 17.8 minutes instead of about 15. The clock now aims a pass at exactly 15 minutes before each tip, and never hands off just before a pass.
- **One stamp covered a whole pass.** Every game was stamped when the pass began, though the last one was read up to about 50 seconds later. Each game is now stamped when its own read starts, and each venue's part is timed to the millisecond.
- **The venues weren't read together.** Kalshi's books came first, then about 200 Polymarket US books one at a time, so a pair across the venues mixed prices about 10 seconds apart. Polymarket US's limit of 20 requests a second rules out reading faster. Instead, its game listing, which has every market's best prices in one call, is read straight after Kalshi's books, so the two venues' prices are a second or two apart. A pair that rests on a price that wasn't there at that moment is rejected (the Skeptic's gate 11).

## Already ours before this

- **An independent re-grade** (its audit recompute): the Skeptic re-grades every exam from the raw reads with its own arithmetic (`lab/skeptic.py`).
- **Planted faults** (its audit tests): `tests/test_audit.py` and `tests/test_stress.py`.
- **A record read once, at a size set in advance** (its milestones): each exam has a registered end and is scored once (`lab/exam.py`).
- **Many tries raise the bar** (its Benjamini-Hochberg step): our luck bar rises with every try ever logged and never drops below a t-stat of 3.0. For a desk testing a few rules at a time, that's a higher bar than a false-discovery cut needs.
- **A range that respects nights** (its shuffle by day): the exam's 95% range resamples whole slates (`lab/exam.py`).
- **Shrinkage, walk-forward fits and calibration** (its value model): `cold_start_usage/features.py`, `evaluation.py` and `decision.py`.

## The model

No change to the model's math. There are three reasons:

1. **The practice data is spent.** Nov 1 to Dec 23 has been used for four tries (`docs/GAP_CHECK.md`). A model change tuned on it would be a fifth.
2. **The evidence points the other way.** edge-machine's write-ups and our own tests agree that a model built from what's known before tip barely moves off the price. Where the model and the price disagree most, the price is usually right. Our model already blends toward the market and abstains on big gaps (`cold_start_usage/decision.py`).
3. **A changed model is a new rule.** It has to take the forward exam on unseen games, like any rule.

So the change is in measurement. A one-sided rule is now judged against a blind pick, the Skeptic counts nights and not only tickets, and the desk records every game it can. Better data and a fairer test are what can show an edge, if there is one. The Research agent can propose a model rule any night; it goes through the exam like the rest.

## Left out, and why

| edge-machine has | Why not here | Who decides |
|---|---|---|
| An always-on server as the clock | Costs money | Rohan |
| An outside cron service that starts runs with a GitHub token | Needs an account and a stored token | Rohan |
| Fills confirmed against Kalshi trade prints | Kalshi's public trades feed is a new data source. Our fills buy only what the book shows at our size, at the ask, with the fee, and the engine reads the book again just before a ticket. | Rohan |
| Live price streams | Kalshi's needs an API key on an account | Rohan |
| A public results page | Publishing is his call | Rohan |
| Live stakes | Hard rule 1: the desk never places an order | Never |
| Other sports, markets and tipster feeds | Outside Rohan's answers in `CLAUDE.md` | Rohan |

## If the chain breaks

The chain needs one run to start each afternoon. The schedule and the daily job each give it a chance. If neither starts a run on some day, that night isn't recorded, and the brief says so the next morning: the night's line shows games listed but not recorded. A run started by hand (Actions, "Desk books and paper engine", Run workflow) starts the chain again. An always-on starter would close that gap; it's the first item in the table above.
