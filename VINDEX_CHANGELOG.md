# Vindex Trader - Changelog

All notable changes to the project are documented here. This project was started fresh on 2026-11-19 (see VENDEX_PROJECT_MEMORY.md).

## [1.0.0-M1] - 2026-11-19 - Project foundation and architecture

### Added
- New project at `C:\Users\user\VINDEX_AI_TRADER` (the previous location, `C:\Users\user\Documents\Default Project`, is on a ReadOnly directory and was verified unwritable).
- `vindex/models.py` - shared models: `Direction`, `Tick`, `Candle`, `OrderRequest`, `OrderResult`, `Position`, `ExecutionResult`, `TradeRecord` (with `close_record` for monetary results).
- `vindex/config/settings.py` - `Settings` and `RiskCeilings` (Section 10 hard ceilings as constants; `RiskCeilings` refuses values above the hard limits), `load_settings` / `save_settings`, DEMO default trading mode, separate LIVE authorisation flag.
- `vindex/log.py` - structured logging (`log_event`, `log_error`, `log_warning`, `configure_logging`, `append_jsonl`).
- `vindex/tests/test_models_settings.py` - 18 tests covering settings defaults, hard-limit enforcement, model math (buy/sell trade records).
- Documentation: VINDEX_ARCHITECTURE.md, VENDEX_PROJECT_MEMORY.md, VENDEX_MISTAKE_REGISTER.md, VENDEX_TRADING_LESSONS.md, VENDEX_BROKER_CAPABILITIES.md, VENDEX_STRATEGY_PERFORMANCE.md, VENDEX_MODEL_REGISTRY.md, VENDEX_DECISION_HISTORY.md, VENDEX_SYSTEM_HEALTH.md, README.md.
- `pyproject.toml` - project metadata (stdlib-only core; pytest as test runner).

### Verified
- `python -m pytest vindex/tests` -> **18 passed, 0 failed** (`test_models_settings.py`).

### Not yet implemented (Milestones 2-12)
Universal broker adapters (M2-M3), market data infra (M4), market intelligence (M5), learning memory engine (M6), strategy engine (M7), risk engine (M8), backtesting (M9), execution gateway (M10), autonomous DEMO operation (M11), continuous learning and monitoring (M12). See the project memory for the milestone status table.

## [1.0.0-M2/M3] - 2026-11-19 - Universal broker interfaces and MT5/FBS DEMO adapter

### Added
- `vindex/brokers/base.py` - the universal `BrokerAdapter` interface (Milestone 2): discovery methods raise `BrokerUnavailable` instead of fabricating data (Section 5); `BrokerCapabilities`, `BrokerSpec`, `BrokerAccount`, `BrokerError`.
- `vindex/brokers/registry.py` - adapter registry (`fbs_mt5` default, `demo`), `available_brokers()`, `select_broker()` (fails safe when the configured broker cannot provide essential information).
- `vindex/brokers/mt5_broker.py` - FBS/MT5 adapter: runtime capability discovery via the MT5 API (account type/currency/leverage, symbol specs, tick size/value, contract size, volume limits, profit/margin via `order_calc_profit`/`order_calc_margin`, order types, restrictions, precision, etc.). Fails safe when the terminal is not connected.
- `vindex/brokers/demo_broker.py` - deterministic synthetic broker (Milestone 3): declares simulated specs at runtime; regime-based synthetic market; executes orders against its own book; used for autonomous DEMO operation and testing.
- `vindex/tests/test_brokers.py` - 23 tests.

### Verified
- `python -m pytest vindex/tests` -> **23 passed, 1 skipped** (MT5 terminal not connected - the adapter's fail-safe behaviour is exercised).

## [1.0.0-M4] - 2026-11-19 - Market data infrastructure and validation

### Added
- `vindex/market/data_validation.py` - `TickValidator` (stale, future-dated, duplicates, out-of-order, impossible prices, abnormal spreads), `validate_candles` (invalid OHLC, missing candles, timestamp/timezone inconsistencies), `DatasetQuality` classification (PRISTINE/DEGRADED/POOR/POISONED), structured issue logging (Section 11).
- `vindex/market/tick_store.py` - thread-safe in-memory tick ring buffer.
- `vindex/market/candle_builder.py` - incremental OHLCV candle builder on M1/M5/M15/M30/H1/H4/D1.
- `vindex/market/data_manager.py` - orchestrates broker tick feeds, validation, candle building, dataset quality classification, historical backfill.
- `vindex/tests/test_market.py` - 31 tests.
- Also updated: demo broker `get_historical` now produces step-aligned candle timestamps.

### Verified
- `python -m pytest vindex/tests` -> **72 passed, 1 skipped** (the skip: MT5 terminal not connected).

## [1.0.0-M6] - 2026-11-19 - Persistent learning and memory engine

### Added
- `vindex/storage/sqlite_store.py` - `SQLiteStore`: persistent SQLite records - learning records, trade journal, decision history, system health, experiments.
- `vindex/learning/records.py` - `LearningRecord` schema (timestamp, source, instrument, broker, market_regime, strategy, observation, outcome, confidence, data_quality, evidence, details - Section 7).
- `vindex/learning/store.py` - `LearningStore` facade (re-exports the SQLite store).
- `vindex/learning/learner.py` - `Learner`: strategy performance summaries (win rate, expectancy, profit factor, max drawdown, average R:R, INCONCLUSIVE samples - Section 11), trade stats, market/broker experience, recurring mistake patterns; updates to the performance, mistake and lessons documents.
- `vindex/learning/experiment.py` - `ExperimentManager`: propose -> validate -> approve/rollback (Section 9; experimental vs production deployment).
- `vindex/memory/project_memory.py` - readable memory documents maintained from the store (milestone table, recent decisions, known issues).
- `vindex/tests/test_learning.py` - 20 tests.

### Verified
- `python -m pytest vindex/tests` -> **126 passed, 1 skipped** (the skip: MT5 terminal not connected).

## [1.0.0-M7] - 2026-11-19 - Adaptive strategy engine

### Added
- `vindex/strategies/base.py` - `Strategy` ABC (never submits orders directly), `Hypothesis` (with reward-to-risk), `Evidence`, `Confirmation`.
- `vindex/strategies/context.py` - `MarketContext`: single assembled view passed to strategies.
- `vindex/strategies/catalogue.py` - `StrategyCatalogue` with 10 strategies: TrendContinuation, LiquiditySweepReversal, MarketStructureShift, MomentumContinuation, VolatilityExpansion, MeanReversion, SupportResistanceReaction, SessionOpportunity, MultiTimeframeConfirmation, AdaptiveHybrid.
- `vindex/strategies/orchestrator.py` - `StrategyOrchestrator`: central BUY / SELL / WAIT decision (Section 6): conditions -> applicable strategies -> independent hypotheses -> confirmation -> ranking -> decision; WAIT is always valid.
- `vindex/strategies/__init__.py` - package exports.
- `vindex/tests/test_strategies.py` - 30 tests.

### Verified
- `python -m pytest vindex/tests` -> **156 passed, 1 skipped** (the skip: MT5 terminal not connected).

## [1.0.0-M8] - 2026-11-19 - Independent risk and portfolio management

### Added
- `vindex/risk/risk_engine.py` - central risk engine: hard ceilings (Section 10), monetary calculations via authoritative broker functions (`calc_profit`, `calc_margin`), dynamic sizing (`size_position`: risk budget 0.5% equity, combined open risk 1% equity, margin 25% free margin, volume step rounding down), cost estimation (`expected_costs_usd`).
- `vindex/risk/exposure_monitor.py` - `ExposureMonitor`: open risk, open positions, daily/weekly P&L, limit tracking (`ExposureSummary`).
- `vindex/risk/portfolio_manager.py` - `PortfolioManager`: total/per-symbol/per-broker exposure.
- `vindex/risk/emergency_stop.py` - `EmergencyStop`: persisted circuit breaker.
- `vindex/risk/validation.py` - `PreTradeValidator`: central atomic validation - emergency stop, account/instrument, market data freshness, volume, stop-loss, risk ceilings, margin, exposure ceilings, loss limits, duplicate prevention, unknown exposure detection.
- `vindex/tests/test_risk.py` - 28 tests.

### Fixed during M8 verification
- Percent ceiling math: `RiskEngine.size_position`, `ExposureMonitor.summary` and `PreTradeValidator.validate` now divide the percent ceilings by 100 (0.5% of equity = equity x 0.5/100). Verified: `size_position(20.0/unit)` -> 25.0 for equity 100000; daily loss limit exceeded at -1600 vs 1.5% of 100000.
- `RiskEngine.spec_for` - delegates to the broker adapter (was referenced by `PreTradeValidator` but missing).
- `EmergencyStop` - RLock: `engage()`/`release()` deadlocked via `state()` (the cause of the pytest hang at `TestEmergencyStop`).
- `test_risk.py`: `BrokerUnavailable` import added; 5 `PreTradeValidator` tests now provide a `DataManager` so the entry-price path is exercised.

### Verified
- `python -m pytest vindex/tests` -> **184 passed, 1 skipped** (M1-M8; the skip: MT5 terminal not connected).

## [1.0.0-M9] - 2026-11-19 - Realistic backtesting and validation

### Added
- `vindex/backtest/metrics.py` - `Metrics` + `compute_metrics`: win rate, net profit, expectancy, profit factor, average win/loss, max drawdown (%), max losing streak, recovery factor, average reward-to-risk, trading costs, exposure time, monthly/yearly/session/regime performance (Section 11).
- `vindex/backtest/engine.py` - `BacktestEngine`: event-driven backtest (Section 12): chronological; no look-ahead (execution at the next candle open); realistic fills, costs (`expected_costs_usd`), rejected orders (via `PreTradeValidator`), daily/weekly limits via `ExposureMonitor` + `RiskEngine`; stop/take-profit execution simulation (`_scan_exit`).
- `vindex/tests/test_backtest.py` - 7 tests.

### Verified
- `python -m pytest vindex/tests/test_backtest.py` -> **7 passed**; full suite -> **191 passed, 1 skipped** (M1-M9).

- **Milestones 11-12: NOT STARTED.**
DEMO execution gateway (M10), autonomous DEMO operation (M11), continuous learning, monitoring and self-improvement (M12). See the project memory for the milestone status table.

## [1.0.0-M10] - 2026-11-19 - DEMO execution gateway

### Added
- `vindex/execution/__init__.py` - package exports (`ExecutionGateway`, `ExecutionApproval`, `PositionManager`, `Reconciler`).
- `vindex/execution/execution_gateway.py` - `ExecutionGateway`: central execution gateway (Sections 12-13): validation (account identity, instrument specs, market data freshness, market availability, position size, margin, stop-loss, exposure, execution permissions, duplicate prevention), atomic risk approval + execution, duplicate-order prevention via idempotency keys, broker reconciliation before sending, execution outcome recording.
- `vindex/execution/reconciler.py` - `Reconciler`: reconciles internal records with broker positions after reconnection; adds unknown-exposure tracking; records reconciliation outcomes.
- `vindex/execution/position_manager.py` - `PositionManager`: manages open positions - dynamic stop-loss placement via the broker adapter (Section 10), exposure reduction via `close_position` (Section 7).
- `vindex/tests/test_execution.py` - 12 tests.

### Fixed during M10 verification
- `ExposureMonitor.record_new_position/record_closed_position`: now also register broker tickets (in addition to idempotency keys) so reconciliation can match positions after reconnection.
- `ExecutionGateway.execute`: registers the open position with both the request's idempotency key and the broker ticket.
- `PositionManager.place_dynamic_stop`: passes `volume=position.volume` in the modify request (was missing; `OrderRequest` requires volume).
- Deleted the stale `C:\Users\user\.vindex\emergency_stop.json` left ENGAGED by the earlier M8 test run (`test_reject_when_emergency_stop_engaged` wrote to the real user file).
- M8 `test_reject_when_emergency_stop_engaged` and M10 `gateway`/`test_reconcile_reports_reconciled` now use temp stop files so tests never mutate the user's emergency-stop file (Section 14).

### Verified
- `python -m pytest vindex/tests/test_execution.py` -> **12 passed**; full suite -> **203 passed, 1 skipped** (M1-M10).

## [1.0.0-M11] - 2026-11-19 - Autonomous DEMO operation

### Added
- index/autonomous/__init__.py, index/autonomous/loop.py (TradingLoop) - implements Section 19's operating principle: environment/market data check -> market conditions -> regime detection -> competing strategy hypotheses -> confirmation/opportunity quality -> monetary risk calculation -> safety-constraint verification -> BUY/SELL/WAIT -> gated execution -> outcome recording -> learning -> memory regeneration. 
un() runs the loop continuously (Section 14); 
un_once() executes one iteration.
- index/autonomous/runner.py (AutonomousRunner, 
un_autonomous) - wires broker adapter (select_broker), DataManager, RiskEngine, ExposureMonitor, ExecutionGateway and the LearningStore; registers SIGTERM/SIGINT graceful-stop handlers (Section 14).
- index/main.py - CLI: python -m vindex.main run [--broker NAME] [--mode demo|live] [--symbol SYMBOL] [--duration SECONDS]; default mode DEMO (Section 19).
- index/tests/test_autonomous.py - 6 tests (loop decision/execution paths with DemoBroker, WAIT paths, learning-record recording, duration run, runner smoke + component build).

### Verified
- python -m pytest vindex/tests/test_autonomous.py -> **6 passed**; full suite -> **209 passed, 1 skipped** (M1-M11; the skip: MT5 terminal not connected, Section 19 DEMO-only).
- Doc fixes during M11 verification: index/memory/project_memory.py - doc-name literals use the VINDEX_* names (tests read VINDEX_STRATEGY_PERFORMANCE.md / VINDEX_MISTAKE_REGISTER.md); 
egenerate_project_memory milestone-row keying fixed (M10/M11 rows no longer collide with M1).

## [1.0.0-M12] - 2026-11-19 - Continuous learning, monitoring and self-improvement

### Added
- `vindex/monitoring/__init__.py`, `vindex/monitoring/health.py` - `HealthMonitor` + `ComponentHealth` + `SystemHealthSummary`: persistent health records, heartbeats, watchdogs, component status reporting (broker connectivity/account availability, market data freshness, quote timestamp consistency, market session availability, strategy engine, risk engine, execution gateway, learning engine, database, autonomous loop, open positions/exposure, daily/weekly losses, execution latency, order rejections, abnormal errors), error classification, circuit breaker state, controlled recovery (`begin_recovery`), graceful shutdown.
- `vindex/risk/truncated_risk.py` - `TruncatedRiskModel` + `TruncatedRiskEstimate`: risk truncated at the Section 10 hard ceilings (`loss_headroom_usd`, `truncate_risk_usd`) and tail-truncated journal-based risk expectations (`expected_risk_usd`, 95th-percentile tail cap).
- `vindex/learning/learning_engine.py` - `LearningEngine`: experiment-integrated continuous learning (OBSERVE -> RECORD -> ANALYSE -> EXPERIMENT -> BACKTEST -> VALIDATE -> APPROVE -> DEPLOY -> MONITOR): `refresh_documents` (memory regeneration), `record_context` (contextual learning records, deduped), `detect_deterioration` (Section 8/11), `propose_experiments` (Section 9/F, SUFFICIENT_SAMPLE only), `reconcile_experiments` (rollback on deterioration), `strategy_regime_report` (Section 5/D). Governance: never auto-deploys.
- `vindex/tests/test_monitoring.py` - 19 tests; `vindex/tests/test_truncated_risk.py` - 7 tests; `vindex/tests/test_learning_engine.py` - 12 tests.

### Changed
- `vindex/autonomous/loop.py` - `TradingLoop`: `learning_engine` + `health_monitor` constructor params; truncated risk model applied to position volume (risk truncated to remaining loss budget); records order rejections via the health monitor; runs `LearningEngine.run_cycle()` every iteration (continuous learning); new `running` property.
- `vindex/autonomous/runner.py` - wires `LearningEngine` + `HealthMonitor` into components and the loop.

### Verified
- `python -m pytest vindex/tests` -> **248 passed, 1 skipped** (M1-12).

## [1.0.0-M13] - 2026-11-19 - End-to-end integration, reliability and real DEMO verification

### Added
- `vindex/monitoring/health.py` (M12 + M13): `HealthMonitor` gains heartbeat-based loop-stall detection (`beat_loop`, `loop_stalled`, `MAX_LOOP_AGE_SECONDS`), `blocks_new_entries()` (ERROR components from the current cycle and a stalled loop block new entries immediately), history-based `check_abnormal_errors` reporting, and a stronger `begin_recovery()` (full heartbeat verification; all current-cycle ERROR components as blockers; risk-control + exposure-ceiling checks).
- `vindex/tests/test_m13_integration.py` (~40 tests): full-stack run on a simulated second broker (`SecondBrokerAdapter`) + engine-independence static check; truncated-risk boundaries; execution/reconciliation (duplicate prevention, stop-loss, dynamic stops, position monitoring/closure); database reliability (journal replace, concurrent writes, unknown-exposure blocking, restart recovery); autonomous stability (no/stale data, broker disconnect, strategy/learning/database failures, graceful shutdown, restart without duplicates); health-monitor enforcement (critical failures block; stalled loop; recovery semantics); real-broker demo integration (MT5 fail-safe, DEMO-account enforcement, LIVE authorisation); experiment pipeline (approve-with-edge, reject-without-edge).

### Changed
- `vindex/autonomous/loop.py`: health gate (`blocks_new_entries`) before decisions; data-quality gate; strategy/execution sections wrapped in failure handlers (WAIT, never crash); `_monitor_positions()` (journal records whose broker positions are gone are closed with broker-authoritative profit; exposure/P&L updated); `_place_dynamic_stop()` for unprotected positions; truncated volume via `_truncated_volume()`; order rejections recorded via `HealthMonitor.record_order_rejection`; `beat_loop()` heartbeats each iteration; LearningEngine cycle + throttled doc regeneration.
- `vindex/autonomous/runner.py`: `gateway.reconcile()` at startup (restart state recovery); `gateway` added to components.
- `vindex/risk/validation.py`: DEMO environment enforcement (Section 19): accounts that are not DEMO are rejected while trading mode is DEMO.
- `vindex/storage/sqlite_store.py`: `journal_all` restores `trade.ticket` (journal consistency, M13 TASK 3/9).

### Verified
- `python -m pytest vindex/tests` -> **288 passed, 1 skipped** (M1-13).
