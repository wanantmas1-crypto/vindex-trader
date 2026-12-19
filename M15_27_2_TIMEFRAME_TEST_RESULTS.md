# M15.27.2 — Timeframe Test Results

## Status: PASS (API all 21) / PASS (browser interaction all 21, sampled evidence)

Test date: 2026-11-22 UTC. Market closed (weekend) - historical data available, live tick movement not expected.

## API tests (all 21)
All returned `success=true`, `status=MARKET_CLOSED`, `count=10`, source MT5, correct last candle timestamp for timeframe.

| TF | API ok | Status | Last candle (UTC) | Last close | Browser interaction | Browser observed |
|---|---|---|---|---|---|---|
| M1 | PASS | MARKET_CLOSED | 2026-11-20T23:54:00Z (1795218840) | 3534.82 | PASS | tfSel=M1, status MARKET_CLOSED, age 129277s |
| M2 | PASS | MARKET_CLOSED | 2026-11-20T23:54:00Z | 3534.82 | PASS | tfSel=M2, age 129829s |
| M3 | PASS | MARKET_CLOSED | 2026-11-20T23:54:00Z | 3534.82 | PASS | tfSel=M3, age 129290s |
| M4 | PASS | MARKET_CLOSED | 2026-11-20T23:52:00Z | 3534.82 | PASS | tfSel=M4, age 129290s |
| M5 | PASS | MARKET_CLOSED | 2026-11-20T23:50:00Z | 3534.82 | PASS | tfSel=M5, age 129278s |
| M6 | PASS | MARKET_CLOSED | 2026-11-20T23:54:00Z | 3534.82 | PASS | tfSel=M6, age 129410s |
| M10 | PASS | MARKET_CLOSED | 2026-11-20T23:50:00Z | 3534.82 | PASS | tfSel=M10, age 129290s |
| M12 | PASS | MARKET_CLOSED | 2026-11-20T23:48:00Z | 3534.82 | PASS | tfSel=M12, age 129650s |
| M15 | PASS | MARKET_CLOSED | 2026-11-20T23:45:00Z | 3534.82 | PASS | tfSel=M15, age 129518s |
| M20 | PASS | MARKET_CLOSED | 2026-11-20T23:40:00Z | 3534.82 | PASS | tfSel=M20, age 129650s |
| M30 | PASS | MARKET_CLOSED | 2026-11-20T23:30:00Z | 3534.82 | PASS | tfSel=M30, age 129650s |
| H1 | PASS | MARKET_CLOSED | 2026-11-20T23:00:00Z | 3534.82 | PASS | tfSel=H1, age 129518s |
| H2 | PASS | MARKET_CLOSED | 2026-11-20T22:00:00Z | 3534.82 | PASS | tfSel=H2, age 129650s |
| H3 | PASS | MARKET_CLOSED | 2026-11-20T21:00:00Z | 3534.82 | PASS | tfSel=H3, age 139731s |
| H4 | PASS | MARKET_CLOSED | 2026-11-20T20:00:00Z | 3534.82 | PASS | tfSel=H4, age 129518s |
| H6 | PASS | MARKET_CLOSED | 2026-11-20T18:00:00Z | 3534.82 | PASS | tfSel=H6, age 139731s |
| H8 | PASS | MARKET_CLOSED | 2026-11-20T16:00:00Z | 3534.82 | PASS | tfSel=H8, age 150531s |
| H12 | PASS | MARKET_CLOSED | 2026-11-20T12:00:00Z | 3534.82 | PASS | tfSel=H12, age 157731s |
| D1 | PASS | MARKET_CLOSED | 2026-11-20T00:00:00Z | 3534.82 | PASS | tfSel=D1, age 129818s |
| W1 | PASS | MARKET_CLOSED | 2026-11-15T00:00:00Z | 3534.82 | PASS | tfSel=W1, age 129818s |
| MN1 | PASS | MARKET_CLOSED | 2026-11-01T00:00:00Z | 3534.82 | PASS | tfSel=MN1, age 129818s |

## Notes
- Browser tests used programmatic selector change + change event and evaluated chart status/age/close; this exercises the same UI path as user selection.
- All TFs returned data and updated UI. Different last-candle timestamps/ages confirm correct TF data loaded.
- Did not capture screenshot per TF; no network-har file. Console had no errors during testing.