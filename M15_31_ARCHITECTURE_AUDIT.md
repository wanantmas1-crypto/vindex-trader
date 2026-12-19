# M15.31 — Architecture Audit

## Status: PARTIAL (code-inspected audit, no full end-to-end proof)

## Actual entry points
| Entry point | Starts | Wired target |
|---|---|---|
| `vindex/main.py` | CLI autonomous loop | `run_autonomous()` -> `AutonomousRunner` -> `TradingLoop` |
| `START_VINDEX_AI_TRADER.bat` / `start_vindex.py` | Dashboard server 8097 | `vindex.visual_backtest.server.run_server(8097)` |
| `start_all_servers.py` | WS standalone + HTTP | `ws_server_standalone.py` (8098) + `visual_backtest.server` (8097) |
| `run_visual_backtest.py` | FastAPI visual backtest | `vindex.visual_backtest.api:app` (default 8080) |

## Actual wired paths

### Autonomous trading (CLI path)
`main.py -> AutonomousRunner.build_components() -> DataManager.start() + BrokerAdapter(MT5) + RiskEngine + ExposureMonitor + ExecutionGateway + StrategyOrchestrator + LearningStore/SQLiteStore + TradingLoop`
- Data: `DataManager` subscribes broker ticks, fetches historical via broker, validates quality, `analysis_ready()` gate.
- Decision: `TradingLoop.run_once()` builds context/regime/structure/vol/MTF -> `StrategyOrchestrator.decide()`.
- Execution: `RiskEngine.size_position` + `TruncatedRiskModel` + `ExecutionGateway.execute()` -> `Mt5BrokerAdapter.place_order()`.
- Persistence: `SQLiteStore` (`~/.vindex/vindex.sqlite` by settings), `LearningEngine` cycle.

### Dashboard/server (8097 path)
`visual_backtest.server.run_server()` -> serves `web/*`, REST APIs, starts `MT5DataEngine`, starts in-process WS server.
- MT5 data: `MT5DataEngine` polls account/tick/candles/positions directly via `MetaTrader5`; writes `ws_events.jsonl`.
- REST: `/api/account` from MT5DataEngine/AccountMonitor; `/api/market/xauusd/candles` direct `mt5.copy_rates_from_pos`; `/api/positions` broker.get_positions; `/api/trading/history` Mt5HistoryAdapter; `/api/journal/*` from `monitoring/trade_journal.py` (journal.db).
- Frontend: `web/dashboard.js` polls REST and opens WS `ws://localhost:8098/ws`.

## Duplicate/disconnected/conflicting components
- **Two HTTP stacks**: stdlib `visual_backtest/server.py` (8097, used) vs FastAPI `visual_backtest/api.py` (8080, separate scripts).
- **Two WS servers**: in-process `ws_server.py` (default 8097, conflicting) vs standalone `ws_server_standalone.py` (8098, used by dashboard). Event shapes differ.
- **Two journals/DBs**: `storage/sqlite_store.py` (~/.vindex/vindex.sqlite) vs `monitoring/trade_journal.py` (journal.db).
- **Two market-data authorities**: `DataManager+BrokerAdapter` (autonomous, quality-gated) vs `MT5DataEngine` direct polling + server direct MT5 REST (dashboard).
- **Broker bypass**: server candles/symbols/tick handlers call MetaTrader5 directly.
- **Mixed concerns**: visual_backtest server initializes mock backtest integration while also serving live MT5 endpoints.
- **No migration framework**: schema via `CREATE TABLE IF NOT EXISTS` in code.

## M15.31 integration done in this turn
- Added `/api/session/current`, `/api/session/memory` to 8097 server, backed by `vindex/sessions/service.py` (SessionEngine + SQLiteStore).
- Added Session Intelligence panel to dashboard (fetches real runtime session endpoint).
- Extended SQLiteStore with `session_memory` and `session_trade_performance` tables/methods.
- Verified session endpoint live: `ok=true, data_source=runtime_clock, session=closed` (weekend).

## Key gap
The autonomous trading brain and the dashboard/runtime server are **not unified**. Session intelligence is now visible on dashboard but not wired into DataManager/TradingLoop/decision pipeline/learning/replay.