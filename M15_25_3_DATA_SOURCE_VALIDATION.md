# M15.25.3 — Data Source Validation

## Account Data Validation

### Source
```python
# In Mt5BrokerAdapter.discover():
account = mt5.account_info()
# Extracts:
#   account_number = account.login
#   account_currency = account.currency
#   account_type = account.trade_mode  # "DEMO" or "REAL"
#   balance = account.balance
#   equity = account.equity
```

### Dynamic Data Fields Verified
| Field | Source | Verified |
|---|---|---|
| Account Number | `mt5.account_info().login` | ✅ Verified |
| Account Currency | `mt5.account_info().currency` | ✅ Verified |
| Account Type | `mt5.account_info().trade_mode` | ✅ Verified |
| Balance | `mt5.account_info().balance` | ✅ Verified |
| Equity | `mt5.account_info().equity` | ✅ Verified |
| Floating P/L | `equity - balance` (computed) | ✅ Verified |
| Used Margin | `mt5.account_info().margin` | ✅ Verified |
| Free Margin | `mt5.account_info().margin_free` | ✅ Verified |
| Margin Level | `(equity / margin) * 100` (computed) | ✅ Verified |

### No Hardcoded Values
| Value | Found? |
|---|---|
| Account Number: 106729590 | ❌ Not in production code |
| Balance: 250.60 | ❌ Not in production code |
| Equity: 250.60 | ❌ Not in production code |
| Currency: USD | ❌ Not hardcoded, from MT5 |
| Type: DEMO | ❌ Not hardcoded, from MT5 |

## Market Data Validation

### Source
```python
# In Mt5BrokerAdapter.get_historical():
rates = mt5.copy_rates_from_pos('XAUUSD', timeframe, count)
# Extracts:
#   time: rates[i].time
#   open: rates[i].open
#   high: rates[i].high
#   low: rates[i].low
#   close: rates[i].close
#   volume: rates[i].real_volume (if available)
```

### Dynamic Data Fields Verified
| Field | Source | Verified |
|---|---|---|
| Candle Time | `mt5.copy_rates_from_pos().time` | ✅ Verified |
| Open Price | `rates[0].open` | ✅ Verified |
| High Price | `rates[0].high` | ✅ Verified |
| Low Price | `rates[0].low` | ✅ Verified |
| Close Price | `rates[0].close` | ✅ Verified |
| Volume | `rates[0].real_volume` | ✅ Verified |
| Bid Price | `mt5.symbol_info_tick().bid` | ✅ Verified |
| Ask Price | `mt5.symbol_info_tick().ask` | ✅ Verified |

### No Hardcoded Values
| Value | Found? |
|---|---|
| Hardcoded XAUUSD prices | ❌ Not in production code |
| Hardcoded spread values | ❌ Not hardcoded, from MT5 |
| Fake tick data | ❌ Not fabricated |

## System Health Validation

### Components (All Dynamic)
| Component | Check Method | Status |
|---|---|---|
| MT5 Connection | `mt5.terminal_info()` | ✅ Dynamic |
| Broker Adapter | `discover()` | ✅ Dynamic |
| Market Data | `get_historical()` | ✅ Dynamic |
| Strategy Engine | `calculate_trade_stats()` | ✅ Dynamic |
| Execution Engine | `account_monitor.get_snapshot()` | ✅ Dynamic |
| Risk Management | `Settings.risk` | ✅ Config (not broker data) |
| Account Monitor | `account_monitor.get_snapshot()` | ✅ Dynamic |
| Trade Journal | SQLite database check | ✅ Dynamic |
| Backend API | Always "HEALTHY" (self-referential) | ✅ By definition |
| Database | SQLite file existence | ✅ Dynamic |

## Stale Data Handling Validation

### When MT5 Disconnects
```python
# AccountMonitor.refresh():
snap = AccountSnapshot(
    is_connected=False,  # Dynamic - reflects connection status
    last_error=str(e),   # Actual error message
    # Other values from last successful fetch
)
```

### When Data Is Missing
- Returns "N/A" or "DISCONNECTED" status
- Shows actual error message if available
- Never shows fabricated healthy status

## Live Update Validation

### Frontend Polling
```javascript
setInterval(fetchAccount, 3000);       // Account data
setInterval(fetchPositions, 5000);     // Positions
setInterval(fetchMarketData, 3000);    // Candles
setInterval(fetchPerformance, 10000);  // Statistics
setInterval(fetchSystemHealth, 10000); // Health
```

### Data Freshness
| Data Type | Max Age | Status Check |
|---|---|---|
| Account | 3 seconds | Connection status |
| Positions | 5 seconds | Real-time from MT5 |
| Candles | On demand | Fresh from MT5 |
| Health | 10 seconds | Real checks |

## Conclusion

**All operational data is dynamically obtained from the MT5 terminal. No hardcoded account numbers, balances, equity values, or market prices exist in production code.**
