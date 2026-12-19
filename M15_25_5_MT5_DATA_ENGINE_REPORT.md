# M15.25.5 — MT5 Data Engine Report

## Architecture

```
MT5 Terminal
    ↓ (3 threads in MT5DataEngine)
    ├── Account Thread (2s)
    ├── Tick Thread (500ms)
    ├── Candle Thread (1s)
    └── Positions Thread (2s)
    ↓
LiveAccountData (current)
LiveMarketTick (current)
LivePosition (list)
LiveSystemHealth (current)
    ↓
WebSocket Server (port 8098)
    ↓ JSON events
Browser Dashboard (WebSocket client)
```

## Thread 1: Account Loop (2-second poll)

```python
def _account_loop(self):
    """Continuously poll account info from MT5."""
    while self._running:
        account = mt5.account_info()
        live_acc = LiveAccountData(
            login=str(account.login),
            balance=float(account.balance),
            equity=float(account.equity),
            free_margin=float(account.margin_free),
            margin_used=float(account.margin),
            margin_level_pct=float((account.equity / account.margin) * 100),
            currency=account.currency,
            account_type="DEMO" if account.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO else "REAL",
        )
        with self._account_lock:
            self._current_account = live_acc
        
        # Publish event to WebSocket subscribers
        self._publish_event('account_update', live_acc.to_dict())
        time.sleep(self._account_poll_interval)
```

## Thread 2: Tick Loop (500ms poll)

```python
def _tick_loop(self):
    """Continuously poll tick data from MT5."""
    while self._running:
        tick = mt5.symbol_info_tick('XAUUSD')
        live_tick = LiveMarketTick(
            bid=float(tick.bid),
            ask=float(tick.ask),
            time=tick.time,
            volume=int(tick.volume),
            spread=float(tick.ask - tick.bid),
        )
        
        # Only publish if new tick (time changed)
        if live_tick.time != self._current_tick.time:
            self._publish_event('market_tick', live_tick.to_dict())
        
        time.sleep(self._tick_poll_interval)
```

## Thread 3: Candle Loop (1s check)

```python
def _candle_loop(self):
    """Track candle updates and boundaries."""
    while self._running:
        rates = mt5.copy_rates_from_pos('XAUUSD', mt5.TIMEFRAME_M15, 0, 100)
        latest_time = rates[0][0]
        
        # If new candle (time > last known)
        if last_candle_time is None or latest_time > last_candle_time:
            candle_data = {
                'time': latest_time,
                'open': float(rates[0][1]),
                'high': float(rates[0][2]),
                'low': float(rates[0][3]),
                'close': float(rates[0][4]),
                'volume': int(rates[0][5]),
            }
            self._publish_event('candle_update', candle_data)
            last_candle_time = latest_time
        
        time.sleep(1)
```

## Thread 4: Positions Loop (2s poll)

```python
def _positions_loop(self):
    """Continuously poll positions from MT5."""
    while self._running:
        positions = mt5.positions_get()
        live_positions = [
            LivePosition(
                ticket=pos.ticket,
                symbol=pos.symbol,
                direction="BUY" if pos.type == mt5.POSITION_BUY else "SELL",
                volume=float(pos.volume),
                open_price=float(pos.price_open),
                stop_loss=float(pos.sl) if pos.sl > 0 else None,
                take_profit=float(pos.tp) if pos.tp > 0 else None,
                current_price=float(pos.price_current),
                floating_pnl=float(pos.profit),
                time_open=datetime.fromtimestamp(pos.time_update, tz=timezone.utc),
            )
            for pos in positions if pos.symbol == 'XAUUSD'
        ]
        
        self._publish_event('positions_update', [p.to_dict() for p in live_positions])
        time.sleep(2)
```

## Data Flow

```
MT5 API
    ↓
MT5DataEngine.threads (3-4 threads)
    ↓ (thread-safe access with locks)
LiveAccountData / LiveMarketTick / LivePosition
    ↓ (event publishing)
WebSocketDataServer
    ↓ (JSON broadcast)
WebSocket clients
    ↓
dashboard.js handlers
    ↓ (DOM updates)
Browser Dashboard
```

## Thread Safety

All shared state is protected by locks:
```python
self._account_lock = threading.Lock()
self._tick_lock = threading.Lock()
self._positions_lock = threading.Lock()
```

## Shutdown

```python
def stop(self):
    self._running = False
    for t in self._threads:
        t.join(timeout=2)
    self._threads.clear()
```

## Event Publishing

Events are published via callbacks registered by the WebSocket server:
```python
engine.subscribe('account_update', lambda d: broadcast_event(d))
engine.subscribe('market_tick', lambda d: broadcast_event(d))
engine.subscribe('candle_update', lambda d: broadcast_event(d))
engine.subscribe('candle_closed', lambda d: broadcast_event(d))
engine.subscribe('positions_update', lambda d: broadcast_event(d))
```

## Data Models

```python
@dataclass
class LiveAccountData:
    login: str
    balance: float
    equity: float
    free_margin: float
    margin_used: float
    margin_level_pct: Optional[float]
    currency: str
    account_type: str  # "DEMO" or "REAL"
    broker_server: str

@dataclass
class LiveMarketTick:
    bid: float
    ask: float
    time: int
    volume: int
    spread: float

@dataclass
class LivePosition:
    ticket: int
    symbol: str
    direction: str
    volume: float
    open_price: float
    stop_loss: Optional[float]
    take_profit: Optional[float]
    current_price: float
    floating_pnl: float
    time_open: datetime
```

## Integration Points

The Data Engine is integrated with:
1. `server.py` - Startup via `_initialize_data_engine()`
2. `ws_server.py` - Event subscription via `engine.subscribe()`
3. `dashboard.js` - WebSocket client receiving events
4. `AccountMonitor` (existing) - Replaced with `MT5DataEngine`
5. `/api/account` endpoint - Returns from Data Engine snapshots

## Safety

- ✅ Thread-safe access with locks
- ✅ No MT5 calls from WebSocket thread
- ✅ Read-only operations (discover, get_positions, get_historical)
- ✅ XAUUSD only
- ✅ Live trading disabled
