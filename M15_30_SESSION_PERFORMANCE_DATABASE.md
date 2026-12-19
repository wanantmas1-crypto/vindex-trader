# M15.30 — Session Performance Database

## Status: PARTIAL (schema/foundation only)

## Implemented
- SQLiteStore schema extended with `session_trade_performance` table (trade_id, symbol, entry/exit UTC, entry/exit session, overlap, regime, strategy, setup, volume, gross/spread/commission/slippage/swap/net, MFE/MAE, exit reason, data_source, created_at).
- SQLiteStore methods: `add_session_trade_performance`, `get_session_trade_performance`.
- Smoke test passed: insert/read performance record.

## Incomplete
- Not wired to actual completed trade outcomes from MT5/runtime journal.
- No consistent attribution rules documented/implemented for trades crossing session boundaries (fields exist, logic not implemented).
- No aggregate metrics (expectancy, PF, drawdown, consecutive losses, regime/strategy breakdown) computed from real data.
- No separation guarantee enforced between simulated and actual broker-performance stats in reporting.
- No sample sufficiency/confidence gating.