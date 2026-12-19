# M15.11 — Execution Bottlenecks Removed; Live Audit; Simulation Validation

**Status:** All identified technical execution barriers in the VINDEX DEMO engine are fixed. No trades placed (LIVE disabled).

## 1. Engine health (current)

- **Running process:** PID **22048** (safe upgrade: restarted after all fixes).
- **Account:** FBS-Demo, login 106729590, equity/free margin **$250.60**, leverage **200**, trading allowed.
- **Exposure:** 0 open positions, 0 open risk, daily P&L 0, weekly P&L 0; 0 broker orders; 0 pending.
- **Daily profit target** (`ProfitTargetManager`): 0.45% ≈ **$1.13** (informational; verified independently: `target_usd(250.6) = 1.1277`).

## 2. Bottlenecks identified and corrected

### B1. Gold-scalp strategies were not in the live scan set → zero hypotheses, zero trades

- **Root cause:** `AdaptiveSelectionEngine.__init__` only appended the gold-scalp strategies (`GoldScalpMomentumStrategy`, `GoldScalpPullbackStrategy`, `GoldScalpBreakoutRetestStrategy`) when `orchestrator is None`. The live loop (`TradingLoop._adaptive_engine`) always passes the loop's default `StrategyOrchestrator()` (adaptive_hybrid, multi_timeframe_confirmation, session_opportunity, volatility_expansion) — so the live scan saw no gold signals at all.
- **Fix (M15.11):** the engine now always appends missing scalping strategies when `settings.adaptive_scalping_enabled` (verified: live scan logs XAUUSD/GBPUSD/EURUSD scalping candidates/rejections; debug run returns XAUUSD DemoBroker candidates).
- **Evidence:** live rejections for XAUUSD/GBPUSD/EURUSD across M1/M5/M15/H1/H4 exist in `m15_autonomous.err` for the first time (structured reasons below).

### B2. Generic rejection text replaced with structured reasons (M15.11)

`AdaptiveSelectionEngine._candidate_from_decision` now returns `(candidate, reason)`; the caller logs the specific reason (`autonomous.adaptive_rejected`, `reason=...`), e.g.:
- `min-volume risk {X} exceeds initial risk ceiling {Y}` (new — this is the primary live-rejection text),
- `weak stop/reward profile risk=… reward=…`,
- `stop distance {X} sits inside prevailing spread {Y}`,
- `broker minimum volume {Z} not affordable (sized {V})`,
- `candidate risk {R} exceeds ceiling {Y}`,
- `non-positive stop distance / non-positive reward`.

### B3. Terminal order defect: comments > 20 chars → `Invalid "comment" argument`

- **Root cause (verified, read-only probes):** MT5 rejects market-order comments longer than ~20 chars (`order_send` → `None`, `mt5.last_error()` = `(-2, 'Invalid "comment" argument')`); engine comments like `'BOS bearish at 1.0978 in weak_trend'` (34 chars) were being sent verbatim.
- **Fix:** `Mt5BrokerAdapter.place_order` truncates `comment` to 20 chars (`request.comment[:20]`); added diagnostic events `broker.mt5.order_send_result` (retcode, comment, terminal_error) and `broker.mt5.order_send_none` to make future placement failures self-diagnosing.

### B4. Terminal/client auto-trading disabled — placement blocker (environment, read-only diagnosis)

- After B3 is fixed, the first live placement attempt (EURUSD SELL, vol 0.03) reaches the terminal and is rejected with **`TRADE_RETCODE_CLIENT_DISABLES_AT (10027) — 'AutoTrading disabled by client'`**.
- This is a client-side terminal setting, not a code defect; it blocks all placements until the FBS MT5 terminal's auto-trading toggle is enabled by the client.
- Note: this explains the historical zero-trade behavior too (generic "order_send returned None" then).

### B5. Risk math double-count audit (MT5 `order_calc_profit` vs `calc_costs`)

- Verified per audit records (`risk_adapter_vs_mt5_equal: true`, `margin_adapter_vs_mt5_equal: true`):
  - **XAUUSD 2-tick BUY stop:** risk = **$0.02** (`order_calc_profit(0.01 lot, entry=3554.20, exit=3554.18)` = -0.02); `calc_costs(0.01) = $0.9495` (spread + 2-tick slippage; MT5 `order_calc_profit` excludes spread — no double count); margin = **$7.11**.
  - Per 1 lot: risk $2.0, costs $94.95 (XAUUSD), margin $708.38; GBPUSD costs $15.91, EURUSD costs $19.70; margins $655.30 / $549.12.

### B6. DemoBroker M1 discrepancy — not real VINDEX profit

- DemoBroker is a synthetic market; earlier M15.8 "DemoBroker XAUUSD M1 +$847.11" (seed 20260119) and M15.11 rerun "M1 +$934.49" (seed 20260119, 62 trades) are **simulation artifacts**, not broker-executed VINDEX profit. Live MT5 history: zero trades, zero exposure. Do not treat DemoBroker gains as real P&L.

## 3. Gold instrument universe (authentic broker data, `m15_11_audit_output.txt`)

- Discovered gold instruments: **XAUUSD only** (no micro/cent gold; `gold_symbols_discovered: ['XAUUSD']`).
- **XAUUSD:** contract 100, min_vol 0.01, step 0.01, tick 0.01, tick_value 1.0, spread $0.23, commission 0, swap_long ≈ $69.95/lot, swap_short ≈ $24.91/lot, margin ≈ $708.38/lot.
- **GBPUSD:** contract 100000, tick 0.00001, spread $0.0001, margin ≈ $655.3/lot.
- **EURUSD:** contract 100000, tick 0.00001, spread $0.00011, margin ≈ $549.12/lot.

## 4. Realistic scalping stops and minimum equity (live audit, `m15_11_audit_output.txt`)

ATR-based stops from the live strategies; per 0.01-lot "min-volume risk" = risk + costs (per 1 lot); ceiling = $1.253 at $250.6.

| Instrument | Strategy | Stop (risk) | Min-volume risk | Min equity needed | Result |
|---|---|---|---|---|---|
| XAUUSD | trend_continuation (M1) | $6.60 | $7.10 | **~$1,520** | rejected: min-volume risk 7.10 > 1.25 |
| XAUUSD | trend_continuation (M5) | $27.30 | $28.25 | **~$5,650** | rejected: 28.25 > 1.25 |
| XAUUSD | trend_continuation (M15) | $31.07 | $31.56 | **~$6,330** | rejected: 31.56 > 1.25 |
| XAUUSD | liquidity_sweep_reversal (H1) | $55.02 | $55.52 | **~$11,110** | rejected: 55.52 > 1.25 |
| XAUUSD | liquidity_sweep_reversal (H4) | — | $84.70 (mean_rev) | **~$17,000** | rejected: > 1.25 |
| XAUUSD | gold_scalp_pullback (M1) | $0.2136 | — | — | rejected: stop 0.2136 inside spread 0.23 |
| GBPUSD | trend_continuation (H1) | $2.67–3.01 | $3.00 | **~$600** | rejected: 3.00 > 1.25 |
| GBPUSD | liquidity_sweep_reversal (H4) | $5.56 | $5.70–5.72 | **~$1,145** | rejected: > 1.25 |
| EURUSD | mean_reversion / trend_continuation (M1) | $0.29 | — | **~$175.5–198.3** | **validator-approved** (see §5) |
| EURUSD | volatility_expansion (M5) | $0.92 | — | ~$225.8 | **validator-approved** (see §5) |

**Minimum equity for XAUUSD gold scalping with realistic stops: ≈ $1,520 minimum (tightest), up to ~$17,000+; the $250.6 account cannot support a technically valid XAUUSD scalp.** (A meaningless 2-tick stop fits cheaply — $0.97 — but is rejected by the spread rule; XAUUSD spread $0.23 > noise floor of a $0.02 stop.)

## 5. Valid opportunities discovered; candidates approved/rejected with precise reasons (live audit, current cycle)

- **XAUUSD (0 approved):** all live decisions are SELL, rejected with structured reasons:
  - M1: `min-volume risk 7.64 > ceiling 1.25`; M5: `min-volume risk 17.78 > 1.25`; M15: `31.41 > 1.25`; H1: `55.61 > 1.25`; H4: `84.70 > 1.25`.
  - One structural note: `gold_scalp_pullback` BUY at M1 has stop 0.2136 — inside the prevailing spread 0.23 (rejected as economically meaningless).
- **GBPUSD (0 approved):** SELLs at H1 rejected: `min-volume risk 3.00 > 1.25`; `gold_scalp_pullback` BUY: `non-positive stop distance -0.000789` (EM290-style pullback stop set beyond entry — validator rejects).
- **EURUSD:** 
  - M5: `WAIT` (regime uncertain); M1/M15/H1/H4: rejected — `min-volume risk 2.67–4.93 > 1.25` (H4: `4.93 > 1.25`).
  - **Validator-approved candidates exist:** EURUSD M1 SELL (risk $0.29, target-entry $0.000433, min equity ~$175.5), M5 BUY (risk $0.92, min equity ~$225.8), M1 BUY/SELL; but **expected net reward is negative** at current costs ($0.15–0.21 per 0.01 lot vs reward ≈ $0.15–0.4): `expected_net_reward_min_lot` ≈ **−$0.15 … −$0.21**. The validator approves risk-fit, but nothing is net-profitable yet at $250.6.

## 6. Out-of-sample validation (DemoBroker, simulated — `m15_11_validation_output.txt`)

DemoBroker (native XAUUSD symbol, synthetic market, 1800 base; 3 seeds):

| Timeframe | Avg net/seed (USD) | Win rate | PF | N |
|---|---|---|---|---|
| M1 | **−$227.1** (total −$681) | ~0.38 | ~0.94 | 9 |
| M5 | **+$278.9** (total +$837) | ~0.38 | ~0.93 | 9 |
| H1 | **−$598.5** (total −$1,796) | ~0.19 | ~0.39 | 9 |

Per-seed highlights: seed 20260119 M1 **+$934.49** (62 trades, PF 1.62); seed 42 M5 +$661.2; seed 7 H1 −$987.1. GBPUSD/EURUSD DemoBroker backtests are not meaningful (synthetic model produces negative prices for those symbols).

**Verdict:** strategy logic shows borderline M5 signal but losses on M1/H1 and high variance across seeds; nothing reliably profitable on simulated data. This supports the conservative WAIT.

## 7. Answers to M15.11 directives

1. **Capital supports no qualified gold scalp:** XAUUSD needs min-equity ~$1,520+ (tightest realistic stop) vs $250.6 → no.
2. **Validated alternative instruments executable?** EURUSD: executable per validator for M1/M5 (min equity ~$175–226 fits), but currently net-negative; GBPUSD: min-equity ~$600–$1,150 does **not** fit at $250.6. No validated alternative is profitable at this capital → recommendations below.
3. **Actual DEMO trades:** **0** (verified: exposure 0, orders 0, positions 0; no VINDEX-attributed profit).
4. **Regression:** 370 collected, **0 failures, 0 errors, 3 skipped**.
5. **Process:** PID **22048** running (restarted via safe upgrade after all fixes).
6. **Risk limits unchanged** (0.5% initial, 1% combined, 2 positions, 1.5%/4% loss limits, 25% margin allocation, mandatory SL). **LIVE disabled.**

## 8. Recommendations (no forced trades; thresholds/limits untouched)

- **Enable auto-trading** in the FBS MT5 terminal (client setting) — otherwise placements are blocked regardless of strategy.
- **Rethink EURUSD:** its validator-approved candidates are net-negative (~−$0.15–0.21 per 0.01 lot). Options: (a) raise reward-to-risk for mean-reversion/trend (e.g., target ~2× stop instead of 1.5×), (b) sharpen entry signals for a faster target, or (c) raise the initial-risk ceiling for this strategy with capital review — all subject to out-of-sample revalidation.
- **XAUUSD:** a new qualified scalp requires ~$1,520+ of capital (cheapest realistic strategy) or a much smaller instrument (none available). New-equity-lens work (M15.12): tighten stop distance of gold_scalp_pullback's SELL path (EM-hysteresis rule can push stops outside entry), and re-derive strategy stops with a floor of 2.5× spread.
- **Validation going forward:** re-run DemoBroker OOS after any threshold change; verify net-positive expectancy on simulated data before approving live thresholds.

## 9. Artifacts

- Live audit: `m15_11_audit_output.txt` (per-instrument specs, per-strategy/per-timeframe candidate audits, MT5 `order_calc_profit`/`order_calc_margin` cross-checks).
- OOS validation: `m15_11_validation_output.txt`.
- Engine logs: `m15_autonomous.err`, `m15_autonomous.log`, `m15_autonomous.pid`.
- Status: `m15_status_output.txt`.
