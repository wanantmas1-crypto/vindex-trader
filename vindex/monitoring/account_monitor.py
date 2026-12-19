"""Account monitoring service for M15.24.

Polls MT5 account information via the BrokerAdapter.discover() method.
Provides:
- Live account balance, equity, margin, free margin
- Trading mode (DEMO/REAL)
- Connection status
- Automatic refresh with caching

All data is read from the actual MT5 terminal via the existing BrokerAdapter.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from vindex.brokers.base import BrokerAccount, BrokerUnavailable

REFRESH_INTERVAL_SECONDS = 3.0  # 3-second polling as recommended


@dataclass
class AccountSnapshot:
    """A snapshot of the MT5 account at a point in time."""

    timestamp: datetime
    balance: Optional[float]
    equity: Optional[float]
    floating_pl: Optional[float]
    used_margin: Optional[float]
    free_margin: Optional[float]
    margin_level_pct: Optional[float]
    account_number: Optional[str]
    account_currency: Optional[str]
    account_type: Optional[str]  # "DEMO" or "REAL"
    broker_name: Optional[str]
    is_connected: bool = True
    last_error: Optional[str] = None


class AccountMonitor:
    """Monitors MT5 account information with automatic polling."""

    def __init__(self, broker_adapter):
        self._broker = broker_adapter
        self._last_snapshot: Optional[AccountSnapshot] = None
        self._last_successful_time: Optional[datetime] = None
        self._lock = threading.Lock()
        self._polling_enabled = True
        self._thread: Optional[threading.Thread] = None
        self._refresh_event = threading.Event()
        self._refresh_interval = REFRESH_INTERVAL_SECONDS

    def start_polling(self, interval: float = REFRESH_INTERVAL_SECONDS) -> None:
        """Start automatic account polling in background thread."""
        self._refresh_interval = interval
        self._polling_enabled = True
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(
                target=self._polling_loop,
                daemon=True,
                name="AccountMonitor"
            )
            self._thread.start()

    def stop_polling(self) -> None:
        """Stop background polling."""
        self._polling_enabled = False
        self._refresh_event.set()  # Wake up any waiting pollers
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def _polling_loop(self) -> None:
        """Background thread: poll account info at regular intervals."""
        while self._polling_enabled:
            try:
                self.refresh()
            except Exception:
                pass  # Connection errors handled in refresh()
            # Wait for interval or stop signal
            if self._refresh_event.wait(timeout=self._refresh_interval):
                # Event was set (stop signal)
                break

    def refresh(self) -> AccountSnapshot:
        """Fetch and cache the latest account snapshot from MT5.

        Returns:
            AccountSnapshot with current or last-known account data.

        Note:
            If MT5 is disconnected, returns last known snapshot with
            is_connected=False.
        """
        now = datetime.now(timezone.utc)
        with self._lock:
            try:
                # Get account info via discover()
                caps = self._broker.discover()
                account: BrokerAccount = caps.account

                if account is None:
                    raise BrokerUnavailable("Account info is not available from broker")

                # Calculate floating P/L and margin level
                floating_pl = account.equity - account.balance
                margin_level = None
                if account.margin_used > 0:
                    margin_level = (account.equity / account.margin_used) * 100
                elif account.equity > 0 and account.margin_used == 0:
                    margin_level = 999.0  # No positions, margin level is infinite/very high

                # Get broker name from caps
                broker_name = caps.broker_name

                snapshot = AccountSnapshot(
                    timestamp=now,
                    balance=account.balance,
                    equity=account.equity,
                    floating_pl=floating_pl,
                    used_margin=account.margin_used,
                    free_margin=account.free_margin,
                    margin_level_pct=margin_level,
                    account_number=account.account_number,
                    account_currency=account.account_currency,
                    account_type=account.account_type.upper() if account.account_type else None,
                    broker_name=broker_name,
                    is_connected=True,
                    last_error=None,
                )
                self._last_snapshot = snapshot
                self._last_successful_time = now
                return snapshot

            except (BrokerUnavailable, ConnectionError) as e:
                # Connection error - return last known snapshot as stale
                if self._last_snapshot is not None:
                    stale_snapshot = AccountSnapshot(
                        timestamp=self._last_snapshot.timestamp,
                        balance=self._last_snapshot.balance,
                        equity=self._last_snapshot.equity,
                        floating_pl=self._last_snapshot.floating_pl,
                        used_margin=self._last_snapshot.used_margin,
                        free_margin=self._last_snapshot.free_margin,
                        margin_level_pct=self._last_snapshot.margin_level_pct,
                        account_number=self._last_snapshot.account_number,
                        account_currency=self._last_snapshot.account_currency,
                        account_type=self._last_snapshot.account_type,
                        broker_name=self._last_snapshot.broker_name,
                        is_connected=False,
                        last_error=str(e),
                    )
                    return stale_snapshot
                else:
                    # Never successfully connected
                    return AccountSnapshot(
                        timestamp=now,
                        balance=None,
                        equity=None,
                        floating_pl=None,
                        used_margin=None,
                        free_margin=None,
                        margin_level_pct=None,
                        account_number=None,
                        account_currency=None,
                        account_type=None,
                        broker_name=None,
                        is_connected=False,
                        last_error=str(e),
                    )
            except Exception as e:
                # Other errors - return last known or error snapshot
                return AccountSnapshot(
                    timestamp=now,
                    balance=None,
                    equity=None,
                    floating_pl=None,
                    used_margin=None,
                    free_margin=None,
                    margin_level_pct=None,
                    account_number=None,
                    account_currency=None,
                    account_type=None,
                    broker_name=None,
                    is_connected=False,
                    last_error=f"Unexpected error: {e}",
                )

    def get_snapshot(self) -> AccountSnapshot:
        """Get current or last known account snapshot."""
        if self._last_snapshot is None:
            # Force a refresh if we have never refreshed
            return self.refresh()
        return self._last_snapshot

    def is_connected(self) -> bool:
        """Check if account is currently connected."""
        snap = self.get_snapshot()
        return snap.is_connected

    def get_staleness(self) -> Optional[float]:
        """Get seconds since last successful snapshot, or None if never successful."""
        if self._last_successful_time is None:
            return None
        return (datetime.now(timezone.utc) - self._last_successful_time).total_seconds()


# Global singleton (for convenience)
_account_monitor: Optional[AccountMonitor] = None


def get_account_monitor(broker_adapter=None) -> AccountMonitor:
    """Get or create the global AccountMonitor instance."""
    global _account_monitor
    if _account_monitor is None:
        if broker_adapter is None:
            from vindex.brokers.registry import get_broker
            broker_adapter = get_broker("fbs_mt5")
        _account_monitor = AccountMonitor(broker_adapter)
    return _account_monitor
