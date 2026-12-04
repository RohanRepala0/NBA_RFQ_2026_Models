"""Snapshot sweeps: fetch public books, write raw first, then parse into DuckDB.

A sweep file is JSONL under data/raw/hl/:
  line 1: {"kind": "sweep_meta", "ts": ..., "label": ..., "markets": [MarketSide rows]}
  then:   {"kind": "l2Book", "coin", "market_id", "outcome_id", "requested_at", "received_at", "body"}
  or:     {"kind": "error", ...}
`body` is the exact response text.
"""
from __future__ import annotations

import gzip
import json
from datetime import datetime
from pathlib import Path

from .config import RAW_DIR, ROOT
from .hl_client import HLClient, HLError, utcnow
from .inventory import MarketSide, parse_hl_time
from .metrics import book_metrics
from .parse_book import BookParseError, hl_coin, parse_hl_l2book
from .store import already_ingested, connect, insert_rows


def _stamp(t: datetime) -> str:
    return t.strftime("%Y%m%dT%H%M%SZ")


def save_outcome_meta(client: HLClient) -> tuple[dict, Path]:
    body, _, received = client.outcome_meta()
    path = RAW_DIR / "hl" / f"{_stamp(received)}_outcomeMeta.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        f.write(body)
    return json.loads(body), path


def sweep(client: HLClient, targets: list[tuple[MarketSide, str]], label: str) -> tuple[Path, list[str]]:
    """targets: (market side, outcome_id to fetch). Returns (raw path, errors)."""
    start = utcnow()
    path = RAW_DIR / "hl" / f"{_stamp(start)}_sweep_{label}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    seen = {}
    for side, _ in targets:
        seen.setdefault((side.market_id, side.outcome_id), side.row())
    with path.open("w") as f:
        f.write(json.dumps({"kind": "sweep_meta", "ts": start.isoformat(), "label": label,
                            "markets": list(seen.values())}) + "\n")
        f.flush()
        for side, oid in targets:
            coin = hl_coin(side.market_id, oid)
            try:
                body, req, rec = client.l2book(coin)
                f.write(json.dumps({"kind": "l2Book", "coin": coin, "market_id": side.market_id,
                                    "outcome_id": oid, "requested_at": req.isoformat(),
                                    "received_at": rec.isoformat(), "body": body}) + "\n")
            except HLError as exc:
                errors.append(str(exc))
                f.write(json.dumps({"kind": "error", "coin": coin, "ts": utcnow().isoformat(),
                                    "error": str(exc)}) + "\n")
                f.flush()
                break  # rule 7: retried once already; stop and report
            f.flush()
    return path, errors


def ingest_sweep(con, path: Path) -> int:
    rel = str(path.relative_to(ROOT))
    if already_ingested(con, rel):
        return 0
    markets, levels, metrics = [], [], []
    tips, kinds = {}, {}
    label = ""
    with path.open() as f:
        for line in f:
            rec = json.loads(line)
            if rec["kind"] == "sweep_meta":
                label = rec.get("label", "")
                for m in rec["markets"]:
                    tips[m["market_id"]] = m.get("tip_utc")
                    kinds[m["market_id"]] = m.get("kind")
                    markets.append({"ts": rec["ts"], "market_id": m["market_id"], "outcome_id": m["outcome_id"],
                                    "name": m["name"], "sport": m["sport"], "ends_at": m["ends_at"],
                                    "tip_utc": m["tip_utc"], "title": m["title"], "kind": m["kind"],
                                    "competition": m["competition"], "counted_play": m["counted_play"],
                                    "official_source": m["official_source"], "source": "hl_outcomeMeta"})
            elif rec["kind"] == "l2Book":
                ts = rec["received_at"]
                try:
                    book = parse_hl_l2book(rec["body"], rec["market_id"], rec["outcome_id"])
                except BookParseError as exc:
                    raise BookParseError(f"{path.name} {rec['coin']}: {exc}") from exc
                for side, lv in (("bid", book.bids), ("ask", book.asks)):
                    ns = book.orders_per_level.get(side, [])
                    for i, l in enumerate(lv):
                        levels.append({"ts": ts, "market_id": book.market_id, "outcome_id": book.outcome_id,
                                       "side": side, "level": i, "price_c": l.price_c,
                                       "contracts": l.contracts, "n_orders": ns[i] if i < len(ns) else None,
                                       "source": "hl_public"})
                row = book_metrics(book)
                tip = tips.get(book.market_id)
                hours = None
                if tip:
                    hours = (datetime.fromisoformat(tip) - datetime.fromisoformat(ts)).total_seconds() / 3600
                metrics.append({
                    "ts": ts, "market_id": book.market_id, "outcome_id": book.outcome_id,
                    "kind": kinds.get(book.market_id), "hours_to_tip": hours,
                    **{k: row.get(k) for k in (
                        "mid", "spread", "ask_1c", "ask_3c", "bid_1c", "bid_3c",
                        "slip_250", "slip_500", "slip_1000", "slip_2500",
                        "fill_250", "fill_500", "fill_1000", "fill_2500",
                        "o1_slip_250", "o1_slip_500", "o1_slip_1000", "o1_slip_2500",
                        "o1_fill_250", "o1_fill_500", "o1_fill_1000", "o1_fill_2500",
                        "best_bid", "best_ask", "n_bids", "n_asks", "one_sided")},
                    "sweep_label": label, "source": "hl_public", "raw_path": rel})
    insert_rows(con, "markets", markets)
    insert_rows(con, "book_levels", levels)
    insert_rows(con, "book_metrics", metrics)
    con.execute("INSERT INTO ingested VALUES (?, now())", [rel])
    return len(metrics)


def rebuild(db_path=None) -> int:
    """Re-create the DuckDB index from every raw sweep file, oldest first."""
    from .config import DB_PATH
    p = db_path or DB_PATH
    for suffix in ("", ".wal"):
        q = Path(str(p) + suffix)
        if q.exists():
            q.unlink()
    con = connect(p)
    n = 0
    for path in sorted((RAW_DIR / "hl").glob("*_sweep_*.jsonl")):
        n += ingest_sweep(con, path)
    con.close()
    return n
