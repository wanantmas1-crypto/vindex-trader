# M15.27.2 — WebSocket Architecture

## Status: PARTIAL

## Observed runtime (2026-11-22)
- HTTP server: `127.0.0.1:8097`, PID `20752`, process started by `_restart_8097_m15271.py` / `python -m vindex.visual_backtest.server 8097`.
- Standalone WebSocket: `0.0.0.0:8098`, PID `1564` after recovery test (previously `3464`), `vindex/monitoring/ws_server_standalone.py`.
- Browser WS client: `web/dashboard.js` connects to `ws://localhost:8098/ws`.

## Ownership decision
- **Authoritative WS owner: standalone `ws_server_standalone.py` on port 8098**.
- Rationale: dashboard already connected to 8098; standalone is simple file-bridge broadcaster; in-process `ws_server.py` had conflicting default port 8097 and duplicate startup path.

## Changes made
- `vindex/visual_backtest/server.py`: disabled in-process `start_ws_server()` call in `_initialize_data_engine()`; added explicit note that standalone 8098 is authoritative. Import retained but unused at runtime.
- No duplicate in-process WS started by current code path.

## Remaining risks
- Standalone WS clears `ws_events.jsonl` on startup (`main()` removes file) - can cause brief event gap; acceptable but should be improved with rotation/offset.
- `vindex/monitoring/ws_server.py` still exists with default port 8097 and different event shape; unused but confusing - should be removed or clearly deprecated.
- WS ownership is process-split (HTTP 8097 writes events, WS 8098 broadcasts file). Simple but fragile; no single-process lifecycle manager.
- No explicit heartbeat/status message protocol beyond existing events; reconnect relies on browser WS onclose.

## Evidence
- `netstat` showed 8097 LISTENING PID 20752, 8098 LISTENING PID 3464 then 1564 after restart.
- Browser console: no errors. WS debug last event `account_update`, connected=1.