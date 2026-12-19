# M15.31 — Permanent Architecture

## Status: NOT IMPLEMENTED (target only, not achieved)

## Target (required)
Unified event-driven architecture with MT5 connectivity, market data, structure intelligence, session intelligence, cross-session memory, regime detector, strategy intelligence, adaptive learning, execution cost, position sizing, risk, trade management, replay/backtest, persistent storage, API/WS, dashboard.

## Current reality
- Two main runtimes: CLI autonomous loop and 8097 dashboard server. Not unified.
- Session intelligence partially wired to dashboard only.
- No single authoritative event bus; ws_events.jsonl is a simple file bridge.
- No versioned migrations; schema is CREATE TABLE IF NOT EXISTS.
- No restart recovery proof for session/learning state.
- No end-to-end acceptance sequence passing.

## Minimal progress this turn
- Session service + API endpoint + dashboard panel wired (real runtime).
- SQLiteStore session tables added.

## Required to complete
Unify data/decision pipelines, add authoritative event contracts, persistent session memory population, trade outcome ingestion, shadow learning, replay parity, migration/versioning, and full end-to-end tests with evidence.