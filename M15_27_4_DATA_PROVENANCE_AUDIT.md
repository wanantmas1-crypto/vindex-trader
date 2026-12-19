# M15.27.4 — Data Provenance Audit

## Status: PARTIAL

## Implemented
- Runtime snapshot/API components include: `source`, `status`, `timestamp`/`last_update`, `data_age_seconds`, `snapshot_id`, `error` (where applicable).
- Dashboard chart meta: Source, Status, Age, Last update.
- Data Provenance panel: account, tick (bid/ask/spread), chart (status/src/age/tf), positions count, system MT5/workers/API.
- WS messages include snapshot_id and component metadata.

## Required field coverage

| Field group | Provenance visible | Status |
|---|---|---|
| Account balance/equity/free/used margin/margin level | Panel + API fields | PARTIAL (not per-field inline tooltip) |
| Account identity/broker/mode | Partially in account strip and API | PARTIAL |
| XAUUSD bid/ask/spread | Panel + chart/tick data | PARTIAL |
| Market status/tick age | Chart meta + panel | PASS |
| Chart timeframe/candle values/timestamps | Chart meta + TF selector + candle display | PARTIAL |
| Open positions and fields | Positions panel; empty state | PARTIAL (no per-position provenance tooltip) |
| Trading/performance stats | Tables show data; provenance not per-stat | PARTIAL |
| Worker/API/MT5 state | Panel + health | PARTIAL |

## Gaps
- Not every displayed value has inline tooltip with source/status/timestamp/age/snapshot_id/error.
- Derived values not explicitly labeled as derived.
- Need compact per-field provenance affordance without clutter.