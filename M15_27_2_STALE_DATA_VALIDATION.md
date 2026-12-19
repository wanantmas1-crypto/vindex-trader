# M15.27.2 — Stale/Disconnected Data Validation

## Status: PARTIAL

| Scenario | Result | Evidence | Notes |
|---|---|---|---|
| A. MT5 connected, market active | **BLOCKED** | Market closed weekend | Cannot verify live ticks moving |
| B. MT5 connected, market closed | **PASS** | `/api/health` market_data MARKET_CLOSED; tick status MARKET_CLOSED; chart status MARKET_CLOSED; age increasing | No false LIVE status |
| C. WS disconnected while MT5 connected | **PASS/PARTIAL** | Killed standalone WS: browser showed Reconnecting/WS Disconnected; MT5 REST still 200; WS recovered after restart | UI overwrite bug found/fixed |
| D. MT5 terminal unavailable | **NOT TESTED** | - | Would risk disrupting environment; not executed |
| E. Account info unavailable | **NOT TESTED** | - | Not simulated safely against live runtime |
| F. XAUUSD symbol unavailable | **NOT TESTED** | - | Not executed |
| G. Historical candle request returns no data | **PARTIAL** | Code returns UNAVAILABLE/empty candles with status; not browser-tested as forced condition | Needs controlled mock/integration test |
| H. API timeout | **NOT TESTED** | - | Not executed |
| I. Stale cached snapshot | **PARTIAL** | Market-closed tick age increases; status MARKET_CLOSED; no fabricated live values seen | Full stale-cache injection not tested |
| J. Background worker failure | **NOT TESTED** | - | Not executed |

## Findings
- `data_age_seconds` and `status` now exposed in key endpoints. Good.
- UI polling previously overwrote WS disconnect status due to missing `is_connected` in account payload - fixed in JS.
- No fabricated replacement values observed.