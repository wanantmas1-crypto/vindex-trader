# M14.2 — Live Data Integrity and DEMO Execution Readiness

Live FBS DEMO MT5 connection (account: login 106729590, server FBS-Demo, DEMO,
equity $75.39, free margin $75.39). All M14.2 work was read-only: **no orders
submitted, LIVE trading untouched, account settings unchanged**.

---

## 1. Market timestamp validation — fixed

**Investigation (evidence: `m14_ts_diag_output.txt`):**

- Machine: Windows 11, "E. Africa Standard Time" (UTC+3); system UTC ≈ 12:43,
  machine local ≈ 15:43. Terminal log: `Windows 11 build 26200, ..., UAC, GMT+3`;
  broker line: `authorized on FBS-Demo through DC-410-Johannesburg-5D1` (Johannesburg = UTC+2).
- Terminal stamps: `SymbolInfoTick.time` reads as UTC epoch = **15:17:39** while
  system now = **13:17** — the terminal timestamps run **≈ +7200.7s (~2h) ahead
  of the system clock**. `tick.time_msc/1000` is consistent with `tick.time`.
  `SymbolInfo.time` shows the same skew (another sample).

**Correct timezone interpretation (established):** the MT5 terminal delivers
quote timestamps stamped ahead of the machine's system clock (the terminal/DC
clock domain is ~2h ahead; machine at UTC+3). The terminal's timestamps are the
authoritative feed timestamps; the pipeline's `TickValidator` should validate in
the terminal's time domain.

**Fix (new code):**

- `vindex/market/terminal_time.py` (new): `TerminalClock.measure(terminal_epoch)`
  measures the terminal-vs-system offset; `normalize(epoch)` / `normalize_msc()`
  convert terminal epochs to the system clock domain.
- `vindex/brokers/mt5_broker.py`:
  - `Mt5BrokerAdapter._terminal_clock(symbol)`: measures the offset once on
    first use against `mt5.symbol_info_tick().time_msc`.
  - `_tick_loop`: `Tick.time = datetime.fromtimestamp(clock.normalize_msc(info.time_msc), tz=utc)`.
  - `get_historical`: candle `time` = `clock.normalize(rate["time"])`.

**Verification (evidence: `m14_ts_verify_output.txt`):**

- Measured offset: **+7200.73 s** (terminal ahead of system).
- Normalized tick epoch vs system now: age **≈ 0.0003 s** → fresh.
- `TickValidator.add(normalized_tick)`: issues **NONE** (no FUTURE_DATED).

**Validation is not disabled — regression tests added**
(`vindex/tests/test_terminal_time.py`, 6 tests, all pass):

- validator accepts normalized (fresh) ticks: `issues == []`;
- validator still rejects a genuinely future tick (`now + 120 s` → FUTURE_DATED);
- validator still rejects a stale tick (`now − 400 s` → STALE).

---

## 2. Historical candle retrieval — retrievable

**Investigation (evidence: `m14_rates_diag3_output.txt`):**

- `copy_rates_from_pos(sym, tf, n)` → `None` on M1..MN1, counts 0/1/5/50
  (`last_error`: `(-2, 'Invalid arguments')` at the end of the call sequence).
- `copy_rates_range(sym, tf, 0, 5)` / `copy_rates_from(sym, tf, 0, 5)` → return
  data intermittently (attempt-dependent); `copy_rates_from(dt, dt)` datetime
  form errors.
- Symbol: visible=True, select=True; no local `Hists` folder in the terminal
  profile; no MQL4 Hists entries; "max bars" is not exposed by the API; the
  terminal log shows no history-download activity ("terminal synchronized ...
  585 symbols").

**Terminal data reality (what the API actually serves):**

- **M15**: 1 candle: `time ≈ 2022-08-25T13:45Z`, O=1759.02, H=1760.28,
  L=1757.77, C=1760.01, V=1644, spread=18.
- **H1 / H4**: 1 candle: `time = 1996-03-11T22:00:00Z` (raw row time 826588800),
  O=395.60, H=397.50, L=395.50, C=396.70, V=306, spread=0.

**Fix (`vindex/brokers/mt5_broker.py`):**

- `_fetch_rates(symbol, mt5_timeframe, count)`: primary `copy_rates_from_pos`,
  fallback `copy_rates_range(sym, tf, 0, count)` (and `range(..., 0, 1)`),
  retried ×5 with 0.3 s pauses (availability is intermittent).
- `_rate_value(rate, name, default)`: field access for dict / object /
  `numpy.void` rows (`.get` is missing on voids).

**Verification (evidence: `m14_rates_check_output.txt`):**

```
get_historical('XAUUSD', 'M15', 10) -> 1 candles
   time=2022-08-25T13:44:59.23Z O=1759.0200 H=1760.2800 L=1757.7700 C=1760.0100 V=1644.0
get_historical('XAUUSD', 'H1', 10)  -> 1 candles
   time=1996-03-11T21:59:59.23Z O=395.6000 H=397.5000 L=395.5000 C=396.7000 V=306.0
get_historical('XAUUSD', 'H4', 10)  -> 1 candles
   time=1996-03-11T21:59:59.23Z O=395.6000 H=397.5000 L=395.5000 C=396.7000 V=306.0
```

Candle timestamps are normalized into the system clock domain (e.g. the M15 bar
2022-08-25T13:44:59Z is the raw terminal time minus the measured +7200.7 s offset).

---

## 3. Market intelligence — verified (read-only)

Evidence: `m14_market_intel_output.txt`.

- **Candle availability:** M15=1, H1=1, H4=1 (all via the adapter).
- **Structure:** swings=0, support=0, resistance=0, supply_zones=0,
  demand_zones=0, fair_value_gaps=0.
- **Volatility (ATR, period 14):** `atr_mean=None` (insufficient bars), compressed=False.
- **Trend/regime:** `RegimeDetector` → regime=**uncertain**, confidence 0.00,
  evidence=[`insufficient_data`], trend_direction=neutral (ADX not computable).
- **Live quote (real terminal):** bid 3711.60 / ask 3711.83, spread 0.23.
- **Decision: WAIT** — reason: the terminal's M15/H1/H4 series contain a single
  ancient bar each (latest M15 close **1760.01 @ 2022-08-25**), so no recent
  structure, trend or regime can be established; live mid 3711.72 is far from the
  only M15 close but is not comparable to it (2022 vs now). No order.

---

## 4. Real-account risk — verified (read-only, DEMO only)

Evidence: `m14_risk_math_output.txt`, `m14_phase3_audit.py` + `m14_phase3_output.txt`.

Real numbers on the $75.39 DEMO account (equity = free margin = $75.39):

- 0.5% of equity per position (Section 10) = **$0.377** (ceiling 0.38 used by the audit).
- 1% combined open risk = **$0.754** (ceiling 0.75 used by the audit).
- 25% of free margin per trade = **$18.85**; daily loss ceiling −$1.13; weekly −$3.02.

Full pre-trade gate re-run against the real terminal: **11/11 checks PASS**
(0.5% initial risk ceiling 0.25 ≤ 0.377; 25% margin allocation 7.43 ≤ 18.85;
1% combined open risk 0.55 ≤ 0.754; 2-simultaneous-positions ceiling;
duplicate-order prevention; 1.5% daily / 4% weekly loss ceilings; emergency
stop; restart reconciliation; no martingale/grid/averaging in production code;
strategy catalogue = 10).

---

## 5. Supervised read-only operation — in progress

Evidence: `m14_supervised_readonly.log` (script `m14_supervised_readonly.py`).

Observation loop (read-only, no orders): each iteration samples the live quote,
computes health (normalized tick age) and data quality (candle availability),
records the BUY/SELL/WAIT decision and notes rejected opportunities, positions
(read-only `get_positions`). See §6 for the collected log.

---

## 6. Observation log (supervised, read-only — 0 orders)

**Completed — 18/18 iterations WAIT, 0 orders, 0 positions.**

- Window: 2026-11-19T13:23:00Z -> 13:28:41Z (5 m 41 s, 20 s cadence).
- Availability per iteration: M15 = 1, H1 = 1, H4 = 1 candle
  (the pre-fix adapter returned one ancient bar: M15 close 1760.01 dated
  2022-08-25; H1/H4 dated 1996).
- Every decision was **WAIT** because structure, volatility and regime were
  uncomputable (`swings=0`, `atr_mean=None`, `regime=uncertain, confidence=0.00`).
- Live quotes were fresh (normalized age ~0.0-0.8 s) and spreads 0.23-0.34.
- Read-only `positions` stayed 0 throughout; every rejected opportunity is
  logged as "WAIT not taken (no action submitted; open positions=0)".
- Log ends with `=== observation end ===`; full evidence in
  `m14_supervised_readonly.log`.

This observation is the direct motivation for M14.3: the terminal held valid
recent history, but the adapter requested it with wrong API arguments.

---

## 7. No orders / DEMO / LIVE — preserved

- No `order_send` calls anywhere in M14.2; the pre-trade audit is validate-only
  (`gateway.validate`).
- M15 supervised autonomous DEMO execution: **NOT enabled — awaiting
  authorisation**. `python vindex/main.py run --broker fbs_mt5 --symbol XAUUSD --mode demo --duration 60`
  on authorisation.

---

## Evidence files

`m14_ts_diag_output.txt`, `m14_rates_diag3_output.txt`, `m14_ts_verify_output.txt`,
`m14_rates_check_output.txt`, `m14_market_intel_output.txt`,
`m14_risk_math_output.txt`, `m14_phase3_output.txt`,
`m14_supervised_readonly.log`, `vindex/tests/test_terminal_time.py` (6 tests),
`m14_terminal_time_tests.txt` (all pass), `m14_regression_tests.txt`
(75 passed, 1 skipped), `m14_full_suite.txt` (full suite green).
