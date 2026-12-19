# M15.27.4 — Automated Test Results

## Status: PARTIAL

## Executed
| Test | Result | Evidence |
|---|---|---|
| 21 TF API regression (post-refactor) | PASS (21/21) | `OK 21 /21` |
| Simulated fault suite E-H,J-L | PASS (7/7) | `_m15273_sim_faults.py` |
| REST timeout simulation I | PASS (SIMULATED) | `TimeoutError` caught |
| 5-min continuous API/WS monitor | PASS (7/7 checkpoints) | `M15_27_4_5MIN_RAW.jsonl` |
| WS snapshot poller smoke test | PASS | initial_snapshot with snapshot_id + account_update |

## Not executed
- Full existing pytest suite
- New automated WS reconnect/heartbeat integration tests
- Browser Playwright 21-TF automated suite
- Per-checkpoint browser console/network automated capture
- Live-trading-disabled static/runtime guard test suite (beyond manual inspection)