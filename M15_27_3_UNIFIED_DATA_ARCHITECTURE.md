# M15.27.3 — Unified Data Architecture

## Status: PARTIAL

## Implemented
- Created `vindex/monitoring/runtime_snapshot.py` with `RuntimeSnapshotService` (singleton).
- Snapshot includes: `snapshot_id`, `source`, `symbol`, `timestamp`, `last_successful_update`, `connection_state`, `errors`, and per-component `mt5`, `account`, `tick`, `positions`, `workers` with status/source/timestamps/age/data.
- Wired REST endpoints in `vindex/visual_backtest/server.py` to use the service: `/api/account`, `/api/market/xauusd/tick`, `/api/market/xauusd/candles`, `/api/market/symbols`, `/api/positions`, `/api/health`, added `/api/runtime/snapshot`.
- Candle fetch remains MT5 historical read but routed through service `get_candles()`.

## Not complete
- WebSocket publisher still uses MT5DataEngine event file bridge (`ws_events.jsonl`) and standalone `ws_server_standalone.py`; not consuming RuntimeSnapshotService snapshots directly.
- Some direct MT5/broker access remains in other modules (mt5_history_adapter, system_health, brokers, tests). Server.py still has some MT5 checks in legacy areas not all removed.
- No unified locking/transactional snapshot across all components (components have individual timestamps - as required).
- No per-component fallback caching policy fully formalized.

## Runtime verification
- After restart: `/api/runtime/snapshot` returned `connection_state=CONNECTED`, components `[mt5,account,tick,positions,workers]`, errors `[]`.
- `/api/health` overall STALE, WS CONNECTED. `/api/account` CONNECTED. `/api/tick` MARKET_CLOSED.