# M15.25.3 — Live Data Architecture Document

## Overview

The Vindex Trader application uses a centralized live data architecture that obtains all operational data from the MT5 terminal via the BrokerAdapter.

## Architecture Diagram

```
MT5 Terminal
    ↓
MetaTrader5 Python API
    ├── account_info() → BrokerAccount (account, balance, equity, margin)
    ├── symbol_info() → BrokerSpec (symbol specs)
    ├── symbol_info_tick() → Tick (live price)
    └── copy_rates_from_pos() → Candle[] (historical data)
    ↓
Mt5BrokerAdapter (existing adapter)
    ├── discover() → BrokerCapabilities (dynamic)
    ├── get_historical() → Candle[] (dynamic)
    └── get_positions() → Position[] (dynamic)
    ↓
AccountMonitor (vindex/monitoring/account_monitor.py)
    ├── refresh() → AccountSnapshot (cached with staleness tracking)
    └── get_snapshot() → Latest or last known
    ↓
VisualBacktestHandler (vindex/visual_backtest/server.py)
    ├── /api/account → {data: AccountSnapshot data}
    ├── /api/account/health → {connected, staleness}
    ├── /api/market/xauusd/candles → {candles: [...]}
    └── /api/system/health → {components: [...]}
    ↓
HTTP API (JSON)
    ↓
dashboard.js (web/dashboard.js)
    ├── fetchAccount() → Updates Account Summary
    ├── fetchPositions() → Updates Position Panel
    ├── fetchMarketData() → Updates Chart
    └── fetchSystemHealth() → Updates Health Cards
    ↓
DOM (Live Dashboard)
```

## Data Sources

### 1. Account Data Source
```
Source: mt5.account_info()
Path: Mt5BrokerAdapter.discover() → BrokerAccount
Updated: Every 3-5 seconds (AccountMonitor.refresh())
Fields:
  - balance: from account_info().balance
  - equity: from account_info().equity
  - floating_pl: computed as (equity - balance)
  - account_number: from account_info().login
  - account_currency: from account_info().currency
  - account_type: from account_info().trade_mode (DEMO/REAL)
  - used_margin: from account_info().margin
  - free_margin: from account_info().margin_free
  - margin_level_pct: computed as (equity / margin) * 100
```

### 2. Market Data Source
```
Source: mt5.copy_rates_from_pos() + mt5.symbol_info_tick()
Path: Mt5BrokerAdapter.get_historical()
Updated: On request (no caching, fresh fetch each time)
Fields:
  - time: candle timestamp
  - open: opening price
  - high: highest price
  - low: lowest price
  - close: closing price
  - volume: trading volume
```

### 3. System Health Source
```
Source: mt5.terminal_info(), mt5.account_info(), adapter methods
Path: SystemHealthMonitor.check_all()
Updated: Every 10 seconds
Components:
  1. MT5 Connection: mt5.terminal_info()
  2. Broker Adapter: discover()
  3. Market Data: get_historical()
  4. Strategy Engine: calculate_trade_stats()
  5. Execution Engine: account_monitor.get_snapshot()
  6. Risk Management: Settings.risk config
  7. Account Monitor: account_monitor.get_snapshot()
  8. Trade Journal: TradeJournal database
  9. Backend API: Always HEALTHY
  10. Database: SQLite file check
```

## Freshness Guarantees

### Account Data
- **Polling**: Every 3-5 seconds (configurable in dashboard.js)
- **Staleness**: Tracked by AccountMonitor
- **Disconnected**: Returns last known with `is_connected: false`

### Market Data
- **On-demand**: Fresh fetch from MT5 every time `/api/market/xauusd/candles` is called
- **Chart updates**: Every 3 seconds (dashboard.js polling)

### Health Data
- **Polling**: Every 10 seconds
- **Checks**: All components verified

## No Hardcoded Values

| Value Type | Status | Source |
|---|---|---|
| Account Balance | ✅ Dynamic | `mt5.account_info().balance` |
| Account Equity | ✅ Dynamic | `mt5.account_info().equity` |
| Account Number | ✅ Dynamic | `mt5.account_info().login` |
| Account Currency | ✅ Dynamic | `mt5.account_info().currency` |
| Account Type | ✅ Dynamic | `mt5.account_info().trade_mode` |
| Broker Name | ✅ Dynamic | `BrokerCapabilities.broker_name` |
| XAUUSD Bid | ✅ Dynamic | `mt5.symbol_info_tick().bid` |
| XAUUSD Ask | ✅ Dynamic | `mt5.symbol_info_tick().ask` |
| XAUUSD Candles | ✅ Dynamic | `mt5.copy_rates_from_pos()` |
| Component Health | ✅ Dynamic | Real checks on each component |

## Refresh Strategy

| Data Type | Polling Interval | Reason |
|---|---|---|
| Account | 3 seconds | Fast enough for balance changes |
| Positions | 5 seconds | Positions change on order execution |
| Market Data | On demand (3s) | Chart should update with new candles |
| System Health | 10 seconds | Health doesn't change that often |
| Performance | 10 seconds | Changes after each trade closes |

## Stale Data Handling

When MT5 disconnects:
1. `AccountMonitor` returns snapshot with `is_connected: false`
2. `/api/account` returns the last known snapshot
3. Dashboard shows "DISCONNECTED" status
4. Previous balance/equity is marked STALE
5. When MT5 reconnects, fresh data is fetched

## Security Considerations

- No credentials stored or displayed
- Account login masked if shown in UI (not currently displayed)
- Read-only operations only (discover, get_positions, get_historical)
- No order submission or position modification

## Integration Points

The architecture integrates with existing systems:
- ✅ Mt5BrokerAdapter (no changes needed)
- ✅ AccountMonitor (no changes needed, uses discover())
- ✅ Server.py (existing endpoints, no changes needed)
- ✅ dashboard.js (existing polling, no changes needed)
- ✅ Health checks (already use real checks)

## Conclusion

The live data architecture is centralized around `BrokerAdapter.discover()` for account data and `BrokerAdapter.get_historical()` for market data. All other data flows through existing services with polling.
