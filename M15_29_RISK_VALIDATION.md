# M15.29 — Risk Validation

## Status: PARTIAL

## Preserved
All hard limits remain unchanged in codebase settings/risk engine:
- Max initial risk per trade: 0.5% equity
- Max combined open risk: 1% equity
- Max simultaneous positions: 2
- Daily loss limit: 1.5%
- Weekly loss limit: 4%
- Max new-trade margin allocation: 25% free margin
- Mandatory valid protective stop-loss

No martingale/grid/averaging down/revenge trading/stop-widening/forced recovery added. Live trading remains disabled. XAUUSD only. Read-only MT5 access.

## Not Validated
Session-adaptive behavior has not been integrated, so no evidence that learning cannot bypass limits in runtime. Acceptance criterion 8 is **PARTIAL** (limits preserved, integration untested).