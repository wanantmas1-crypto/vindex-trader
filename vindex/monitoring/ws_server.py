"""WebSocket server for M15.25.5 — Live data streaming to browser."""

from __future__ import annotations

import asyncio
import json
import threading
from datetime import datetime, timezone
from typing import Dict, Any, Callable, Optional

try:
    import websockets
except:
    websockets = None


class WebSocketDataServer:
    """
    WebSocket server that broadcasts live data to connected browsers.
    
    Listens on port 8098 and publishes events from MT5DataEngine.
    """
    
    def __init__(self, data_engine, host: str = "0.0.0.0", port: int = 8097):
        self._data_engine = data_engine
        self._host = host
        self._port = port
        self._clients: set = set()
        self._lock = threading.Lock()
        self._running = False
        self._loop = None
        
        # Subscribe to all events
        self._subscribe_to_engine()
    
    def _subscribe_to_engine(self):
        """Subscribe to MT5DataEngine events and broadcast to clients."""
        event_types = [
            'connection_status',
            'account_update',
            'market_tick',
            'candle_update',
            'candle_closed',
            'positions_update',
            'health_update',
        ]
        
        for event_type in event_types:
            self._data_engine.subscribe(event_type, self._broadcast_event)
    
    def _broadcast_event(self, event_data: dict):
        """Broadcast an event to all connected WebSocket clients."""
        with self._lock:
            clients = list(self._clients)
        
        if not clients:
            return
        
        # Prepare message
        message = json.dumps({
            'event': event_data.get('type', 'update'),
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'data': event_data.get('data', event_data),
        })
        
        # Send to all clients (using the loop in a thread-safe way)
        if self._loop:
            async def send_to_all():
                for client in clients:
                    try:
                        await client.send(message)
                    except:
                        pass
            
            # Schedule async sends
            asyncio.run_coroutine_threadsafe(send_to_all(), self._loop)
    
    async def handler(self, websocket):
        """Handle new WebSocket connections."""
        client_id = id(websocket)
        print(f"WebSocket client connected: {client_id}")
        
        with self._lock:
            self._clients.add(websocket)
        
        try:
            # Send initial snapshot
            await self._send_initial_snapshot(websocket)
            
            # Keep connection alive
            async for message in websocket:
                # Handle incoming messages (ping/pong/refresh)
                if message == 'ping':
                    await websocket.send('pong')
                elif message == 'refresh':
                    await self._send_initial_snapshot(websocket)
                elif message == 'subscribe':
                    # Already subscribed to all events
                    await websocket.send(json.dumps({'event': 'subscribed', 'data': {}}))
                    
        except Exception as e:
            print(f"WebSocket client disconnected (error): {e}")
        finally:
            with self._lock:
                self._clients.discard(websocket)
            print(f"WebSocket client disconnected: {client_id}")
    
    async def _send_initial_snapshot(self, websocket):
        """Send initial snapshot of all current data."""
        snapshot = {
            'account': None,
            'tick': None,
            'positions': [],
            'health': None,
        }
        
        # Get account snapshot
        account = self._data_engine.get_account()
        if account:
            snapshot['account'] = account.to_dict()
        
        # Get tick
        tick = self._data_engine.get_tick()
        if tick:
            snapshot['tick'] = tick.to_dict()
        
        # Get positions
        positions = self._data_engine.get_positions()
        snapshot['positions'] = [p.to_dict() for p in positions]
        
        # Get health
        health = self._data_engine.get_health()
        snapshot['health'] = health.to_dict()
        
        await websocket.send(json.dumps({
            'event': 'initial_snapshot',
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'data': snapshot,
        }))
    
    def start(self):
        """Start the WebSocket server."""
        if self._running:
            return
        
        self._running = True
        
        def run_server():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            
            async def start_ws():
                if websockets is None:
                    print("WebSocket library not available - streaming disabled")
                    return
                
                async with websockets.serve(self.handler, self._host, self._port):
                    print(f"WebSocket server listening on ws://{self._host}:{self._port}/")
                    await asyncio.Future()  # Run forever
            
            try:
                self._loop.run_until_complete(start_ws())
            except Exception as e:
                print(f"WebSocket server error: {e}")
            finally:
                self._running = False
        
        thread = threading.Thread(target=run_server, daemon=True, name="WebSocketServer")
        thread.start()
        
        return thread
    
    def stop(self):
        """Stop the WebSocket server."""
        self._running = False


# Singleton
_ws_server: Optional[WebSocketDataServer] = None


def get_ws_server(data_engine) -> WebSocketDataServer:
    """Get or create the global WebSocket server."""
    global _ws_server
    if _ws_server is None:
        _ws_server = WebSocketDataServer(data_engine)
    return _ws_server


def start_ws_server(data_engine) -> WebSocketDataServer:
    """Start the global WebSocket server."""
    server = get_ws_server(data_engine)
    server.start()
    return server
