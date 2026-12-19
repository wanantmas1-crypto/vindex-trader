# Vindex Trader - Model Registry

Model registry: model names, versions, release status, and verification evidence. Updated by the learning engine (Milestone 6) and experiment deployment (Section 9, Milestone 12). Milestones 1-13 complete; full suite 288 passed, 1 skipped (2026-11-19).

| Model / component | Version | Status | Notes |
|---|---|---|---|
| vindex (trading intelligence) | 0.1.0 | PRODUCTION | Milestones 1-13 complete; full suite 288 passed, 1 skipped (2026-11-19) |
| vindex/brokers/* | 0.1.0 | PRODUCTION | Universal interface + FBS/MT5 adapter + demo broker; M2/M3 complete (2026-11-19) |
| vindex/market/* | 0.1.0 | PRODUCTION | Data validation, tick store, candle builder, data manager; M4 complete (2026-11-19) |
| vindex/intelligence/* | 0.1.0 | PRODUCTION | Indicators, structure, volatility, regime, multi-timeframe; M5 complete (2026-11-19) |
| vindex/learning, vindex/storage | 0.1.0 | PRODUCTION | Learning records, SQLite store, learner, experiment manager, LearningEngine (experiment integration, M13); M6-M13 complete (2026-11-19) |
| vindex/strategies | 0.1.0 | PRODUCTION | 10 strategies (TrendContinuation, LiquiditySweepReversal, MarketStructureShift, MomentumContinuation, VolatilityExpansion, MeanReversion, SupportResistanceReaction, SessionOpportunity, MultiTimeframeConfirmation, AdaptiveHybrid); M7 complete (2026-11-19) |
| vindex/risk | 0.1.0 | PRODUCTION | Risk engine, exposure monitor, portfolio manager, pre-trade validation, truncated risk model (Section 10 ceilings, M13); M8 (28 tests in `vindex/tests/test_risk.py`) |
| vindex/backtest | 0.1.0 | PRODUCTION | Event-driven backtest, Section 11 metrics; M9 (7 tests in `vindex/tests/test_backtest.py`; full suite 191 passed, 1 skipped) |
| vindex/execution | 0.1.0 | PRODUCTION | Execution gateway, reconciliation, position management; M10 (12 tests in `vindex/tests/test_execution.py`; full suite 203 passed, 1 skipped) |
| vindex/brokers/mt5_broker.py (FBS adapter) | 0.1.0 | EXPERIMENTAL | Runtime capability discovery; no terminal connected in this environment (verified fail-safe) |
| vindex/autonomous | 0.1.0 | PRODUCTION | Autonomous DEMO operation: `TradingLoop` (Section 19 operating principle), `AutonomousRunner`, `vindex/main.py run`; 6 passed in `vindex/tests/test_autonomous.py`; M11+M12: LearningEngine + HealthMonitor wired into the loop; M13: health gate, position monitoring, dynamic stops, truncated risk sizing, second-broker portability |
index/main.py run; 6 passed in index/tests/test_autonomous.py; M11 (2026-11-19) |
| vindex/monitoring | 0.1.0 | PRODUCTION | System health monitor: heartbeats, watchdogs, component health, health records, controlled recovery, loop-stall detection; M12 + M13 (2026-11-19) |
