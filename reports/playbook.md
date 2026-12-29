# Playbook

What the Research agent hunts for. It reads this before every night's work. Changes need Rohan's OK and an entry in `decisions.md`.

## The market we're in

- **Kalshi's price 15 minutes before tip is well calibrated.** Across 7,946 main-line candidates on Dec 10 to 23, Kalshi said 49.4% and they won 49.1%. Buying all of them lost 5.4%, which is the spread plus the fee ([`docs/GAP_CHECK.md`](../docs/GAP_CHECK.md)). Every attempt to out-predict that price has failed; see "Already tried" in `ideas.md`.
- **Fees** on a 10-contract order:
  - Kalshi: 0.07 × P × (1 − P), rounded up to the cent per order.
  - Polymarket US: 0.0695 × P × (1 − P), rounded to the cent.
  - About 1.8c and 1.7c a contract at 50c, less near the tails. Use `fees.all_in_cost`.
- **Top quotes can be dust.** A Polymarket US best ask can be for 0.06 of a contract. Price everything at the size we'd trade, from the book.
- **A player who doesn't play is not a void.** Kalshi settles at a fair price it sets; Polymarket US at the last fair market price. The two can differ.

## The luck bar in numbers

A directional bet on a contract near 50c needs about this many trades to reach a t-stat of 3:

| Edge per contract | Trades needed |
|---|---:|
| 2c | about 5,600 |
| 5c | about 900 |
| 10c | about 225 |
| 15c | about 100 |

So a narrow rule that fires a few times a night needs a huge edge, against a price that has taken in every signal we've tested. The ideas that can pass are low-variance ones, such as arbitrage that pays the same every time, or broad ones that fire thousands of times.

Count nights, not only tickets. One night's tickets share a slate, the same scratches and the rule's same read, so they win and lose together. The Skeptic's tenth gate wants tickets on 10 or more nights, a t-stat that still clears the luck bar when each night's tickets move together, and a profit that survives dropping the best night (`lab/skeptic.py`).

## A rule that buys one side needs a blind control

A pair that covers every outcome (R1) is judged against zero, because it pays the same whatever happens. A rule that buys one side is judged against a blind pick, because most of a one-sided rule's result is the price level and the fee, which any pick at that price shares. When it registers its exam, such a rule registers a control with it:

- for each ticket, one contract from the same game, on the same side, at an ask within 3c of the ticket's, never the same player;
- picked by a seed made from the ticket's ID, so it can be rebuilt and isn't chosen with hindsight;
- held to the end and charged the same costs at its own ask (`fees.all_in_cost`).

The rule passes only if it beats its control by at least 2c a contract after costs, on top of every other gate. A one-sided rule registered without a control is rejected. Building the one-leg exam grader and its control is part of the first one-sided rule's work: today `lab.exam` grades pairs only.

## Lessons from another desk

[edge-machine](https://github.com/aliu2298/edge-machine) is a public paper-tracked research desk that also prices Kalshi NBA player props. Its write-ups agree with what our own tests found (`docs/GAP_CHECK.md`, "Already tried" in `ideas.md`). Its numbers are its own and aren't repeated here.

- A model built only from what's known before tip barely moves off the price, and where the model and the price disagree most, the price is usually the one that's right. A big gap is more often our error than the market's.
- A player's next game follows his season average more than his last five. Hot-hand rules lose.
- A rule's board is compared with a blind board from the same games and prices. Most of what looks like skill or bad luck is the price level and the fee.
- A record is read once, at a size set before it starts. Reading it every night until it looks good is a try each time.
- A quoted price isn't a fill. Its desk confirms a fill against trade prints. Ours buys only what the book shows at our size, and charges the fee.

## Where an edge could still come from

The four edge types from the desk prompt, adapted to props:

- **Price gaps:** the same contract, or a pair of contracts that covers every outcome, priced differently on the two venues. Untested before this desk.
- **Crowded trades:** one side bought so hard that its price runs past fair. Last season's price-bucket calibration test on Kalshi (the long-shot bias) lost 8.9% at 15 minutes before tip.
- **Overreactions:** a price that jumps on news and partly comes back. Tested last season at 1-minute speed (reversion, −21%). Untested at our timing.
- **Momentum:** a move that keeps going. Tested at 1-minute speed (+2.6%, range −14% to +17%). Untested at our timing.

## Data we may use, and what it costs

- Kalshi and Polymarket US public books: free (`python -m cold_start_usage.crossvenue`).
- Kalshi's archive of settled markets with price history: free but slow (`cli history`, rate-limited).
- The committed paper record (`bets/`) and test pages (`docs/`).
- Box scores, the official injury report, and Court AI facts (never its prices).
- Web pages and papers through WebSearch and WebFetch, cited with URL and date.
- Public Reddit threads, as leads only (`.claude/skills/reddit-sports-research`, logged in `reports/leads.jsonl` with `python -m lab.leads`). A lead can suggest a rule. It can't be an input to a rule's exam, because the exam's reads hold only the venues' books.
- SportsGameOdds: 2,500 objects a month with a hard stop at 2,200. Ask Rohan first.

## Out of bounds

Anything outside Rohan's answers in `CLAUDE.md`: other stats or sports, another timing than 15 minutes before tip, another venue. Such ideas go under "Held for Rohan", never into rules.
