# M15.26 — Backtest Comparison

## Baseline (original, recorded 3M MT5 XAUUSD M15)
| Metric | Baseline |
|---|---:|
| Period | 3M M15 (MT5 XAUUSD) |
| Start Balance | $275.60 |
| End Balance | $276.68 |
| Net P/L | +$1.08 |
| Trades | 42 |
| Wins / Losses | 20 / 22 |
| Win Rate | 47.62% |
| Profit Factor | 1.40 |
| Gross Profit / Loss | $3.75 / $2.67 |
| rejects_risk (misclassified) | 2263 |
| rejects_min_volume | 195 |

**Notes:** Baseline used old cost model (spread=tick_size), scalping strategies had `regimes=frozenset()` (never applicable), breakout confirmation bug, and rejection misclassification.

## Improved (M15.26, same 3M period / MT5 data / $275.60, realistic costs)
| Metric | Baseline (old costs) | Improved (realistic costs) |
|---|---:|---:|
| Period | 3M M15 | 3M M15 |
| Start / End | $275.60 / $276.68 | $275.60 / $195.53 |
| Net P/L | +$1.08 | **-$80.07** |
| Trades | 42 | 228 |
| Wins / Losses | 20 / 22 | 1 / 227 |
| Win Rate | 47.62% | 0.44% |
| Profit Factor | 1.40 | 0.0006 |
| Gross Profit / Loss | $3.75 / $2.67 | $0.048 / $80.12 |
| Entries / Stops / Targets | 42 / 22 / 20 | 228 / 171 / 57 |
| rejects_min_volume | 195 | 3703 |
| rejects_risk (compat) | 2263 | 28 |
| rejects_orchestrator_wait | n/a | 28 |
| rejects_missing_levels | n/a | 0 |
| rejects_sizing | n/a | 0 |

**Critical observation:** 57 take-profit exits but only 1 net-winning trade - 56 TP exits were net negative after realistic spread/costs. This indicates TP/stop distances and/or trade frequency are not cost-viable at $275 account size with min 0.01 lot and assumed $30/lot round-trip spread.

## Verdict
**M15.26 improved run FAILS.** It is worse than baseline on after-cost expectancy and drawdown. No success declared. Baseline remains stronger pending further validated improvements. Live trading remains disabled.