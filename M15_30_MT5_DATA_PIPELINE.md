# M15.30 — MT5 Data Pipeline

## Status: FAILED / NOT IMPLEMENTED

## Existing
- `vindex/monitoring/mt5_data_engine.py` polls MT5 account/tick/candle/positions and writes ws_events.jsonl.
- Dashboard/server consumes MT5 data for account/candles.

## Missing for M15.30
- Session context initialization/loading from persistent store.
- Processing new ticks/completed candles into session memory/statistics.
- Cross-session memory updates.
- Completed trade outcome ingestion into session performance DB.
- Publishing session intelligence to dashboard.
- Disconnect/reconnect/missing data/duplicate tick/out-of-order candle/stale snapshot handling for session pipeline.
- Clear unavailable/stale state labeling in session intelligence.
- Separation of historical vs live in pipeline.