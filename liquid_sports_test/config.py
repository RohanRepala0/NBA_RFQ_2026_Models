"""Thresholds and fixed settings for the Liquid sports-market tests.

Everything that a reviewer might want to change lives here, in one place.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "liquid.duckdb"
REPORTS_DIR = ROOT / "reports"
CHARTS_DIR = ROOT / "charts"

# --- Data sources -----------------------------------------------------------
# Hyperliquid's documented public info endpoint. Liquid's prediction markets
# are HIP-4 outcome markets on Hyperliquid, so the same books are public here.
HL_INFO_URL = "https://api.hyperliquid.xyz/info"

# Rule 7: at most one call every 2 seconds in loops; retry once, then stop.
MIN_SECONDS_BETWEEN_CALLS = 2.0
HTTP_TIMEOUT_S = 20

# Rule 5: never use FanDuel (or FanDuel Predicts) data, in any form.
EXCLUDED_BOOK_SUBSTRINGS = ("fanduel",)


def is_excluded_book(book_id: str | None) -> bool:
    return book_id is not None and any(s in book_id.lower() for s in EXCLUDED_BOOK_SUBSTRINGS)


# --- Metric definitions (handoff section 5) --------------------------------
# Books end in far-off resting orders (asks 94-99.7c, bids 0.03-6c). Depth and
# fills only count levels within this many cents of mid.
PLACEHOLDER_BAND_C = 3.0
DEPTH_BANDS_C = (1.0, 3.0)
TICKETS_USD = (250, 500, 1000, 2500)

# --- Snapshot schedule ------------------------------------------------------
# Named checkpoints, in hours before scheduled tip.
CHECKPOINTS_H = {
    "T-24h": 24.0,
    "T-6h": 6.0,
    "T-2h": 2.0,
    "T-30m": 0.5,
    "T-5m": 5.0 / 60.0,
}
# Between checkpoints, also sweep every game on this grid (public API is free).
SWEEP_EVERY_MIN = 30
# Inventory window: games tipping within this many hours.
INVENTORY_WINDOW_H = 72.0

# --- Edge card (WS3) ---------------------------------------------------------
EDGE_MIN_NET_C = 2.0
EDGE_MIN_BOOKS = 2
EDGE_MAX_QUOTE_AGE_MIN = 30
EDGE_TICKET_USD = 250

# Liquid's stated prediction-market fee (Co-Invest `help`, Dec 4 2026): 0.90%
# on buys and sells. Edge cards read the fee from an actual order preview;
# this constant is only a cross-check.
LIQUID_PREDICTION_FEE_STATED = 0.009
