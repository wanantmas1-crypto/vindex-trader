# M15.31 — Storage and Recovery

## Status: PARTIAL

## Existing
- SQLiteStore uses `CREATE TABLE IF NOT EXISTS`; session_memory/session_trade_performance tables added.
- Trade/decision/journal persistence exists in SQLiteStore and monitoring TradeJournal.

## Missing
- Versioned schema migrations.
- Transaction-safe writes audit across all services.
- Integrity checks, backup/recovery, restart recovery proof.
- Unique event IDs / duplicate-event protection for session pipeline.
- Clear safe-state behavior when storage unavailable.
- Evidence that restart preserves session intelligence accumulated records.