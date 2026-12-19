# M15.27.4 — Final Report

## Final status: **PARTIAL**

Not COMPLETE. Major post-refactor gaps closed (fresh 5-min 7-checkpoint run, WS snapshot-poller refactor, 21-TF API+browser rerun post-refactor, WS disconnect/recovery post-refactor, fault I simulated). Remaining gaps prevent COMPLETE.

## Acceptance gate

| Criterion | Status | Evidence |
|---|---|---|
| 1. One authoritative MT5 runtime data service | **PARTIAL** | `RuntimeSnapshotService` created and REST wired; MT5DataEngine feeds; some direct MT5 remains in other modules |
| 2. REST and WebSocket consume same snapshots | **PARTIAL** | REST uses service; standalone WS polls `/api/runtime/snapshot` (same service via REST), includes snapshot_id; not in-process same object |
| 3. No competing production MT5 acquisition paths | **PARTIAL** | Key endpoints consolidated; legacy paths still exist in non-key modules |
| 4. One supervised service lifecycle/no duplicate workers | **PARTIAL** | In-process WS disabled; no supervised launcher/lock; legacy `ws_server.py` still present |
| 5. Complete operational data provenance | **PARTIAL** | Chart meta + Data Provenance panel + API/WS snapshot metadata; not per-field inline for every required field |
| 6. Existing 8097 dashboard and 8098 WS work together | **PASS** | Browser live, WS connected, snapshot updates received |
| 7. Actual XAUUSD MT5 chart works in main Trading workspace | **PASS** | MT5 candles rendered, close 3534.82, MARKET_CLOSED, canvases present |
| 8. All 21 timeframes pass API and browser verification | **PASS** | 21/21 API post-refactor PASS; 21/21 browser post-refactor rerun PASS (`M15_27_4_TIMEFRAME_REGRESSION.csv`) |
| 9. Full seven-checkpoint five-minute test passes | **PASS (API/WS/health/workers)** | `M15_27_4_5MIN_RAW.jsonl` 7 checkpoints post-refactor, all CONNECTED/expected MARKET_CLOSED, ages increasing, no errors |
| 10. Browser state/console/network captured during 5-min run | **PARTIAL** | T+0 and T+end clean; mid-checkpoints not captured |
| 11. Every fault case A-L tested, including I | **PARTIAL** | A-D live PASS; E-H,J-L SIMULATED PASS; I SIMULATED PASS |
| 12. WS disconnect/recovery pass after final changes | **PASS** | Post-refactor: killed WS PID 18808 -> browser Reconnecting/WS Disconnected; restarted WS -> Live, health_update received |
| 13. Dashboard refreshes automatically without AI-agent involvement | **PASS (observed)** | WS/polling updates observed; 5-min stable |
| 14. Regression and automated tests pass | **PARTIAL** | 21-TF API+browser PASS, sim faults PASS, WS smoke PASS; full pytest suite not run |
| 15. Read-only safety preserved | **PASS** | Read-only MT5; no orders/modifications |
| 16. Automated live trading remains disabled | **PASS** | Disabled |
| 17. All deliverables contain genuine evidence | **PASS** | 13 deliverables created with real timestamps/results; caveats stated |

## Files changed (key)
- `vindex/monitoring/runtime_snapshot.py` (new)
- `vindex/visual_backtest/server.py` (snapshot REST wiring, /api/runtime/snapshot, WS startup disabled)
- `vindex/monitoring/ws_server_standalone.py` (snapshot REST poller, heartbeat, snapshot_id)
- `vindex/monitoring/mt5_data_engine.py` (broker_server fix)
- `web/index.html` (21 TFs, chart meta, Data Provenance panel, cache bust)
- `web/dashboard.js` (TF wiring, provenance, WS heartbeat, status fix)
- `M15_27_4_*` deliverables

## Services running (observed)
- 8097 HTTP: `python -m vindex.visual_backtest.server 8097`
- 8098 WS: `vindex/monitoring/ws_server_standalone.py` snapshot REST poller
- MT5: FBS-Demo 106729590 USD, XAUUSD, read-only

## Tests executed
- Fresh 5-min continuous 7-checkpoint monitor (post-refactor): PASS
- 21-TF API regression post-refactor: 21/21 PASS
- 21-TF browser rerun post-refactor: 21/21 PASS
- WS disconnect/recovery post-refactor: PASS
- WS smoke (snapshot_id, account_update): PASS
- Simulated faults E-H,J-L: 7/7 PASS
- REST timeout simulation I: PASS (SIMULATED)

## Remaining blockers for COMPLETE
1. Capture browser console/network/chart at all 7 checkpoints during 5-min run.
2. Full pytest/regression suite execution and fixes.
3. Per-field inline provenance for all required operational fields.
4. Supervised startup/shutdown + legacy `ws_server.py` retirement/delegation.
5. Remove/justify remaining direct MT5 production paths.