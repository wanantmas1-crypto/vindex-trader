from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


@dataclass
class ClaimResult:
    ok: bool
    reason: str = ""
    claim_key: str = ""


class EntryClaimRegistry:
    """Process-wide entry claim registry (Task 1).

    Claim BEFORE broker call, under the same lock that checks open positions +
    pending/in-flight orders.
    """

    def __init__(self, store=None):
        self._store = store
        self._lock = threading.RLock()
        self._in_flight: set[str] = set()
        self._terminal: dict[str, str] = {}  # claim_key -> status for in-memory safety

    @property
    def lock(self):
        return self._lock

    def in_flight_count(self) -> int:
        with self._lock:
            return len(self._in_flight)

    def _claim_key(self, symbol: str, bar_time: str, direction: str) -> str:
        return f"{symbol}|{bar_time}|{direction}"

    def claim(self, *, symbol: str, bar_time: str, direction: str, open_positions: int, max_positions: int, pending_orders: int = 0) -> ClaimResult:
        key = self._claim_key(symbol, bar_time, direction)
        with self._lock:
            if open_positions + pending_orders + len(self._in_flight) >= max_positions:
                return ClaimResult(False, "MAX_POSITIONS", key)
            if self._terminal.get(key) in {"CLAIMED", "SENT", "FILLED"}:
                return ClaimResult(False, "BAR_ALREADY_CLAIMED", key)
            if self._store is not None and hasattr(self._store, "entry_claim_get"):
                existing = self._store.entry_claim_get(symbol, bar_time, direction)
                if existing and str(existing.get("status")) in {"CLAIMED", "SENT", "FILLED"}:
                    self._terminal[key] = str(existing.get("status"))
                    return ClaimResult(False, "BAR_ALREADY_CLAIMED", key)
            if key in self._in_flight:
                return ClaimResult(False, "IN_FLIGHT_DUPLICATE", key)
            ok, reason = (True, "CLAIMED")
            if self._store is not None and hasattr(self._store, "entry_claim_try"):
                ok, reason = self._store.entry_claim_try(symbol, bar_time, direction, key)
            if not ok:
                return ClaimResult(False, reason or "CLAIM_REJECTED", key)
            self._in_flight.add(key)
            self._terminal[key] = "CLAIMED"
            return ClaimResult(True, "CLAIMED", key)

    def mark_sent(self, symbol: str, bar_time: str, direction: str, ticket: int | None = None) -> None:
        key = self._claim_key(symbol, bar_time, direction)
        with self._lock:
            self._in_flight.discard(key)
            self._terminal[key] = "SENT"
            if self._store is not None and hasattr(self._store, "entry_claim_mark"):
                self._store.entry_claim_mark(symbol, bar_time, direction, "SENT", ticket=ticket)

    def mark_filled(self, symbol: str, bar_time: str, direction: str, ticket: int | None = None) -> None:
        key = self._claim_key(symbol, bar_time, direction)
        with self._lock:
            self._in_flight.discard(key)
            self._terminal[key] = "FILLED"
            if self._store is not None and hasattr(self._store, "entry_claim_mark"):
                self._store.entry_claim_mark(symbol, bar_time, direction, "FILLED", ticket=ticket)

    def release(self, symbol: str, bar_time: str, direction: str, status: str = "RELEASED", ticket: int | None = None) -> None:
        key = self._claim_key(symbol, bar_time, direction)
        with self._lock:
            self._in_flight.discard(key)
            self._terminal[key] = status
            if self._store is not None and hasattr(self._store, "entry_claim_mark"):
                self._store.entry_claim_mark(symbol, bar_time, direction, status, ticket=ticket)
