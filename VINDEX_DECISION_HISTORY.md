# Vindex Trader — Decision History

Machine-readable + human-readable log of major decisions. The autonomous loop appends entries (Milestone 11); the learning engine records strategy/mistake decisions (Milestone 6).

## Format

Each entry: ISO timestamp, decision, context (regime, strategy, market conditions), evidence, and outcome when available.

## Milestone 1 decisions (2026-11-19)

1. **Project location**: `C:\Users\user\Documents\Default Project` is on a ReadOnly directory (verified: `Documents` attributes include ReadOnly; `New-Item` into it → `FileNotFoundException`). Created the new project at `C:\Users\user\VINDEX_AI_TRADER` (verified writable). Rationale: the master instruction says "completely NEW software project" — the new location keeps the project functional; the previous location cannot host new files.

2. **Trading mode**: DEMO by default; LIVE requires `live_authorized` (Section 19). Hard risk ceilings set to Section 10 values (0.5% initial risk, 2 positions, 1% combined open risk, 1.5% daily, 4% weekly, 25% free margin).

3. **Foundation scope** (M1): models, config+ceilings, structured logging, package skeleton, tests (18 passed), architecture + memory docs. Broker adapters deferred to M2/M3.

4. **Fixed (not weakened) during M1**: `demo_enabled()` helper added to `Settings`; test updated accordingly.


4. **M10 - Execution gateway**: central execution gateway + reconciliation + position manager implemented (Milestone 10); open positions now registered with broker tickets so reconciliation can match them after reconnection; stale emergency-stop file deleted; M8/M10 tests use temp stop files. (2026-11-19)
5. **M11 - Autonomous DEMO operation**: TradingLoop implements Section 19 (env/data check -> regime -> hypotheses -> confirmation -> risk calc -> constraint verification -> BUY/SELL/WAIT -> gated execution -> outcome record -> learning -> memory regeneration); AutonomousRunner + CLI index/main.py run wired (Milestone 11)

6. **M12 - Continuous learning, monitoring and self-improvement**: `vindex/monitoring/health.py` (HealthMonitor: broker/account/data/session/strategy/risk/execution/learning/database/loop health, open positions/exposure, daily/weekly losses, execution latency, order rejections, circuit breaker, controlled recovery, persistent health records); `vindex/risk/truncated_risk.py` (TruncatedRiskModel: risk truncated at the Section 10 loss ceilings); `vindex/learning/learning_engine.py` (LearningEngine: experiment-integrated continuous learning, OBSERVE-to-MONITOR); `TradingLoop` runs the LearningEngine each iteration and applies truncated risk sizing (Milestone 12)

6. **M13 - End-to-end integration, reliability and real DEMO verification**: `vindex/monitoring/health.py` (+ loop-stall detection, `blocks_new_entries`, strengthened `begin_recovery`); `vindex/autonomous/loop.py` (+ health gate, data-quality gate, failure handling, `_monitor_positions`, dynamic stops, truncated volume); `vindex/risk/validation.py` (DEMO-account enforcement); `vindex/storage/sqlite_store.py` (`journal_all` restores tickets); second-broker portability demonstrated with `SecondBrokerAdapter`
