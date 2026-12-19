# M15.29 — Session Calendar Validation

## Status: PARTIAL

## Validated
Quick sanity check (`test_session_engine_quick.py`) using `zoneinfo`:
- 2026-07-01T13:30:00Z (summer): `london_ny_overlap`, London 14:30, NY 09:30, overlap=True
- 2026-01-15T13:30:00Z (winter): `london_ny_overlap`, London 13:30, NY 08:30, overlap=True
- 2026-07-01T07:30:00Z: `london`, London 08:30, NY 03:30
- 2026-01-15T07:30:00Z: `asian`, London 07:30, NY 02:30

This confirms DST-aware local conversion works for the tested cases.

## Not Validated / FAILED criteria
- London/NY DST transition days (spring/fall clock changes) - not fully tested.
- Broker server timezone changes - not implemented.
- Weekend/holiday/market closure calendar from MT5 - not implemented.
- Broker rollover periods - not implemented.
- Session transitions across all boundaries for a full year - not tested.
- Acceptance criterion 1 is **PARTIAL**.