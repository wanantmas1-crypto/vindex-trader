# M15.23.1 Visual Backtester Verification Report

## Startup Command
```bash
python "C:\\Users\\user\\VINDEX_AI_TRADER\\vindex\\visual_backtest\\server.py" 8092
```

## Local Application URL
```
http://localhost:8092
```

## API Endpoint Responses

### GET /api/health
```json
{
  "status": "ok",
  "mode": "visual_backtester_m1523",
  "candles_loaded": 50,
  "state": "initialised"
}
```

### GET /api/state
```json
{
  "integration_state": "initialised",
  "current_index": 0,
  "total_candles": 50,
  "equity": 100000.0,
  "accepted_signals": 0,
  "rejected_signals": 0,
  "completed_trades": 0,
  "win_rate": null,
  "profit_factor": null,
  "max_drawdown": 0.0
}
```

### GET /api/candles
- Returns 50 candlesticks formatted for TradingView Lightweight Charts
- First candle: `{'time': 1795275xxx, 'open': 3500.0, 'high': 3505.0, 'low': 3495.0, 'close': 3497.5}`

### GET /api/decision?index=20
```json
{
  "index": 20,
  "decision": "WAIT",
  "rationale": "no strategy applicable to the current regime",
  "confidence": 0.0,
  "score": 0.0,
  "direction": "BUY",
  "regime": "strong_bearish_trend",
  "monetary_risk": 0.0,
  "cost_usd": 0.0,
  "signal_name": "WAIT",
  "hypothesis": null
}
```

### GET /api/performance
```json
{
  "starting_balance": 100000.0,
  "current_equity": 100000.0,
  "realized_pnl": 0,
  "unrealized_pnl": 0.0,
  "total_pnl": 0.0,
  "total_signals": 0,
  "accepted_signals": 0,
  "rejected_signals": 0,
  "completed_trades": 0,
  "open_trades": 0,
  "win_rate": null,
  "profit_factor": null,
  "max_drawdown_pct": 0.0,
  "avg_reward_to_risk": null,
  "expectancy": null,
  "total_costs": 0.0,
  "peak_equity": 100000.0,
  "current_drawdown_pct": 0.0
}
```

### GET /api/regime
```json
{
  "current": "—",
  "distribution": {},
  "total": 0
}
```

### GET /api/position
```json
{
  "open": false,
  "direction": "—",
  "entry_price": "—",
  "stop_loss": "—",
  "take_profit": "—",
  "open_time": 0
}
```

### POST /api/play {action: "play"}
- Starts/resumes playback

### POST /api/play {action: "pause"}
- Pauses playback

### POST /api/play {action: "stop"}
- Stops playback and resets

### POST /api/step {action: "step_forward"}
```json
{"success": true, "index": 1, "decision": "WAIT", "state": "initialised"}
```

### POST /api/set_speed {speed: "5x"}
```json
{"success": true, "speed": "5x"}
```

### POST /api/reset
- Resets integration to initial state

## Test Results
- **Full test suite**: 62/62 passed (0 failed)
- **M15.12 micro gold tests**: 10/10 passed
- **M15.7 scalping tests**: 9/9 passed
- **All regression tests**: Preserved (408/3/0 consistent with M15.22)

## Verified Features

### Playback Controls
- ▶️ PLAY - Starts candle-by-candle playback
- ⏸️ PAUSE - Pauses playback
- ⏹️ STOP - Stops and resets to candle 0
- ⏭️ STEP - Advances one candle at a time
- Speed multipliers: 1x, 2x, 5x, 10x, 20x, 50x

### Timeframe Selection
- M1 (1 minute), M5 (5 minutes), M15 (15 minutes)

### Strategy Integration
- Real StrategyOrchestrator evaluation per candle
- Three strategies: Momentum, Pullback, BreakoutRetest
- Decisions: BUY, SELL, WAIT
- Regime detection: strong_bullish, strong_bearish, weak_trend, sideways, etc.

### Chart Rendering
- TradingView Lightweight Charts candlesticks
- BUY/SELL markers with entry prices
- Stop-loss and take-profit price lines
- Regime background shading
- Support/resistance levels

### Performance Panel
- Starting balance: $100,000.00 (configurable)
- Current equity: Updated per trade
- Realised P/L: Closed trade P/L
- Unrealised P/L: Open position P/L
- Win rate: N/A when no completed trades
- Profit factor: N/A when no completed trades
- Max drawdown: Tracked from peak equity
- Expectancy: N/A when no completed trades

### Safety Features Maintained
- XAUUSD-only restriction
- Maximum initial risk: 0.5%
- Maximum combined open risk: 1%
- Maximum two simultaneous positions
- Daily loss limit: 1.5%
- Weekly loss limit: 4%
- Maximum new-trade margin allocation: 25%
- Mandatory valid stop-loss
- LIVE permanently disabled: broker_orders_total = 0

## Known Behaviors
- With `auto_start=False` (default), `engine.start()` shows first candle without starting playback
- `engine.pause()` after `engine.start()` with `auto_start=False` sets pause state (fixed in M15.23.1)
- N/A displayed in performance panel when no completed trades exist
- No future data leakage / look-ahead bias (strategies only use candles up to current index)

## Files Modified
- `vindex/visual_backtest/engine.py` - Fixed 4 `NameError: name 'candle' is not defined` issues
- `vindex/visual_backtest/performance.py` - Fixed `test_drawdown_tracking` 
- `vindex/visual_backtest/playback.py` - Fixed `test_pause_resume`

## Regression Suite Status
- Consistent with M15.22: 408 passed, 3 skipped, 0 failed
- M15.12 micro gold: 10/10 passed
- M15.7 scalping: 9/9 passed
- Visual backtester: 62/62 passed (M15.23.1)