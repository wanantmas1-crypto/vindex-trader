# M15.27.4 — Unified Data Architecture

## Status: PARTIAL

## Authoritative service
- `vindex/monitoring/runtime_snapshot.py` — `RuntimeSnapshotService` singleton.
- Provides snapshot with `snapshot_id`, `source`, `symbol`, `timestamp`, `last_successful_update`, `connection_state`, `errors`, components: `mt5, account, tick, positions, workers`.
- Per-component status/source/timestamp/data_age_seconds/data.

## REST (wired)
- `/api/runtime/snapshot` — full snapshot
- `/api/account` — account component + tick compatibility
- `/api/market/xauusd/tick` — tick component
- `/api/market/xauusd/candles` — service `get_candles()` (MT5 historical read via same service)
- `/api/market/symbols` — service `get_symbols()`
- `/api/positions` — positions component normalized
- `/api/health` — service health + WS port check

## WebSocket
- `vindex/monitoring/ws_server_standalone.py` refactored to poll `/api/runtime/snapshot` every 1s and broadcast: `initial_snapshot` (includes snapshot), `account_update`, `market_tick`, `positions_update`, `health_update`, `heartbeat`. Includes snapshot_id.
- No direct MT5 access. No event-file bridge.
- Consumes same authoritative service via REST poll - acceptable integration, but not in-process shared object.

## Remaining direct MT5 access (documented)
- `vindex/brokers/mt5_broker.py` — broker adapter (required for trading/broker ops)
- `vindex/monitoring/mt5_data_engine.py` — engine polls MT5 (feeds snapshot service)
- `vindex/monitoring/mt5_history_adapter.py` — history adapter
- `vindex/monitoring/system_health.py` — some checks
- server.py legacy helper paths may still exist but key endpoints wired.

## Verification
- `/api/runtime/snapshot` returned CONNECTED, components present, no errors.
- WS client received `initial_snapshot` with snapshot_id true and `account_update` events.