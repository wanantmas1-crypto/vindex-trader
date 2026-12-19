# M15.31 — MT5 Pipeline Verification

## Status: PARTIAL

## Verified existing
- MT5 direct data used by server: `/api/market/xauusd/candles` returns MT5 candles (previously verified 500 candles). `/api/account` returns MT5DataEngine data.
- MT5DataEngine polls account/tick/candles/positions and writes ws_events.jsonl.
- Session endpoint uses runtime clock; not yet driven by MT5 tick/candle pipeline.

## Not verified / missing
- Single authoritative MT5 pipeline feeding all intelligence services.
- Source/timestamp/freshness labels on every important update.
- Disconnect/reconnect/restart reconciliation proof.
- No lookahead in session updates.
- Session context updated from MT5 ticks/candles.
- Dashboard WebSocket updates for session intelligence.