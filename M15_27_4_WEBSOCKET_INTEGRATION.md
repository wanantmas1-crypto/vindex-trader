# M15.27.4 — WebSocket Integration

## Status: PARTIAL

## Changes
- Rewrote `vindex/monitoring/ws_server_standalone.py` to poll `http://127.0.0.1:8097/api/runtime/snapshot` (authoritative RuntimeSnapshotService) instead of reading `ws_events.jsonl`.
- Sends `initial_snapshot` on connect with account/tick/positions/health/snapshot.
- Broadcasts incremental `account_update`, `market_tick`, `positions_update`, `health_update` on component fingerprint change.
- Sends `heartbeat` every 5s.
- Supports `ping`, `refresh`, `subscribe` messages.
- Includes `snapshot_id` and source metadata.

## Verification
- WS 8098 restarted after refactor. Python client test: received `initial_snapshot` with snapshot_id present, then `account_update`.
- Browser: WS connected, last event `health_update`/`account_update`, no console errors.

## Gaps
- Not in-process same object as REST; polls REST endpoint (same authoritative service, different transport).
- No explicit reconnect-backoff protocol beyond browser existing logic; browser has onclose reconnect.
- No per-client delta sequence numbers/ack protocol.
- `ws_server.py` legacy still exists (not started by server.py).