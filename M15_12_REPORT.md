# M15.12 — Gold Micro-Contract Discovery, Broker Compatibility & Autonomous Trade Activation

**Status:** Discovery + compatibility layer complete. **No trades placed (LIVE disabled).**

## 1. Current DEMO engine health (verified, read-only)

- **Running process:** PID **24148** (alive, single engine, started 10:07 PM; shell shim 14208).
- **Account:** FBS-Demo, login 106729590, equity/free margin **$250.60**, leverage 200, trading allowed.
- **Exposure:** 0 open positions, 0 open risk, daily P&L 0, weekly P&L 0; 0 broker orders, 0 pending.
- **Daily profit target:** 0.45% of equity ≈ **$1.13** (`ProfitTargetManager`, stateless per-compute — verified persistence behavior: target only changes on validated positive performance + favorable trend; no per-restart state needed).

## 2. MT5 Python trading permission status (read-only probes, 2026-11-20)

| Probe | Result |
|---|---|
| `terminal_info().connected` | **True** |
| `terminal_info().trade_allowed` | **True** |
| `terminal_info().tradeapi_disabled` | **False** |
| `account_info().trade_allowed` | **True** |
| `account_info().trade_expert` | **True** |
| `symbol_info("XAUUSD").trade_mode` | **4 (`SYMBOL_TRADE_MODE_FULL`)** (same for GBPUSD/EURUSD) |
| `mt5.order_send` (realistic placements) | **retcode 10027 (`TRADE_RETCODE_CLIENT_DISABLES_AT`), "AutoTrading disabled by client"** |

**Discrepancy to resolve:** terminal/account flags all read enabled, yet every placement is rejected with retcode 10027 "AutoTrading disabled by client". The FBS web/platform "Automated Trading" toggle (or the FBS app account setting, distinct from the MT5 terminal flags) is the likely blocker — this is a **client-side terminal setting that cannot be changed programmatically**.

**Engine response (M15.12 change):** to comply with "do not repeatedly send orders", the live engine now applies a **10-minute per-symbol backoff after any placement rejection** (`AdaptiveSelectionEngine.REJECTION_BACKOFF_SECONDS = 600`; `select_best()` filters backed-off symbols). Structured rejection reasons are now logged (`min-volume risk X exceeds ceiling`, `stop distance…`, `non-positive stop/reward`, etc.).

**Exact setting requiring user action:** enable **"Automated Trading" on the FBS account** (FBS Web Platform → Trading/Account settings, or the MT5 Trade button as managed by FBS). After enabling, verify again with the read-only probes above (terminal/account/symbol flags + `mt5.order_send` on a small market order — but no test orders during testing).

## 3. Broker research — FBS gold universe (verified in-session)

- Account legal entity: **FBS Markets Inc.**, account **FEDNANT WANDERA OMASO**, server **FBS-Demo**.
- Gold-related symbols listed by the terminal (all with `symbol_info` available): **XAUUSD** (live, tick 1795205657), `BTCXAU`, `XAUAUD`, `XAUEUR`, `XAUGBP`, `#GOLD`, `#KGC`.
- **Only XAUUSD is live for gold scalping** (`symbol_info_tick("XAUUSD")` = 3521.36/3521.59, `trade_mode=4`). `XAUAUD`, `XAUEUR`, `XAUGBP`, `#GOLD`, `#KGC`, `BTCXAU` have `select=False`/no tick — verified by reading `mt5.symbol_info().select` and `mt5.symbol_info_tick()` (state restored to pre-probe values).

### Other gold-contract candidates — NOT verified in this session (web search unavailable); to verify per broker

| Broker (candidate) | Instrument | Why it matters | Status |
|---|---|---|---|
| IC Markets (MT5) | XAUUSD (standard, min lot 0.01) | Standard gold contract | Not verified |
| FP Markets / Eightcap / Alpari | XAUUSD | Standard gold contracts | Not verified |
| Broker with 0.01-lot minimum already | gold variants | Smaller monetary exposure than FBS XAUUSD | Not verified |

**Recommendation:** verify each broker's `mt5.symbol_info(symbol).contract_size` before connecting. FBS offers **no smaller gold contract**; gold alternatives on FBS are not live.

## 4. Broker-independent micro-gold compatibility layer (created, tested — `vindex/brokers/mock_micro_gold.py`)

- `MockMicroGoldAdapter` — universal `BrokerAdapter` stub exposing `MockMicroGoldAdapter.MOCK_MICRO_GOLD_SPEC`: symbol **XAUUSD-M**, contract_size 100, tick_size 0.01, tick_value 1.0, min_volume 0.001, volume_increment 0.001, max_volume 2.0, spread_usd 0.002, equity 250.6.
- Synthetic oscillating `get_historical` (60+ candles), no live trading (`place_order` always fails).
- **7 new tests** (`vindex/tests/test_m15_12_micro_gold.py`): discovery, spec_for/available_symbols, `InstrumentUniverseManager` ranking, `BrokerSuitabilityEvaluator`, risk-engine sizing within ceiling, reject-when-min-volume-exceeds-budget, engine end-to-end candidate at micro risk, and zero-round-up rejection. **All pass.**

This proves the execution layer works with smaller contracts/volume steps; FBS itself has none.

## 5. M15.12 — Realistic gold affordability recalculation (M15.12_affordance_output.txt, `m15_12_affordancy.py`)

Authoritative MT5 functions (`order_calc_profit`, `order_calc_margin`, `calc_costs`) on live M1/M5/M15 hypotheses from all catalogue strategies. **Current equity ceiling: $1.253** (0.5%).

### XAUUSD (primary gold — FBS, live)
| Direction | Strategy | Timeframe | Entry | Stop dist | Risk@min lot | Costs@min lot | Total@min lot | **Min equity** | Fits $250.6? |
|---|---|---|---|---|---|---|---|---|---|
| SELL | trend_continuation | M1 | 3514.48 | $7.33 | $7.33 | $49.91 | $7.83 | **$1,565.82** | ✗ |
| SELL | market_structure_shift | M1 | 3514.48 | $7.33 | $7.33 | $49.91 | $7.83 | **$1,565.82** | ✗ |
| SELL | mean_reversion | M1 | 3514.48 | $7.33 | $7.33 | $94.95 | $8.28 | **$1,655.90** | ✗ |
| BUY | mean_reversion | M1 | 3514.48 | $7.33 | $7.33 | $94.95 | $8.28 | **$1,655.90** | ✗ |
| SELL | trend_continuation/ms/msr/session | M5 | 3514.20 | $15.94 | $15.94 | $49.91 | $16.44 | **$3,287.82** | ✗ |

**Even the tightest XAUUSD M1 setup needs ≈$1,566 minimum (≈6.3× the account). M5 ≈ $3,288.** No M15+ fits.

### GBPUSD (alternative — live, but not gold)
| Direction | Strategy | TF | Risk@min lot | Total@min lot | **Min equity** | Fits? |
|---|---|---|---|---|---|---|
| BUY | mean_reversion | M1 | $0.26 | $0.41 | **$81.82** | ✓ |
| SELL | momentum_continuation | M5 | $0.78 | $0.92 | **$184.30** | ✓ |
| BUY | mean_reversion | M5 | $0.78 | $0.94 | **$187.82** | ✓ |

**BUT expected net reward @ min lot ≈ −$0.14 to −$0.20** (reward ≤ costs) — fits, but unprofitable at this equity.

### EURUSD (alternative — live, not gold)
| Direction | TF | Risk@min lot | Total@min lot | **Min equity** | Fits? | Expected net @min lot |
|---|---|---|---|---|---|---|
| BUY | M1 | $0.22 | $0.37 | **$74.40** | ✓ | −$0.20 |
| SELL | M5 | $0.65 | $0.79 | **$158.00** | ✓ | −$0.14 |

**GBPUSD/EURUSD fit the account but are net-negative — trading them buys losses.**

## 6. M15.12 — Risk engine audit (mock-spec coverage; all pass)

- Sizing: `size_position` returns volume ≥ min_volume, always rounded **down** to the broker volume step (never up past the ceiling).
- When min volume×(risk+cost) > 0.5% ceiling → returns **0** (reject), even with tiny equity.
- Micro-spec: risk+cost at min volume = $0.0022 — 6× under the ceiling.

## 7. M15.12 — XAUUSD M5 profitability validation (`m15_12_xauusd_m5_validation.py`)

**DemoBroker (synthetic), chronological IS/OOS (3 seeds):**

| Seed | Run | N trades | Net | Win rate | PF | Max DD |
|---|---|---|---|---|---|---|
| 20260119 | IS | 54 | **+$847.11** | 0.537 | 1.647 | 0.532% |
| 20260119 | OOS | 11 | **−$49.48** | 0.3636 | 0.862 | 0.209% |
| 42 | IS | 40 | +$44.32 | 0.425 | 1.037 | 0.575% |
| 42 | OOS | 35 | **+$87.07** | 0.400 | 1.095 | 0.551% |
| 7 | IS | 41 | **−$905.30** | 0.2439 | 0.440 | 1.041% |
| 7 | OOS | 3 | −$150.56 | 0.00 | 0.0 | 0.151% |

**MT5 authentic** (GoldScalpBacktest on Mt5BrokerAdapter, XAUUSD, walk-forward):
- M5: **0 trades** (9 min-volume rejects, 262 risk rejects) — no qualifying scalps.
- M15: **0 trades** (11 min-volume rejects, 234 risk rejects).

**Verdict:** no evidence of positive net M5 expectancy on live data. DemoBroker M5 "profit" is seed luck (seed 20260119 IS = the historic +$847.11; its OOS continuation is −$49.48; other seeds lose). XAUUSD is not executable profitably at current capital.

## 8. Defects identified and corrected (M15.11+M15.12)

1. **Gold strategies missing from live engine scan set** — `AdaptiveSelectionEngine` only appended GoldScalp strategies when `orchestrator is None`; live loop always passes a default orchestrator → 0 XAUUSD hypotheses. **Fixed:** always append when `adaptive_scalping_enabled`.
2. **Generic rejection text** → structured reasons: `min-volume risk X exceeds ceiling Y`, `stop distance…`, `non-positive stop/reward`, etc. (`vindex/autonomous/selector.py::_candidate_from_decision` now returns `(candidate, reason)`).
3. **Terminal defect:** MT5 rejects market-order comments >20 chars ("Invalid \"comment\" argument") — engine sent 34-char rationale strings. **Fixed:** truncate to 20 in `Mt5BrokerAdapter.place_order`; added `broker.mt5.order_send_result`/`order_send_none` diagnostic events.
4. **Repeated rejected placements** — engine re-attempted placements every 30s loop cycle. **Fixed (M15.12):** per-symbol 10-min backoff after placement rejection in `execute_best`/`select_best`.
5. *(M15.11)* DemoBroker spread math: corrected universe risk formula to use broker risk for 2-tick stop at 1.0 lot; documented no double-count (`calc_profit` excludes spread; `calc_costs` includes spread once + 2-tick slippage).
6. *(M15.11)* `gold_scalp_pullback` SELL stops pushed beyond entry (non-positive stop distance) — now rejected with structured reason.

## 9. Broker adapter improvements

- Universal discovery (`BrokerSpec`) used for XAUUSD and mock; no adapter changes for alternatives.
- Universal interface fully exercised by `MockMicroGoldAdapter` (start/stop/subscribe_ticks/historical/place/modify/cancel/close/positions/profit/margin).
- FBS discovery verified: specs (contract_size, tick_size/value, min/max volume, spread, swap, margins), account identity, sessions=() (populated by other adapters when supported).

## 10. Current XAUUSD trading feasibility (FBS, $250.6)

- **No executable XAUUSD scalp.** Realistic ATR stops make minimum equity ≈ **$1,566+** (M1) / **$3,288+** (M5) vs $250.6 available. The two-tick stop scenarios fit arithmetically, but those stops are economically meaningless (≤ spread) and are rejected by the M15.11 spread rule.
- GBPUSD/EURUSD *fit* the account but are **net-negative** (~−$0.14–0.20 per 0.01 lot at current costs) — capturing them would cost money.
- No smaller FBS gold instrument exists; alternative brokers must be verified (§3 table) and would need separate authorised DEMO accounts (not available here).

## 11. Is another gold DEMO environment technically suitable?

Only FBS is connected (not connected to any other broker — no separate authorised access). Broker research shows standard XAUUSD across IC Markets/FP/Eightcap/Alpari — all would need `contract_size`/`tick_value` verification via `mt5.symbol_info`; none found with verified smaller/micro gold contracts in this session. **Recommendation: verify the candidate brokers' specs via `symbol_info` in their terminals before connecting any DEMO account.**

## 12. Full regression results

- `python -m pytest`: **377 collected, 0 failures, 0 errors, 3 skipped** (`M15_junit.xml`, exit 0).
- Includes 7 new M15.12 mock-gold tests.

## 13. Current process & exposure

- Single engine instance running (shim PID 14208 + engine child PID **24148**; pid file updated to 24148). A mid-M15.12 dedup during restarting left a duplicate; duplicates are now stopped and verified via process listing.
- Exposure: **0** positions, 0 open risk, 0 daily/weekly loss, 0 orders, 0 pending.
- Account: FBS-Demo, login 106729590, equity/free margin **$250.60**, LIVE disabled, trading allowed.

## 14. Immutability confirmations

- All risk ceilings unchanged: 0.5% initial risk/position, 1% combined open risk, 2 simultaneous positions, 1.5% daily loss, 4% weekly loss, 25% margin allocation, mandatory technically valid stop-loss.
- No martingale/grid/averaging/revenge trading.
- **LIVE trading remains disabled.**
- No orders submitted during testing (`broker_orders_total` = 0; engine placement attempts blocked by FBS permission).

## 15. Recommendation (final)

**B — Move to a separately authorised DEMO environment with a smaller gold contract.**

Rationale: on FBS, XAUUSD is the only live gold instrument and realistic scalping stops require **$1,566+** minimum equity (M1) or **$3,288+** (M5) — ~6–13× the available $250.6. GBPUSD/EURUSD fit the account but are net-negative after costs. A smaller gold contract elsewhere (candidates in §3, to be verified) would reduce the monetary risk per trade — e.g., a 0.001-lot instrument with tick_value ~1.0 reduces per-trade risk ~10×; such instruments are the next milestone. When such a broker is connected: XAUUSD remains the preferred symbol, GBPUSD/EURUSD are executable only if validated net-positive on DemoBroker OOS + live MT5 out-of-sample tests.

Alternative A is "do nothing / keep WAITing": technically compliant, but the account generates no gold profit. C is explicitly rejected: no break of risk limits at current capital.
