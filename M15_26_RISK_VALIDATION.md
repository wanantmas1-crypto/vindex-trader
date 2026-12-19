# M15.26 — Risk Validation

## Non-Negotiable Limits (preserved)
- Max initial risk per trade: **0.5% equity** - unchanged (`Settings.RiskCeilings.max_initial_risk_pct`, hard-capped).
- Max combined open risk: **1% equity** - unchanged.
- Max simultaneous positions: **2** - unchanged.
- Daily loss limit: **1.5%** - unchanged.
- Weekly loss limit: **4%** - unchanged.
- Max new-trade margin allocation: **25% of free margin** - unchanged.
- Mandatory valid stop loss - enforced by `RiskEngine.calculate_position_risk_usd` raising on missing/invalid SL.

No martingale, grid recovery, averaging down, revenge trading, or stop-loss widening introduced.

## Changes Affecting Risk Calculations
- `GoldScalpBacktest` now passes `cost_usd_per_unit` to `RiskEngine.size_position` - **more conservative** sizing (includes execution costs in risk budget).
- Cost assumption increased to $30/lot spread - **more conservative** for net expectancy and sizing.
- Scoring threshold lowered (0.35 -> 0.25) affects trade selection, **not** risk ceilings. Risk engine still enforces all hard ceilings.

## Gaps / Risks
- GoldScalpBacktest is a sequential single-trade simulator; it does not enforce daily/weekly loss stops, max simultaneous positions, or combined open risk across overlapping trades. BacktestEngine has more of these controls but uses different strategy flow.
- DemoBrokerAdapter spec/calc_profit/calc_margin are simplified; real FBS XAUUSD contract specs should be validated at runtime via MT5.
- No live trading enabled. All tests/backtests are on DEMO/historical data.