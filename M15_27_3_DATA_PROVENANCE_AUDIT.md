# M15.27.3 — Data Provenance Audit

## Status: PARTIAL

## Implemented
- API provenance fields added/exposed: `source`, `status`, `timestamp`, `last_update`, `data_age_seconds` on account/tick/candles/positions/health/runtime snapshot.
- Chart meta in UI shows: Source, Status, Age, Last update.
- Added "Data Provenance" panel in dashboard (`web/index.html`, `web/dashboard.js`) populated from `/api/runtime/snapshot`.
- Browser verified: provenance panel showed real values (Account CONNECTED src=MT5 age=1s; Tick MARKET_CLOSED bid/ask/spread age; Chart MARKET_CLOSED tf=M15; Positions count=0; System MT5/workers/API status).

## Gaps
| Required field | Source shown | Last update | Age | Status | Notes |
|---|---:|---:|---:|---:|---|
| Account balance/equity/margin/level | partial | panel only | panel only | panel only | No per-field tooltip in account strip |
| Market bid/ask/spread/tick time | panel | panel | panel | panel | Not inline on each value |
| Positions volume/entry/SL/TP/floating P/L | panel count only | partial | partial | partial | No per-position provenance tooltip |
| Chart historical source/tf/last candle/data age | yes | yes | yes | yes | Chart meta covers most; provenance panel duplicates |
| System MT5/API/WS/workers | panel | partial | partial | yes | Compact, not full per-component detail |

## Verdict
Provenance is **accessible and real** via chart meta + provenance panel, but not complete inline per-field coverage as requested. PARTIAL.