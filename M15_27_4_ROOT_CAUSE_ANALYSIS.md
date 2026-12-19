# M15.27.4 — Root Cause Analysis

## Outstanding M15.27.3 issues and causes

| Issue | Root cause | Fix in M15.27.4 | Status |
|---|---|---|---|
| REST and WS not same authoritative source | WS used MT5DataEngine event file bridge (`ws_events.jsonl`), separate from REST snapshot service | Rewrote `vindex/monitoring/ws_server_standalone.py` to poll `/api/runtime/snapshot` (authoritative service) and broadcast initial_snapshot/incremental/heartbeat. Removed file-bridge dependency. | PARTIAL (WS consumes same service via REST poll, not in-process same object) |
| Competing MT5 acquisition paths | server.py had direct MT5 calls; multiple modules use MT5 | Wired key REST endpoints to `RuntimeSnapshotService`; candles/symbols routed through service. Some direct MT5 remains in mt5_history_adapter/system_health/brokers (documented). | PARTIAL |
| Duplicate service ownership/startup | in-process ws_server.py start in server.py; legacy ws_server.py present | Disabled in-process WS startup; standalone 8098 authoritative. Legacy `ws_server.py` still present but not started by server.py. | PARTIAL |
| 5-min test missing continuous browser checkpoints | monitor script blocked; browser tool timing hack failed | Ran fresh 7-checkpoint API/WS monitor after changes; captured browser T+0 and T+end clean. Per-checkpoint browser capture not automated. | PARTIAL |
| Fault injection I not tested | no harness | Added SIMULATED REST timeout test (local slow handler, urllib timeout) - PASS. | PASS (SIMULATED) |
| Provenance not per-field inline | only chart meta + panel | Added Data Provenance panel; still missing per-field inline tooltips for every required field. | PARTIAL |