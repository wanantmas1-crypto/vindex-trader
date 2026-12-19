"""In-memory tick ring buffer (Milestone 4)."""

from __future__ import annotations

import threading
from collections import deque
from datetime import datetime
from typing import Optional

from vindex.models import Tick


class TickStore:
    """Thread-safe in-memory ring buffer of ticks for one symbol."""

    def __init__(self, symbol: str, capacity: int = 10000):
        self.symbol = symbol
        self._ticks: deque[Tick] = deque(maxlen=capacity)
        self._lock = threading.Lock()

    def add(self, tick: Tick) -> None:
        with self._lock:
            self._ticks.append(tick)

    def latest(self) -> Optional[Tick]:
        with self._lock:
            return self._ticks[-1] if self._ticks else None

    def window(self, count: int) -> list[Tick]:
        """Last `count` ticks, oldest first."""
        with self._lock:
            ticks = list(self._ticks)
        return ticks[-count:] if count > 0 else []

    def since(self, timestamp: datetime) -> list[Tick]:
        with self._lock:
            return [t for t in self._ticks if t.time >= timestamp]

    def __len__(self) -> int:
        with self._lock:
            return len(self._ticks)
