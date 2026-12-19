# M15.27.3 — Regression Test Results

## Status: PARTIAL

| Area | Result | Evidence |
|---|---|---|
| /api/health | PASS | overall STALE, MT5 CONNECTED, websocket CONNECTED, workers CONNECTED |
| /api/account | PASS | CONNECTED MT5, balance/equity 275.6, metadata present |
| /api/market/xauusd/tick | PASS | MARKET_CLOSED, bid 3534.82 ask 3535.27 spread 0.45, metadata present |
| /api/market/xauusd/candles | PASS | M15 500 candles, MARKET_CLOSED, MT5, metadata; 21 TFs previously verified |
| /api/positions | PASS (empty) | CONNECTED, 0 positions |
| /api/runtime/snapshot | PASS | snapshot_id, components mt5/account/tick/positions/workers, no errors |
| WebSocket snapshots/updates | PASS (observed) | WS connected on 8098; account_update events received in browser debug |
| WebSocket reconnect | PASS (earlier) | M15.27.2 recovery test passed |
| 21 timeframe selections | PASS (earlier) | M15.27.2 browser+API results; not rerun all in browser after M15.27.3 restart but API contract preserved |
| Chart rendering | PASS | Browser reload showed canvases, candle close 3534.82, MARKET_CLOSED |
| Data provenance panel | PASS | Real values rendered after fetchProvenance |
| JS console errors | PASS (observed) | no errors in checked sessions |

## Not rerun
- Full automated pytest suite
- Full 21-TF browser click-through after restart
- Long-duration unattended monitoring
- Fault injection matrix