# Gap-size check

Does a signal beat Kalshi more often when it disagrees with Kalshi more? Each bet takes the side the signal favours. It buys at Kalshi's ask 15 minutes before tip, with the taker fee, and bets are grouped by how far the signal was from Kalshi's midpoint. A signal worth anything wins more than the price says, most of all where the gap is biggest. Rerun with `python -m cold_start_usage.gapcheck` after `cli replay`.

## Reading

- **The model adds nothing beyond Kalshi's price.** In every gap group, the win rate matches Kalshi's price, not the model. Where the model disagreed by 15+ points, it said 72% and Kalshi said 49%. Those bets won 49.5% and lost 8.8% after fees. Small gaps lose about 3-4%, which is just the spread and the fee.
- **L10 hit rates are already in the price.** A player who cleared a line in 8 or 9 of his last 10 games wins about as often as Kalshi says, not as often as the hit rate says. The bigger the gap, the bigger the loss: -12% at 30+ points.
- **The prop page's ranking chooses worse than random.** Its top 10 overs and top 10 unders a slate said 82% and Kalshi said 59%. They won 53% and lost 13.7% after fees (95% range -20% to -7%). Buying every main-line candidate lost 5.4%, the cost of trading. Use the page to look things up, not as a pick list.
- **The other side of the page's picks is not an edge.** It made +7.5% overall, but +16% in the first half of the slates and -1% in the second. Its 95% range includes zero, and it was found after looking at this data. It needs slates this check has not seen before it counts.

## Tries so far

Four ideas checked on this data: the model gap, the L10 gap, the page's ranking, and the other side of the page's picks (found after looking). None beat the price after fees.

## Tables

Data: 2026-11-01 to 2026-12-08, 36 slates, 34,116 Kalshi rungs priced 5-95c (points, rebounds, assists), prices 15 minutes before tip. Hit-rate rows need 10 earlier games: 23,745 rungs, 2026-11-07 on.

### Model vs Kalshi, every rung

| Gap (points) | Bets | Signal said | Kalshi said | Won | ROI after fees | 95% range |
|---|---:|---:|---:|---:|---:|---:|
| 0 to 5 | 15806 | 56.4% | 54.1% | 54.7% | -3.6% | -5% to -2% |
| 5 to 10 | 9569 | 64.2% | 57.0% | 57.2% | -4.4% | -6% to -3% |
| 10 to 15 | 4572 | 66.8% | 54.6% | 55.7% | -3.5% | -5% to -2% |
| 15+ | 4169 | 71.9% | 49.4% | 49.5% | -8.8% | -11% to -6% |

### Model vs Kalshi, one rung per player and game (nearest 50c)

| Gap (points) | Bets | Signal said | Kalshi said | Won | ROI after fees | 95% range |
|---|---:|---:|---:|---:|---:|---:|
| 0 to 5 | 3569 | 52.5% | 50.0% | 51.6% | -2.5% | -6% to +1% |
| 5 to 10 | 2804 | 57.9% | 50.6% | 50.0% | -6.6% | -10% to -4% |
| 10 to 15 | 1616 | 62.6% | 50.4% | 53.0% | -0.8% | -5% to +3% |
| 15+ | 1985 | 73.0% | 49.9% | 50.1% | -8.4% | -12% to -4% |

### L10 hit rate vs Kalshi, every rung

| Gap (points) | Bets | Signal said | Kalshi said | Won | ROI after fees | 95% range |
|---|---:|---:|---:|---:|---:|---:|
| 0 to 10 | 13987 | 60.0% | 55.2% | 55.4% | -3.9% | -5% to -2% |
| 10 to 20 | 7144 | 68.8% | 54.7% | 55.5% | -3.4% | -6% to -1% |
| 20 to 30 | 2039 | 70.5% | 46.8% | 47.4% | -5.2% | -9% to -1% |
| 30+ | 575 | 77.5% | 41.6% | 42.5% | -10.7% | -19% to -2% |

### L10 hit rate vs Kalshi, one rung per player and game

| Gap (points) | Bets | Signal said | Kalshi said | Won | ROI after fees | 95% range |
|---|---:|---:|---:|---:|---:|---:|
| 0 to 10 | 3412 | 55.2% | 50.2% | 49.8% | -6.1% | -9% to -3% |
| 10 to 20 | 2258 | 65.4% | 50.9% | 51.0% | -5.1% | -9% to -2% |
| 20 to 30 | 891 | 75.1% | 51.2% | 50.6% | -7.0% | -13% to -1% |
| 30+ | 326 | 84.4% | 49.2% | 48.5% | -12.2% | -23% to -2% |

### The prop page's rule

| Bets | Count | Hit rate said | Kalshi said | Won | ROI after fees | 95% range |
|---|---:|---:|---:|---:|---:|---:|
| Every main-line candidate | 13225 | 49.3% | 49.3% | 49.2% | -5.4% | -6% to -5% |
| Page picks: top 10 overs + top 10 unders a slate | 620 | 82.0% | 59.0% | 53.1% | -13.7% | -20% to -7% |
| Page picks, overs | 310 | 81.1% | 58.8% | 55.4% | -9.8% | -19% to -0% |
| Page picks, unders | 310 | 82.8% | 59.1% | 50.8% | -17.6% | -27% to -8% |

### Lead found after looking: the other side of the page's picks

| Bets | Count | Hit rate said | Kalshi said | Won | ROI after fees | 95% range |
|---|---:|---:|---:|---:|---:|---:|
| All | 620 |  | 41.0% | 46.9% | +7.5% | -1% to +16% |
| First half of slates | 300 |  | 42.5% | 52.4% | +16.1% | +3% to +28% |
| Second half of slates | 320 |  | 39.7% | 41.8% | -1.1% | -11% to +9% |
