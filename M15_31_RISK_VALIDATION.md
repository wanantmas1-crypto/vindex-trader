# M15.31 — Risk Validation

## Status: PARTIAL (preserved)

## Preserved boundaries
- Initial risk per trade: max 0.5% equity.
- Combined open risk: max 1% equity.
- Max simultaneous positions: 2.
- Daily loss limit: 1.5%.
- Weekly loss limit: 4%.
- New-trade margin allocation: max 25% free margin.
- Mandatory valid protective stop-loss.

No martingale, grid recovery, averaging down, revenge trading, SL widening. XAUUSD only. Live trading disabled. Read-only MT5 access. No orders placed.

## Not proven
- End-to-end enforcement through new session/intelligence pipeline (not integrated).
- Any learning/recommendation path cannot alter hard limits (no learning path implemented).