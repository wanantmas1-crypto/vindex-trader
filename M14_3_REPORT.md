# M14.3 — Historical Market Data Recovery and Reliability Engineering

**Status**: **CONDITIONAL PASS** — all market-data and intelligence targets met; M15
remains **NOT AUTHORISED** pending explanation of external DEMO account activity.
**Date**: 2026-11-19
**Mode**: READ-ONLY MT5. No orders were submitted, modified or closed by this
work. No LIVE trading. No leverage or account-setting changes. No risk ceiling
was weakened.

---

## 1. Executive summary and acceptance matrix

The M14.3 root cause was **not** a lack of broker history. It was a set of wrong
MetaTrader 5 API arguments in the adapter: an integer candle count was passed
where MT5 expects a date, and the range request was expressed in system-UTC
while MT5 compares dates in the terminal's server-clock domain. The terminal
returned the oldest available bar instead of recent history.

Once corrected, the FBS DEMO terminal returned fresh, continuous XAUUSD history
for every required timeframe. The mandatory data-quality gate opened, ATR and
market structure became computable, regime detection produced evidence-based
results, and the strategy layer correctly returned **WAIT** rather than forcing
a trade.

| # | Acceptance target | Result | Verdict |
|---|-------------------|--------|---------|
| 1 | M15 history >= 500 candles | 500 completed candles | **PASS** |
| 2 | H1 history >= 300 candles | 300 completed candles | **PASS** |
| 3 | H4 history >= 150 candles | 150 completed candles | **PASS** |
| 4 | Recent, correctly timestamped data | +7200.84 s terminal offset measured; newest completed M15 16:30 UTC; independent alignment confirms | **PASS** |
| 5 | Validated continuity | 0 missing periods, 0 duplicates, 0 out-of-order, 0 OHLC violations on all three timeframes | **PASS** |
| 6 | ATR / volatility computable | ATR mean 8.44 / 17.18 / 32.43 (M15/H1/H4) | **PASS** |
| 7 | Evidence-based regime | Breakout-bearish, confidence 1.00, on all three timeframes; MTF aligned bearish | **PASS** |
| 8 | Risk controls passing | 11/11 checks PASS at current equity 67.84 USD and leverage 200 | **PASS** |
| 9 | Orders still gated | 0 orders by this session; strategies WAIT; 0 positions; 0 pending orders | **PASS** (external deals flagged, §10) |
| 10 | Report and stop before M15 | This report; M15 not started | **PASS** |

**Overall**: technical M14.3 objectives are met. However, two XAUUSD deals and a
leverage change appeared on the DEMO account from **outside this session**. They
are documented in §10 and must be explained before M15 authorisation.

---

## 2. Environment, storage, and provider reconciliation

### 2.1 Execution environment

- Host: local Windows 11 (build 26200), 4 x Intel Core i5-4210U, 7 GB RAM,
  hostname `phoner`, system timezone `E. Africa Standard Time` (UTC+3).
- Shell: PowerShell; Python and pytest operate normally.
- MetaTrader 5 terminal: build 6325, `C:\Program Files\MetaTrader 5`, data path
  `C:\Users\user\AppData\Roaming\MetaQuotes\Terminal\D0E8209F77C8CF37AD8BF550E51FF075`.
- Project size: ~2.1 MB. Project is not a Git repository; changes are on disk.

### 2.2 Disk exhaustion — reproduced locally, then recovered

During the first complete pytest run this host genuinely reached **0 bytes free**:

```
Program 'python.exe' failed to run: There is not enough space on the disk.
... failed to write output file: There is not enough space on the disk. (os error 112)
```

Recovery removed only disposable data:

- `%TEMP%\pytest-of-user` (8.1 MB),
- stale `%TEMP%\m14_audit_*` directories,
- `%TEMP%` files older than one day.

No project source, report, database, VirtualBox VM, ISO, model or user document
was deleted. Free space moved from 0 to 152.7 MB immediately and reached
**~7.6 GB** by the end of the run (additional space was released by the OS/other
processes). Final free space: **7.6 GB of 237 GB**.

The dominant consumers are user data, not the project: VirtualBox VDI ~29.9 GB,
Windows ISOs ~9.6 GB, Ollama models ~7 GB, archives ~14 GB. Any further storage
expansion should target those with explicit user approval.

### 2.3 The `VM_DISK_SPACE_INSUFFICIENT` report is a different environment

The earlier `VM_DISK_SPACE_INSUFFICIENT` / unavailable `mcp__workspace__bash`
failure belongs to a separate isolated Linux workspace and MCP tool. That tool
does not exist in this session, and no cloud VM is attached here. The symptom
(disk exhaustion) is real and independently occurred on this host, but the
environment is **not the same**, and expanding this host's C: drive would not
expand a cloud workspace volume.

**Provider identification**:

- This session: **OpenCode**, running locally; model provider `opencode`, model
  `deepseek-v4.1-flash-free`.
- MetaTrader's built-in assistant configured on this machine:
  **MQL5.community**, model **MQL5 Lite**, endpoint `https://api.inferdeck.net`.
- The cloud coding agent that reported the VM error cannot be identified from
  this machine. Its provider/workspace ID must be read from that agent's own
  settings or vendor console. Guessing would be unsafe.

---

## 3. Root cause and corrective design

### 3.1 Root cause

The old adapter called MT5 with malformed arguments:

```python
copy_rates_from_pos(symbol, timeframe, count)          # missing start_pos
copy_rates_range(symbol, timeframe, 0, count)          # 1970-01-01 -> 1970-01-01
```

MT5 interpreted the integers as epoch dates and returned the **oldest**
available bar. That produced exactly one candle per timeframe:

- M15: 1 candle, 2022-08-25, close 1760.01
- H1/H4: 1 candle, 1996-03-12, close 396.70

A second defect cut the newest data off: the range end was system-UTC, while
MT5 compares date arguments against bar epochs in the terminal's server clock,
which runs **+7200 s** ahead. The request therefore stopped about two hours
before the genuine present.

### 3.2 Correct API signatures

```python
copy_rates_from_pos(symbol, timeframe, start_pos, count)   # 0 = latest
copy_rates_from(symbol, timeframe, date_from, count)
copy_rates_range(symbol, timeframe, date_from, date_to)
copy_ticks_from(symbol, date_from, count, flags)
copy_ticks_range(symbol, date_from, date_to, flags)
```

### 3.3 Retrieval pipeline (implemented)

1. Measure the terminal clock offset from a live tick.
2. Convert the UTC request window into the terminal clock domain:
   `server_now = now_utc + offset`.
3. Request `count + 1` bars (the extra bar covers the still-forming candle).
4. Try `copy_rates_range` first, then `copy_rates_from_pos`, then
   `copy_rates_from`; three attempts each with bounded retries.
5. Reject raw epochs above `now + offset + 300 s` before normalization.
6. Normalize with `TerminalClock.normalize_candle` (offset rounded to the
   nearest minute to preserve timeframe alignment).
7. Deduplicate, reject invalid OHLC, sort chronologically, keep the newest rows.
8. **Drop the currently forming bar** — only completed candles enter analysis.
9. Evaluate the per-timeframe quality gate; insufficient, stale, future-dated,
   gapped, duplicate, unordered or OHLC-invalid data forces WAIT.

Live proof of the corrected calls remains in `m14_14_3_diag3_output.txt`:
`copy_rates_range` over 90 days returned 17,507 M5 / 5,878 M15 / 1,470 H1 /
384 H4 bars.

---

## 4. Timestamp calibration and completed-bar policy

- Measured terminal offset: **+7200.84 s** (server clock GMT+2, host local GMT+3).
- Live raw tick epoch `1795114137.68` normalized to `1795106936.84` UTC; normalized
  tick age **0.0003 s**; bid/ask 3690.29 / 3690.52; spread 0.23; no tick issues.
- `TerminalClock.normalize_candle` rounds the offset to the nearest minute, so
  M15/H1/H4 boundaries stay on the broker grid instead of drifting by 0.84 s.
- The newest broker row is the **forming** bar. It is now excluded:
  a bar is retained only when `open_time + timeframe_step <= now`.
  This is why the verified newest bars are 16:30 M15, 15:00 H1 and 10:00 H4
  rather than the then-forming 16:45 / 16:00 / 14:00 bars.
- Regression tests cover exclusion of the forming bar and inclusion of a bar
  that closes exactly at `now` (`test_mt5_history.py`).

Independent confirmation of the offset is in §7: the correct alignment yields a
0.9986 return correlation with COMEX gold; shifting by ±2 h collapses it to
-0.15 / -0.04.

---

## 5. Live historical retrieval and data-quality results

Run: 2026-11-19T16:48:56Z (19:48:56 local), read-only, against login 106729590
(FBS-Demo, trade_mode 0). Evidence: `m14_3_verify_output.txt`.

| Timeframe | Requested | Returned | First (UTC) | Last completed (UTC) | Last close | Age at run | Quality |
|-----------|-----------|----------|-------------|----------------------|------------|------------|---------|
| M15 | 500 | **500** | 2026-11-12 06:45 | 2026-11-19 16:30 | 3688.50 | 1,136.9 s | **OK** |
| H1 | 300 | **300** | 2026-11-02 15:00 | 2026-11-19 15:00 | 3672.70 | 6,536.9 s | **OK** |
| H4 | 150 | **150** | 2026-10-15 14:00 | 2026-11-19 10:00 | 3714.32 | 24,536.9 s | **OK** |

*Age is measured from the bar's open time. A completed bar closes one timeframe
step later, so the newest data is younger by 15 min (M15), 1 h (H1) or 4 h (H4).
The forming bar after each of these was excluded.*

Per-timeframe quality details (all three):

```
min_candles met: yes          available = requested
missing_periods: 0            duplicates: 0
out_of_order: 0               ohlc_violations: 0
quality_reasons: []
```

Grid/continuity:

- M15 and H1 are UTC-boundary aligned (`utc_boundary_aligned: true`).
- H4 is grid-aligned but not UTC-modular (`false`) because FBS anchors H4 bars to
  server session boundaries (02:00/06:00/10:00/14:00/18:00/22:00 UTC). This is
  expected broker behaviour, not a gap.
- The mandatory gate: `analysis_ready(...) -> {"open": true, "reasons": []}`.

---

## 6. Market intelligence and decisions on validated data

Every result below is computed from the completed-bar series in §5. Evidence:
`m14_3_verify_output.txt`.

| Metric | M15 | H1 | H4 |
|--------|-----|----|----|
| Swing points | 135 | 70 | 33 |
| Support / resistance levels | 67 / 67 | 35 / 35 | 14 / 19 |
| Supply / demand zones | 52 / 52 | 28 / 27 | 13 / 14 |
| Fair value gaps | 127 | 64 | 31 |
| ATR mean | 8.4384 | 17.1847 | 32.4344 |
| ATR max | 13.4822 | 23.5537 | 41.0804 |
| Volatility compressed | No | No | No |
| Regime | Breakout | Breakout | Breakout |
| Regime confidence | 1.00 | 1.00 | 1.00 |
| Regime evidence | weak_trend_bearish, breakout_bearish | weak_trend_bearish, breakout_bearish, change_of_character_bearish | strong_trend_bearish, breakout_bearish |

Multi-timeframe alignment:

```json
{"aligned": true, "directions": {"M15": "bearish", "H1": "bearish", "H4": "bearish"}}
```

Strategy decisions (no trade forced):

| Timeframe | Decision | Reason | Hypotheses | Best strategy | Confidence |
|-----------|----------|--------|------------|---------------|------------|
| M15 | **WAIT** | best opportunity below thresholds (confidence 0.60, score 0.30) | 2 | multi_timeframe_confirmation | 0.60 |
| H1 | **WAIT** | best opportunity below thresholds (confidence 0.60, score 0.30) | 1 | multi_timeframe_confirmation | 0.60 |

WAIT is the correct outcome: directional evidence is bearish and aligned, but
the ranked opportunity does not meet the entry threshold. No order was created.

---

## 7. Independent market-data cross-check

Purpose: corroborate timestamps and price basis **without mixing feeds**.
Evidence: `m14_3_independent_output.txt`.

Source: Yahoo Finance COMEX gold futures `GC=F`, 15-minute bars, 1-day range.
This is a **different instrument** from spot XAUUSD, may be delayed, and is used
for verification only. It is never passed to VINDEX strategies or execution.

| Alignment shift | Overlap | Mean absolute diff | Mean diff % | Return correlation | Last diff % |
|-----------------|---------|--------------------|-------------|--------------------|-------------|
| **0 s (correct)** | **47** | **$1.123** | **0.030%** | **0.99858** | **-0.024%** |
| -7,200 s | 39 | $11.240 | 0.302% | -0.14928 | -0.660% |
| +7,200 s | 47 | $11.120 | 0.300% | -0.04313 | +0.592% |

The correct alignment produces near-perfect return correlation and a $1.12 mean
basis difference (futures vs spot). Both wrong shifts destroy the correlation.
This independently confirms that the +7200 s normalization is correct, not an
arbitrary adjustment.

Licensing/reliability: Yahoo's endpoint is suitable for personal, non-commercial
verification only; it is not a licensed execution feed and offers no SLA. No
production dependency was introduced.

---

## 8. Tick fallback and the mandatory quality gate

- The mandatory gate is enforced in `DataManager.analysis_ready` and in the
  autonomous loop. A closed gate forces WAIT; it cannot be bypassed by strategy
  confidence.
- Tick-to-candle reconstruction is implemented and tested but **disabled by
  default**.
- MT5 tick history is still unavailable through the API on this terminal:
  `copy_ticks_from` / `copy_ticks_range` return `None` with
  `(-1, 'Terminal: Call failed')`. Tick files exist on disk
  (`...\bases\FBS-Demo\ticks\XAUUSD\202610.tkc`, `202611.tkc`) but cannot be read
  through the supported API.
- Because genuine ticks cannot be retrieved, reconstruction accuracy cannot be
  independently validated; activating it would violate the no-fabrication rule.
  It remains off and is not needed: broker candles now satisfy every timeframe.
- No historical data was fabricated, synthesized, back-filled from another feed,
  or timestamp-shifted to look recent.

---

## 9. Regression, performance, and risk controls

### 9.1 Test suite

Final machine-readable result (`M14_3_junit.xml`,
`m14_3_full_suite_junit.txt`):

```
collected: 337
passed:    336
skipped:     1   (MT5-unavailable fail-safe test; terminal is connected)
failed:      0
errors:      0
duration:   27.9 s
exit code:   0
```

Focused M14.3 rerun after the completed-bar change: **43 passed, exit 0**
(`m14_3_focused_tests2.txt`).

New regression coverage in this milestone includes:

- exact API argument order and UTC-aware boundaries;
- terminal-clock-domain request window (+7200 s);
- retries and fallback ordering;
- duplicate/OHLC/unordered cleaning without rewriting old epochs;
- forming-bar exclusion and exact-close inclusion;
- count preservation when the forming bar is dropped;
- per-timeframe quality thresholds and mandatory WAIT gate;
- tick reconstruction accuracy and incomplete-bucket rejection.

### 9.2 Performance regression fixed

The synthetic demo broker generated every simulated tick for history backfill:
300 H1 bars x 3,600 steps produced ~1.08 million random prices per call. This
pushed the 5-second autonomous shutdown test over its limit under load. The
simulator now samples at most 60 intrabar prices per candle. The shutdown suite
passes 9/9 in 8.6 s, and the full suite is green. No test timeout was loosened.

### 9.3 Risk audit at the current account state

Re-run read-only after the account changed (`m14_3_risk_audit_output.txt`):

```
equity 67.84 USD, free margin 67.84 USD, leverage 200
PASS 0.5% initial risk        0.25 vs ceiling 0.34
PASS 25% margin allocation    7.38 vs ceiling 16.96
PASS 1% combined open risk    0.52 vs ceiling 0.68
PASS max 2 simultaneous positions
PASS duplicate-order prevention
PASS 1.5% daily loss ceiling
PASS 4% weekly loss ceiling
PASS emergency stop
PASS restart reconciliation
PASS no martingale/grid/averaging in production code
PASS strategy catalogue (10 strategies)
Total: 11/11 checks passed
```

All Section 10 ceilings remain intact. No setting, leverage or account
configuration was changed by this session.

---

## 10. Safety, external account activity, and M15 gate

### 10.1 What this session did

- 0 orders submitted, modified or closed.
- 0 positions and 0 pending orders at the end of every verification run.
- No LIVE trading; account remains DEMO (login 106729590, FBS-Demo, trade_mode 0).
- No leverage, margin, password or terminal-setting change.
- No order path exists in the M14.3 verification scripts; they only call
  read-only account/history APIs.

### 10.2 External account activity — MUST BE EXPLAINED

Two XAUUSD deals and a leverage change appeared on the DEMO account today,
outside this session:

| Event | Server time (GMT+2) | True UTC | Detail |
|-------|---------------------|----------|--------|
| Sell entry | 16:13:02 | **14:13:02** | 0.01 XAUUSD at 3708.10; order 2158329454; deal 1919042020 |
| Buy close (SL) | 16:31:13 | **14:31:13** | 0.01 XAUUSD at 3715.65; order 2158386208; deal 1919095753; profit **-7.55 USD** |

Terminal journal (local GMT+3) records them at 17:13:02 and 17:31:12. Effects:

- Balance/equity: **75.39 -> 67.84 USD** (loss exactly -7.55).
- Leverage: **1000 -> 200** since the M14.2 audit.
- `magic = 0`; comments empty and `[sl 3715.65]`; no Expert Advisor log entry;
  no text trace beyond the terminal journal's Trades lines.
- Trade risk was $7.55 on ~$75 equity, about **10-11% of equity** and roughly
  **20x the 0.5% ceiling ($0.34-0.38)**. No VINDEX risk-approved order could
  have this size/stop. This is strong evidence the deals bypassed VINDEX.
- Timeline: the M14.2 observation ended 13:28:41 UTC, ~44 minutes before the
  entry. M14.3 scripts are read-only and were not placing orders.
- The terminal exposes an **MCP server on 127.0.0.1:22346**, and
  `config/assistant.ini` shows the built-in **MQL5.community / MQL5 Lite**
  assistant with **PermissionsTrade=1**. API credentials are stored there in
  plaintext (redacted here). A manual terminal/mobile order, the built-in
  assistant, or an MCP client are all possible sources; the logs cannot
  distinguish them.

**Conclusion**: the deals were **not placed by M14.3 or VINDEX risk-approved
execution**, but they are unexplained external activity on the trading account.
Until the user confirms their origin, the account must be treated as having an
untrusted order path.

### 10.3 Required actions before M15

1. Confirm whether the 14:13 UTC sell was placed manually or by another agent.
2. If unrecognised: disable the MetaTrader assistant/MCP trading permission,
   rotate the MCP API keys, change the DEMO password, and review terminal
   access.
3. Re-confirm leverage and equity after securing the account.
4. Keep the market-data quality gate and all Section 10 ceilings unchanged.
5. Only then consider a supervised M15 DEMO session.

### 10.4 M15 status

**M15 is NOT authorised and was not started.** No autonomous DEMO execution
occurred. This work stops here, as instructed, and awaits explicit
authorisation.

---

## Appendix: Evidence index

| File | Contents |
|------|----------|
| `m14_14_3_diag3_output.txt` | Correct-signature API proof; 90-day counts (M5 17,507 / M15 5,878 / H1 1,470 / H4 384) |
| `m14_3_verify_output.txt` | Live 500/300/150 retrieval, quality reports, intelligence, decisions, account state |
| `m14_3_independent_output.txt` | Yahoo `GC=F` alignment and correlation |
| `M14_3_junit.xml`, `m14_3_full_suite_junit.txt` | 337 collected / 336 passed / 1 skipped / 0 failed |
| `m14_3_focused_tests2.txt` | 43 focused tests passed after completed-bar fix |
| `m14_3_risk_audit_output.txt` | 11/11 risk checks at 67.84 USD / leverage 200 |
| `m14_3_shutdown_test.txt` | Shutdown suite 9/9 in 8.6 s |
| `m14_supervised_readonly.log` | M14.2 18/18 WAIT observation (13:23:00-13:28:41 UTC) |
| `M14_2_REPORT.md` §6 | Observation summary appended |
| `vindex/brokers/mt5_broker.py` | Correct signatures, clock-domain range, retries, cleaning, plausibility, completed-only filter |
| `vindex/market/data_quality.py` | Per-timeframe requirements and quality report |
| `vindex/market/tick_reconstruction.py` | Disabled tick fallback |
| `vindex/tests/test_mt5_history.py` | API-argument, retry, cleaning and completed-bar tests |
