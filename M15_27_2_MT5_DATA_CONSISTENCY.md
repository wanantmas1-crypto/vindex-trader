# M15.27.2 — MT5 Data Consistency

## Status: PARTIAL

## Authoritative sources (current)
| Data | Source | Notes |
|---|---|---|
| Account snapshot | `MT5DataEngine` -> `/api/account` | Live MT5 account_info via engine; includes balance/equity/margin/leverage/currency |
| Market tick | `MT5DataEngine` -> `/api/market/xauusd/tick` | Fixed to return real bid/ask/spread/timestamp/age/status |
| Historical candles | Direct `mt5.copy_rates_from_pos` in `/api/market/xauusd/candles` | Real MT5 history; supports 21 TFs; returns status/age/source metadata |
| Positions | `_get_broker().get_positions()` in `/api/positions` | Via MT5 broker adapter |
| Health | `SystemHealthMonitor` + `/api/health` | Comprehensive health endpoint added |

## Fixes made
- Added single health model in `/api/health` with MT5/account/market/WS/workers/freshness.
- Tick endpoint no longer returns bid=ask=spread=same.
- Account/candle/tick responses include source/status/timestamp/data_age where applicable.
- MT5DataEngine broker_server now uses `account.server`.

## Remaining inconsistencies / risks
- **Not fully unified**: candles still fetched by direct MT5 call in server handler; account/tick use MT5DataEngine; positions use broker adapter. Same MT5 terminal, but multiple access paths.
- **Multiple MT5 initializations possible**: server handlers call `mt5.initialize()` defensively; MT5DataEngine also initializes. MT5 Python binding is process-global; usually safe but not clean.
- **Broker adapter created per request** in some handlers (`_get_broker()`), can be expensive/inconsistent.
- **No shared snapshot object** with lock across account/tick/positions/candles.
- **Dashboard polling + WS** can overwrite status text (bug found/fixed in JS: is_connected handling). 
- **Stale cached snapshot**: MT5DataEngine keeps last account/tick; when market closed, tick is old but correctly marked MARKET_CLOSED. No fabricated values observed.

## Candle close == bid investigation
- Observed: last M15 close 3534.82 == current bid 3534.82. 
- Verified against MT5 `copy_rates_from_pos`: last candle close is 3534.82 (23:45:00Z bar). Tick time 23:54:59Z bid 3534.82 ask 3535.27. 
- **Conclusion: coincidence, not bid substitution**. API returns MT5 OHLC close from historical bar. See `M15_27_2_CANDLE_RECONCILIATION.csv`.