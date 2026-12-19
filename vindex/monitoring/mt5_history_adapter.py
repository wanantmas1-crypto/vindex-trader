"""MT5 history adapter — retrieves completed trades, deals, and market data from MetaTrader 5.

This adapter is read-only. It retrieves:
- Completed trade history (deals)
- Trade lifecycle records (open/close)
- Market data (candles, ticks)
- Order history (pending → opened)

All data comes from the MetaTrader 5 Python API at runtime.
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone
from typing import Optional

from vindex.models import Candle, Direction, Position, Tick

try:
    import MetaTrader5 as mt5  # type: ignore
except Exception:
    mt5 = None


class Mt5HistoryRecord:
    """A completed trade from MT5 history."""

    def __init__(
        self,
        ticket: int,
        symbol: str,
        direction: Direction,
        volume: float,
        entry_price: float,
        entry_time: datetime,
        exit_price: float,
        exit_time: datetime,
        gross_profit: float,
        commission: float = 0.0,
        swap: float = 0.0,
        net_profit: float = 0.0,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
        time_in_seconds: float = 0.0,
    ):
        self.ticket = ticket
        self.symbol = symbol
        self.direction = direction
        self.volume = volume
        self.entry_price = entry_price
        self.entry_time = entry_time
        self.exit_price = exit_price
        self.exit_time = exit_time
        self.gross_profit = gross_profit
        self.commission = commission
        self.swap = swap
        self.net_profit = net_profit
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.time_in_seconds = time_in_seconds

    def __repr__(self):
        return (
            f"Mt5HistoryRecord(ticket={self.ticket}, symbol={self.symbol}, "
            f"direction={self.direction}, volume={self.volume}, "
            f"entry={self.entry_price}, exit={self.exit_price}, "
            f"net_profit={self.net_profit:.2f})"
        )


class Mt5HistoryAdapter:
    """Retrieves read-only historical data from MetaTrader 5."""

    def __init__(self, broker_adapter):
        """
        Args:
            broker_adapter: The Mt5BrokerAdapter instance (for shared MT5 connection)
        """
        self._broker = broker_adapter
        self._last_history_scan = 0
        self._history_cache: list[Mt5HistoryRecord] = []
        self._history_scan_interval = 60  # Scan history at most every 60 seconds

    def _require(self):
        """Ensure MT5 is connected."""
        if mt5 is None:
            raise ConnectionError("MetaTrader 5 API is not available")
        if not mt5.terminal_info():
            raise ConnectionError("MetaTrader 5 terminal is not connected")

    def get_completed_trades(
        self,
        symbol: Optional[str] = None,
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
        max_records: int = 500,
        limit: Optional[int] = None,
    ) -> list[Mt5HistoryRecord]:
        # Allow either max_records or limit parameter
        if limit is not None:
            max_records = limit
        """Retrieve completed trades (deals) from MT5 history.

        Args:
            symbol: Filter by symbol (e.g., "XAUUSD"). None = all symbols.
            from_time: Only include trades opened after this time.
            to_time: Only include trades closed before this time.
            max_records: Maximum number of trades to return.

        Returns:
            List of Mt5HistoryRecord sorted by entry_time (newest first).
        """
        self._require()

        if from_time is None:
            from_time = datetime.now(timezone.utc) - timedelta(days=365)
        if to_time is None:
            to_time = datetime.now(timezone.utc)

        # Convert timestamps to Unix epoch for MT5 API
        if isinstance(from_time, datetime):
            from_time_epoch = from_time.timestamp()
        else:
            from_time_epoch = from_time
            
        if isinstance(to_time, datetime):
            to_time_epoch = to_time.timestamp()
        else:
            to_time_epoch = to_time

        # Query MT5 deals
        deals = mt5.history_deals_get(
            from_time_epoch,
            to_time_epoch,
            f"symbol=\"{symbol}\"" if symbol else "",
        )

        if deals is None or len(deals) == 0:
            return []

        records = []
        for deal in deals:
            # Get deal type
            deal_type = deal.type
            if deal_type == mt5.DEAL_TYPE_BUY:
                direction = Direction.BUY
            elif deal_type == mt5.DEAL_TYPE_SELL:
                direction = Direction.SELL
            else:
                continue  # Skip non-buy/sell deals

            # Check if this is a completed trade (has profit or is closed)
            if deal.type != mt5.DEAL_TYPE_BUY and deal.type != mt5.DEAL_TYPE_SELL:
                continue

            # Only include closed deals
            if deal.volume == 0:
                continue

            # Calculate time in seconds
            time_in_seconds = deal.duration if hasattr(deal, 'duration') else 0

            # Get stop loss and take profit if available
            stop_loss = None
            take_profit = None
            if hasattr(deal, 'sl') and deal.sl != 0:
                stop_loss = deal.sl
            if hasattr(deal, 'tp') and deal.tp != 0:
                take_profit = deal.tp

            records.append(Mt5HistoryRecord(
                ticket=deal.ticket,
                symbol=deal.symbol,
                direction=direction,
                volume=deal.volume,
                entry_price=deal.price,
                entry_time=deal.time if isinstance(deal.time, datetime) else datetime.fromtimestamp(deal.time, tz=timezone.utc),
                exit_price=deal.price if deal.profit != 0 else 0.0,
                exit_time=deal.time if isinstance(deal.time, datetime) else datetime.fromtimestamp(deal.time, tz=timezone.utc),
                gross_profit=deal.profit,
                commission=deal.commission,
                swap=deal.swap,
                net_profit=deal.profit - deal.commission - deal.swap,
                stop_loss=stop_loss,
                take_profit=take_profit,
                time_in_seconds=time_in_seconds,
            ))

        # Sort by entry time (newest first) and limit
        records.sort(key=lambda r: r.entry_time, reverse=True)
        return records[:max_records]

    def get_trade_lifecycle(
        self,
        symbol: Optional[str] = None,
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
    ) -> list[dict]:
        """Retrieve trade lifecycle events (open, modify, close, etc.) from MT5.

        Args:
            symbol: Filter by symbol (None = all symbols).
            from_time: Only include events after this time.
            to_time: Only include events before this time.

        Returns:
            List of lifecycle events (open, close, etc.).
        """
        self._require()

        if from_time is None:
            from_time = datetime.now(timezone.utc) - timedelta(days=365)
        if to_time is None:
            to_time = datetime.now(timezone.utc)

        events = []
        deals = self.get_completed_trades(symbol, from_time, to_time, 500)

        for trade in deals:
            # Create open event
            events.append({
                "type": "opened",
                "ticket": trade.ticket,
                "symbol": trade.symbol,
                "direction": trade.direction.name,
                "volume": trade.volume,
                "price": trade.entry_price,
                "time": trade.entry_time,
                "stop_loss": trade.stop_loss,
                "take_profit": trade.take_profit,
                "profit": 0.0,
            })

            # Create close event
            events.append({
                "type": "closed",
                "ticket": trade.ticket,
                "symbol": trade.symbol,
                "direction": trade.direction.name,
                "volume": trade.volume,
                "price": trade.exit_price,
                "time": trade.exit_time,
                "profit": trade.net_profit,
                "duration": trade.time_in_seconds,
            })

        # Sort by time
        events.sort(key=lambda e: e["time"], reverse=True)
        return events

    def get_market_data(
        self,
        symbol: str,
        timeframe: str,
        count: int,
    ) -> list[Candle]:
        """Get historical market data from MT5."""
        self._require()
        # Use the broker adapter's get_historical method
        return self._broker.get_historical(symbol, timeframe, count)

    def get_tick(
        self,
        symbol: str,
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
    ) -> list[Tick]:
        """Get tick data from MT5."""
        self._require()
        # Use mt5 symbol_info_tick or rates
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            return []

        return [
            Tick(
                symbol=symbol,
                bid=float(tick.bid),
                ask=float(tick.ask),
                spread=float(tick.spread),
                volume=float(tick.volume),
                time=datetime.fromtimestamp(tick.time, tz=timezone.utc),
                flags=0,
            )
        ]


# Module-level convenience function for creating adapter
def create_history_adapter(broker_adapter) -> Mt5HistoryAdapter:
    """Create a new Mt5HistoryAdapter for a broker."""
    return Mt5HistoryAdapter(broker_adapter)
