# M15.31 — Execution Cost Validation

## Status: PARTIAL (existing components, not fully validated)

## Existing
- `RiskEngine` calculates risk using broker `calc_profit/calc_margin`; `size_position` enforces ceilings and min volume.
- `ExecutionGateway` validates pre-trade via `PreTradeValidator`.
- `GoldScalpBacktest` was patched to include cost_per_unit and more realistic spread assumption ($30/lot) during M15.26, but that exposed unprofitability.

## Gaps
- Real MT5 XAUUSD contract specs/commission/spread/slippage/swap not validated end-to-end for FBS account in this milestone.
- No proof that backtest and live execution use identical broker-constraint validation.
- No double-counting spread audit completed.
- M15.26 showed cost model sensitivity; needs proper broker-spec-driven validation.