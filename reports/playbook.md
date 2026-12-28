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
