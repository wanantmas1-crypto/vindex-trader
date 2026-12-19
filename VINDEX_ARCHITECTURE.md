# Vindex Trader - Architecture (Milestone 1)

`C:\Users\user\VINDEX_AI_TRADER` — Python trading intelligence with broker adapters, per the master specification (see VINDEX_PROJECT_MEMORY.md).

## System layers (13 layers, per the specification §4)

1. **Application management** — entry points: `vindex/main.py` (CLI), `vindex/autonomous/runner.py` (autonomous DEMO runner).
2. **Broker integrations** — `vindex/brokers/` (universal interface + adapters).
3. **Market data** — `vindex/market/` (normalisation, validation, tick store, candle builder, data manager).
4. **Market intelligence** — `vindex/intelligence/` (indicators, structure, volatility, regime, multi-timeframe).
5. **Strategy intelligence** — `vindex/strategies/` (catalogue, orchestrator, hypotheses, market context — 10 strategies, M7).
6. **Decision-making** — `vindex/strategies/orchestrator.py` — central BUY / SELL / WAIT decision process.
7. **Risk management** — `vindex/risk/` (risk engine, position sizer, exposure monitor, emergency stop, validation).
8. **Portfolio management** — `vindex/risk/portfolio_manager.py` — aggregate exposure, per-broker allocation, daily/weekly loss tracking.
9. **Order execution** — `vindex/execution/` (execution gateway, position manager, reconciler).
10. **Learning and memory** — `vindex/learning/` (records, store, learner, experiment) + `vindex/memory/` (project memory files) + `vindex/storage/` (SQLite).
11. **Backtesting** — `vindex/backtest/` (event-driven engine, metrics).
12. **Monitoring and recovery** — `vindex/monitoring/` (health, structured logger, watchdogs).
13. **Configuration and security** — `vindex/config/` (Settings + hard RiskCeilings), `vindex/log.py`.

## Component map (module → responsibilities)

| Module | Layer | Responsibilities |
|---|---|---|
| `vindex/models.py` | 2 | Shared models: `Tick`, `Candle`, `Position`, `OrderRequest`, `OrderResult`, `ExecutionResult`, `TradeRecord` |
| `vindex/config/settings.py` | 13 | `Settings`, `RiskCeilings` (hard limits, constants), `load_settings`, `save_settings` |
| `vindex/log.py` | 13 | Structured logging: `log_event`, `configure_logging`, `append_jsonl` |
| `vindex/brokers/base.py` | 2 | `BrokerAdapter` universal interface, `BrokerCapabilities`, `BrokerSpec`, `BrokerAccount`, `BrokerError`, `BrokerUnavailable` |
| `vindex/brokers/registry.py` | 2 | Adapter registry and `select_broker` (fails safe) |
| `vindex/brokers/mt5_broker.py` | 2 | FBS/MetaTrader 5 adapter (Milestone 2/3): runtime capability discovery via the MT5 API |
| `vindex/brokers/demo_broker.py` | 2 | Deterministic synthetic broker (Milestone 3): autonomous DEMO operation, testing, backtests without an MT5 terminal |
| `vindex/market/data_validation.py` | 3 | Stale, future-dated, duplicate, out-of-order, missing candles, invalid OHLC, impossible prices, abnormal spreads, timezone/timestamp issues; data quality classifications |
| `vindex/market/tick_store.py` | 3 | In-memory ring buffer of ticks |
| `vindex/market/candle_builder.py` | 3 | Aggregates ticks into M1–D1 candles |
| `vindex/market/data_manager.py` | 3 | Orchestrates feed subscription, validation, candle building, quality classification, feed-health journal |
| `vindex/intelligence/indicators.py` | 4 | Pure price-action indicators (SMA, EMA, RSI, ATR, Bollinger, MACD, ADX) on closed candles |
| `vindex/intelligence/structure.py` | 4 | HH/LL, break of structure, change of character, liquidity sweeps, support/resistance, supply/demand, order blocks, FVGs |
| `vindex/intelligence/volatility.py` | 4 | ATR-based volatility, compression detection, regime statistics |
| `vindex/intelligence/regime.py` | 4 | Market regime detector: trending/ranging/consolidating/volatile/quiet/breakout/reversal/uncertain + confidence |
| `vindex/intelligence/multi_timeframe.py` | 4 | Multi-timeframe alignment (Milestone 5) |
| `vindex/strategies/base.py` | 5/6 | Strategy ABC: `generate_hypotheses`, `evaluate_confirmation` |
| `vindex/strategies/catalogue.py` | 5/6 | Strategy catalogue (M7): 10 strategies — trend continuation, liquidity sweep reversal, structure shift, momentum, volatility expansion, mean reversion, S/R & supply/demand reactions, session, multi-timeframe, adaptive hybrid |
| `vindex/strategies/orchestrator.py` | 6 | Central orchestrator: conditions → applicable strategies → independent hypotheses → confirmation → evidence → costs → risk → ranked BUY/SELL/WAIT |
| `vindex/strategies/context.py` | 5/6 | `MarketContext`: single assembled view passed to strategies |
| `vindex/risk/risk_engine.py` | 8 | Central risk engine (M8): hard ceilings (Section 10), monetary math via broker calcs, dynamic sizing (`size_position`), cost estimation |
| `vindex/risk/exposure_monitor.py` | 8 | Open risk, daily/weekly P&L tracking, margin validation, unknown exposure detection (Section 10) |
| `vindex/risk/portfolio_manager.py` | 8 | Aggregate exposure, per-broker allocation, position limits (Section 8) |
| `vindex/risk/validation.py` | 8 | `PreTradeValidator`: central atomic validation — risk approval + execution (Sections 10, 12, 13) |
| `vindex/risk/emergency_stop.py` | 8 | Circuit breaker (Section 10): blocks new entries when any ceiling is reached; persisted state |
| `vindex/execution/execution_gateway.py` | 9 | Central execution gateway: validations, atomic risk approval + execution, duplicate prevention, reconciliation |
| `vindex/execution/position_manager.py` | 9 | Manages open positions: dynamic stop/TP placement, exposure reduction |
| `vindex/execution/reconciler.py` | 9 | Reconciles internal records with broker positions after reconnection |
| `vindex/learning/records.py` | 10 | Learning record schema + validation |
| `vindex/learning/store.py` | 10 | SQLite persistent store: market, strategy, trade, mistake, broker, system experience |
| `vindex/learning/learner.py` | 10 | Analyses records → updates strategy performance, mistake register, model registry |
| `vindex/learning/experiment.py` | 10 | Controlled-improvement experiments: backtest, validate, approve/rollback (Section 9) |
| `vindex/storage/sqlite_store.py` | 10 | Persistent SQLite schema + helpers for journal, decision history, health records |
| `vindex/backtest/engine.py` | 9 | Event-driven backtest: chronological simulation with risk, execution, costs (M9) |
| `vindex/backtest/metrics.py` | 9 | Section 11 metrics (win rate, expectancy, drawdown, exposure time, etc.) (M9) |
| `vindex/backtest/metrics.py` | 11 | Win rate, expectancy, profit factor, max DD, R:R, costs, monthly/yearly/session/regime performance |
| `vindex/monitoring/health.py` | 12/13 | Heartbeats, watchdogs, state, component health, health records, error classification, controlled recovery, graceful shutdown, loop-stall detection |
| `vindex/risk/truncated_risk.py` | 12 | Truncated risk model (Section 10 ceilings): risk truncated at loss budgets, tail-truncated journal expectations |
| `vindex/learning/learning_engine.py` | 12 | LearningEngine: experiment-integrated continuous learning, OBSERVE-to-MONITOR (Section 9) |
| `vindex/memory/project_memory.py` | 10/12 | Generates and maintains the VINDEX_*.md memory documents (Milestone 12; M1 initialisation) |
| `vindex/autonomous/loop.py` | 11/13 | The final operating-principle decision loop (A19); M13: health gate, data-quality gate, strategy/execution failure handling, position monitoring, dynamic stops, truncated risk sizing |
| `vindex/autonomous/runner.py` | 11 | Runner: starts everything, signal handling, restarts safely |
| `vindex/main.py` | 1 | CLI entry point |
| `vindex/tests/` | — | Unit tests (pytest); one per component |

## Data flow (Milestone 1+)

```
Broker tick feed ──► DataManager (validate + quality classify + candles)
                          │
                   Intelligence (regime, structure, volatility)
                          │
                   StrategyOrchestrator (hypotheses, confirmation, ranking)
                          │
                   RiskEngine (sizing, limits, costs) ──► ExecutionGateway
                          │                                  │
                          ▼                                  ▼
                   Decision: BUY / SELL / WAIT        BrokerAdapter (fbs_mt5 | demo)
                          │
                   PositionManager (stops/TP)          │
                          │                            │
                   LearningStore (records) ◄─── TradeRecord journal
                          │
                   Memory docs (VINDEX_*.md) ──► project_memory.py
```

## Safety boundaries (must never be weakened)

- Trading mode is DEMO by default; LIVE requires a separate explicit authorisation (`vindex_settings.json` / environment, Section 19).
- Hard risk ceilings are constants in `vindex/config/settings.py`; `RiskCeilings` refuses any value above them.
- The broker interface is the only path to execution; intelligence never touches FBS/MT5 specifics.
