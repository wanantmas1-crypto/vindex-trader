# Vindex Trader — Project Memory

New project, started fresh on 2026-11-19. This is the authoritative knowledge base for development (see VINDEX_CHANGELOG.md for the milestone log).

## Project overview

**Vindex Trader** is a universal, broker-independent, intelligent, continuously learning algorithmic trading platform.

- **Vision** (master specification): understand the operating environment dynamically; discover opportunities; select strategies; manage risk; learn continuously; not permanently dependent on one broker/account/instrument/strategy/market regime.
- **Initial deployment**: broker FBS, platform MetaTrader 5, instrument XAUUSD, account FBS DEMO, trading mode DEMO ONLY, Python.

## Development location and environment

- Project root: `C:\Users\user\VINDEX_AI_TRADER`
- The original workspace `C:\Users\user\Documents\Default Project` is **read-only**: `Get-Item -LiteralPath "C:\Users\user\Documents"` shows `Attributes: ReadOnly` on `Documents`. `New-Item` into `Documents\Default Project\...` raised `FileNotFoundException`; the shell and the write tool could not create files there; the directory was verified empty before the new project was created. The new project therefore lives at `C:\Users\user\VINDEX_AI_TRADER` (writable; verified).
- Environment: Windows PowerShell (win32), Python 3.14.5, pytest 9.2.0 available, network access for `pip` if needed.

## Milestone status

| M1 - Project foundation and architecture | **DONE** (2026-11-19) | 18/18 tests passed in `vindex/tests/test_models_settings.py` |
| M2 - Universal broker interfaces | **DONE** (2026-11-19) | `vindex/brokers/base.py`, `registry.py`, `__init__.py` - universal `BrokerAdapter` interface + registry; 23 passed, 1 skipped in `test_brokers.py` |
| M3 - Initial MT5/FBS DEMO adapter | **DONE** (2026-11-19) | `vindex/brokers/mt5_broker.py` (FBS/MT5 adapter: runtime capability discovery, `BrokerUnavailable` when terminal not connected - verified) + `vindex/brokers/demo_broker.py` (deterministic synthetic broker for autonomous DEMO operation and testing) |
| M4 - Market data infra and validation | **DONE** (2026-11-19) | `vindex/market/`: data_validation.py, tick_store.py, candle_builder.py, data_manager.py; 31 passed in `test_market.py` |
| M5 - Market intelligence and regime detection | **DONE** (2026-11-19) | `vindex/intelligence/`: indicators, structure, volatility, regime, multi_timeframe; 33 passed in `test_intelligence.py` |
| M6 - Persistent learning and memory engine | **DONE** (2026-11-19) | `vindex/learning/*`, `vindex/storage/sqlite_store.py`, `vindex/memory/project_memory.py`; 20 passed in `test_learning.py` |
| M7 - Adaptive strategy engine | **DONE** (2026-11-19) | `vindex/strategies/*`; 30 passed in `test_strategies.py` |
| M8 - Independent risk and portfolio management | **DONE** (28 tests in `vindex/tests/test_risk.py`; full suite 184 passed, 1 skipped) | `vindex/risk/*` - risk engine, exposure monitor, portfolio manager, emergency stop, pre-trade validation |
| M9 - Realistic backtesting and validation | **DONE** (2026-11-19) | `vindex/backtest/*`; 7 passed in `test_backtest.py` |
| M10 - DEMO execution gateway | **DONE** (2026-11-19) | `vindex/execution/*`; 12 passed in `test_execution.py` |
| M11 - Autonomous DEMO operation | **DONE** (2026-11-19) | 6 passed in `vindex/tests/test_autonomous.py`; `TradingLoop.run_once` implements Section 19 (env/data check, regime, hypotheses, risk calc, constraints, BUY/SELL/WAIT, gated execution, outcome record, learning); `AutonomousRunner` + `vindex/main.py run` wired; full suite 209 passed, 1 skipped |
| M12 - Continuous learning, monitoring and self-improvement | **DONE** (2026-11-19) | `vindex/learning/learning_engine.py` (experiment integration via `ExperimentManager`); `vindex/monitoring/health.py` (heartbeats, watchdogs, component health, health records); `vindex/risk/truncated_risk.py` (truncated risk model); `TradingLoop` runs the LearningEngine every iteration; full suite 248 passed, 1 skipped |

## Lessons from the previous attempt (preserved as context)

The previous development materials described the same project (Vindex Trader) with the same vision and the same hard safety boundaries. Recorded as validated context, not as legacy code:

- The previous "existing project" was **verified empty**: no source files, no entry point, no tests, no config, no VINDEX_*.md memory files, not a git repository, and `Documents\Default Project` contained no files. There is nothing to preserve as code — the new project starts from scratch (this is a new project per the master specification).
- The previous specification's hard limits (maximum initial risk 0.5% equity, max 2 simultaneous positions, max combined open risk 1%, daily loss 1.5%, weekly loss 4%, max margin allocation per trade 25% of free margin) are recorded in `vindex/config/settings.py` as `RiskCeilings` constants — these are hard, system-enforced boundaries, not optimisation parameters.
- The previous specification required broker-independent intelligence with runtime capability discovery (contract size, tick size/value, min/max volume, volume increment, profit/margin calculations, order types, execution modes, restrictions, precision). These are implemented as discovered values from the broker adapter (`vindex/brokers/base.py`), never hard-coded.
- The previous specification required `irm https://opencode.ai/browse/install.ps1 | iex`-style operations to be reviewed before execution (piping a remote script executes server-controlled code). Recorded: the script was read and reviewed before any decisions.

## Key architectural decisions (M1 onwards)

1. **Layered architecture** (13 layers, per specification §4) — see VINDEX_ARCHITECTURE.md.
2. **Universal broker interface first** — `vindex/brokers/base.py` defines `BrokerAdapter`; the FBS/MT5 adapter reads everything from the MT5 API at runtime; a deterministic demo adapter (`vindex/brokers/demo_broker.py`) supports autonomous DEMO operation and testing without a live terminal.
3. **Hard risk ceilings are constants** (`vindex/config/settings.py`) — enforced by the risk engine (Milestone 8) and refused by `RiskCeilings.__post_init__`.
4. **Structured logging everywhere** (`vindex/log.py`) — every event has an event name plus named fields.
5. **Persistent SQLite store** for machine-readable records (Milestone 6), with readable memory docs regenerated after every significant milestone (Milestone 12).
6. **Tests after every milestone** — pytest; test failures are fixed, never hidden (specification §17).
7. **Demo-first operation** — the autonomous system operates in DEMO mode by default; LIVE requires a separate explicit authorisation (Section 19; `Settings.live_authorized`).

## Known environment facts

- `C:\Users\user\Documents` is ReadOnly (verified 2026-11-19). New project at `C:\Users\user\VINDEX_AI_TRADER`.
- Python: 3.14.5 (`python --version`).
- pytest: 9.2.0 (`pytest --version`).
- PowerShell: Windows PowerShell 5.x on win32 (`ls` alias exists; `ls -la` unavailable).
- MetaTrader 5 Python module installed: `C:\Users\user\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\MetaTrader5\__init__.py`. `mt5.terminal_info()` → `None` (no terminal connected) — the FBS adapter fails safe accordingly.

## Test status
