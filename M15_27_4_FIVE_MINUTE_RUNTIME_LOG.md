# M15.27.4 — Five-Minute Runtime Log

## Status: PASS (API/WS/health/workers continuous) / PARTIAL (browser per-checkpoint not fully captured)

## Method
- Fresh continuous monitor after M15.27.4 WS refactor: `_m15274_5min_monitor.py`
- Raw: `M15_27_4_5MIN_RAW.jsonl`
- 7 checkpoints T+0..T+300, 2026-11-22T15:27:32Z - 15:32:32Z
- Browser captures: T+0 and T+end clean (0 console errors, 0 failed requests). Mid-checkpoints not reliably captured due tool timing limitation.

## Checkpoints (real)

| Checkpoint | Time UTC | Backend | MT5 | Account status | Account age s | Tick status | Tick age s | Bid/Ask | WS port | WS health | Workers | Snapshot conn | Errors |
|---|---|---|---|---|---:|---|---:|---|---|---|---|---|---|
| T+0 | 15:27:32.398664Z | STALE | CONNECTED | CONNECTED | 0.27 | MARKET_CLOSED | 142353.51 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+30 | 15:28:02.398301Z | STALE | CONNECTED | CONNECTED | 0.11 | MARKET_CLOSED | 142383.44 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+60 | 15:28:32.398425Z | STALE | CONNECTED | CONNECTED | 1.98 | MARKET_CLOSED | 142413.41 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+120 | 15:29:32.398703Z | STALE | CONNECTED | CONNECTED | 1.76 | MARKET_CLOSED | 142473.41 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+180 | 15:30:32.398260Z | STALE | CONNECTED | CONNECTED | 1.58 | MARKET_CLOSED | 142533.41 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+240 | 15:31:32.398528Z | STALE | CONNECTED | CONNECTED | 1.43 | MARKET_CLOSED | 142593.41 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+300 | 15:32:32.398798Z | STALE | CONNECTED | CONNECTED | 1.31 | MARKET_CLOSED | 142653.42 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |

## Browser evidence
- T+0: status Live, API Online, chart MARKET_CLOSED, close 3534.82, prov CONNECTED, lastEvt account_update, 0 console errors, 0 failed requests.
- T+end: status Live, API Online, chart MARKET_CLOSED, close 3534.82, prov CONNECTED, 0 console errors, 0 failed requests.
- Limitation: per-checkpoint browser console/network/chart not captured at T+30..T+240.