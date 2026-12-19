# M15.27.3 — Fault Injection Results

## Status: PARTIAL (live A-D PASS, simulated E-H,J-L PASS, I not fully executed)

| Scenario | Method | Observed | Result | Notes |
|---|---|---|---|---|
| A. Normal MT5 connection | Live runtime | MT5 CONNECTED, account/tick/positions available | PASS | multiple samples |
| B. Weekend/market closed | Live runtime | MARKET_CLOSED, tick age increases, no false LIVE | PASS | 5-min run |
| C. WS server unavailable | Kill standalone WS PID 3464 | Browser `Reconnecting...` / `WS: Disconnected` | PASS | M15.27.2 controlled |
| D. WS recovery | Restart standalone ws_server_standalone.py | 8098 listening, account_update events resumed, UI recovered | PASS | M15.27.2 controlled |
| E. MT5 terminal unavailable | **SIMULATED** mock mt5.terminal_info=None | snapshot mt5 DISCONNECTED, connection_state DISCONNECTED, error recorded | PASS (SIMULATED) | `_m15273_sim_faults.py` |
| F. Account info unavailable | **SIMULATED** engine.get_account=None | account component UNAVAILABLE | PASS (SIMULATED) | |
| G. XAUUSD tick unavailable | **SIMULATED** engine.get_tick=None | tick component UNAVAILABLE | PASS (SIMULATED) | |
| H. Historical candle retrieval failure | **SIMULATED** copy_rates_from_pos raises | success false, status ERROR, count 0 | PASS (SIMULATED) | |
| I. REST API timeout | NOT EXECUTED (controlled harness needed) | - | NOT TESTED | would require slow endpoint/injected delay |
| J. Stale snapshot | **SIMULATED** 2h-old tick | tick MARKET_CLOSED/STALE, age>300 | PASS (SIMULATED) | |
| K. Background worker unavailable | **SIMULATED** health throws | workers ERROR | PASS (SIMULATED) | |
| L. Partial snapshot | **SIMULATED** positions throws, others ok | mt5/account/workers CONNECTED, positions ERROR | PASS (SIMULATED) | |

## Safety
- No trades placed. No MT5 terminal disrupted. No account settings changed. Simulated tests used mocks only.