# Co-Invest tool inventory (Dec 4, 2026)

Source: the Co-Invest MCP server (`coinvest.liquid.trade/mcp`) as connected in this Claude Code session, its `help` tool, and each tool's published schema. This session uses the standard server, not Co-Invest Computer.

**Paper mode:** `paper_trading_status` reported **DISABLED** at 19:41Z. `enable_paper_trading` was called and the status re-checked: **ENABLED** at 19:42Z. The status text says paper mode is scoped to this MCP connection, the paper account is shared by wallet, and the Liquid web app is not affected.

## Tools the handoff named (all present)

| Group | Tool | Confirmed behaviour / key parameters |
|---|---|---|
| Prediction markets | `search_prediction_markets` | `query`, `match`, `category`, `status` (open/closed/settled/paused), `limit` ≤ 25, `provider`=hip4. Returns groups with `market_id`, `outcome_id`, `probability`, `ends_at`, `volume_24h`. |
| | `show_prediction_orderbook` | `market_id`, `outcome_id`, `depth` 1–20. Text: `Outcome 0: bids P% x N, ...; asks ...` plus a Liquid app link. |
| | `execute_prediction_order` | Preview when `confirmed` is omitted or false. `executionMode` (paper/live) comes back from the preview and must be copied unchanged. `size` is USD notional; `type` market/limit; `price` in (0,1); `time_in_force` gtc/ioc; `reduce_only`. `sell` only reduces a held position. |
| | `view_prediction_positions`, `view_prediction_orders` | Read-only. `status` defaults to `open`. |
| | `cancel_prediction_order`, `close_prediction_position` | Preview, then confirm, same `executionMode` rule. Close `size` is USD notional, converted to contracts at the limit price or the live mark. |
| Paper | `paper_trading_status`, `enable_paper_trading`, `reset_paper_account` | Reset wipes the shared paper account for this wallet (10,000 USD default). **Not called.** |
| Account (read-only) | `get_portfolio`, `get_transaction_history` | History's `type=predictions` filter. Paper rows are flagged by `paperMode`; deposit and transfer rows are always real. |
| Context | `get_news`, `leaderboard_data`, `upcoming_earnings`, `search_markets` | `leaderboard_data` metrics: **pnl, volume, points, streak** only; windows 24H/7D/30D/all_time; `asset` filter by biggest position. No sports-specific or CLV-style metric. |

## Other tools on the server

- **Markets and data:** `analyze_market`, `analyze_markets_batch`, `get_positioning_pulse`, `market_picks`, `show_market_overview`, `show_orderbook` (perps), `show_chart`, `get_technical_indicators`, `get_asset_profile`, `show_portfolio_chart`, `get_position_history`, `view_open_orders`, `get_account`, `leaderboard_rank`, `read_link`, `help`.
- **Trading (perps/spot):** `suggest_trade`, `suggest_trades_batch`, `suggest_order` (paper-only review link), `plan_portfolio`, `execute_order`, `execute_orders_batch`, `execute_spot_order`, `execute_tpsl`, `modify_position`, `close_position`, `close_positions_batch`, `cancel_order`, `update_leverage`, `set_trailing_stop`, `remove_trailing_stop`, `view_trailing_stop`, `edit_watchlist`.
- **Automation:** `enable_automated_trading`, `disable_automated_trading`, `automated_trading_status`.
- **Funding and Earn:** `enable_trading`, `show_deposit`, `generate_deposit_address`, `create_onramp_session`, `payment_link`, `deposit_earn`, `withdraw_earn`, `get_earn_balance`, `_earn_pending_status`, `get_staking`, `refer`.

## Off limits under the handoff's rules

| Rule | Tools never called |
|---|---|
| 3. No money movement | `show_deposit`, `generate_deposit_address`, `create_onramp_session`, `payment_link`, `deposit_earn`, `withdraw_earn`, `get_earn_balance`, `_earn_pending_status` |
| 4. No automation | `enable_automated_trading` (and Co-Invest Computer is not connected) |
| 9. Ask Rohan first | `disable_paper_trading`, `reset_paper_account`, `enable_trading`, any `confirmed: true` call |

## Fees as stated by `help` (Dec 4)

- Prediction markets: Liquid's fee is **0.90% on buys and sells**.
- Paper fills show one combined fee that already includes Liquid's fee. Live history shows the exchange fee only; Liquid's fee is charged on top and is not itemised.
- WS3 reads the fee from an actual order preview rather than relying on this text.

## Notes from first use (Dec 4)

1. **IDs and sides confirmed.** Market IDs are numeric strings with no `hip4:` prefix. In a two-team game, outcome 0 is `participantA` (the first team in the title), outcome 1 the second.
2. **`ends_at` is not tip time.** It equals the market's `resolutionDeadline`, which is tip + 90 days. For example, ATL vs PHI shows `ends_at` 2027-03-05T00:00Z, while `scheduledStart` is 2026-12-05T00:00Z. Co-Invest never shows the tip time.
3. **Results look sorted by `volume_24h`.** (Correction, 20:15Z: an earlier note said search caps at 10 groups. An NFL search returned 14, so there is no cap; the NBA search returned 10 because only 10 NBA groups are in the index.) Groups can show a subset of outcomes: the NBA champion group listed 3 of its 8 teams.
4. **Search misses listed games.** Two of the 11 NBA games in the next 72 hours could not be found by any query form tried:
   - HOU vs PHX (56980) and OKC vs LAL (56986).
   - "Lakers" returned three La Liga matches instead.
   - Both books are live, and `show_prediction_orderbook` serves 56986 by ID. See `data/raw/coinvest/20261204T194500Z_search_prediction_markets_log.md`.
5. **Settlement rules aren't exposed.** No Co-Invest prediction tool returns the resolution rule. Hyperliquid's public `outcomeMeta` does: each sports contest's description has `countedPlay`, `officialSource`, `scheduledStart` and `resolutionDeadline`. For NBA: `countedPlay: the full game including overtime`, `officialSource: nba.com`.
6. **Same books publicly.** Hyperliquid's documented public info endpoint (`POST https://api.hyperliquid.xyz/info`) serves the same books with no sign-in:
   - `{"type":"l2Book","coin":"#<market_id><outcome_id>"}`, e.g. `#547240`. Prices are in dollars (× 100 = Co-Invest's `%`). Each level also carries an order count `n`.
   - Checked on market 54724 at 19:43Z: identical bid ladder and sizes to Co-Invest's depth-20 response (`tests/test_hl_public.py`).
   - Outcome 1's book is an exact mirror of outcome 0's (bids ↔ 100 − asks, same sizes), so outcome 0 is enough. Scheduled polling uses this route.
