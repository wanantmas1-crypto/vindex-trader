"""M15.25.5 — Persistent MT5 Data Engine

A dedicated service that continuously retrieves live data from the connected
MT5 terminal and publishes it through a WebSocket connection.

Architecture:
    MT5 Terminal → MT5DataEngine → DataStore → WebSocket → Browser Dashboard

The engine runs as a background thread and publishes real-time events:
    - connection_status
    - account_update
    - market_tick
    - candle_update
    - candle_closed
    - positions_update
    - health_update
"""

from __future__ import annotations

import threading
import time
import json
import queue
from dataclasses import dataclass, asdict, replace
from datetime import datetime, timezone
from typing import Optional, Callable

import sys
sys.path.insert(0, 'C:\\Users\\user\\VINDEX_AI_TRADER')

from vindex.market.terminal_time import TerminalClock

try:
    import MetaTrader5 as mt5
except:
    mt5 = None


@dataclass
class LiveAccountData:
    """Live MT5 account information."""
    login: str
    balance: float
    equity: float
    free_margin: float
    margin_used: float
    margin_level_pct: Optional[float]
    currency: str
    account_type: str  # "DEMO" or "REAL"
    broker_server: str
    leverage: int = 0
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class LiveMarketTick:
    """Live XAUUSD tick data."""
    bid: float
    ask: float
    time: int  # Unix timestamp
    volume: int
    spread: float
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class LivePosition:
    """Open MT5 position."""
    ticket: int
    symbol: str
    direction: str  # "BUY" or "SELL"
    volume: float
    open_price: float
    stop_loss: Optional[float]
    take_profit: Optional[float]
    current_price: float
    floating_pnl: float
    time_open: datetime
    magic: int = 0
    comment: str = ""
    
    def to_dict(self) -> dict:
        d = asdict(self)
        d['time_open'] = d['time_open'].isoformat() if d['time_open'] else None
        return d


@dataclass
class LiveSystemHealth:
    """Real-time system health status."""
    mt5_connected: bool
    mt5_terminal: str
    mt5_path: str
    account_info_available: bool
    positions_available: bool
    candles_available: bool
    last_account_sync: Optional[datetime]
    last_market_tick: Optional[int]
    last_candle_data: Optional[int]
    
    def to_dict(self) -> dict:
        d = asdict(self)
        d['last_account_sync'] = d['last_account_sync'].isoformat() if d['last_account_sync'] else None
        d['last_market_tick'] = str(d['last_market_tick']) if d['last_market_tick'] else None
        d['last_candle_data'] = str(d['last_candle_data']) if d['last_candle_data'] else None
        return d


class MT5DataEngine:
    """
    Persistent MT5 Data Engine.
    
    Runs a background thread that continuously retrieves live data from the
    MT5 terminal. Implements proper threading, error handling, and automatic
    reconnection logic.
    """
    
    def __init__(self, 
                 account_poll_interval: float = 2.0,  # 2 seconds
                 tick_poll_interval: float = 0.5,     # 500ms
                 initial_candles: int = 500):
        """
        Args:
            account_poll_interval: How often to poll account data (seconds)
            tick_poll_interval: How often to poll ticks (seconds)
            initial_candles: Number of historical candles to fetch on start
        """
        self._account_poll_interval = account_poll_interval
        self._tick_poll_interval = tick_poll_interval
        self._initial_candles = initial_candles
        
        # State
        self._running = False
        self._threads = []
        self._event_queues = {}  # name -> Queue
        self._last_account_update = None
        self._last_tick = None
        self._last_candle_sync = None
        
        # Event subscribers (local)
        self._event_handlers = {}  # event_type -> list of callbacks
        
        # Current data (for snapshot requests)
        self._current_account: Optional[LiveAccountData] = None
        self._current_tick: Optional[LiveMarketTick] = None
        self._current_positions: list[LivePosition] = []
        self._terminal_clock = None
        self._terminal_clock_measured_at = 0.0
        
        # Locks for thread safety
        self._account_lock = threading.Lock()
        self._tick_lock = threading.Lock()
        self._positions_lock = threading.Lock()
        
        # Event file for standalone WebSocket server
        self._event_file = "C:\\Users\\user\\VINDEX_AI_TRADER\\ws_events.jsonl"
        self._event_file_lock = threading.Lock()
    
    def _write_event_file(self, event_type: str, data: dict):
        """Write event to file for standalone WebSocket server."""
        try:
            with self._event_file_lock:
                with open(self._event_file, 'a') as f:
                    f.write(json.dumps({
                        'event': event_type,
                        'data': data,
                        'timestamp': datetime.now(timezone.utc).isoformat(),
                    }, default=str) + '\n')
        except Exception as e:
            print(f"Error writing event file: {e}")
    
    def subscribe(self, event_type: str, callback: Callable):
        """Subscribe to an event type. Callback receives event dict."""
        if event_type not in self._event_handlers:
            self._event_handlers[event_type] = []
        self._event_handlers[event_type].append(callback)
    
    def _publish_event(self, event_type: str, data: dict):
        """Publish event to all subscribers and write to file for WebSocket server."""
        # Write to file for standalone WebSocket server
        self._write_event_file(event_type, data)
        
        # Publish to local subscribers
        if event_type in self._event_handlers:
            for callback in self._event_handlers[event_type]:
                try:
                    callback(data)
                except Exception as e:
                    import traceback
                    traceback.print_exc()
    
    def start(self):
        """Start the data engine background threads."""
        if self._running:
            return
        
        self._running = True
        
        # Start account update thread
        t1 = threading.Thread(target=self._account_loop, daemon=True, name="MT5AccountLoop")
        t1.start()
        self._threads.append(t1)
        
        # Start tick polling thread
        t2 = threading.Thread(target=self._tick_loop, daemon=True, name="MT5TickLoop")
        t2.start()
        self._threads.append(t2)
        
        # Start candle update thread (for current candle tracking)
        t3 = threading.Thread(target=self._candle_loop, daemon=True, name="MT5CandleLoop")
        t3.start()
        self._threads.append(t3)
        
        # Start positions polling
        t4 = threading.Thread(target=self._positions_loop, daemon=True, name="MT5PositionsLoop")
        t4.start()
        self._threads.append(t4)
        
        print(f"MT5 Data Engine started ({len(self._threads)} threads)")
    
    def stop(self):
        """Stop all background threads."""
        self._running = False
        for t in self._threads:
            if t.is_alive():
                t.join(timeout=2)
        self._threads.clear()
        print("MT5 Data Engine stopped")
    
    def _account_loop(self):
        """Continuously poll account info from MT5."""
        last_publish = 0
        publish_interval = self._account_poll_interval
        
        while self._running:
            try:
                if mt5 is None or not mt5.terminal_info():
                    # Try to initialize
                    try:
                        mt5.initialize()
                    except:
                        pass
                    time.sleep(1)
                    continue
                
                account = mt5.account_info()
                if account:
                    live_acc = LiveAccountData(
                        login=str(account.login),
                        balance=float(account.balance),
                        equity=float(account.equity),
                        free_margin=float(account.margin_free),
                        margin_used=float(account.margin),
                        margin_level_pct=float((account.equity / account.margin) * 100) if account.margin > 0 else None,
                        currency=getattr(account, 'currency', 'USD'),
                        account_type="DEMO" if account.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO else "REAL",
                        broker_server=getattr(account, 'server', None) or getattr(mt5.terminal_info(), 'company', None) or 'Unknown',
                        leverage=int(getattr(account, 'leverage', 0) or 0),
                    )
                    
                    with self._account_lock:
                        self._current_account = live_acc
                        self._last_account_update = datetime.now(timezone.utc)
                    
                    # Publish event
                    if time.time() - last_publish > publish_interval:
                        self._publish_event('account_update', live_acc.to_dict())
                        last_publish = time.time()
                        print(f"MT5 Data Engine: Account update published - Balance: {live_acc.balance}, Equity: {live_acc.equity}")
                else:
                    print("MT5 Data Engine: account_info() returned None")
                
            except Exception as e:
                import traceback
                print(f"MT5 Data Engine: Account loop error: {e}")
                traceback.print_exc()
            
            time.sleep(self._account_poll_interval)
    
    def _tick_loop(self):
        """Continuously poll tick data from MT5."""
        while self._running:
            try:
                if mt5 is None or not mt5.terminal_info():
                    time.sleep(0.5)
                    continue
                
                tick = mt5.symbol_info_tick('XAUUSD')
                if tick:
                    # Convert MT5 int64 to Python int
                    tick_time = int(tick.time) if tick.time else int(time.time())
                    live_tick = LiveMarketTick(
                        bid=float(tick.bid),
                        ask=float(tick.ask),
                        time=tick_time,
                        volume=int(tick.volume) if tick.volume else 0,
                        spread=float(tick.ask - tick.bid),
                    )
                    
                    # Check if it's a new tick
                    with self._tick_lock:
                        if self._current_tick is None or live_tick.time != self._current_tick.time:
                            self._current_tick = live_tick
                            self._last_tick = live_tick.time
                            
                            # Publish new tick event
                            self._publish_event('market_tick', live_tick.to_dict())
                
            except Exception as e:
                print(f"Tick loop error: {e}")
            
            time.sleep(self._tick_poll_interval)
    
    def _candle_loop(self):
        """Track candle updates and boundaries."""
        last_candle_time = None
        
        while self._running:
            try:
                if mt5 is None or not mt5.terminal_info():
                    time.sleep(0.5)
                    continue
                
                # Fetch latest candles
                rates = mt5.copy_rates_from_pos('XAUUSD', mt5.TIMEFRAME_M15, 0, 100)
                if rates is not None and len(rates) > 0:
                    latest_time = rates[0][0]  # First candle is most recent
                    
                    # If we have a new candle, publish it
                    if last_candle_time is None or latest_time > last_candle_time:
                        # Format candle data
                        candle_data = {
                            'time': latest_time,
                            'open': float(rates[0][1]),
                            'high': float(rates[0][2]),
                            'low': float(rates[0][3]),
                            'close': float(rates[0][4]),
                            'volume': int(rates[0][5]) if len(rates[0]) > 5 else 0,
                        }
                        
                        self._last_candle_sync = datetime.now(timezone.utc)
                        
                        # Publish new candle event
                        self._publish_event('candle_update', candle_data)
                        
                        last_candle_time = latest_time
                        
            except Exception as e:
                print(f"Candle loop error: {e}")
            
            time.sleep(1)  # Check every second for new candles
    
    def _positions_loop(self):
        """Continuously poll positions from MT5."""
        last_publish = 0
        publish_interval = 2.0  # Every 2 seconds
        
        while self._running:
            try:
                if mt5 is None or not mt5.terminal_info():
                    time.sleep(1)
                    continue
                
                positions = mt5.positions_get()
                live_positions = []
                # Normalize broker-server timestamps (FBS is UTC+2) into the
                # system clock domain. Measure once per TTL, not from every
                # poll: measuring a stale tick would cancel out its age.
                clock = self._terminal_clock or TerminalClock(0.0)
                if (time.time() - self._terminal_clock_measured_at) > 6 * 3600:
                    try:
                        info = mt5.symbol_info_tick('XAUUSD')
                        if info is not None and getattr(info, 'time_msc', 0):
                            measured = TerminalClock.measure(float(info.time_msc) / 1000.0)
                            offset = round(float(measured.offset_seconds) / 60.0) * 60.0
                            if abs(offset) <= 14 * 3600:
                                clock = TerminalClock(offset)
                                self._terminal_clock = clock
                                self._terminal_clock_measured_at = time.time()
                    except Exception:
                        pass
                for pos in (positions or []):
                    # Filter for XAUUSD only
                    if pos.symbol == 'XAUUSD':
                        # MT5 exposes POSITION_TYPE_BUY/SELL; POSITION_BUY does
                        # not exist and previously raised on every XAUUSD
                        # position, leaving the cached list empty forever.
                        direction = "BUY" if pos.type == mt5.POSITION_TYPE_BUY else "SELL"
                        live_pos = LivePosition(
                            ticket=pos.ticket,
                            symbol=pos.symbol,
                            direction=direction,
                            volume=float(pos.volume),
                            open_price=float(pos.price_open),
                            stop_loss=float(pos.sl) if pos.sl > 0 else None,
                            take_profit=float(pos.tp) if pos.tp > 0 else None,
                            current_price=float(pos.price_current),
                            floating_pnl=float(pos.profit),
                            time_open=datetime.fromtimestamp(clock.normalize(pos.time_update), tz=timezone.utc),
                            magic=int(getattr(pos, 'magic', 0) or 0),
                            comment=str(getattr(pos, 'comment', '') or ''),
                        )
                        live_positions.append(live_pos)

                # Always replace the cache, including the empty case. The old
                # code only updated when positions existed, so closed positions
                # stayed visible indefinitely.
                with self._positions_lock:
                    self._current_positions = live_positions

                # Publish event (including an explicit empty update)
                if time.time() - last_publish > publish_interval:
                    self._publish_event('positions_update', [p.to_dict() for p in live_positions])
                    last_publish = time.time()
            
            except Exception as e:
                print(f"Positions loop error: {e}")
            
            time.sleep(1)
    
    def get_account(self) -> Optional[LiveAccountData]:
        """Get current account data (snapshot)."""
        with self._account_lock:
            return self._current_account  # Data is immutable, no need to copy
    
    def get_tick(self) -> Optional[LiveMarketTick]:
        """Get current tick data."""
        with self._tick_lock:
            return self._current_tick  # Data is immutable, no need to copy
    
    def get_positions(self) -> list[LivePosition]:
        """Get current positions (defensive copies).

        LivePosition is a dataclass with no `.copy()`; calling it raised on
        every read, which surfaced as an empty `/api/positions` payload.
        """
        with self._positions_lock:
            return [replace(p) for p in self._current_positions]
    
    def get_health(self) -> LiveSystemHealth:
        """Get system health status."""
        mt5_connected = mt5 is not None and mt5.terminal_info() is not None
        
        return LiveSystemHealth(
            mt5_connected=mt5_connected,
            mt5_terminal=mt5.terminal_info().name if mt5_connected else "N/A",
            mt5_path=mt5.terminal_info().path if mt5_connected else "N/A",
            account_info_available=self._current_account is not None,
            positions_available=True,  # Always checkable
            candles_available=True,     # Always checkable
            last_account_sync=self._last_account_update,
            last_market_tick=self._last_tick,
            last_candle_data=self._last_candle_sync.timestamp() if self._last_candle_sync else None,
        )


# Singleton instance
_data_engine: Optional[MT5DataEngine] = None
_engine_lock = threading.Lock()


def get_data_engine() -> MT5DataEngine:
    """Get or create the global MT5DataEngine singleton."""
    global _data_engine
    with _engine_lock:
        if _data_engine is None:
            _data_engine = MT5DataEngine()
        return _data_engine


def start_data_engine() -> MT5DataEngine:
    """Start the global MT5 Data Engine."""
    engine = get_data_engine()
    engine.start()
    return engine
