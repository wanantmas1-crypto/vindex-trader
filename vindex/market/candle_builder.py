"""Candle aggregation from ticks (Milestone 4).

`CandleBuilder` aggregates ticks into OHLCV candles on the supported
timeframes (M1, M5, M15, M30, H1, H4, D1).
"""

from __future__ import annotations

import threading
from collections import deque
from datetime import datetime, timezone
from typing import Optional

from vindex.market.data_validation import TIMEFRAME_STEP_SECONDS
from vindex.models import Candle, Tick


def timeframe_step_seconds(timeframe: str) -> int:
    return TIMEFRAME_STEP_SECONDS[timeframe]


def _epoch(dt: datetime) -> float:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


class CandleBuilder:
    """Builds candles incrementally from ticks on one symbol/timeframe."""

    def __init__(self, symbol: str, timeframe: str, completed_capacity: int = 1000):
        self.symbol = symbol
        self.timeframe = timeframe
        self._step = TIMEFRAME_STEP_SECONDS[timeframe]
        self._current: Optional[Candle] = None
        self._current_bucket: Optional[int] = None
        self._completed: deque[Candle] = deque(maxlen=completed_capacity)
        self._lock = threading.Lock()

    def add_tick(self, tick: Tick) -> Optional[Candle]:
        """Add a tick; returns the candle that just closed (if any)."""
        with self._lock:
            bucket = int(_epoch(tick.time) // self._step)
            closed: Optional[Candle] = None
            if self._current is not None and self._current_bucket != bucket:
                closed = self._finish(self._current)
                self._completed.append(closed)
                self._current = None
                self._current_bucket = None
            if self._current is None:
                start_time = datetime.fromtimestamp(bucket * self._step, tz=timezone.utc)
                self._current = Candle(
                    symbol=self.symbol,
                    timeframe=self.timeframe,
                    time=start_time,
                    open=tick.bid,
                    high=tick.ask,
                    low=tick.bid,
                    close=tick.bid,
                    volume=float(tick.volume or 1),
                )
                self._current_bucket = bucket
            else:
                candle = self._current
                candle.high = max(candle.high, tick.ask)
                candle.low = min(candle.low, tick.bid)
                candle.close = tick.bid
                candle.volume += float(tick.volume or 1)
            return closed

    def current(self) -> Optional[Candle]:
        """The in-progress candle, if any."""
        with self._lock:
            return self._current

    def completed(self) -> list[Candle]:
        """Completed candles, oldest first."""
        with self._lock:
            return list(self._completed)

    @staticmethod
    def _finish(candle: Candle) -> Candle:
        return Candle(
            symbol=candle.symbol,
            timeframe=candle.timeframe,
            time=candle.time,
            open=candle.open,
            high=candle.high,
            low=candle.low,
            close=candle.close,
            volume=candle.volume,
        )
