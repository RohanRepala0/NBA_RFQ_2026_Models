"""python -m liquid_sports_test.cli <command>

inventory   list NBA games (next 72 h), champion outcomes and the NFL comparator
plan        show the upcoming snapshot schedule
run         run the unattended snapshot scheduler (public API)
rebuild     re-create data/liquid.duckdb from data/raw/
report      write reports/liquidity_<date>.md and charts/depth_vs_time.png
"""
from __future__ import annotations

import argparse
import json
from datetime import timedelta

from .hl_client import HLClient, utcnow


def main(argv=None):
    ap = argparse.ArgumentParser(prog="liquid_sports_test")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("inventory")
    p = sub.add_parser("plan")
    p.add_argument("--hours", type=float, default=12)
    r = sub.add_parser("run")
    r.add_argument("--max-minutes", type=float, default=115)
    r.add_argument("--no-push", action="store_true")
    sub.add_parser("rebuild")
    rp = sub.add_parser("report")
    rp.add_argument("--date", default=None)
    args = ap.parse_args(argv)

    if args.cmd in ("inventory", "plan"):
        from .scheduler import build_universe, plan_events
        body, _, _ = HLClient().outcome_meta()
        now = utcnow()
        u = build_universe(json.loads(body), now)
        if args.cmd == "inventory":
            for m in u.games + u.comparator:
                print(f"{m.market_id:>6}  {m.title:<55} tip {m.tip_utc:%a %m-%d %H:%MZ}  "
                      f"T-{(m.tip_utc - now).total_seconds() / 3600:5.1f}h  rule: {m.counted_play}")
            print("champion:", ", ".join(f"{m.market_id} {m.name}" for m in u.champion))
        else:
            for when, label, due in plan_events(u, now, now + timedelta(hours=args.hours)):
                print(f"{when:%a %H:%MZ}  {label:<16} {due}")
    elif args.cmd == "run":
        from .scheduler import run
        raise SystemExit(run(args.max_minutes, push=not args.no_push))
    elif args.cmd == "rebuild":
        from .snapshot import rebuild
        print(f"ingested {rebuild()} book snapshots")
    elif args.cmd == "report":
        from .report import write_liquidity_report
        print(write_liquidity_report(args.date))


if __name__ == "__main__":
    main()
