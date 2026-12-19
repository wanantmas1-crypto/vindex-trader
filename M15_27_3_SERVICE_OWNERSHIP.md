# M15.27.3 — Service Ownership

## Status: PARTIAL

## Authoritative ownership (current)
| Service | Owner | Port | Status |
|---|---|---|---|
| HTTP dashboard/API | `vindex.visual_backtest.server.run_server` | 8097 | Authoritative |
| MT5 data polling | `MT5DataEngine` singleton started by server | in-process | Authoritative for engine polls |
| WebSocket broadcast | `vindex.monitoring.ws_server_standalone.py` | 8098 | Authoritative |
| Runtime snapshot reads | `RuntimeSnapshotService` | in-process | Authoritative for REST endpoints wired in M15.27.3 |

## Changes
- Disabled in-process `start_ws_server()` in `server.py` `_initialize_data_engine()`. Standalone 8098 documented as authoritative.

## Legacy/competing paths still present
- `vindex/monitoring/ws_server.py` exists, importable, can still be started programmatically; not started by server.py anymore. **Not deleted** (needs proof unused by other components before removal).
- `start_all_servers.py` starts standalone WS and server - compatible.
- `start_visual_backtest_5y.py` / FastAPI visual backtest on 8099 - separate app path, not main 8097.
- Multiple restart scripts in repo root.

## Startup/shutdown (current practical)
- Start: run standalone WS 8098 (`python vindex/monitoring/ws_server_standalone.py`) then server 8097 (`python -m vindex.visual_backtest.server 8097`), or use existing scripts. Verify ports before start.
- Shutdown: terminate processes; standalone WS has no graceful signal handler beyond process kill.

## Gaps
- No single supervised launcher with port-conflict checks and graceful shutdown.
- No formal deprecation/removal of legacy `ws_server.py`.