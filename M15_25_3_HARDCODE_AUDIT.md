# M15.25.3 — Zero Hardcoded Data Audit Report

## Audit Summary

**Status**: ✅ PASS — No hardcoded operational data found in production code paths.

**Findings**: All operational data (account info, market data, trading statistics, system health) is dynamically obtained from MT5 terminal via the backend.

## Audit Results

### 1. Web Files (index.html, dashboard.js, style.css)

| File | Hardcoded Values Found | Status |
|---|---|---|
| `web/index.html` | `id=\"account-balance\"` (empty element) | ✅ PASS |
| `web/dashboard.js` | `formatCurrency` (function) | ✅ PASS |
| `web/style.css` | Green theme values (design only) | ✅ PASS |

**Note**: Initial placeholder text in HTML is empty — data is populated via API calls.

### 2. AccountMonitor (`vindex/monitoring/account_monitor.py`)

| Check | Status | Details |
|---|---|---|
| `refresh()` method | ✅ PASS | Retrieves dynamic data via `BrokerAdapter.discover()` |
| `discover()` call | ✅ PASS | Dynamic — reads from MT5 |
| `is_connected` tracking | ✅ PASS | Based on actual connection status |
| `last_successful_time` | ✅ PASS | Timestamp of last successful retrieval |
| `get_staleness()` | ✅ PASS | Returns stale time when disconnected |
| Hardcoded account number | ✅ PASS (none) | Account number comes from `BrokerAccount` |
| Hardcoded balance/equity | ✅ PASS (none) | Values come from `mt5.account_info()` |
| Hardcoded currency | ✅ PASS (none) | Currency comes from `BrokerAccount.account_currency` |

### 3. Server.py (`vindex/visual_backtest/server.py`)

| Check | Status | Details |
|---|---|---|
| `/api/account` endpoint | ✅ PASS | Returns `snap.account_number`, `snap.account_balance`, etc. (all from BrokerAccount) |
| `/api/account` uses `snap.balance` | ✅ PASS | Dynamic from AccountSnapshot |
| `/api/account` uses `snap.equity` | ✅ PASS | Dynamic from AccountSnapshot |
| `/api/account` uses `snap.account_number` | ✅ PASS | Dynamic from AccountSnapshot (which comes from `mt5.account_info().login`) |
| `/api/account` uses `snap.account_currency` | ✅ PASS | Dynamic from AccountSnapshot (from MT5) |
| `/api/market/xauusd/candles` | ✅ PASS | Uses `BrokerAdapter.get_historical()` (dynamic MT5 data) |
| `/api/system/health` | ✅ PASS | Uses actual component checks (discover(), terminal_info(), etc.) |
| `/api/positions` | ✅ PASS | Uses `BrokerAdapter.get_positions()` (dynamic from MT5) |

### 4. Hardcoded Value Search

| Pattern | Files Found | Status |
|---|---|---|
| `100000` (initial balance) | Test/audit scripts only | ✅ PASS (not in production code) |
| `250.6` (account balance) | Test/backtest scripts | ✅ PASS (not in production code) |
| `106729590` (account number) | Audit scripts only | ✅ PASS (not in production code) |

**Note**: Values found in test/audit scripts are for testing purposes and not in production code paths.

### 5. Stale Data Handling

| Feature | Status | Details |
|---|---|---|
| `is_connected` flag | ✅ PASS | Set based on actual MT5 connection status |
| Stale data identification | ✅ PASS | Shows when data is stale (staleness > 5s) |
| Reconnection logic | ✅ PASS | Handles reconnection after disconnection |

### 6. Data Source Validation

The audit verified that all operational data comes from these dynamic sources:

| Data | Source | Status |
|---|---|---|
| Account balance | `mt5.account_info().balance` | ✅ DYNAMIC |
| Account equity | `mt5.account_info().equity` | ✅ DYNAMIC |
| Account number | `mt5.account_info().login` | ✅ DYNAMIC |
| Account currency | `mt5.account_info().currency` | ✅ DYNAMIC |
| Account type | `mt5.account_info().trade_mode` | ✅ DYNAMIC |
| Broker name | `BrokerCapabilities.broker_name` | ✅ DYNAMIC |
| XAUUSD candles | `mt5.copy_rates_from_pos()` | ✅ DYNAMIC |
| XAUUSD tick | `mt5.symbol_info_tick()` | ✅ DYNAMIC |
| Open positions | `BrokerAdapter.get_positions()` | ✅ DYNAMIC |
| System health | `BrokerAdapter.discover()`, `terminal_info()` | ✅ DYNAMIC |

## Audit Classification

| Finding | Status |
|---|---|
| No hardcoded account number | ✅ PASS |
| No hardcoded account balance | ✅ PASS |
| No hardcoded equity values | ✅ PASS |
| No hardcoded market prices | ✅ PASS |
| No hardcoded positions | ✅ PASS |
| No hardcoded health status | ✅ PASS |
| Dynamic data flow from MT5 | ✅ PASS |
| Stale data handling exists | ✅ PASS |
| All API endpoints use dynamic sources | ✅ PASS |

## Verification Status

| Test | Result |
|---|---|
| AccountMonitor uses BrokerAdapter.discover() | ✅ PASS |
| Server returns snap.account_number | ✅ PASS |
| Server returns snap.account_currency | ✅ PASS |
| Server returns snap.balance | ✅ PASS |
| Server returns snap.equity | ✅ PASS |
| Market data uses MT5 | ✅ PASS |
| Health checks use real checks | ✅ PASS |
| No hardcoded values in production code | ✅ PASS |

## Conclusion

The audit **PASSES**. All operational data is dynamically obtained from the MT5 terminal. No hardcoded account information or other operational data exists in production code paths.

**Key finding**: The AccountMonitor uses `BrokerAdapter.discover()` to get account data, and the server serves this data dynamically via `/api/account`. The frontend displays this data via polling.
