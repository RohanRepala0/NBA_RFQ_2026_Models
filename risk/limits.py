"""The risk wall's numbers. Each comes from Rohan (reports/decisions.md); changing one needs his OK in chat.

Every limit is a share of the paper bankroll, so it moves with it. The dollar amounts in the
comments are at the $5,000 start.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
KILL = HERE / "KILL"                    # while this file exists, no ticket passes
WINNERS = HERE.parent / "reports" / "winners.csv"   # the only rules the desk trades

START_BANKROLL_USD = 5000.0
TICKET_PCT = 0.02          # one ticket: $100
GAME_PCT = 0.04            # every ticket on one game: $200
SLATE_PCT = 0.10           # every ticket on one night's slate: $500
DAY_STOP_PCT = 0.02        # no new tickets once a slate has lost this share of the day's starting bankroll: $100
HALT_PCT = 0.15            # full stop once the bankroll has been this far below its peak: $750
HALVE_AT = 0.05            # sizes halve from this far below the peak
QUARTER_AT = 0.10          # and quarter from this far

FAT_FINGER_X = 3.0         # a rule asking over 3x its normal size is refused
NORMAL_OF_LAST = 20        # normal = the median ask of the rule's last 20 tickets
NORMAL_NEEDS = 5           # with fewer, the rule has no normal size yet

MAX_PRICE_AGE_S = 60       # the ask must have been read in the last minute
PLACE_WINDOW_MIN = (5, 45)  # minutes before tip; the window lab/books.py records the exam's reads in

STATS = ("points", "rebounds", "assists")
VENUES = ("kalshi", "polymarket_us")
SIDES = ("YES", "NO")
ET = "America/New_York"
