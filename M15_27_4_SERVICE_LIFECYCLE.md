# M15.27.4 — Service Lifecycle

## Status: PARTIAL

## Current canonical runtime
| Component | Command | Port | Owner |
|---|---|---:|---|
| HTTP/API/dashboard | `python -m vindex.visual_backtest.server 8097` | 8097 | server.py |
| Standalone WS (snapshot poller) | `python vindex/monitoring/ws_server_standalone.py` | 8098 | ws_server_standalone.py |
| MT5 data engine | started inside server.py | in-process | MT5DataEngine singleton |

## Controls
- server.py no longer starts in-process WS server (M15.27.2/3/4).
- WS standalone polls snapshot REST; no MT5 direct access.
- Port checks possible via netstat; no automatic supervisor lock implemented.

## Gaps
- No single supervised launcher with PID/lock file, port-conflict precheck, graceful shutdown ordering, auto-restart policy.
- Legacy `ws_server.py` still present; not used by server.py but could be started manually.
- Multiple root scripts can start services inconsistently.
- No formal Windows service/systemd unit.