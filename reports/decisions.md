# Decisions

Every OK Rohan gave the trading desk, oldest first. Entries are added, never edited or removed.

## 2026-12-25

- Build the desk from the 10-page trading desk prompt, one page at a time, with Rohan's OK between pages.
- Markets: NBA player points, rebounds and assists props only.
- Timing: price once, 15 minutes before tip, and hold every contract until the game ends.
- Venues: Kalshi and Polymarket US. Each paper ticket fills at the better ask after fees. Novig is not wired in and would need its own OK.
- Paper bankroll: $5,000.
- Ticket size: set by the edge, not a fixed dollar amount. Quarter Kelly on the model's probability after pulling it toward the market price, capped at 2% of the current bankroll.
- Limits: no new tickets after a $100 loss in a day (2%), full stop at $750 below the peak (15%). Size halves at 5% below the peak and quarters at 10%.
- Plan approved:
  - Pages 08 and 10 are paper only: no order code, no go-live step.
  - Real venue fees, not a flat 0.1%.
  - The exam runs forward on games from 2026-12-26.
  - A rule must beat both "don't bet" and "bet every candidate at the price".
  - The desk's files in `reports/` are committed.

## 2026-12-26

- Prop page refresh: spend about 300 SportsGameOdds objects. That is about 290 to rebuild the box score cache from Nov 15 to Dec 25, so the page has L5, L10 and L20 hit rates, plus about 8 for the slate read.
- Lift the `risk/` edit lock to build page 07, the risk wall. It goes back on once the page is built.
- Game cap 4% and slate cap 10% of the current bankroll ($200 and $500 at the start). Like the ticket cap, both halve at 5% below the peak and quarter at 10%.

## 2026-12-28

- Adopt what improves the process from kittyresearchlab/sports-research-skills (MIT): its five Agent School courses as skills the agents read, and their data checks as code in `lab/audit.py`. Its Reddit Sports Research skill would add a data source, so it waits for its own OK.
- Add the Reddit Sports Research skill (kittyresearchlab/sports-research-skills, MIT) as a source of leads for the Research agent. Public pages only, read with web search and fetch: no login, no API, no posting. Leads are hypotheses for rules, never inputs to a price, a model or a ticket.
- Page 09, the night shift: five scheduled tasks a night on US Eastern time (Research 1:38 am, Quant 2:41, Skeptic 4:39, Coach 5:41, brief 7:11), each a fresh session that spends usage credits and pushes to `claude/beautiful-newton-8x7xet`. The exam's book recorder and the paper engine move to their own GitHub workflow, every 10 minutes through the game hours, free on a public repo.
- The night tasks start a few minutes earlier than first written, off the top of the hour: Research 1:34 am, Quant 2:37, Skeptic 4:35, Coach 5:37, brief 7:07 ET.

## 2026-12-29

- The night tasks wake their own sessions, one per task, each made with the repo attached, in place of a fresh session per run. Three test runs of the brief as a fresh session could read the repo but were refused at the push.
- Page 10, the stress test and final check ("start page 10 now"): seven failures adapted to props, ending with why the desk could still fail. No go-live step. Three fixes from it: the engine refuses and logs a ticket whose second book read fails, the recorder goes on to the next game when one can't be read, and the desk workflow starts at 15:05 UTC so noon tips are covered after the clock change on Mar 14.
- R1's exam counts its 3 Dec 26 games (POR@WAS, CHA@ATL, IND@UTA), even though the Skeptic found that 10 of their exam reads and R1's own file first appear in git in e8502fc at 22:22 UTC, after those games tipped ("Count Dec 26 games").
- Build the desk's infrastructure like edge-machine's (aliu2298/edge-machine, no license, so ideas only and none of its code) ("i want us to build our infrastructure similar to this"). The desk keeps its own clock: a run makes a pass every 10 minutes while a game is near and starts its next run itself, and the daily job finishing also starts one. A preflight checks both venues once a day, and a health check goes into the brief. The tests run on every push, with a test that `winners.csv` holds only accepted exams. One-sided rules register a blind control and must beat it by 2c a contract. The Skeptic adds a tenth gate, the evidence test: 10 or more nights, a t-stat by night that clears the luck bar, and still up without the best night. It applies to every exam not yet scored, R1's included, and can only reject more. No change to the model, and nothing that costs money or adds a data source or account (`docs/EDGE_MACHINE.md`).
- R1's exam, already running, takes the Skeptic's evidence test too: tickets on 10 or more nights, a t-stat by night that clears the luck bar, and still up without its best night ("yes", asked whether it should apply to R1's exam). R1's rule, file and registration are unchanged.
- Fix how the desk reads prices ("yes letw go ahead", to four fixes from the first chained night's reads). The clock aims a pass at exactly 15 minutes before each tip, with the exam's other reads at 45, 35, 25 and 7, and never hands off to a new run just before a pass. The engine's pricing window narrows from 5 to 20 minutes before tip to 5 to 16. Each game is stamped when its own read starts, and each venue's part is timed to the millisecond. Polymarket US's game listing, every market's best prices in one call, is read straight after Kalshi's books as a matched snapshot, and its full books are read after it, paced at 15 requests a second, under its limit of 20. The Skeptic adds an eleventh gate: no ticket may rest on a Polymarket US price cheaper than the snapshot showed. Like the evidence test, it applies to every exam not yet scored, R1's included, and can only reject more; R1's reads from before the snapshot was kept are counted, not rejected. The closing move, from our own reads, goes into the brief and each exam's score notes (`lab/closing.py`). No new data source, no cost, and R1's rule, file and registration are unchanged.
