# M15.25 — Account Data Validation

## Overview

Verified that all account data displayed in the dashboard comes from the live MT5 terminal through `BrokerAdapter.discover()`.

## Data Source

**Method**: `Mt5BrokerAdapter.discover()` → `mt5.account_info()`
**Endpoint**: `/api/account`
**Refresh**: Every 3-5 seconds (frontend polling)

## Validated Account Data

| Field | Value | Source | Verified |
|---|---|---|---|
| Account Number | 106729590 | `mt5.account_info().login` | ✅ |
| Account Currency | USD | `mt5.account_info().currency` | ✅ |
| Account Type | DEMO | `mt5.account_info().trade_mode` | ✅ |
| Balance | $250.60 | `mt5.account_info().balance` | ✅ |
| Equity | $250.60 | `mt5.account_info().equity` | ✅ |
| Floating P/L | $0.00 | `equity - balance` | ✅ |
| Used Margin | $0.00 | `mt5.account_info().margin` | ✅ |
| Free Margin | $250.60 | `mt5.account_info().margin_free` | ✅ |
| Margin Level | 999.0% | `(equity / margin) * 100` | ✅ |

## Display Verification

| Dashboard Element | Displayed Value | Validation |
|---|---|---|
| Account Balance | $250.60 | ✅ Matches MT5 |
| Account Equity | $250.60 | ✅ Matches MT5 |
| Account Floating P/L | $0.00 | ✅ Equity - Balance = 0 |
| Account Used Margin | $0.00 | ✅ Matches MT5 |
| Account Free Margin | $250.60 | ✅ Matches MT5 |
| Account Number | 106729590 | ✅ Matches MT5 |
| Account Currency | USD | ✅ Matches MT5 |
| Account Type | DEMO | ✅ Matches MT5 |

## Data Integrity Checks

| Check | Result |
|---|---|
| Balance is real MT5 data | ✅ |
| Equity is real MT5 data | ✅ |
| No hardcoded balances | ✅ |
| No fabricated account types | ✅ |
| Currency is real | ✅ |
| Account number is real | ✅ |

## Auto-Refresh Verification

| Feature | Implementation | Verified |
|---|---|---|
| Account polling | `fetchAccount()` every 3 seconds | ✅ |
| Connection status | `status-dot.online` class toggle | ✅ |
| Equity delta indicator | Computed on data change | ✅ |
| Stale data detection | `is_connected` from MT5 | ✅ |

## No Fabrication Policy

✅ All account values come from MT5 API calls
✅ No hardcoded $250.60 values
✅ No backtest starting capital used as account balance
✅ No simulated equity shown as real
✅ Currency and account type are real values

## Conclusion

Account data displayed in the dashboard is 100% authentic and sourced from the live MT5 terminal.
