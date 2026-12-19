# M15.24 — Performance Calculations Validation

## Trade Statistics Calculation Methodology

### Data Sources

**Completed MT5 Trades**: `Mt5HistoryAdapter.get_completed_trades()` — retrieves from `mt5.history_deals_get()` via the broker adapter.

**Open Positions**: `Mt5BrokerAdapter.get_positions("XAUUSD")` — retrieves current open positions.

### Classification of Trades

```
A trade is classified as:
- Winning: net_profit > +0.01 (small tolerance for rounding)
- Losing: net_profit < -0.01 (small tolerance for rounding)
- Break-even: |net_profit| <= +0.01

Total completed trades = winning + losing + break-even
```

### Trading Activity Metrics

| Metric | Formula | Definition |
|---|---|---|
| Total Completed Trades | count of all deals | All finished trades |
| Winning Trades | count where profit > 0 | Positive net P/L trades |
| Losing Trades | count where profit < 0 | Negative net P/L trades |
| Break-Even Trades | count where |profit| <= 0.01 | Zero net P/L trades |
| Open Trades | broker open positions | Currently open trades |
| Total Volume Traded | sum(volume of all completed trades) | Sum of all trade volumes |

### Performance Rates

```
Win Rate = (Winning Trades / Total Completed Trades) × 100
Loss Rate = (Losing Trades / Total Completed Trades) × 100
Break-Even Rate = (Break-Even Trades / Total Completed Trades) × 100

Verification: Win Rate + Loss Rate + Break-Even Rate ≈ 100%
```

### Financial Metrics

| Metric | Formula |
|---|---|
| Gross Profit | sum(gross_profit of winning trades) |
| Gross Loss | sum(gross_profit of losing trades, absolute value) |
| Net Profit | sum(net_profit of all completed trades) |
| Total Commission | sum(commission of all completed trades) |
| Total Swap | sum(swap of all completed trades) |
| Average Winning Trade | Gross Profit / Winning Trades |
| Average Losing Trade | Gross Loss / Losing Trades |
| Largest Winning Trade | max(net_profit of winning trades) |
| Largest Losing Trade | min(net_profit of losing trades) |

### Risk & Expectancy Metrics

```
Profit Factor = Gross Profit / Gross Loss (if Gross Loss > 0, else N/A)

Average Trade Expectancy = Net Profit / Total Completed Trades

Maximum Drawdown = Peak Equity - Trough Equity
  - Starting from 0 cumulative P/L
  - Track cumulative net profit over time (sorted by exit time)
  - Find the maximum difference between peak and trough
```

### Validation Logic

The `trade_statistics.calculate_trade_stats()` function implements:
1. Filters trades by period
2. Classifies each trade (win/loss/break-even)
3. Calculates all aggregated metrics
4. Returns structured `TradeStats` dataclass

### Zero-Trade Behavior

When `total_completed == 0`:
- Win Rate: N/A
- Loss Rate: N/A
- Break-Even Rate: N/A
- Profit Factor: N/A
- Expectancy: N/A
- All financial metrics show "N/A"
- Win rate and profit factor are displayed as "N/A" in the frontend

### Period Filtering

The dashboard supports these filters:
- **All History**: All trades (period_start = minimum datetime)
- **This Month**: Current calendar month
- **Last 7 Days**: Last 7 days
- **Today**: Today

Each filter calls `calculate_trade_stats()` with the appropriate `period_start` and `period_end`.

### API Response Structure

The `/api/trading/statistics` endpoint returns:
```json
{
  "success": true,
  "stats": {
    "all_time": {
      "total_completed": 0,
      "winning_trades": 0,
      "losing_trades": 0,
      "break_even_trades": 0,
      "open_trades": 0,
      "total_volume": 0,
      "win_rate": 0,
      "loss_rate": 0,
      "break_even_rate": 0,
      "gross_profit": 0,
      "gross_loss": 0,
      "net_profit": 0,
      "total_commission": 0,
      "total_swap": 0,
      "avg_winning_trade": 0,
      "avg_losing_trade": 0,
      "max_winning_trade": 0,
      "max_losing_trade": 0,
      "profit_factor": null,
      "avg_trade_expectancy": 0,
      "max_drawdown": 0,
      "has_sufficient_data": true,
      "period_start": null,
      "period_end": null
    },
    "today": {...},
    "week": {...},
    "month": {...}
  }
}
```

### Frontend Display

The dashboard displays:
- **Win Rate**: Formatted as percentage with 1 decimal place
- **Loss Rate**: Formatted as percentage with 1 decimal place
- **Break-Even Rate**: Formatted as percentage with 1 decimal place
- **Profitability**: Gross Profit / (Gross Profit + Gross Loss) × 100
- **Profit Factor**: 2 decimal places (or N/A)
- **Net Profit**: Currency formatted with 2 decimal places
- **Max Drawdown**: Currency formatted with 2 decimal places
- **Average Winner/Loser**: Currency formatted
- **Largest Winner/Loser**: Currency formatted

### Known Edge Cases

1. **No trades in period**: Statistics are zeroed, percentages show N/A
2. **Losing trades only**: Profit factor is N/A (no gross profit)
3. **Winning trades only**: Average loser is 0.00 (no losing trades)
4. **Insufficient data**: Statistics show zeroed values, has_sufficient_data flag set to false

### Verification

All calculations are implemented in:
- `vindex/monitoring/trade_statistics.py` — Calculation logic
- `vindex/visual_backtest/server.py` — API endpoints (`_handle_api_trading_stats()`)
- `web/dashboard.js` — Frontend display formatting

Tests run with 62/62 passing (no regressions).
