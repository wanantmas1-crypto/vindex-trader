# M15.27.3 — Five-Minute Runtime Log

## Status: PASS (API/health/WS/workers continuous) / PARTIAL (browser per-checkpoint capture not automated)

## Method
- Real continuous monitor script: `_m15273_5min_monitor.py`
- Target: `http://127.0.0.1:8097` + `ws://localhost:8098` port check
- Duration: 300 seconds, checkpoints T+0/T+30/T+60/T+120/T+180/T+240/T+300
- Raw output: `M15_27_3_5MIN_RAW.jsonl`
- Market: weekend closed (no new ticks expected); tick age should increase.

## Checkpoints (real)

| Checkpoint | Time UTC | Backend | MT5 | Account status | Account last_update | Account age s | Tick status | Tick ts | Tick age s | Bid/Ask | WS port | WS health | Workers | Snapshot conn | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T+0 | 2026-11-22T13:04:43.531864Z | STALE | CONNECTED | CONNECTED | 13:04:42.652806Z | 1.02 | MARKET_CLOSED | 2026-11-20T23:54:59Z | 133784.66 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+30 | 2026-11-22T13:05:13.532076Z | STALE | CONNECTED | CONNECTED | 13:05:13.128288Z | 0.43 | MARKET_CLOSED | 2026-11-20T23:54:59Z | 133814.55 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+60 | 2026-11-22T13:05:43.532574Z | STALE | CONNECTED | CONNECTED | 13:05:43.231082Z | 0.34 | MARKET_CLOSED | 2026-11-20T23:54:59Z | 133844.56 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+120 | 2026-11-22T13:06:43.532419Z | STALE | CONNECTED | CONNECTED | 13:06:43.430209Z | 0.14 | MARKET_CLOSED | 2026-11-20T23:54:59Z | 133904.55 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+180 | 2026-11-22T13:07:43.532488Z | STALE | CONNECTED | CONNECTED | 13:07:41.611721Z | 1.97 | MARKET_CLOSED | 2026-11-20T23:54:59Z | 133964.55 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+240 | 2026-11-22T13:08:43.532604Z | STALE | CONNECTED | CONNECTED | 13:08:41.769386Z | 1.80 | MARKET_CLOSED | 2026-11-20T23:54:59Z | 134024.56 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |
| T+300 | 2026-11-22T13:09:43.532216Z | STALE | CONNECTED | CONNECTED | 13:09:41.923743Z | 1.64 | MARKET_CLOSED | 2026-11-20T23:54:59Z | 134084.56 | 3534.82/3535.27 | true | CONNECTED | CONNECTED | CONNECTED | [] |

## Browser/console/network (end-state check)
- At end of run (browser evaluate): `status=Live, api=API: Online, chart=MARKET_CLOSED, close=3534.82, provBadge=CONNECTED`. Browser console errors: 0. Failed network requests: 0 (in sampled list).
- Limitation: per-checkpoint browser console/network/chart were not captured during the blocking 5-min script. API/WS/health checkpoints are complete and real.