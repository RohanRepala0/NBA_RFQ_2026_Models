# Read this first

This project projects NBA player points, rebounds and assists, prices the props on Kalshi and Polymarket US, and grades paper tickets. On top of it sits a **paper trading desk**: agents research ideas, turn them into tested rules, and throw out whatever the exam can't prove. Nothing is ever bet.

After this file, read [`HANDOFF.md`](HANDOFF.md): its hard rules (section 2) and the list of things to ask Rohan about first (section 12) apply here too. Where this file and `HANDOFF.md` differ, follow the stricter one.

## Rohan's answers

1. **Markets:** NBA player points, rebounds and assists props. Nothing else.
2. **Timing:** price once, 15 minutes before tip, and hold every contract until the game ends.
3. **Venues:** Kalshi and Polymarket US. Each paper ticket fills at whichever ask is better after that venue's fee.
4. **Paper bankroll:** $5,000.
5. **Ticket size:** set by the edge, not a fixed dollar amount. Use quarter Kelly on the model's probability after pulling it toward the market price, by however much the practice data shows the model overstates. Cap each ticket at 2% of the current bankroll ($100 at the start), every ticket on one game at 4% ($200), and every ticket on one night's slate at 10% ($500).

The desk's limits: no new tickets after a $100 loss in a day (2%), and a full stop at $750 below the peak (15%). Sizes and caps halve at 5% below the peak and quarter at 10%. All of these are shares of the bankroll, so they move with it; the dollars are at the start. The daily job's own sizing in `cold_start_usage/config.py` is separate and unchanged.

## Hard rules

1. **Never place a real order, and never write order code.** No order, cancel, portfolio or account calls on Kalshi, Polymarket, sportsbooks or anything else. Venue reads are public GETs only. Polymarket US is read from `gateway.polymarket.us`, never `api.polymarket.us`. The desk has no go-live step. Only Rohan can change this rule, in chat, in his own words.
2. **Never put an API key in code, chat, logs or files.** The SportsGameOdds key comes from the environment variable `SPORTS_ODDS_API_KEY` and is never printed. The ntfy topic name stays in `.env` or secrets and never appears in output or in the repo.
3. **Final tests use unseen games only:** games on or after 2026-12-26, and only those after the day the rule was registered. Oct 20 to Dec 24 is practice data, and Nov 1 to Dec 23 has already been used for four tries ([`docs/GAP_CHECK.md`](docs/GAP_CHECK.md)). Each rule takes the exam once. A rule that fails is never retaken or tweaked until it passes.
4. **Log every idea, pass or fail,** to `reports/trials.csv`. Rows are added, never edited or deleted.
5. **Ask Rohan before** anything that can't be undone, spending money, adding a data source, venue or market, or anything touching trading or accounts. Spending money includes SportsGameOdds objects: 2,500 a month, with a hard stop at 2,200. Court AI watchlist changes count as account changes.
6. **Charge real costs.** Buy at the ask, never the mid, and charge each venue's actual fee (`fees.all_in_cost`).
7. **Never invent a number.** Every number in a report comes from a file or a run that's in the project.

## Data rules

- Don't use SportsGameOdds' precomputed consensus fields (`fairOdds`, `bookOdds` and their variants).
- No scraping of private or hidden endpoints.
- Court AI: its facts and its own reads (matchup scores, minutes reads) may be shown, labeled as Court AI's and untested. Its prices are never turned into probabilities or edges and never enter our consensus.
- Reddit: public threads only, read through web search and fetch, as leads. No login, Reddit API, posting or usernames in files. A lead is never an input to a price, the model or a ticket.
- Log before the outcome. Tables are append-only.

## The desk's files (committed)

| File | What it holds | Page |
|---|---|---|
| `reports/decisions.md` | every OK Rohan gave, with the date | 02 |
| `reports/playbook.md` | what the Research agent hunts for, and the luck bar in numbers | 03 |
| `reports/ideas.md` | at most 5 testable rules a night, each with its source, reason and the fees it must beat | 03 |
| `reports/leads.jsonl` | the Research agent's Reddit leads, each attributed, dated and labeled by how far it's verified (`python -m lab.leads`) | 03 |
| `reports/trials.csv` | every test run, pass or fail, and each exam's registration | 04 |
| `lab/data/exam/` | both venues' books before each tip, recorded 45, 35, 25, 15 and 7 minutes before each tip (`.github/workflows/desk.yml`, timed by `desk/clock.py`), each venue's read timed to the millisecond with a matched snapshot of both venues, and settlements; `python -m lab.audit` checks every row, and `lab.exam` won't score a rule on data that fails it | 04 |
| `lab/data/preflight/` | each day's check that both venues list tonight's props and our code parses them (`python -m lab.preflight`) | after 10 |
| `reports/verdicts.csv` | the Skeptic's ACCEPTED, REJECTED or REGISTERED for every trial, with the file and line | 05 |
| `reports/winners.csv` | only the rules that passed every gate | 05 |
| `reports/lessons.md`, `reports/weekly.md` | one lesson a night; the Sunday challenger and its verdict | 06 |
| `reports/promotions.csv` | each promotion decision and its four tests; the last rule promoted is the champion | 06 |
| `reports/desk.csv`, `reports/desk_settled.csv`, `reports/desk_refused.csv` | every paper ticket the engine placed, each settlement, and every ticket the wall or the engine refused, with the reasons (`python -m desk.engine --status`) | 08 |
| `desk/data/reads/` | both venues' books for each game the engine priced, the read its tickets rest on | 08 |
| `risk/` | the risk wall (`risk/wall.py`) and its limits (`risk/limits.py`); `risk/KILL`, if Rohan adds it, stops the desk | 07 |
| `reports/brief.md` | the 07:30 ET brief, with the one decision it needs from Rohan (`python -m lab.brief`) | 09 |
| `reports/night.csv` | how each night task ended, one row each, so a task that failed or never ran shows in the brief | 09 |
| `docs/STRESS_TEST.md` | the seven failures the desk was pushed through (`tests/test_stress.py`), the final check, and why the desk could still fail (`python -m lab.stress`) | 10 |
| `docs/PROCESS.md`, `docs/EDGE_MACHINE.md` | every step the project runs, end to end; what the desk took from edge-machine and what needs Rohan (`python -m lab.health` checks every part is running) | after 10 |

The other files in `reports/` are generated and git-ignored. Night-shift sessions start on a fresh copy of the project, so they commit and push these files before they end. Otherwise the count of tries is lost.

## Walls

`.claude/settings.json` blocks Claude's file tools from reading `.env` and `secrets/` and from editing `risk/`. These rules stop the file tools, not shell commands, so they are a guard rail, not a vault. The real protection is that no key is stored in the project. Never work around a deny rule, and never edit `.claude/settings.json` without Rohan's OK in chat.

Only the paper engine (`python -m desk.engine`, run by `.github/workflows/desk.yml` on each pass, and pricing each game on the pass 15 minutes before tip) places paper tickets, and every one passes `risk.wall.check` or isn't placed. It trades only the rules in `winners.csv` whose files still match the SHA-256 they passed with, and it has no order code. Its 13 checks are listed at the top of `risk/wall.py`, and `python -m risk.wall` prints today's limits. To stop the desk, Rohan adds a file named `KILL` to `risk/` (GitHub's Add file works from a phone), and deletes it to restart. No agent adds or deletes it. After a full stop, only Rohan restarts the desk, and that is a change to `risk/`, so it needs his OK.

## Night shift

Five scheduled tasks run each night, on US Eastern time: Research at 1:34 am, Quant at 2:37, Skeptic at 4:35, Coach at 5:37 and the brief at 7:07, ready before 7:30. They're named "NBA night shift: ..." in Rohan's scheduled tasks, and each wakes its own session of the same name, which has the repo attached. Each run follows [`docs/NIGHT_SHIFT.md`](docs/NIGHT_SHIFT.md), logs how it ended to `reports/night.csv`, and pushes to `claude/beautiful-newton-8x7xet`. A night session can't ask Rohan anything, so whatever needs his OK is logged as blocked and becomes the brief's decision. Each task spends usage credits.

## Working rules

- Never name the sportsbook that `REFERENCE_BOOKS` excludes, in any file. No Philadelphia featured example in docs. No build dates in docs; logs such as `decisions.md` and `trials.csv` carry dates. No model IDs in repo files; agent cards use `model: inherit`.
- Never force-push. Never run `pkill -f`. Never log in to fcp.news. Don't open pull requests unless Rohan asks.
- Never put backticked commands in unquoted shell heredocs.
- The agents work by five Agent School courses in `.claude/skills/` (from kittyresearchlab/sports-research-skills, MIT, which also gives the Research agent its `reddit-sports-research` skill): `lab-house-rules`, `leakage-and-timing`, `agreement-is-not-validation`, `hindsight-labels` and `reviewing-a-result`. Each agent card names the ones it reads. Where a course differs from this file, this file wins.
- Pages and charts follow [`.claude/skills/deslop-ui`](.claude/skills/deslop-ui/SKILL.md) (from gwevans/skills, MIT). Where it differs from other chart guidance, it wins: square marks, straight lines, no share bars. The project's own rules still come first, so Court AI's reads stay labeled as its own on every page.

## Build progress

The desk is built one page at a time, and each page needs Rohan's OK before the next one starts.

- [x] 01 Questions and plan
- [x] 02 This file, the deny rules and the decisions log
- [x] 03 Research agent (`.claude/agents/research.md`, `reports/playbook.md`, first night in `reports/ideas.md`)
- [x] 04 Quant agent and the exam (`.claude/agents/quant.md`, `lab/`, `reports/trials.csv`; R1's exam registered)
- [x] 05 Skeptic agent (`.claude/agents/skeptic.md`, `lab/skeptic.py`, `reports/verdicts.csv`)
- [x] 06 Coach agent (`.claude/agents/coach.md`, `lab/coach.py`, first lesson in `reports/lessons.md`)
- [x] 07 Risk wall (`risk/wall.py`, `risk/limits.py`, `tests/test_risk.py`)
- [x] 08 Paper engine (`desk/engine.py`, `desk/fills.py`, `tests/test_desk.py`)
- [x] 09 Night shift (`docs/NIGHT_SHIFT.md`, `lab/brief.py`, `.github/workflows/desk.yml`, five scheduled tasks)
- [x] 10 Stress test and final check (`docs/STRESS_TEST.md`, `tests/test_stress.py`)
- [x] After 10: edge-machine's infrastructure, at Rohan's request (`docs/EDGE_MACHINE.md`, `docs/PROCESS.md`): the desk's own clock, the preflight, health in the brief, the Skeptic's evidence test, the tests workflow and the blind control
