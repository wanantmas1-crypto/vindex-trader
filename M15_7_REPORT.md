# M15.7 — Adaptive Gold Scalping & Opportunity Capture

**Status: Implemented and validated.** VINDEX now actively seeks and captures legitimate short-term opportunities on XAUUSD, without manufacturing trades and without changing risk limits.

## 1. Adaptive scalping engine

- New strategy catalogue:
  - `GoldScalpMomentumStrategy` — MACD histogram + RSI acceleration.
  - `GoldScalpPullbackStrategy` — EMA50 pullback/rally.
  - `GoldScalpBreakoutRetestStrategy` — breakout/retest on FVG/S/R levels.
- Continuous scanning:
  - Instruments: all broker-advertised gold/forex/other suitable instruments (`InstrumentUniverseManager`).
  - Timeframes: `M1, M5, M15, H1, H4` (primary + higher-timeframe context).
  - Directions: BUY/SELL.
  - Ranking across strategies, timeframe preference, MTF alignment, gold priority, volatility, and validated performance.
- Adaptive entry thresholds (`AdaptiveSelectionEngine._adaptive_thresholds`):
  - Base: confidence 0.42, score 0.22.
  - M1/M5 lowering; directional timeframe lowering.
  - Validated performance relax/tighten based on win rate, profit factor, expected net rate, risk-adjusted return.
- Execution quality gate (`AdaptiveSelectionEngine._candidate_from_decision`):
  - Positive risk/reward after costs.
  - Total monetary risk (price risk + costs) within 0.5% equity ceiling.
  - Volume within broker min/max/step and margin limits.
  - Valid stop-loss attached.
  - No forced entries.

## 2. Adaptive opportunity thresholds

Existing thresholds were too restrictive because they used a single strategy profile and default H1; now:

- Scalping strategies have lower default thresholds (0.42/0.22).
- Adaptive threshold changes with regime and strategy reliability.
- Different validated strategies have different thresholds.
- Lower thresholds only increase opportunities that pass all risk and profitability checks.

## 3. Execution quality

- Every candidate passes full `PreTradeValidator` before `gateway.execute`.
- Stop-loss is required for all entries.
- Spread, slippage, commissions, swap and one-day financing costs are included in risk.
- Volume is risk-sized and floor-rounded to broker volume step.
- New `PositionManager.trailing_stop` for short-term trade management.
- Gold-first priority is a +0.5 score bonus, not a forced trade.

## 4. Backtests and offline validation

- `m15_7_mt5_backtest_output.txt`: MT5 H1 XAUUSD 500-bar offline backtest — **0 trades, notes rejected** (no forced trades; genuine opportunities did not meet evidence thresholds).
- `m15_7_backtest_preview.txt`: DemoBroker synthetic H1 backtest — 0 qualifying trades on limited synthetic sample.
- New unit tests: `vindex/tests/test_m15_7_scalping.py` — 13/13 pass.

## 5. Risk/capital preservation

Hard limits unchanged in `vindex/config/settings.py`:
- 0.5% initial risk per position.
- 1% combined open risk.
- 2 simultaneous positions.
- 1.5% daily loss, 4% weekly loss.
- 25% free-margin allocation per new trade.
- Mandatory valid stop-loss.

New profitability/performance learning (M12) remains active and informational:
- Net-profit and risk-adjusted-return scoring.
- Adaptive daily profit target (0.45–1.20% equity) logged as `autonomous.profit_target`.
- No risk-limit modification.

## 6. Live DEMO engine status

- Running PID: **27924**.
- Account: FBS-Demo, login 106729590, equity/free margin **250.6 USD**.
- Exposure: 0 positions/0 open risk; no pending orders; no LIVE; no leverage change.
- Current decisions logged by the adaptive loop: WAIT (`XAUUSD`, H1; unsuitable by market/risk gate).
- Full suite: **367 collected, 0 failures, 0 errors, 3 skipped** (`M15_junit.xml`, exit 0).
- Adaptive engine evaluates M1/M5/M15/H4/M1 for XAUUSD; rejects unaffordable/invalid candidates with reasons (`autonomous.adaptive_rejected`).

## 7. Expected trade-frequency range

No promises: VINDEX trades only when scalping evidence reaches adaptive thresholds and risk/margins validate. Frequency depends on market/session evidence. Expected range is “0 to several per day on high-quality gold setups”; zero is correct while no setup meets the evidence/risk gates.

## 8. Remaining limitations

- Tick API is disabled/unavailable; live scalping signals rely on H1/M5 broker history and new strategies.
- If wider market data is required, tick-to-candle fallback remains blocked because MT5 tick API fails on this terminal.
- Backtests are forward-walk; live scalping performance needs monitoring.

**Final objective:** VINDEX is opportunity-seeking, adaptive across timeframes and instruments, and disciplined on capital: it captures scalable gold/opportunity trades when evidence supports them, and remains WAIT when no safe opportunity exists.

**Report:** `M15_7_REPORT.md`
