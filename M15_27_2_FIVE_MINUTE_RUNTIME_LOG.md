# M15.27.2 — Five-Minute Runtime Log

## Status: PARTIAL (not a fully continuous 7-checkpoint monitored run)

## Environment
- App: `http://127.0.0.1:8097/` (PID 20752)
- WS: `ws://localhost:8098/ws` standalone (PID 3464 initially, 1564 after recovery test)
- MT5: FBS-Demo, account 106729590 USD, XAUUSD, read-only
- Market: CLOSED (weekend) during observation; no new ticks expected

## Samples collected (real timestamps)

| Checkpoint | Time (UTC) | Backend/MT5 | Account | Market | WS | Browser | Notes |
|---|---|---|---|---|---|---|---|
| T+0 | 2026-11-22T11:47:11Z | health overall STALE; MT5 CONNECTED; workers CONNECTED(4) | CONNECTED bal/eq 275.6 age ~1.15s | MARKET_CLOSED XAUUSD 3534.82/3535.27 spread 0.45 tick age ~129133s | CONNECTED 8098 PID 3464 ESTABLISHED | No console errors earlier; chart rendered; WS events account_update | Baseline snapshot |
| T+~240s | 2026-11-22T11:51:10Z | overall STALE; MT5 CONNECTED; workers CONNECTED(4) | CONNECTED bal/eq 275.6 age ~1.1s last_update 11:51:09Z | MARKET_CLOSED same bid/ask 3534.82/3535.27 tick age ~129371s | CONNECTED 8098 PID 1564 (after recovery test) | Reloaded after JS fix; status Live/DEMO; WS account_update events flowing | Account snapshot refreshed; tick age increased correctly; no false LIVE |

## Observations
- Account snapshots continued refreshing (last_update advanced, age ~1s).
- Tick age increased as expected while market closed.
- No false LIVE status; market remained MARKET_CLOSED.
- Dashboard remained usable after WS recovery and page reload.
- No JS console errors observed in browser checks.

## Gaps / not completed
- Missing required checkpoints T+30,T+60,T+120,T+180,T+300 as a continuous monitored sequence.
- No continuous 5-minute browser video/screenshot series captured.
- No automated unattended watcher script running full duration.
- Result: **PARTIAL**.