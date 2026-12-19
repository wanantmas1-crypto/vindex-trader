# M15.27.4 — Fault Injection Results

## Status: PARTIAL (A-D live PASS; E-H,J-L SIMULATED PASS; I SIMULATED PASS)

| ID | Scenario | Method | Observed | Result |
|---|---|---|---|---|
| A | Normal operation | Live runtime snapshots/health | MT5 CONNECTED, account CONNECTED, WS CONNECTED, workers CONNECTED | PASS |
| B | Market closed | Live weekend runtime | MARKET_CLOSED, tick age increases, no false disconnection | PASS |
| C | WS unavailable | Killed standalone WS PID 3464 (M15.27.2) | Browser Reconnecting/WS Disconnected | PASS |
| D | WS recovery | Restarted standalone WS | 8098 listening, account_update events resumed | PASS |
| E | MT5 unavailable | SIMULATED mock mt5.terminal_info=None | snapshot DISCONNECTED, error recorded | PASS (SIMULATED) |
| F | Account unavailable | SIMULATED engine.get_account=None | account UNAVAILABLE | PASS (SIMULATED) |
| G | Tick unavailable | SIMULATED engine.get_tick=None | tick UNAVAILABLE | PASS (SIMULATED) |
| H | Candle retrieval failure | SIMULATED copy_rates_from_pos raises | success false, status ERROR | PASS (SIMULATED) |
| I | REST timeout | SIMULATED local slow HTTP server + urllib timeout=1s | TimeoutError raised, handled | PASS (SIMULATED) |
| J | Stale snapshot | SIMULATED 2h-old tick | status MARKET_CLOSED/STALE, age>300 | PASS (SIMULATED) |
| K | Worker unavailable | SIMULATED health throws | workers ERROR | PASS (SIMULATED) |
| L | Partial snapshot | SIMULATED positions throws | mt5/account/workers CONNECTED, positions ERROR | PASS (SIMULATED) |

## Notes
- Live MT5 not disrupted. No trades. Simulations clearly labeled.
- I is no longer NOT TESTED; it is SIMULATED PASS (client timeout behavior verified). Full end-to-end dashboard timeout UX not browser-automated.