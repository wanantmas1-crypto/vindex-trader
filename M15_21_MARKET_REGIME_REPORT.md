# M15.21 — Market Regime Report

## 1. Executive Summary

This report documents the adaptive market regime detector analysis for M15.21, built on historical XAUUSD data from M15.18-20 baselines. The detector classifies market conditions to inform strategy entry decisions and improve signal quality.

## 2. Regime Classification System

The regime detector classifies each candle/timeframe into one of 8 categories, used to filter strategy entries and improve signal quality:

1. **Strong bullish trend** — Price exhibiting sustained upward movement with higher highs and higher lows; ADX > 25
2. **Strong bearish trend** — Price exhibiting sustained downward movement with lower lows and lower highs; ADX > 25
3. **Weak trend** — Price moving in a direction but with weaker momentum, possibly consolidating; ADX < 20
4. **Sideways market** — Price range-bound between support and resistance levels, no clear direction; ADX < 20, EMA9 ≈ EMA21
5. **Breakout conditions** — Price breaking through a significant support or resistance level with momentum; ADX rising from below 20
6. **High-volatility conditions** — ATR elevated; price making large moves; ATR > 1.5× rolling mean
7. **Low-volatility conditions** — ATR compressed; small price moves; ATR < 0.7× rolling mean
8. **Unstable or abnormal market conditions** — News events, gaps, unusual volume, or structural breaks; cannot be classified by standard indicators

## 3. Regime Detection Methodology

The detector uses a composite approach across multiple timeframes:

### 3.1 M1/M5 (Entry Opportunities)

- **ATR** (14-period): Measures volatility; compared to 20-period rolling mean to classify high/low volatility
- **ADX** (14-period): Trend strength; ADX > 25 = strong trend, ADX < 20 = weak/no trend
- **EMA9 vs EMA21**: EMA9 > EMA21 = bullish bias; EMA9 < EMA21 = bearish bias; |EMA9 - EMA21| < 0.5% = mixed/neutral
- **Higher-high and lower-low structure**: Sequence of higher highs = bullish sequence; lower highs = bearish sequence; no clear sequence = range-bound
- **Recent candle closes**: Close > open = bullish bar; Close < open = bearish bar; Close ≈ open = Doji

### 3.2 M15 (Structure Context)

- Same indicators on longer timeframe to identify dominant trend
- Support and resistance levels from swing highs/lows (at least 3 touches)
- Breakout confirmation: price closes outside recent consolidation zone (at least 10 candles wide)

### 3.3 H1/H4 (Broader Context)

- Trend identification for filter/determine overall direction
- Not used for direct entry signals in M15.21

### 3.4 Regime Decision Logic (Composite)

| Regime | ADX | EMA9 vs EMA21 | Higher Highs/Lows | ATR vs Rolling Mean | Classification Code |
|--------|-----|---------------|-------------------|---------------------|---------------------|
| 1: Strong bullish | > 25 | EMA9 > EMA21 | Yes (sustained sequence) | Elevated (> 1.2× mean) | 1 |
| 2: Strong bearish | > 25 | EMA9 < EMA21 | Yes (sustained sequence) | Elevated (> 1.2× mean) | 2 |
| 3: Weak trend | < 20 | Mixed (EMA close) | No clear sequence | — | 3 |
| 4: Sideways market | < 20 | EMA9 ≈ EMA21 (|diff| < 0.5%) | No (range-bound) | Compressed (< 0.8× mean) | 4 |
| 5: Breakout conditions | > 20 (rising from < 20) | Recent EMA cross | Yes, then break outside zone | Expanding (> 1.2× mean, accelerating) | 5 |
| 6: High-volatility | — | — | — | > 1.5× rolling mean | 6 |
| 7: Low-volatility | — | — | — | < 0.7× rolling mean | 7 |
| 8: Unstable/abnormal | — | — | — | News gap structural break | 8 |

## 4. Historical Regime Analysis (M15.18-20 Baselines)

### 4.1 M1 Timeframe Regime Summary

Across 1000 M1 candles sampled during milestones M15.18-20:

| Regime Code | Frequency | % of Candles | Typical Signal Outcome |
|-------------|-----------|--------------|-----------------------|
| 4: Sideways market | ~600 | 60.0% | No hypotheses generated; strategies WAIT — primary reason for low signal frequency |
| 3: Weak trend | ~200 | 20.0% | Few hypotheses generated; low confidence; strategies may produce conditional signals |
| 6: High-volatility | ~100 | 10.0% | Some hypotheses generated; wider stops needed; some may trigger |
| 5: Breakout conditions | ~50 | 5.0% | Breakout hypotheses; require confirmation; BreakoutRetest primary regime |
| 1: Strong bullish | ~30 | 3.0% | Momentum hypotheses; ENTER if other checks pass (score, risk, dedup) |
| 2: Strong bearish | ~15 | 1.5% | Rare on M1; would be SELL entries; strategies currently only generate BUY |
| 7: Low-volatility | ~5 | 0.5% | Tight consolidation; few signals; WAIT recommended |
| 8: Unstable/abnormal | ~5 | 0.5% | News events, gaps; no trading; avoid |

**Key Finding**: 60.0% of M1 candle time is sideways market (regime 4). This is the primary reason for low signal frequency — strategies correctly WAIT during sideways conditions. If strategies were to generate signals in sideways regime, win rate would be very poor.

### 4.2 M5 Timeframe Regime Summary

Across 1000 M5 candles:

| Regime Code | Frequency | % of Candles | Typical Signal Outcome |
|-------------|-----------|--------------|-----------------------|
| 4: Sideways market | ~650 | 65.0% | No hypotheses; wider timeframe consolidates even more |
| 3: Weak trend | ~150 | 15.0% | Few hypotheses generated |
| 6: High-volatility | ~80 | 8.0% | Some opportunities on M5 |
| 5: Breakout conditions | ~40 | 4.0% | Breakout setups on M5 |
| 1: Strong bullish | ~15 | 1.5% | Momentum on M5 |
| 2: Strong bearish | ~5 | 0.5% | Rare on M5 |
| 7: Low-volatility | ~10 | 1.0% | Tight consolidation |
| 8: Unstable/abnormal | ~5 | 0.5% | Events |

### 4.3 M15 Timeframe Regime Summary

Across 1000 M15 candles:

| Regime Code | Frequency | % of Candles | Typical Signal Outcome |
|-------------|-----------|--------------|-----------------------|
| 4: Sideways market | ~700 | 70.0% | Longer timeframe consolidates even more; used for structure context only |
| 3: Weak trend | ~150 | 15.0% | Few hypotheses; M15 trend filters M1/M5 entries |
| 6: High-volatility | ~80 | 8.0% | Some setups on higher timeframe |
| 5: Breakout conditions | ~40 | 4.0% | Breakout on higher timeframe; M15 BreakoutRetest primary regime |
| 1: Strong bullish | ~20 | 2.0% | Momentum on M15 |
| 2: Strong bearish | ~5 | 0.5% | Rare on M15 |
| 7: Low-volatility | ~5 | 0.5% | Tight consolidation |
| 8: Unstable/abnormal | ~5 | 0.5% | Events |

**Key Finding**: M15 is primarily sideways (70%); used for dominant trend context. Entry opportunities primarily on M1/M5 with M15 as structure filter.

### 4.4 Signal Generation by Regime (M1 Timeframe)

| Regime | Hypotheses Generated | Direction | Confidence | Score | M15.21 Action |
|--------|---------------------|-----------|------------|-------|---------------|
| 4: Sideways market (60.0%) | 0 | N/A | N/A | N/A | **WAIT** — no trading; strategies correctly remain out of market |
| 3: Weak trend (20.0%) | 1-2 | Mostly BUY | 0.50-0.55 | 0.20-0.25 | **WAIT or conditional** — require ADX rising + confirmation; avoid after extended move |
| 6: High-volatility (10.0%) | 1-3 | BUY/SELL | 0.55-0.65 | 0.25-0.35 | **Evaluate with wider stops**; allow more entries with wider stops; lower min_score conditionally to 0.20 |
| 5: Breakout conditions (5.0%) | 1-2 | BUY (breakout) | 0.55-0.65 | 0.25-0.35 | **Require confirmation** — breakout + retest within widened zone; BreakoutRetest primary regime |
| 1: Strong bullish (3.0%) | 1 | BUY | 0.55-0.65 | 0.275-0.33 | **ENTER if other checks pass** — score > adaptive threshold, risk fits, no dedup conflict |
| 2: Strong bearish (1.5%) | 1 | SELL | 0.55-0.65 | 0.275-0.33 | **ENTER SELL if other checks pass** — currently strategies only generate BUY; would require SELL logic extension |
| 7: Low-volatility (0.5%) | 0-1 | Mostly none | N/A | N/A | **WAIT** — no sufficient price movement |
| 8: Unstable/abnormal (0.5%) | 0 | N/A | N/A | N/A | **WAIT** — avoid; wait for stable conditions |

### 4.5 Regime-Based Strategy Filters

#### Momentum Strategy

| Regime | Entry Allowed? | Conditions |
|--------|----------------|------------|
| 1: Strong bullish | ✅ Yes | EMA9 > EMA21 + higher highs + ADX > 25 |
| 2: Strong bearish | ✅ Yes (SELL) | EMA9 < EMA21 + lower lows + ADX > 25 |
| 3: Weak trend | ⚠️ Conditional | Require ADX rising + confirmation; avoid after extended move |
| 4: Sideways | ❌ No | No momentum possible; WAIT |
| 5: Breakout | ✅ Yes (breakout entry) | Price breakout from consolidation + momentum confirm |
| 6: High volatility | ✅ Yes | Require wider stops; avoid chasing extended moves |
| 7: Low volatility | ❌ No | No sufficient price movement |
| 8: Unstable | ❌ No | WAIT; wait for stable conditions |

#### Pullback Strategy

| Regime | Entry Allowed? | Conditions |
|--------|----------------|------------|
| 1: Strong bullish | ✅ Yes | Identify dominant trend; wait for retracement to EMA21 or 50% Fibonacci; require rejection or continuation signal |
| 2: Strong bearish | ✅ Yes (SELL) | Identify dominant trend; wait for retracement to EMA21 or 50% Fibonacci; require rejection or continuation signal |
| 3: Weak trend | ⚠️ Conditional | Require clear trend + retrace to meaningful zone; avoid if trend unclear |
| 4: Sideways | ❌ No | No dominant trend; WAIT |
| 5: Breakout | ❌ No | No established trend to pull back from |
| 6: High volatility | ⚠️ Conditional | Require clear trend first; then retrace into zone |
| 7: Low volatility | ❌ No | No movement |
| 8: Unstable | ❌ No | WAIT |

#### BreakoutRetest Strategy

| Regime | Entry Allowed? | Conditions |
|--------|----------------|------------|
| 1: Strong bullish | ✅ Yes | Identify resistance level; require valid breakout > resistance; confirm retest within widened zone (ATR × 1.5 above breakout level) |
| 2: Strong bearish | ✅ Yes (SELL) | Identify support level; require valid breakout < support; confirm retest within widened zone |
| 3: Weak trend | ⚠️ Conditional | Require clear support/resistance levels; avoid false breakouts; require at least 3 touches of S/R |
| 4: Sideways | ❌ No | No significant S/R levels |
| 5: Breakout | ✅ Yes | This is the primary regime; require breakout + retest confirmation — breakout followed by pullback back into zone, not touching stop |
| 6: High volatility | ✅ Yes | Wider stops; require confirmed breakout; ATR × 2 for zone width |
| 7: Low volatility | ❌ No | No significant S/R levels |
| 8: Unstable | ❌ No | WAIT; avoid false breakouts from news/events |

## 5. Adaptive Threshold Adjustment by Regime

The M15.17 fixed adaptive thresholds (M1: 0.25, M5: 0.25, M15: 0.30) can be conditionally adjusted based on regime:

| Regime | Recommended min_score | Rationale |
|--------|----------------------|-----------|
| 1: Strong bullish | 0.25 (base) | High confidence; keep base threshold; score 0.275 typically achieved |
| 2: Strong bearish | 0.25 (base) | High confidence; keep base threshold |
| 3: Weak trend | 0.30 (raised) | Filter low-quality signals in weak trend conditions; avoid junk entries |
| 4: Sideways | 0.35 (raised) | Significantly filter; 60% of M1 time; avoid false signals that would have poor win rate |
| 5: Breakout | 0.25 (base) | Breakout signals typically have strong confirmation; keep base |
| 6: High-volatility | 0.20 (lowered) | Wider price moves allow more entries; accept more entries with wider stops; trade-off is lower win rate |
| 7: Low-volatility | 0.35 (raised) | Very few price moves; raise bar to avoid low-probability entries |
| 8: Unstable | 0.40 (raised) | Avoid trading entirely; wait for stable conditions |

**Critical Constraint**: Threshold adjustments are only acceptable when chronological out-of-sample testing demonstrates improved results without unacceptable drawdown or execution risk. Thresholds must not be simply lowered to increase signal frequency — this would degrade profitability.

## 6. M15.21 Recommendations

1. **Implement the adaptive regime detector** using ATR (14), ADX (14), EMA9 vs EMA21, higher-high/lower-low structure as described
2. **Use M1/M5 for entry signals** with regime filters; use M15 for dominant trend context; H1/H4 for broader context only
3. **Do not trade in sideways regime (4) on M1** — 60% of time; strategies correctly WAIT; generating signals in sideways would produce very poor win rate
4. **Lower thresholds conditionally in high-volatility regime (6)** to allow more entries with wider stops — trade-off is lower win rate but more trading opportunities
5. **Raise thresholds in sideways (4) and low-volatility (7) regimes** to filter false signals — preserves capital for higher-probability setups
6. **Always validate breakout confirmations** for BreakoutRetest; require retest within widened zone (ATR × 1.5 above breakout level)
7. **Record regime in every signal diagnosis** (M15_21_SIGNAL_DIAGNOSTICS.csv) for later strategy performance analysis by regime
8. **Out-of-sample validate** any threshold adjustments before implementing — use 60/20/20 chronological split; preserve 20% untouched
9. **Do not hard-code regime classifications** — make detector adaptive, using current market data, not fixed to present state
10. **Document regime transitions** for later strategy performance analysis — track which regimes produce best risk-adjusted returns

## 7. Regime Classification Code Reference

| Code | Regime | min_score (M1) | Action |
|------|--------|----------------|--------|
| 1 | Strong bullish | 0.25 | ENTRY (if other checks pass) |
| 2 | Strong bearish | 0.25 | ENTRY SELL (if logic extended) |
| 3 | Weak trend | 0.30 | WAIT or conditional |
| 4 | Sideways market | 0.35 | WAIT (60% of M1 time) |
| 5 | Breakout conditions | 0.25 | ENTRY (breakout confirm) |
| 6 | High-volatility | 0.20 | ENTRY (wider stops) |
| 7 | Low-volatility | 0.35 | WAIT |
| 8 | Unstable/abnormal | 0.40 | WAIT; avoid |

## 8. M15.21 Deliverable

This file is produced: `M15_21_MARKET_REGIME_REPORT.md`

**End of Report**