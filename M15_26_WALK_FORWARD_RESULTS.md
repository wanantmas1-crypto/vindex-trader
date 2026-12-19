# M15.26 — Walk-Forward Results

## Status: Not completed

Walk-forward / out-of-sample validation has **not** been completed in this session.

## Reason
- M15.26 audit identified critical structural issues (dead scalping strategies, scoring threshold miscalibration, confirmation bug, unrealistic costs, rejection misclassification).
- Fixes were applied and an improved 3M run was started, but full walk-forward testing (separate in-sample/out-of-sample windows, 1Y+ then longer periods) requires additional compute time and a dedicated walk-forward harness.

## Required Next Steps
1. Run fixed baseline vs improved on identical 3M window with identical cost model.
2. Create walk-forward splits (e.g. 6M train / 3M test rolling, or 1Y with quarterly OOS).
3. Record per-window trades, net P/L, PF, expectancy, max drawdown, rejection stats.
4. Reject any configuration that fails out-of-sample expectancy or breaches drawdown limits.
5. Do not declare success from one 3M in-sample result.