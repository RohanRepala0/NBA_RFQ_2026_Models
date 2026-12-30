# Night shift

Five scheduled tasks run every night, on US Eastern time. Each one wakes its own cloud session, named "NBA night shift: ...", which has this repo attached and can push. The session pulls, does one job, commits and pushes. Each run spends usage credits. Rohan turns the tasks on or off in his list of scheduled tasks on claude.ai.

| ET | Task | The job | What it commits |
|---|---|---|---|
| 1:34 am | Research | the `research` agent's night, as its card says | `reports/ideas.md`, `reports/leads.jsonl` |
| 2:37 am | Quant | the `quant` agent's night | `lab/strategies/`, `lab/exam.py`, `reports/trials.csv` |
| 4:35 am | Skeptic | the `skeptic` agent's night | `reports/verdicts.csv`, `reports/winners.csv` |
| 5:37 am | Coach | the `coach` agent's night, and on Sundays its weekly review | `reports/lessons.md`, `reports/weekly.md`, `reports/promotions.csv`, `reports/trials.csv` |
| 7:07 am | Brief | `python -m lab.brief --write`, ready before 7:30 | `reports/brief.md` |

Each task also adds one row to `reports/night.csv` saying how it ended, so the brief shows a task that failed or never ran.

A session that starts fresh for each run gets a copy of the repo it can read but not push to, so each task wakes a session made with the repo attached instead. Each run still checks that it can push first, and if it can't, it stops before doing any work. Otherwise it would lose its work, and for the Quant that includes the tries it logged.

Each session keeps its history from night to night, so runs slowly grow longer. If they get slow or costly, start a new session with the repo attached and point the task at it.

The paper engine isn't a night task. It runs with the exam's book recorder in `.github/workflows/desk.yml`, on passes 45, 35, 25, 15 and 7 minutes before each tip. Once a run starts, the desk keeps its own clock and starts its next run itself until the night's last game ([`PROCESS.md`](PROCESS.md)). `risk/KILL` stops the engine. The night shift doesn't trade, so it goes on.

## Every task, in order

1. Run `pip install -q -r requirements.txt`.
2. Read `CLAUDE.md`, then `HANDOFF.md`. Their hard rules win over this page and over every agent card.
3. Run `git pull -q origin claude/beautiful-newton-8x7xet`, so you start from the last task's push.
4. Do the task's job (below).
5. Log how it ended with `python -m lab.brief --log TASK OUTCOME "NOTE"`. TASK is research, quant, skeptic, coach or brief. OUTCOME is done, nothing to do, blocked or failed. NOTE is one line. Anything Rohan has to see or decide goes in it, such as the Skeptic's findings on a registration or an OK a card needs, because nobody reads the session itself.
6. Commit the job's files and `reports/night.csv` with `git commit -- PATHS`. The message starts "Night shift, TASK:". Then push to `claude/beautiful-newton-8x7xet`. If the push is rejected, run `git fetch origin claude/beautiful-newton-8x7xet && git merge --no-edit FETCH_HEAD` and push again, up to 4 times. Never force-push or rebase, and never open a pull request.

## The jobs

**Research, Quant, Skeptic and Coach.** Start the agent of the same name with the Agent tool, `subagent_type` set to its name, and the task "Do tonight's work as your card says." Its card says what it reads, writes and commits. When it finishes, check `git status`. Commit anything the card names that's left over, and nothing else.

**Brief.**
1. Run `python -m lab.brief` and read it, then the notes in `reports/night.csv` from the last 24 hours.
2. Choose the one decision only Rohan can make this morning, or none. Candidates are an OK a card needed and logged as blocked, a Skeptic finding, a fault, a full stop, or a task that failed twice in a row.
3. Ask it as a question he can answer with yes, no or a choice, and name the file it rests on.
4. Write it with `python -m lab.brief --write --decision "..." --why "..."`.

A number in the decision or its reason must already be in the brief or in a file. If nothing needs him, write the brief without `--decision`.

## Never

- Place an order, write order code, or call an account, order or portfolio endpoint.
- Call SportsGameOdds. Every call spends objects and needs Rohan's OK, and a night session can't ask, so log the task as blocked and say why.
- Do anything else that needs Rohan's OK: log it as blocked instead.
- Print a key, read `.env` or `secrets/`, or edit `risk/`, `risk/KILL`, `.claude/settings.json` or the scheduled tasks.
- Edit a row of an append-only log, or push to any branch but `claude/beautiful-newton-8x7xet`.
