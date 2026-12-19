# M15.30 — DST and Timezone Tests

## Status: PARTIAL

## Executed
`test_m15_30_dst2.py` (weekdays around 2026 DST transitions) - PASS:

| UTC | Expected behavior | Result | London | NY | Overlap |
|---|---|---|---|---|---|
| 2026-03-06 13:30Z | before US spring DST | london_ny_overlap | 13:30 | 08:30 | True |
| 2026-03-09 13:30Z | after US spring DST | london_ny_overlap | 13:30 | 09:30 | True |
| 2026-03-27 07:30Z | before UK spring DST | asian | 07:30 | 03:30 | False |
| 2026-03-30 07:30Z | after UK spring DST | london | 08:30 | 03:30 | False |
| 2026-10-23 07:30Z | before UK autumn DST | london | 08:30 | 03:30 | False |
| 2026-10-26 07:30Z | after UK autumn DST | asian | 07:30 | 03:30 | False |
| 2026-10-30 13:30Z | before US autumn DST | london_ny_overlap | 13:30 | 09:30 | True |
| 2026-11-02 13:30Z | after US autumn DST | london_ny_overlap | 13:30 | 08:30 | True |

## Not Executed / Missing
- Actual DST transition-day/hour boundary tests (exact clock-change hours).
- Broker server timezone/MT5 timestamp semantics validation.
- Holidays/early closures/weekend open-close boundaries.
- Missing/ambiguous timestamp handling tests.
- Full-year session boundary validation.
- Broker trading availability vs session classification tests.

Acceptance criterion 1: **PARTIAL**.