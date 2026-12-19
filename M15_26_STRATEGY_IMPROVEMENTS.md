# M15.26 — Strategy Improvements

## Implemented (code changes)

1. **BreakoutRetest confirmation bug fixed** (`vindex/strategies/scalping.py`)
   - Removed faulty `else` branch that forced `price == level` equality; confirmation now explicitly checks BUY price > resistance or SELL price < support.

2. **Scalping strategy regime applicability fixed** (`vindex/strategies/scalping.py`)
   - Added Regime imports and assigned regimes:
     - Momentum: STRONG_BULLISH/BEARISH_TREND, WEAK_TREND, BREAKOUT
     - Pullback: STRONG_BULLISH/BEARISH_TREND, WEAK_TREND, SIDEWAYS
     - BreakoutRetest: BREAKOUT, STRONG_BULLISH/BEARISH_TREND, WEAK_TREND
   - Previous `regimes=frozenset()` made them never applicable under base `Strategy.applicable()`.

3. **Scalping orchestrator threshold calibration** (`vindex/backtest/gold_scalp_backtest.py`)
   - min_score lowered from 0.35 to 0.25. Rationale: score = confidence*min(RR,3)/3; valid 1.33 RR scalp with 0.65 confidence scores 0.288 and was previously blocked.

4. **Backtest rejection accounting improved** (`vindex/backtest/gold_scalp_backtest.py`)
   - Added counters: `rejects_orchestrator_wait`, `rejects_missing_levels`, `rejects_sizing`.
   - Classifies size==0 as min-volume vs other sizing/budget rejection.
   - Passes `cost_usd_per_unit` into `size_position`.

5. **More realistic cost assumption** (`vindex/backtest/gold_scalp_backtest.py`)
   - Spread assumption changed from `spec.tick_size` (0.1) to $30/lot ($0.30 per 0.01 lot) conservative XAUUSD round-trip spread; commission 0; slippage from RiskEngine model.

## Not Yet Implemented / Recommended Next
- Use real MT5 `symbol_info` for contract size, tick size/value, min volume/step, margin at runtime in backtest.
- Enforce daily/weekly loss, max simultaneous positions, combined open risk inside GoldScalpBacktest (currently sequential single-trade sim).
- Add cost-aware minimum expected net R:R gate (after spread/slippage/commission).
- Add session/spread/volatility filters and regime-specific strategy weighting.
- Add walk-forward/out-of-sample framework and 1Y+ validation.
- Validate DemoBrokerAdapter calc_profit/calc_margin against real FBS XAUUSD.
- Investigate why 2263 original WAITs occurred with new counter breakdown.