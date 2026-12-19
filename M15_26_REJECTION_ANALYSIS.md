# M15.26 — Rejection Analysis

## Baseline 3M (recorded before M15.26 fixes)
- Trades: 42, rejects_risk: 2263, rejects_min_volume: 195
- Starting balance: $275.60, 0.5% risk = $1.378/trade max initial risk

## Root Causes

### A. "rejects_risk" was misclassified (major)
- `GoldScalpBacktest` counted any WAIT-with-best-hypothesis as `rejects_risk`, and missing SL/TP as `rejects_risk`.
- Actual causes inside that bucket: orchestrator confidence/score threshold failures, confirmation failures, regime WAITs, missing levels.
- **Fix applied:** added `rejects_orchestrator_wait`, `rejects_missing_levels`, `rejects_sizing` counters; kept `rejects_risk` for compatibility.

### B. Scoring threshold blocked valid scalps
- Orchestrator score = `confidence * min(RR,3)/3`. Scalping min_score was 0.35.
- Momentum scalp: confidence 0.65, RR 1.333 => score 0.289 < 0.35 (rejected).
- **Fix applied:** scalping orchestrator min_score lowered to 0.25 (calibrated for 1.2+ RR scalps).

### C. Scalping strategies were never applicable
- `GoldScalpMomentum/Pullback/BreakoutRetest` declared `regimes=frozenset()`. Base `Strategy.applicable()` returns `context.regime.regime in self.regimes`, so empty set => never applicable.
- 42 baseline trades came from default catalogue strategies, not the three gold-scalp strategies.
- **Fix applied:** assigned appropriate regimes to each scalping strategy.

### D. Min-volume rejections (195) - partly legitimate, partly classifiable
- `RiskEngine.size_position` correctly returns 0 when sized volume < broker min volume; it never rounds up to min lot when risk budget disallows.
- For $275.60, max initial risk is $1.378. If 1-lot stop risk + cost exceeds $137.8, min lot 0.01 cannot be sized safely.
- **Fix applied:** improved classification (min-volume vs other sizing rejects) and included cost_per_unit in sizing.

### E. BreakoutRetest confirmation bug
- Confirmation had an `else` attached to SELL branch causing BUY confirmations to fall through to `price == level` equality check, making valid confirmations fail.
- **Fix applied:** explicit direction-based confirmation.

### F. Unrealistic cost model
- Baseline used `spread_usd=spec.tick_size` (0.1), understating real XAUUSD spread/costs.
- **Fix applied:** conservative XAUUSD assumption in backtest: $30/lot spread ($0.30 per 0.01 lot), commission 0, slippage from RiskEngine model. This makes results more realistic but may reduce net P/L.

## Remaining Risk Rejections to Investigate
- 2,263 original bucket needs re-run with new counters for true breakdown.
- Need to verify DemoBrokerAdapter calc_profit/calc_margin against real MT5 FBS XAUUSD specs.
- Need to enforce daily/weekly loss, max positions, combined open risk in GoldScalpBacktest loop (BacktestEngine has some of this; GoldScalpBacktest does not).