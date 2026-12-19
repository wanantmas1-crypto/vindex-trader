# M15.26 — Strategy Audit

## Baseline (3M, MT5 XAUUSD M15, $275.60 balance)
- Net: +$1.08, Trades: 42, Wins/Losses: 20/22, Win rate: 47.62%
- Profit factor: 1.40, Gross profit/loss: $3.75/$2.67
- Stats: entries 42, stops 22, targets 20, rejects_min_volume 195, rejects_risk 2263
- Engine: `vindex/backtest/gold_scalp_backtest.py` + `DemoBrokerAdapter` (MT5 history patch)

## Critical Findings

### 1. "Risk rejections" are mostly orchestrator threshold rejects, not risk-engine rejects
- `GoldScalpBacktest.run` increments `rejects_risk` when `decision.decision not in ("BUY","SELL") and best is not None` (`vindex/backtest/gold_scalp_backtest.py:87-89`) and when SL/TP missing. It does **not** distinguish orchestrator confidence/score rejection, regime WAIT, confirmation failure, or actual risk-engine sizing rejection.
- The 2,263 "risk rejections" are therefore misleading; many are strategy/orchestrator WAITs.

### 2. Scoring threshold blocks valid scalps
- `StrategyOrchestrator` default min_confidence 0.55, min_score 0.5; scalping backtest uses min_confidence 0.40, min_score 0.35 (`gold_scalp_backtest.py:40-44`).
- Score formula: `confidence * min(RR,3)/3` (`orchestrator.py:66-72`).
- GoldScalpMomentumStrategy: confidence 0.60-0.65, RR=2.0/1.5=1.333, score=0.289-0.289. **Below 0.35 threshold**, so momentum hypotheses are systematically rejected despite valid RR.
- GoldScalpPullbackStrategy: confidence 0.65, RR depends on EMA/ATR geometry; often near 1.0-1.5 => score ~0.22-0.33, frequently below threshold.
- GoldScalpBreakoutRetestStrategy: confidence 0.7, RR=2.0, score=0.467 - passes.

### 3. Min-volume rejection misclassification and small-account sizing
- `RiskEngine.size_position` returns 0 when computed volume < `spec.min_volume` (`risk_engine.py:143-146`). Correct for safety.
- Backtest labels any `volume < spec.min_volume` as `rejects_min_volume` (`gold_scalp_backtest.py:102-104`), but size_position also returns 0 for equity/risk invalid, combined headroom < 0, margin headroom. Classification is incomplete.
- Demo spec: min_volume 0.01, volume_increment 0.01, contract 100, tick_size 0.1, tick_value 1.0. With $275.60 equity, 0.5% risk = $1.378. For 1 lot, $1 XAUUSD move = $100 P/L? With contract_size 100 and tick_value 1.0/tick_size 0.1, 1.0 price move per 1 lot = $1000; this needs validation against real FBS spec. Demo broker calc_profit/margin may not match real MT5 XAUUSD.

### 4. Cost model is unrealistic in baseline backtest
- Backtest: `expected_costs_usd(..., spread_usd=self._risk_engine.spec_for(symbol).tick_size)` (`gold_scalp_backtest.py:131`). Passes tick_size (0.1) as spread_usd; expected_costs treats spread as USD per volume unit and adds slippage 2*tick_size*volume*tick_value. This understates real spread/commission for XAUUSD and over-simplifies.
- No real spread history, no commission schedule, no swap, no slippage model based on session/liquidity.

### 5. Strategy logic weaknesses
- **Momentum** (`scalping.py`): always emits BUY/SELL when hist slope nonzero; no trend/regime filter, no RSI/MACD alignment quality, no session/spread filter, no cost-aware expected move filter.
- **Pullback**: requires 120 candles and price near EMA50 with loose RSI bounds; can generate poor-quality pullbacks in ranges; confirmation is simplistic (price on side of EMA50).
- **BreakoutRetest**: confirmation has logic bug - when neither BUY-above-level nor SELL-below-level branch is taken, it falls to `ok = ok and context.current_price == level` (`scalping.py:200-202`), making confirmation almost always false except exact equality. Also retest detection is simplistic.
- **All scalping strategies** declare `regimes = frozenset()` and rely on `Strategy.applicable` default `context.regime.regime in self.regimes` - empty set means never applicable by default? Need to verify base.applicable behavior. If empty, strategies may be inapplicable, which conflicts with how backtest uses them.

### 6. Backtest realism gaps
- Sequential single-trade simulation, no overlapping positions, enters next candle open without spread/slippage adjustment.
- Uses DemoBrokerAdapter spec/calc_profit/calc_margin (simplified) not real FBS XAUUSD contract specs.
- No walk-forward, no out-of-sample split, no look-ahead audit beyond simple sequential loop.
- Daily/weekly loss limits, max positions, margin allocation not enforced in GoldScalpBacktest loop.

### 7. Small-account / XAUUSD constraints
- $275.60 with 0.5% risk means $1.378 max risk per trade. Minimum lot 0.01 may exceed risk budget depending on stop distance. System must reject such trades (correct), but should also find setups with tighter valid stops and sufficient RR after costs.
- FBS XAUUSD contract spec must be read at runtime (MT5 symbol_info). Demo spec is not authoritative.

## Immediate Priorities
1. Fix backtest rejection accounting and cost realism.
2. Fix orchestrator scoring/thresholds or strategy confidence/RR calibration so valid R:R trades are not discarded.
3. Fix BreakoutRetest confirmation bug.
4. Add regime-aware filtering and cost-aware trade gating.
5. Use MT5 symbol specs for sizing/profit/margin where available.
6. Add walk-forward/out-of-sample evaluation and baseline comparison.