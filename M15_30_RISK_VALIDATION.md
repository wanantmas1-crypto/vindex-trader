# M15.30 — Risk Validation

## Status: PARTIAL (preserved, not fully integration-tested)

## Preserved
- XAUUSD only.
- Automated live trading disabled.
- Read-only MT5 access; no orders placed.
- No broker settings/leverage changes; no credentials exposed.
- Hard limits unchanged in settings/risk engine:
  - Initial risk per trade: 0.5% equity
  - Combined open risk: 1% equity
  - Max simultaneous positions: 2
  - Daily loss limit: 1.5%
  - Weekly loss limit: 4%
  - Max new-trade margin allocation: 25% free margin
  - Mandatory valid stop-loss
- No martingale/grid/averaging down/revenge trading/SL widening.

## Not Validated
- Session intelligence pipeline not integrated, so runtime enforcement through session-learning path untested.
- Acceptance criterion 9: **PARTIAL** (limits preserved, integration unproven).