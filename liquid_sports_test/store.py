"""DuckDB storage. Append-only: code here only INSERTs.

The raw responses under data/raw/ are the source of truth and are committed to
git; the .duckdb file is a rebuildable index (`cli rebuild`).
"""
from __future__ import annotations

from pathlib import Path

import duckdb

from .config import DB_PATH, ROOT

FINDINGS_CSV = ROOT / "data" / "findings.csv"
FINDINGS_COLS = ["ts", "workstream", "finding", "evidence_path", "suggested_fix"]

SCHEMA = {
    "markets": """ts TIMESTAMPTZ, market_id VARCHAR, outcome_id VARCHAR, name VARCHAR, sport VARCHAR,
        ends_at TIMESTAMPTZ, tip_utc TIMESTAMPTZ, title VARCHAR, kind VARCHAR, competition VARCHAR,
        counted_play VARCHAR, official_source VARCHAR, source VARCHAR""",
    "book_levels": """ts TIMESTAMPTZ, market_id VARCHAR, outcome_id VARCHAR, side VARCHAR, level INTEGER,
        price_c DOUBLE, contracts DOUBLE, n_orders INTEGER, source VARCHAR""",
    "book_metrics": """ts TIMESTAMPTZ, market_id VARCHAR, hours_to_tip DOUBLE, mid DOUBLE, spread DOUBLE,
        ask_1c DOUBLE, ask_3c DOUBLE, bid_3c DOUBLE, slip_250 DOUBLE, slip_500 DOUBLE, slip_1000 DOUBLE,
        slip_2500 DOUBLE, fill_2500 DOUBLE,
        outcome_id VARCHAR, kind VARCHAR, bid_1c DOUBLE, fill_250 DOUBLE, fill_500 DOUBLE, fill_1000 DOUBLE,
        o1_slip_250 DOUBLE, o1_slip_500 DOUBLE, o1_slip_1000 DOUBLE, o1_slip_2500 DOUBLE,
        o1_fill_250 DOUBLE, o1_fill_500 DOUBLE, o1_fill_1000 DOUBLE, o1_fill_2500 DOUBLE,
        best_bid DOUBLE, best_ask DOUBLE, n_bids INTEGER, n_asks INTEGER, one_sided BOOLEAN,
        sweep_label VARCHAR, source VARCHAR, raw_path VARCHAR""",
    "consensus": "ts TIMESTAMPTZ, game_key VARCHAR, book VARCHAR, prob_novig_power DOUBLE, prob_novig_mult DOUBLE",
    "edge_cards": """ts TIMESTAMPTZ, market_id VARCHAR, side VARCHAR, liquid_ask DOUBLE, consensus_p DOUBLE,
        costs DOUBLE, net_edge DOUBLE, verdict VARCHAR, reason VARCHAR""",
    "paper_orders": """ts TIMESTAMPTZ, test_id VARCHAR, market_id VARCHAR, preview_text VARCHAR,
        confirmed_by_rohan BOOLEAN, fill_price DOUBLE, fees DOUBLE, result VARCHAR""",
    "findings": "ts TIMESTAMPTZ, workstream VARCHAR, finding VARCHAR, evidence_path VARCHAR, suggested_fix VARCHAR",
    "ingested": "path VARCHAR, ts TIMESTAMPTZ",
}

METRIC_COLS = [c.strip().split()[0] for c in SCHEMA["book_metrics"].replace("\n", " ").split(",")]


def connect(path: Path = DB_PATH) -> duckdb.DuckDBPyConnection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute("SET TimeZone='UTC'")
    for table, cols in SCHEMA.items():
        con.execute(f"CREATE TABLE IF NOT EXISTS {table} ({cols})")
    return con


def insert_rows(con, table: str, rows: list[dict]) -> int:
    if not rows:
        return 0
    cols = list(rows[0].keys())
    placeholders = ", ".join("?" for _ in cols)
    con.executemany(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})",
                    [[r.get(c) for c in cols] for r in rows])
    return len(rows)


def already_ingested(con, path: str) -> bool:
    return con.execute("SELECT count(*) FROM ingested WHERE path = ?", [path]).fetchone()[0] > 0


def append_finding(ts: str, workstream: str, finding: str, evidence_path: str, suggested_fix: str):
    """Append one row to data/findings.csv (committed, append-only)."""
    import csv
    new = not FINDINGS_CSV.exists()
    with FINDINGS_CSV.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(FINDINGS_COLS)
        w.writerow([ts, workstream, finding, evidence_path, suggested_fix])


def read_findings():
    import pandas as pd
    if not FINDINGS_CSV.exists():
        return pd.DataFrame(columns=FINDINGS_COLS)
    return pd.read_csv(FINDINGS_CSV)
