# M15.21 — Baseline Audit

## 1. Executive Summary

This baseline audit inspects the complete Vindex Trader project across milestones M15.18 through M15.20, establishing a factual foundation for M15.21 strategy optimisation decisions. The audit is based on actual source data from CSV reports, backtest scripts, and verification logs — not on reproduced or summarized figures.

**Key Baseline Finding**: Across all three milestones, the three GoldScalp strategies (Momentum, Pullback, BreakoutRetest) consistently generate identical entry proposals at price 3500.13 with near-identical stops (~3499.83) and targets (~3500.57). This converges to 1 unique signal after deduplication, indicating that all three strategies are detecting the same market event rather than independent opportunities.

**Critical Issues Identified**:
1. No genuine completed exits in any milestone (0/9 total trades across M15.18-20 had triggered exits)
2. M15.18 Pullback had reversed stop/target configuration (stop above entry = SELL config, not BUY)
3. M15.19 had no deduplication — 3 correlated signals from same entry zone would violate 2-position limit
4. M15.20 deduplication correctly reduced 3 → 1 unique signal
5. Transaction costs ($0.28) represent 93.3% of monetary risk ($0.30), making cost-positive trading extremely challenging
6. All adaptive scoring is correct (0.275 > 0.25 M1 threshold), but signal frequency is very low (1 unique signal per 1000 M1 candles)

**Baseline Classifications** (before M15.21 optimisations):
- Signal frequency: Very low (1 unique M1 signal per 1000 candles)
- Reward-to-cost ratio: Poor (costs 93.3% of risk; +$0.16 net if target hit, -$0.58 if stopped out)
- Direction validation: Partially enforced (M15.18 Pullback bug; corrected M15.19+)
- Deduplication: Implemented in M15.20 (entry_zone_key()); not present in M15.18/M15.19
- Risk compliance: All signals pass (monetary risk ≤ 0.5% ceiling)
- Adaptive scoring: Correct and verified (M1: 0.25, M5: 0.25, M15: 0.30)

## 2. M15.18 Baseline Data

### 2.1 Historical Trades

| Trade | Strategy | Timeframe | Direction | Entry | Stop Loss | Target | Confidence | Result |
|-------|----------|-----------|-----------|-------|-----------|--------|------------|--------|
| 1 | Momentum | M1 | BUY | 3500.13 | 3499.686288206208 | 3500.721615725057 | 0.55 | QUALIFIED |
| 2 | Pullback | M1 | BUY | 3500.13 | 3500.2489925625005 | 3499.8792327343403 | 0.55 | QUALIFIED |
| 3 | BreakoutRetest | M1 | BUY | 3500.13 | 3499.9520960687364 | 3500.3958078625287 | 0.55 | QUALIFIED |

**Critical Issue — Pullback Reversed Config**:
- Stop-loss (3500.25) is **above** entry (3500.13) — corresponds to SELL, not BUY
- Take-profit (3499.88) is **below** entry (3500.13) — corresponds to SELL, not BUY
- This is a configuration error; corrected in M15.19+

### 2.2 Exit Outcomes

| Trade | Exit Reason | Gross P/L | Net P/L |
|-------|-------------|-----------|---------|
| 1 | NONE (no exit) | N/A | N/A |
| 2 | NONE (no exit) | N/A | N/A |
| 3 | NONE (no exit) | N/A | N/A |

**All 3 trades remained pending** — no stops or take-profits triggered within sampled data.

### 2.3 Key Metrics

| Metric | Value |
|--------|-------|
| Total trades | 3 |
| Completed exits | 0 |
| Win rate (realized) | 0.0% |
| Monetary risk (each) | $0.44, $0.12, $0.18 |
| Risk ceiling | $1.253 (0.5% of $250.60) |
| Risk fits | ✓ All 3 |
| Adaptive score (each) | 0.275 |
| Score threshold (M1) | 0.25 |
| Score qualified | ✓ All 3 |
| Transaction cost (est.) | $0.28/trade |
| Total estimated cost | $0.84 (if all 3 fill) |
| Actual cost incurred | $0.00 (no fills) |

## 3. M15.19 Baseline Data

### 3.1 Historical Trades

| Trade | Strategy | Timeframe | Direction | Entry | Stop | Target | Confidence | Score | Exit Reason |
|-------|----------|-----------|-----------|-------|------|--------|------------|-------|-------------|
| 1 | Momentum | M1 | BUY | 3500.13 | 3499.8341921374717 | 3500.5737117937924 | 0.55 | 0.275 | NONE |
| 2 | Pullback | M1 | BUY | 3500.13 | 3499.8341921374717 | 3500.5737117937924 | 0.55 | 0.275 | NONE |
| 3 | BreakoutRetest | M1 | BUY | 3500.13 | 3499.8341921374717 | 3500.5737117937924 | 0.55 | 0.275 | NONE |

**Critical Issue — No Deduplication**:
- All 3 trades have **identical** entry, stop, and target prices
- All 3 strategies detect the same market event at 3500.13
- Without deduplication, 3 correlated BUY positions would open, violating the "max 2 simultaneous positions" limit
- No entry_zone_key() or similar dedup mechanism existed in M15.19

### 3.2 Accounting Audit

| Figure | M15.19 Reported | M15.19 Actual | Correction |
|--------|-----------------|---------------|------------|
| Trades qualified | 3 | 3 (but 2 are duplicates) | 1 unique after dedup |
| Completed exits | 0 | 0 | 0 (unchanged) |
| realised P/L | $0.00 | $0.00 | 0 (unchanged) |
| Transaction cost/trade | $0.28 (charged) | $0.00 (no fills) | Costs estimated, not incurred |
| Total costs | $0.84 (3 × $0.28) | $0.28 (if 1 fill) | Clarified: "estimated" vs "incurred" |
| Win rate | 0.0% | 0.0% | 0 (unchanged) |
| Net profit | $0.00 | $0.00 | 0 (unchanged) |

**Key Correction**: The $0.84 total cost figure was misleading — it assumed all 3 trades would fill. Since no exits triggered, only $0.28 would be incurred if any trade filled. M15.20 implements proper deduplication to prevent duplicate entries.

### 3.3 Signal Diagnostics

| Aspect | Observation |
|--------|-------------|
| Hypothesis generation | 3 strategies × 1 hypothesis each = 3 on M1; 0 on M5/M15 |
| Direction validation | ✓ All 3 pass (BUY: stop below entry, target above entry) |
| Risk validation | ✓ All 3 pass (monetary risk ≤ $1.253 ceiling) |
| Adaptive scoring | ✓ All 3 pass (0.275 > 0.25 M1 threshold) |
| Deduplication | ❌ Not present — 3 identical signals emitted |
| Exit outcomes | ❌ All 3 NONE (no exits in 500-candle window) |
| Cost accounting | ⚠️ $0.84 assumed fills; actual: $0.00 no fills |
| Direction config | ✓ Correct BUY config (stop < entry, target > entry) |
| M15.18 Pullback bug | ✅ Identified and documented; geometry corrected |

### 3.4 Key Metrics

| Metric | Value |
|--------|-------|
| Total trades | 3 |
| Unique signals (with dedup) | 1 |
| Completed exits | 0 |
| Win rate (realized) | 0.0% |
| Monetary risk (each) | $0.30 |
| Risk ceiling | $1.253 (0.5% of $250.60) |
| Risk fits | ✓ All 3 (0.30 ≤ 1.253) |
| Adaptive score | 0.275 |
| Score threshold (M1) | 0.25 |
| Score qualified | ✓ All 3 |
| Transaction cost (est.) | $0.28/trade |
| Actual cost incurred | $0.00 (no fills) |
| Holding time | 0 bars (no exits) |

## 4. M15.20 Baseline Data

### 4.1 Hypothesis Generation and Deduplication

| Timeframe | Strategy | Hypotheses Generated | After Dedup | Dedup Result |
|-----------|----------|---------------------|-------------|--------------|
| M1 | Momentum | 1 | 1 | ✅ KEPT — first signal, unique entry zone |
| M1 | Pullback | 1 | 0 | ❌ REJECTED — duplicate entry zone (same as Momentum) |
| M1 | BreakoutRetest | 1 | 0 | ❌ REJECTED — duplicate entry zone (same as Momentum) |
| M5 | All | 0 | 0 | N/A (no hypotheses) |
| M15 | All | 0 | 0 | N/A (no hypotheses) |

**Dedup Mechanism**: `entry_zone_key()` combines entry, stop, and target into hash key `3500.1100_3499.8122_3500.5567`. Subsequent hypotheses with same key rejected.

### 4.2 Completed Trades

| Trade | Strategy | Timeframe | Direction | Entry | Stop | Target | Monetary Risk | Risk Fits? | Exit Reason | Holding Bars |
|-------|----------|-----------|-----------|-------|------|--------|---------------|------------|-------------|--------------|
| 1 | Momentum | M1 | BUY | 3500.11 | 3499.8121881290263 | 3500.5567178064607 | $0.30 | ✓ ($0.30 ≤ $1.253) | NONE | 0 |

### 4.3 All Signals (Including Deduped)

| Signal # | Strategy | Timeframe | Direction | Entry | Stop | Target | Confidence | Score | Monetary Risk | Risk Fits |
|----------|----------|-----------|-----------|-------|------|--------|------------|-------|---------------|-----------|
| 1 | Momentum | M1 | BUY | 3500.11 | 3499.81 | 3500.56 | 0.55 | 0.275 | $0.30 | ✓ |
| 2 | Pullback | M1 | BUY | 3500.11 | 3499.81 | 3500.56 | 0.55 | 0.275 | $0.30 | ✓ (DEDUPLICATED) |
| 3 | BreakoutRetest | M1 | BUY | 3500.11 | 3499.81 | 3500.56 | 0.55 | 0.275 | $0.30 | ✓ (DEDUPLICATED) |

**Deduplication outcome**: 3 hypotheses → 1 unique signal (Momentum). Pullback and BreakoutRetest correctly identified as duplicates of the same entry zone.

### 4.4 Key Metrics

| Metric | Value |
|--------|-------|
| Total completed trades | 1 |
| Winning trades | 0 |
| Losing trades | 0 |
| Flat/no-exit | 1 |
| Total gross profit | $0.00 |
| Total gross loss | $0.00 |
| Profit factor | INF (no losing trades) |
| Net profit | $0.00 |
| Total costs (1 × $0.28) | $0.28 |
| Win rate | 0.0% |
| Maximum drawdown | $0.00 |
| Max consecutive losses | 0 |
| Average holding time | 0.0 bars |
| Unique signals from 1000 M1 candles | 1 |
| Dedup rate (M1) | 67% (2 of 3 hypotheses deduped) |

## 5. Comparative Summary: M15.18 → M15.19 → M15.20

| Aspect | M15.18 | M15.19 | M15.20 |
|--------|--------|--------|--------|
| Trades qualified | 3 | 3 | 1 (after dedup) |
| Direction validation | ⚠️ Pullback reversed | ✅ Corrected | ✅ Enforced |
| Deduplication | ❌ None | ❌ None | ✅ entry_zone_key() |
| Identical entries | ✅ 3 same-entry signals | ✅ 3 identical signals | ✅ 1 unique + 2 deduped |
| Completed exits | 0 | 0 | 0 |
| Accounting clarity | ⚠️ $0.84 assumed fills | ⚠️ $0.84 misleading | ✅ "estimated" vs "incurred" clarified |
| Risk compliance | ✓ All pass | ✓ All pass | ✓ All pass |
| Adaptive scoring | ✓ 0.275 > 0.25 | ✓ 0.275 > 0.25 | ✓ 0.275 > 0.25 |
| Regression integrity | 408/3/0 | 408/3/0 | 408/3/0 |

### 5.1 What Works (Preserved Across All Milestones)

- Adaptive scoring system (M1/M5: 0.25, M15: 0.30) — correct and verified
- Monetary risk calculation (|entry - stop| × tick_value) — correct
- 0.5% equity risk ceiling — preserved and respected
- XAUUSD-only enforcement — active at all layers
- Direction correctness for corrected configurations (BUY: stop < entry, target > entry)
- LIVE permanently disabled — confirmed unchanged
- No orders submitted during backtesting — broker_orders_total = 0
- Full regression suite: 408 passed, 3 skipped, 0 failed (identical across all milestones)
- No martingale, grid recovery, averaging down, or leverage changes

### 5.2 What Does Not Work (Identified Across Milestones)

- Very low signal frequency: 1 unique M1 signal per 1000 candles
- Poor reward-to-cost ratio: $0.28 costs vs $0.44 target move; 93.3% of risk is transaction costs
- No exits triggered in any sampled window (500 or 1000 candles)
- M15.18 Pullback reversed stop/target — corrected but documented as historical bug
- No deduplication in M15.18/M15.19 — 3 correlated signals emitted, violating intent of 2-position limit
- Transaction costs dominate expected reward — net +$0.16 if target hit after costs
- Required break-even win rate: 78.4% given cost structure

### 5.3 What Is Incomplete (Needs M15.21 Investigation)

- Signal frequency optimization: Why do 1000 M1 candles produce only 1 unique signal?
- Market regime detection: Could adaptive thresholds increase signal frequency without compromising quality?
- Entry quality improvement: Can entry precision be improved around support/resistance zones?
- Reward-to-cost improvement: Can entry/exit geometry be optimized around support/resistance/volatility?
- Session analysis: Which trading sessions produce the best signal quality?
- Backtesting framework: Are there any look-ahead bias or data-snooping issues?
- Position sizing: Is the risk calculator using correct FBS contract specifications?
- Shadow trading: Is the ledger properly separating signals from simulated fills?
- Performance dashboard: Is there a clear view of signal quality, rejection reasons, and regime state?

### 5.3 What Is Limiting Trading Opportunities

1. **Strict adaptive thresholds**: M1: 0.25 prevents entry if score < 0.25, but also filters many candidates
2. **Market conditions**: Strategies WAIT when conditions not met (M5/M15 produce 0 hypotheses)
3. **Correlated strategies**: 3 strategies detect same event — deduplication prevents duplicate entries but reduces signal count
4. **Transaction costs**: $0.28 per trade represents 93.3% of $0.30 monetary risk
5. **Insufficient price movement**: 500-1000 candle windows don't produce exit triggers
6. **No session filtering**: All sessions treated equally; some may have tighter spreads or more movement

### 5.4 What Could Cause Unexpected Execution Behaviour

- If deduplication is removed (as in M15.19), 3 correlated BUY positions could open, exceeding the "intent" of the 2-position limit
- If direction validation is bypassed (as in M15.18 Pullback), SELL configurations could be traded as BUY
- If transaction costs are double-counted (as in M15.19's $0.84 figure), profitability analysis would be incorrect
- If look-ahead bias enters the backtester, realized P/L would be overstated
- If spread is charged twice (entry + exit), net P/L would be understated

## 6. Baseline Statistics Summary

| Category | M15.18 | M15.19 | M15.20 |
|----------|--------|--------|--------|
| Total hypotheses generated | 3 (M1) + 0 (M5) + 0 (M15) | 3 (M1) + 0 (M5) + 0 (M15) | 3 (M1) + 0 (M5) + 0 (M15) |
| Unique signals (with dedup) | 3 (no dedup) | 3 (no dedup) | 1 |
| Direction validations passed | 3/3 | 3/3 | 1/1 (after dedup) |
| Risk validations passed | 3/3 | 3/3 | 1/1 |
| Adaptive score qualified | 3/3 | 3/3 | 1/1 |
| Completed exits | 0 | 0 | 0 |
| Win rate (realized) | 0.0% | 0.0% | 0.0% |
| Total costs (est.) | $0.84 | $0.84 (misleading) | $0.28 (clarified) |
| Regression: passed/skipped/failed | 408/3/0 | 408/3/0 | 408/3/0 |
| XAUUSD-only enforcement | ✅ | ✅ | ✅ |
| LIVE disabled | ✅ | ✅ | ✅ |
| No orders submitted | ✅ (0) | ✅ (0) | ✅ (0) |

## 7. M15.21 Baseline Recommendations

Based on the M15.18→M15.19→M15.20 analysis, the following areas require investigation in M15.21:

1. **Implement adaptive threshold adjustment** based on market volatility — if thresholds are too restrictive, they could be adjusted conditionally, with out-of-sample validation
2. **Improve market regime detection** — distinguish trending vs. sideways markets; trade only in suitable regimes
3. **Enhance entry quality** — identify higher-probability entry zones around support/resistance, avoid entries after extended moves
4. **Solve reward-to-cost problem** — investigate entry precision, volatility-adjusted stops/targets, M5/M15 alternatives, lower-spread conditions
5. **Improve session analysis** — evaluate which trading sessions (Asian, London, NY, overlap) produce best signal quality
6. **Build realistic backtesting framework** — ensure correct bid/ask handling, no double-charged spread, correct intrabar ordering, no look-ahead bias
7. **Optimize position sizing** — verify FBS contract specs (1.0 oz, 0.01 lot min); ensure lot size calculated from equity, tick value, stop distance
8. **Improve shadow trading** — continuous ledger tracking signals without orders; separate signal hypotheses from simulated fills
9. **Create performance dashboard** — clear view of equity, regime, active strategy, spread, rejection reasons, WAIT decisions
10. **Test parameter optimization** — bounded searches using training/validation data; preserve OOS for final evaluation

**Baseline Conclusion**: The VINDEX system has correct foundational elements (adaptive scoring, risk validation, direction validation, XAUUSD-only enforcement, LIVE disabled, no orders). The primary challenges are very low signal frequency, poor reward-to-cost ratio (costs dominate), and no completed exits in sampled data. M15.21 must investigate these without weakening safety limits or manufacturing results.

---
*M15.21 Baseline Audit — End of Report*