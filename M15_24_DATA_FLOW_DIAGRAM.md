# M15.24 — Data Flow Diagram: MT5 Account Data to Frontend

```mermaid
flowchart TD
    A[MT5 Terminal] --> B[Mt5BrokerAdapter]
    B --> C[BrokerAdapter.discover()]
    B --> D[BrokerAdapter.get_positions()]
    B --> E[BrokerAdapter.get_historical()]
    B --> F[BrokerAdapter.heartbeat()]
    B --> G[MT5 API: account_info(), terminal_info()]

    C --> H[BrokerCapabilities]
    D --> I[list[Position]]
    E --> J[list[Candle]]
    F --> K[bool]
    G --> L[BrokerAccount]

    H --> M[DashboardBackend]
    I --> M
    J --> M
    K --> M
    L --> M

    M --> N[API Endpoints]
    N --> O[/api/account]
    N --> P[/api/positions]
    N --> Q[/api/trading/statistics]
    N --> R[/api/market/xauusd/candles]
    N --> S[/api/system/health]
    N --> T[/api/journal/*]

    O --> U[Frontend Dashboard]
    P --> U
    Q --> U
    R --> U
    S --> U
    T --> U

    U --> V[Account Summary Panel]
    U --> W[XAUUSD Candles]
    U --> X[Open Positions Panel]
    U --> Y[Performance Analytics]
    U --> Z[System Health]
    U --> AA[Trade History & Journal]
```

## Data Categories

### A. Actual Connected MT5 Account Data
**Source**: `BrokerAdapter.discover()` → `BrokerAccount`  
**Data**: Account number, currency, type (DEMO/REAL), leverage, balance, equity, margin_used, free_margin, server_time  
**Refresh**: Polled via `discover()` every 2–5 seconds  

### B. Actual MT5 Broker Trading History
**Source**: `mt5.history_deals_get()` or equivalent  
**Data**: All completed trades with entry/exit prices, volume, profit, commission, swap  
**Note**: Currently NOT implemented in `Mt5BrokerAdapter` — needs to be added  

### C. Bot-Specific Trading Statistics
**Source**: `StrategyOrchestrator` + SQLite journal (TradeRecord)  
**Data**: Decisions made, backtest trades executed, performance metrics  
**Category**: Bot-specific, NOT the MT5 account  

### D. Simulated Backtest Data
**Source**: `VisualBacktesterIntegration`  
**Data**: Simulated trading during historical replay  
**Category**: Clearly labeled as "BACKTEST" mode  

## API Endpoint Mapping

| Endpoint | Source | Data Category |
|---|---|---|
| `/api/account` | `BrokerAccount` from `discover()` | A. Actual MT5 Account |
| `/api/account/health` | `BrokerAdapter.heartbeat()` | A + S |
| `/api/positions` | `BrokerAdapter.get_positions()` | A. Actual MT5 Positions |
| `/api/trading/statistics` | `BrokerAccount` + `get_positions()` + `Mt5HistoryAdapter` | A. Actual MT5 Trade History |
| `/api/market/xauusd/candles` | `BrokerAdapter.get_historical("XAUUSD", "M15", 500)` | A. Actual MT5 Market Data |
| `/api/market/xauusd/tick` | `BrokerAdapter.subscribe_ticks()` or `mt5.symbol_info_tick()` | A. Actual MT5 Ticks |
| `/api/system/health` | Heartbeat checks + component status | S. System Health |
| `/api/journal/decisions` | SQLite trade journal | C. Bot Journal |
| `/api/journal/executions` | Execution log | C. Bot Journal |
| `/api/journal/system` | System log | C. Bot Journal |

## MT5 Deal History Access (To Implement)

The `Mt5BrokerAdapter` needs additional methods for:
1. `get_account_info()` - Full account details
2. `get_deals(from_time, symbol)` - Historical deals
3. `get_trade_history(from_time, to_time)` - Completed trades
4. `get_orders(symbol)` - Pending orders

These use `mt5.history_deals_get()`, `mt5.orders_get()`, etc.

## Safety Classification

| Display Element | Category | Never Display |
|---|---|---|
| Account Balance | A | Backtest capital ($100,000) |
| Equity | A | Simulated equity |
| Floating P/L (Account) | A | Backtest P/L |
| MT5 Open Positions | A | Backtest positions |
| Completed Trades | A | Backtest trades |
| Decision Journal | C | Fabricated records |
| System Health | S | False "HEALTHY" |
| XAUUSD Candles | A | Artificial candles |
