# M15.25.5 — WebSocket Report

## Architecture

```
MT5DataEngine (publishes events)
    ↓
WebSocket Server (port 8098)
    ↓ (JSON broadcast)
Browser dashboard.js (WebSocket client)
    ↓
Live UI Updates
```

## WebSocket Server Implementation

```python
class WebSocketDataServer:
    def __init__(self, data_engine, host="0.0.0.0", port=8098):
        self._data_engine = data_engine
        self._host = host
        self._port = port
        self._clients = set()
        self._lock = threading.Lock()
    
    def _subscribe_to_engine(self):
        event_types = [
            'account_update',
            'market_tick', 
            'candle_update',
            'candle_closed',
            'positions_update',
            'health_update',
        ]
        for event_type in event_types:
            self._data_engine.subscribe(event_type, self._broadcast_event)
    
    def _broadcast_event(self, event_data):
        message = json.dumps({
            'event': event_data.get('type'),
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'data': event_data,
        })
        # Send to all clients
        for client in list(self._clients):
            asyncio.run_coroutine_threadsafe(client.send(message), self._loop)
    
    async def handler(self, websocket):
        client_id = id(websocket)
        self._clients.add(websocket)
        
        # Send initial snapshot
        await self._send_initial_snapshot(websocket)
        
        # Handle incoming messages
        async for message in websocket:
            if message == 'ping':
                await websocket.send('pong')
            elif message == 'subscribe':
                await websocket.send(json.dumps({'event': 'subscribed'}))
        
        self._clients.discard(websocket)
```

## Events Published

| Event | Data Source | Frequency | Browser Handler |
|---|---|---|---|
| `initial_snapshot` | Current data | On connect | Updates all UI |
| `account_update` | `mt5.account_info()` | 2s | `updateAccountDisplay()` |
| `market_tick` | `mt5.symbol_info_tick()` | 500ms | `updateMarketTickDisplay()`, `updateCurrentCandle()` |
| `candle_update` | `mt5.copy_rates_from_pos()` | 1s | `updateCurrentCandle()`, `updateCandleChart()` |
| `candle_closed` | MT5 rates (boundary) | On close | `updateCandleChart()` |
| `positions_update` | `mt5.positions_get()` | 2s | `updatePositionsDisplay()` |
| `health_update` | Real component checks | 10s | `updateHealthDisplay()` |

## Browser Client

```javascript
function connectWebSocket() {
    ws = new WebSocket('ws://localhost:8098/ws');
    
    ws.onopen = () => {
        updateConnectionStatus(true);
    };
    
    ws.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        handleWebSocketEvent(msg);
    };
    
    ws.onclose = () => {
        updateConnectionStatus(false);
        setTimeout(connectWebSocket, 2000); // Reconnect
    };
}

function handleWebSocketEvent(msg) {
    switch (msg.event) {
        case 'account_update':
            updateAccountDisplay(msg.data);
            break;
        case 'market_tick':
            updateMarketTickDisplay(msg.data);
            updateCurrentCandle(msg.data);
            break;
        case 'candle_update':
            updateCurrentCandle(msg.data);
            updateCandleChart(msg.data);
            break;
        // ... etc
    }
}
```

## Connection Handling

### Initial Connection
1. WebSocket connects
2. Server sends initial_snapshot with:
   - Account data
   - Current tick
   - Positions
   - Health status

### During Connection
1. Real-time events broadcast
2. Client updates UI on each event
3. Ping/pong heartbeat

### Reconnection
1. Detect disconnect
2. Set status to "Reconnecting..."
3. Attempt reconnect every 2 seconds
4. On reconnect, get new snapshot

## Heartbeat

- Client sends `ping` every 30 seconds
- Server responds with `pong`
- If no response, disconnect and reconnect

## Error Handling

```javascript
ws.onerror = (error) => {
    console.error('WebSocket error:', error);
    updateConnectionStatus(false);
};
```

## Security

- No credentials exposed
- Read-only broadcast
- No control commands
- XAUUSD data only

## Performance

- Non-blocking (async)
- Batched events (no spam)
- Efficient broadcasting (only to connected clients)
- Minimal data serialization
