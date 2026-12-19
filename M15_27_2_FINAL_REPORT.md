# M15.27.2 — Final Report

## Overall status: **PARTIAL**

M15.27.2 is **not complete**. Core runtime reliability/integration improved and several acceptance checks passed, but the full unattended 5-minute monitored test, full stale/disconnect matrix, and full architecture unification were not completed.

## Acceptance criteria

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | Existing dashboard operates without duplicate service ownership | **PARTIAL** | Standalone WS 8098 made authoritative in server.py; in-process WS startup disabled in code. Old in-process ws_server.py still exists; process split remains (8097 HTTP + 8098 WS). |
| 2 | MT5 data access has one authoritative source | **PARTIAL** | MT5DataEngine used for account/tick; candles still direct `mt5.copy_rates_from_pos`; positions via broker adapter. No single snapshot service. |
| 3 | Historical candle values reconcile with MT5 | **PASS** | `M15_27_2_CANDLE_RECONCILIATION.csv` - 5 M15 candles match MT5 exactly; last close==bid coincidence verified as historical close, not substitution. |
| 4 | All 21 timeframes tested in browser | **PASS** | `M15_27_2_TIMEFRAME_TEST_RESULTS.md` - all 21 API PASS; all 21 browser selector interactions PASS. |
| 5 | Five-minute unattended test passes | **PARTIAL** | `M15_27_2_FIVE_MINUTE_RUNTIME_LOG.md` - T+0 and T+~240s snapshots captured; missing continuous T+30/60/120/180/300 checkpoints and full monitoring. No freeze/errors observed in sampled period. |
| 6 | WebSocket disconnect and automatic recovery pass | **PASS** | `M15_27_2_WEBSOCKET_RECOVERY.md` - kill 3464 -> browser Reconnecting/WS Disconnected; restart 1564 -> account_update events resumed. UI status overwrite bug found/fixed. |
| 7 | Stale and disconnected states correctly handled | **PARTIAL** | MARKET_CLOSED correctly reported; tick age increases; WS disconnect detected. Full matrix (MT5 unavailable, symbol unavailable, API timeout, worker failure, cache injection) not tested. |
| 8 | No JS errors or unresolved critical network failures remain | **PASS (observed)** | Browser console error checks empty on load and after tests. Key APIs returned 200. |
| 9 | Data provenance visible | **PARTIAL** | APIs include source/status/timestamp/data_age; chart meta shows Source/Status/Age/Last update. Not every operational field has inline provenance tooltip/panel. |
| 10 | Read-only safety maintained | **PASS** | No order/modify/settings/leverage calls. MT5 read-only. |
| 11 | Live automated trading remains disabled | **PASS** | No live trading enabled/started. |

## Key fixes in this milestone
- Disabled in-process WS startup in `vindex/visual_backtest/server.py`; documented standalone 8098 as authoritative.
- Confirmed candle integrity: MT5 OHLC matches API; last close==bid was coincidence.
- Added browser/API 21-timeframe coverage.
- WS recovery tested; found and fixed polling-overwrite UI status bug (`web/dashboard.js` is_connected handling; cache-busted to v20260615b).
- Added `is_connected` in account API for compatibility.

## Deliverables
- `M15_27_2_WEBSOCKET_ARCHITECTURE.md` — PARTIAL
- `M15_27_2_MT5_DATA_CONSISTENCY.md` — PARTIAL
- `M15_27_2_CANDLE_RECONCILIATION.csv` — PASS evidence
- `M15_27_2_FIVE_MINUTE_RUNTIME_LOG.md` — PARTIAL
- `M15_27_2_WEBSOCKET_RECOVERY.md` — PASS/PARTIAL
- `M15_27_2_STALE_DATA_VALIDATION.md` — PARTIAL
- `M15_27_2_TIMEFRAME_TEST_RESULTS.md` — PASS
- `M15_27_2_BROWSER_E2E_RESULTS.md` — PARTIAL
- `M15_27_2_SECURITY_VALIDATION.md` — PASS
- `M15_27_2_FINAL_REPORT.md` — this file

## Next required work
1. Run a true continuous 5-minute monitored test with T+0/30/60/120/180/240/300 checkpoints, JS console/network/WS/worker logs.
2. Unify MT5 data access behind one authoritative snapshot service (account/tick/candles/positions/health) with consistent locking/timestamps.
3. Complete stale/disconnect matrix with safe simulated fault injection.
4. Add inline provenance (source/timestamp/age/status) for all operational fields or a data-details panel.
5. Clean up legacy in-process `ws_server.py` and document single startup path.