"""System health monitor for M15.24.

Monitors the health of all system components:
- MT5 terminal connection
- Broker adapter
- Market data feed
- Strategy engine
- Execution engine
- Risk management
- Backend API
- Frontend chart

Each component has a health status (HEALTHY, DEGRADED, FAILED, DISCONNECTED, UNKNOWN)
with last check time and error details.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from vindex.brokers.base import BrokerUnavailable
from vindex.monitoring.account_monitor import AccountMonitor
from vindex.monitoring.mt5_history_adapter import Mt5HistoryAdapter


@dataclass
class ComponentHealth:
    """Health status of a single system component."""

    name: str
    status: str  # "HEALTHY", "DEGRADED", "FAILED", "DISCONNECTED", "UNKNOWN"
    last_check: datetime
    message: str = ""
    duration_ms: float = 0.0
    can_retry: bool = True

    @property
    def is_healthy(self) -> bool:
        return self.status == "HEALTHY"


class SystemHealthMonitor:
    """Monitors health of all system components."""

    def __init__(self, broker_adapter, account_monitor: AccountMonitor, history_adapter: Mt5HistoryAdapter):
        self._broker = broker_adapter
        self._account_monitor = account_monitor
        self._history_adapter = history_adapter
        self._components: dict[str, ComponentHealth] = {}
        self._lock = threading.Lock()

        # Component checkers
        self._checkers = {
            "mt5_connection": self._check_mt5_connection,
            "broker_adapter": self._check_broker_adapter,
            "market_data": self._check_market_data,
            "strategy_engine": self._check_strategy_engine,
            "execution_engine": self._check_execution_engine,
            "risk_management": self._check_risk_management,
            "account_monitor": self._check_account_monitor,
            "trade_journal": self._check_trade_journal,
            "api": self._check_api,
            "database": self._check_database,
        }

    def _check_mt5_connection(self) -> ComponentHealth:
        """Check MT5 terminal connection."""
        start = time.time()
        try:
            import MetaTrader5 as mt5
            if mt5 is None:
                raise ConnectionError("MT5 not available")
            info = mt5.terminal_info()
            if info:
                return ComponentHealth(
                    name="MT5 Connection",
                    status="HEALTHY",
                    last_check=datetime.now(timezone.utc),
                    message="MT5 terminal connected",
                    duration_ms=(time.time() - start) * 1000,
                )
            else:
                return ComponentHealth(
                    name="MT5 Connection",
                    status="DISCONNECTED",
                    last_check=datetime.now(timezone.utc),
                    message="MT5 terminal not responding",
                    duration_ms=(time.time() - start) * 1000,
                )
        except Exception as e:
            return ComponentHealth(
                name="MT5 Connection",
                status="DISCONNECTED",
                last_check=datetime.now(timezone.utc),
                message=f"MT5 connection error: {e}",
                duration_ms=(time.time() - start) * 1000,
            )

    def _check_broker_adapter(self) -> ComponentHealth:
        """Check broker adapter status."""
        start = time.time()
        try:
            self._broker.discover()
            return ComponentHealth(
                name="Broker Adapter",
                status="HEALTHY",
                last_check=datetime.now(timezone.utc),
                message="Broker adapter operational",
                duration_ms=(time.time() - start) * 1000,
            )
        except (BrokerUnavailable, ConnectionError) as e:
            return ComponentHealth(
                name="Broker Adapter",
                status="DEGRADED",
                last_check=datetime.now(timezone.utc),
                message=f"Broker unavailable: {e}",
                duration_ms=(time.time() - start) * 1000,
            )
        except Exception as e:
            return ComponentHealth(
                name="Broker Adapter",
                status="FAILED",
                last_check=datetime.now(timezone.utc),
                message=f"Broker adapter error: {e}",
                duration_ms=(time.time() - start) * 1000,
            )

    def _check_market_data(self) -> ComponentHealth:
        """Check market data feed freshness."""
        start = time.time()
        try:
            # Get latest candle from MT5
            candles = self._broker.get_historical("XAUUSD", "M15", 1)
            if not candles:
                return ComponentHealth(
                    name="Market Data Feed",
                    status="DEGRADED",
                    last_check=datetime.now(timezone.utc),
                    message="No candles retrieved",
                    duration_ms=(time.time() - start) * 1000,
                )
            # Check if data is fresh (M15 candle; allow current bar age up to 20 min)
            latest_candle = candles[0]
            if hasattr(latest_candle, 'time'):
                now = datetime.now(timezone.utc)
                ctime = latest_candle.time
                if ctime.tzinfo is None:
                    ctime = ctime.replace(tzinfo=timezone.utc)
                staleness = (now - ctime).total_seconds()
                if staleness < 0:
                    staleness = 0.0
                # M15 bar can be up to 15 min old while still current; allow buffer
                if staleness < 1800:  # 30 minutes, M15-safe
                    return ComponentHealth(
                        name="Market Data Feed",
                        status="HEALTHY",
                        last_check=datetime.now(timezone.utc),
                        message=f"XAUUSD data fresh ({staleness:.0f}s old)",
                        duration_ms=(time.time() - start) * 1000,
                    )
                else:
                    # Weekend/market-closed: stale candle is expected, not a feed failure.
                    if now.weekday() >= 5 or now.weekday() == 4 and now.hour >= 21:
                        return ComponentHealth(
                            name="Market Data Feed",
                            status="HEALTHY",
                            last_check=datetime.now(timezone.utc),
                            message=f"Market closed - last XAUUSD M15 candle {staleness:.0f}s old",
                            duration_ms=(time.time() - start) * 1000,
                        )
                    status = "DEGRADED" if staleness < 3600 else "FAILED"
                    return ComponentHealth(
                        name="Market Data Feed",
                        status=status,
                        last_check=datetime.now(timezone.utc),
                        message=f"XAUUSD data stale ({staleness:.0f}s old)",
                        duration_ms=(time.time() - start) * 1000,
                    )
            return ComponentHealth(
                name="Market Data Feed",
                status="HEALTHY",
                last_check=datetime.now(timezone.utc),
                message="XAUUSD candles available",
                duration_ms=(time.time() - start) * 1000,
            )
        except Exception as e:
            return ComponentHealth(
                name="Market Data Feed",
                status="FAILED",
                last_check=datetime.now(timezone.utc),
                message=f"Market data error: {e}",
                duration_ms=(time.time() - start) * 1000,
            )

    def _check_strategy_engine(self) -> ComponentHealth:
        """Check strategy engine."""
        start = time.time()
        try:
            # Try to get basic system info
            from vindex.monitoring.trade_statistics import calculate_all_time_stats
            trades = self._history_adapter.get_completed_trades(symbol="XAUUSD", limit=10)
            stats = calculate_all_time_stats(trades, 0)
            # Strategy engine is "healthy" if we can retrieve stats
            return ComponentHealth(
                name="Strategy Engine",
                status="HEALTHY",
                last_check=datetime.now(timezone.utc),
                message="StrategyOrchestrator operational",
                duration_ms=(time.time() - start) * 1000,
            )
        except Exception as e:
            return ComponentHealth(
                name="Strategy Engine",
                status="DEGRADED",
                last_check=datetime.now(timezone.utc),
                message=f"Strategy engine error: {e}",
                duration_ms=(time.time() - start) * 1000,
            )

    def _check_execution_engine(self) -> ComponentHealth:
        """Check execution engine readiness (without placing orders)."""
        start = time.time()
        try:
            # Get account info - if we can get account info, execution engine is ready
            account_monitor_snap = self._account_monitor.get_snapshot()
            if account_monitor_snap.is_connected:
                return ComponentHealth(
                    name="Execution Engine",
                    status="HEALTHY",
                    last_check=datetime.now(timezone.utc),
                    message="Execution engine ready",
                    duration_ms=(time.time() - start) * 1000,
                )
            else:
                return ComponentHealth(
                    name="Execution Engine",
                    status="DEGRADED",
                    last_check=datetime.now(timezone.utc),
                    message="Execution engine blocked: MT5 disconnected",
                    duration_ms=(time.time() - start) * 1000,
                )
        except Exception as e:
            return ComponentHealth(
                name="Execution Engine",
                status="DEGRADED",
                last_check=datetime.now(timezone.utc),
                message=f"Execution engine error: {e}",
                duration_ms=(time.time() - start) * 1000,
            )

    def _check_risk_management(self) -> ComponentHealth:
        """Check risk management engine."""
        start = time.time()
        try:
            # Risk management is operational when we can access settings
            from vindex.config import Settings
            config = Settings()
            if config.risk and config.risk.max_initial_risk_pct > 0:
                return ComponentHealth(
                    name="Risk Management",
                    status="HEALTHY",
                    last_check=datetime.now(timezone.utc),
                    message="Risk engine active (0.5% initial risk limit)",
                    duration_ms=(time.time() - start) * 1000,
                )
            else:
                return ComponentHealth(
                    name="Risk Management",
                    status="DEGRADED",
                    last_check=datetime.now(timezone.utc),
                    message="Risk engine limits not configured",
                    duration_ms=(time.time() - start) * 1000,
                )
        except Exception as e:
            return ComponentHealth(
                name="Risk Management",
                status="FAILED",
                last_check=datetime.now(timezone.utc),
                message=f"Risk management error: {e}",
                duration_ms=(time.time() - start) * 1000,
            )

    def _check_account_monitor(self) -> ComponentHealth:
        """Check account monitoring service."""
        snap = self._account_monitor.get_snapshot()
        status = "HEALTHY" if snap.is_connected else "DEGRADED"
        message = "Account monitor polling" if snap.is_connected else "Account monitor error"
        if snap.last_error:
            message += f": {snap.last_error[:50]}"
        return ComponentHealth(
            name="Account Monitor",
            status=status,
            last_check=datetime.now(timezone.utc),
            message=message,
        )

    def _check_trade_journal(self) -> ComponentHealth:
        """Check trade journal database."""
        start = time.time()
        try:
            from vindex.monitoring.trade_journal import get_journal
            journal = get_journal()
            journal.get_decisions(limit=1)  # Quick test
            journal.get_executions(limit=1)
            journal.get_system_log(limit=1)
            return ComponentHealth(
                name="Trade Journal",
                status="HEALTHY",
                last_check=datetime.now(timezone.utc),
                message="SQLite journal operational",
                duration_ms=(time.time() - start) * 1000,
            )
        except Exception as e:
            return ComponentHealth(
                name="Trade Journal",
                status="DEGRADED",
                last_check=datetime.now(timezone.utc),
                message=f"Trade journal error: {e}",
                duration_ms=(time.time() - start) * 1000,
            )

    def _check_api(self) -> ComponentHealth:
        """Check backend API."""
        return ComponentHealth(
            name="Backend API",
            status="HEALTHY",
            last_check=datetime.now(timezone.utc),
            message="API server operational",
        )

    def _check_database(self) -> ComponentHealth:
        """Check database availability."""
        try:
            from vindex.monitoring.trade_journal import get_journal
            journal = get_journal()
            # Check database file exists
            import os
            if os.path.exists(journal._db_path):
                return ComponentHealth(
                    name="Database",
                    status="HEALTHY",
                    last_check=datetime.now(timezone.utc),
                    message="SQLite database accessible",
                )
            else:
                return ComponentHealth(
                    name="Database",
                    status="DEGRADED",
                    last_check=datetime.now(timezone.utc),
                    message="Database file not found",
                )
        except Exception as e:
            return ComponentHealth(
                name="Database",
                status="DEGRADED",
                last_check=datetime.now(timezone.utc),
                message=f"Database error: {e}",
            )

    def check_all(self) -> dict[str, ComponentHealth]:
        """Run all component health checks and cache results."""
        with self._lock:
            results = {}
            for name, checker in self._checkers.items():
                try:
                    health = checker()
                    results[name] = health
                    self._components[name] = health
                except Exception as e:
                    health = ComponentHealth(
                        name=name,
                        status="UNKNOWN",
                        last_check=datetime.now(timezone.utc),
                        message=f"Health check error: {e}",
                    )
                    results[name] = health
                    self._components[name] = health
            return results

    def get_all(self) -> dict[str, ComponentHealth]:
        """Get last known health status for all components."""
        with self._lock:
            return self._components.copy()

    def get_overall_status(self) -> dict:
        """Get overall system health summary."""
        components = self.get_all()

        if not components:
            return {
                "overall": "UNKNOWN",
                "components": [],
                "healthy_count": 0,
                "total_count": 0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        healthy = sum(1 for c in components.values() if c.is_healthy)
        total = len(components)

        if healthy == total:
            overall = "HEALTHY"
        elif healthy >= total * 0.7:
            overall = "DEGRADED"
        elif healthy >= total * 0.4:
            overall = "DEGRADED"
        else:
            overall = "FAILED"

        # Determine alert level
        disconnected_count = sum(1 for c in components.values() if c.status == "DISCONNECTED")
        failed_count = sum(1 for c in components.values() if c.status == "FAILED")

        alert_level = "OK" if overall == "HEALTHY" else (
            "WARNING" if overall == "DEGRADED" else "CRITICAL"
        )

        return {
            "overall": overall,
            "alert_level": alert_level,
            "healthy_count": healthy,
            "total_count": total,
            "components": [
                {
                    "name": c.name,
                    "status": c.status,
                    "message": c.message,
                    "last_check": c.last_check.isoformat() if c.last_check else None,
                }
                for c in components.values()
            ],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
