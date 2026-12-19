# Vindex Trader

A universal, broker-independent, intelligent, continuously learning algorithmic trading platform.

New project, started from scratch on 2026-11-19 (see VINDEX_PROJECT_MEMORY.md).

## Initial deployment

- Broker: **FBS** (MetaTrader 5 adapter — Milestone 3)
- Instrument: **XAUUSD**
- Account: **FBS DEMO**
- Trading mode: **DEMO ONLY** (Section 19)
- Architecture: Python trading intelligence with broker adapters

## Milestones

See VINDEX_PROJECT_MEMORY.md (milestone status table). Milestones 1–12 execute in order: foundation → broker interfaces → MT5/FBS DEMO adapter → market data → market intelligence → learning memory → adaptive strategies → risk and portfolio management → backtesting → execution gateway → autonomous DEMO operation → continuous learning and monitoring.

## Documentation

- VINDEX_ARCHITECTURE.md — component map and data flow
- VINDEX_PROJECT_MEMORY.md — project overview, decisions, lessons
- VINDEX_CHANGELOG.md — change log
- VINDEX_MISTAKE_REGISTER.md — recorded mistakes and failure patterns
- VINDEX_TRADING_LESSONS.md — trading principles
- VINDEX_BROKER_CAPABILITIES.md — discovered broker specs (populated after M3)
- VINDEX_STRATEGY_PERFORMANCE.md — strategy performance records (populated after M9)
- VINDEX_MODEL_REGISTRY.md — model versions and status
- VINDEX_DECISION_HISTORY.md — decision log
- VINDEX_SYSTEM_HEALTH.md — system health snapshot

## Quick start

```bash
cd C:\Users\user\VINDEX_AI_TRADER
python -m pytest -q           # run the test suite
python vindex/main.py         # application entry point (after Milestone 11)
```

## Safety boundaries (never change)

- Trading mode: DEMO by default; LIVE requires separate explicit authorisation (Section 19).
- Hard risk ceilings: 0.5% initial risk, 2 positions max, 1% combined open risk, 1.5% daily loss, 4% weekly loss, 25% free margin per trade — hard limits in `vindex/config/settings.py`.
- No live orders, no leverage changes, no account setting changes (master specification §19).
