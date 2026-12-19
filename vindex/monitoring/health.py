"""System health monitoring (Milestone 12, Sections 14).

Persistent health records for every system component, heartbeats, watchdog
checks, component status reporting, system health summaries, structured event
logging and error classification. A critical component failure (status
ERROR) blocks new trade entries; controlled recovery never bypasses the risk
controls (Section 14).
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from vindex.brokers.base import BrokerAdapter, BrokerError, BrokerUnavailable
from vindex.config.settings import Settings
from vindex.execution import ExecutionGateway
from vindex.log import log_event
from vindex.market.data_validation import DatasetQuality
from vindex.market.data_manager import DataManager
from vindex.risk import ExposureMonitor, RiskEngine
from vindex.strategies import StrategyOrchestrator

HEALTH_OK = "OK"
HEALTH_DEGRADED = "DEGRADED"
HEALTH_ERROR = "ERROR"
HEALTH_NONE = "NONE"

COMPONENT_BROKER = "broker"
COMPONENT_DATA = "data_manager"
COMPONENT_SESSIONS = "market_sessions"
COMPONENT_STRATEGIES = "strategy_engine"
COMPONENT_RISK = "risk_engine"
COMPONENT_EXECUTION = "execution_gateway"
COMPONENT_LEARNING = "learning_engine"
COMPONENT_DATABASE = "database"
COMPONENT_LOOP = "autonomous_loop"
COMPONENT_EXPOSURE = "exposure"
COMPONENT_LOSSES = "losses"
COMPONENT_REJECTIONS = "order_rejections"
COMPONENT_ERRORS = "abnormal_errors"

STALE_TICK_SECONDS = 30.0     # data freshness threshold
FUTURE_TICK_SECONDS = 5.0     # quote timestamp sanity
LATENCY_WARN_MS = 5000.0      # execution pipeline latency warning

_VERDICTS = ("HEALTHY", "DEGRADED", "CRITICAL")


@dataclass
class ComponentHealth:
    """Health status of one component (Section 14)."""

    component: str
    status: str                 # "OK" | "DEGRADED" | "ERROR" | "NONE"
    details: str = ""
    latency_ms: float = 0.0
    timestamp: str = ""

    @property
    def critical(self) -> bool:
        return self.status == HEALTH_ERROR


@dataclass
class SystemHealthSummary:
    """Aggregate system health (Section 14)."""

    verdict: str                # "HEALTHY" | "DEGRADED" | "CRITICAL"
    components: list
    health_records: int
    timestamp: str


class HealthMonitor:
    """Records and reports persistent health for every system component.

    Components monitored: broker connectivity, account availability, market
    data freshness, quote timestamp consistency, market session availability,
    strategy engine, risk engine, execution gateway, learning engine, database,
    autonomous loop health, open positions and exposure, daily/weekly losses,
    execution latency and order rejections (Section 14).
    """

    MAX_LOOP_AGE_SECONDS = 60.0  # autonomous loop heartbeat freshness (Section 14)

    def __init__(
        self,
        settings: Optional[Settings] = None,
        broker: Optional[BrokerAdapter] = None,
        data_manager: Optional[DataManager] = None,
        strategy_orchestrator: Optional[StrategyOrchestrator] = None,
        risk_engine: Optional[RiskEngine] = None,
        exposure_monitor: Optional[ExposureMonitor] = None,
        execution_gateway: Optional[ExecutionGateway] = None,
        learning_store=None,
        autonomous_loop=None,
    ):
        self._settings = settings or Settings()
        self._broker = broker
        self._data_manager = data_manager
        self._strategy_orchestrator = strategy_orchestrator
        self._risk_engine = risk_engine
        self._exposure_monitor = exposure_monitor
        self._execution_gateway = execution_gateway
        self._learning_store = learning_store
        self._autonomous_loop = autonomous_loop
        self._last_results: list[ComponentHealth] = []
        self._last_loop_beat: Optional[str] = None

    # -- persistence / structured logging -----------------------------------------------------------------

    def _record(self, component: str, status: str, details: str = "", latency_ms: float = 0.0) -> ComponentHealth:
        health = ComponentHealth(
            component=component,
            status=status,
            details=details or "",
            latency_ms=latency_ms,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        if self._learning_store is not None:
            try:
                self._learning_store.health_add(component, status, details or "")
            except Exception as exc:  # noqa: BLE001 - monitoring must not crash the system
                log_event("monitoring.record_error", component=component, error=str(exc))
        log_event(
            "monitoring.health_check",
            component=component,
            status=status,
            details=details,
            latency_ms=round(latency_ms, 3),
        )
        return health

    def _ok(self, component: str, details: str = "", latency_ms: float = 0.0) -> ComponentHealth:
        return self._record(component, HEALTH_OK, details, latency_ms)

    def _degraded(self, component: str, details: str = "") -> ComponentHealth:
        return self._record(component, HEALTH_DEGRADED, details)

    def _error(self, component: str, details: str = "") -> ComponentHealth:
        return self._record(component, HEALTH_ERROR, details)

    def _none(self, component: str, details: str = "") -> ComponentHealth:
        return self._record(component, HEALTH_NONE, details)

    def recent_health(self, limit: int = 100) -> list[dict]:
        """Persistent health records (Section 15, newest first)."""
        store = self._learning_store
        if store is None:
            return []
        return store.health_all(limit=limit)

    # -- loop heartbeats and entry blocking ---------------------------------------------------------------------------

    def beat_loop(self) -> None:
        """Autonomous loop heartbeat (Section 14): the loop is alive and running."""
        self._last_loop_beat = datetime.now(timezone.utc).isoformat()
        self._record(COMPONENT_LOOP, HEALTH_OK, "loop heartbeat")

    def loop_stalled(self, max_age_seconds: Optional[float] = None) -> bool:
        """True when the autonomous loop heartbeat is stale (Section 14)."""
        age = None
        if self._last_loop_beat:
            try:
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(self._last_loop_beat)).total_seconds()
            except ValueError:
                age = None
        if age is None:
            store = self._learning_store
            if store is None:
                return False
            try:
                rows = [r for r in store.health_all(limit=10) if r["component"] == COMPONENT_LOOP]
            except Exception:  # noqa: BLE001 - fail open on unreadable monitoring data
                return False
            if not rows:
                return False
            try:
                beat = datetime.fromisoformat(rows[0]["timestamp"])
            except (ValueError, TypeError):
                return False
            age = (datetime.now(timezone.utc) - beat).total_seconds()
        threshold = self.MAX_LOOP_AGE_SECONDS if max_age_seconds is None else max_age_seconds
        return age > threshold

    def blocks_new_entries(self) -> bool:
        """True when a critical component failure blocks new trade entries (Section 14).

        A stalled autonomous loop and any ERROR-status component from the
        current check cycle block new entries immediately. Recovery
        (`begin_recovery`) requires verified components and all safety
        controls; entries are not resumed simply because a connection
        returns.
        """
        if self.loop_stalled():
            return True
        return any(h.status == HEALTH_ERROR for h in self._last_results)

    # -- component checks ----------------------------------------------------------------------------------------

    def check_broker(self) -> ComponentHealth:
        """Broker connectivity + account availability (Section 14)."""
        if self._broker is None:
            return self._error(COMPONENT_BROKER, "no broker adapter configured")
        try:
            caps = self._broker.discover()
        except BrokerUnavailable as exc:
            return self._error(COMPONENT_BROKER, f"broker unavailable: {exc}")
        except BrokerError as exc:
            return self._error(COMPONENT_BROKER, f"broker error: {exc}")
        except Exception as exc:  # noqa: BLE001
            return self._error(COMPONENT_BROKER, f"unexpected error: {exc}")
        account = caps.account
        if account is None:
            return self._error(COMPONENT_BROKER, "no account discovered")
        if not account.trading_allowed:
            return self._error(COMPONENT_BROKER, "trading not allowed on the account")
        # DEMO environment enforcement (Section 19, Milestone 13 TASK 6).
        if self._settings.demo_enabled() and (account.account_type or "") != "DEMO":
            return self._error(
                COMPONENT_BROKER,
                f"account type {account.account_type or 'UNKNOWN'} is not a DEMO account (Section 19)",
            )
        start = time.monotonic()
        try:
            heartbeat = self._broker.heartbeat()
        except Exception as exc:  # noqa: BLE001
            return self._error(COMPONENT_BROKER, f"heartbeat error: {exc}")
        latency_ms = (time.monotonic() - start) * 1000.0
        if not heartbeat:
            return self._degraded(COMPONENT_BROKER, f"heartbeat suspect (latency {latency_ms:.1f} ms)")
        broker_name = getattr(caps, "broker_name", "") or getattr(self._broker, "name", "") or "unknown"
        return self._ok(COMPONENT_BROKER, f"connected: {broker_name}", latency_ms)

    def check_data(self) -> ComponentHealth:
        """Market data freshness + quote timestamp consistency (Section 14, 11)."""
        dm = self._data_manager
        symbols = sorted(dm.symbols()) if dm is not None else []
        if not symbols:
            return self._none(COMPONENT_DATA, "no symbols yet")
        problems = []
        for symbol in symbols:
            tick = dm.latest_tick(symbol)
            if tick is None:
                problems.append(f"{symbol}: no quotes yet")
                continue
            now = datetime.now(timezone.utc)
            age = (now - tick.time).total_seconds()
            if age > STALE_TICK_SECONDS:
                problems.append(f"{symbol}: stale quotes (age {age:.0f}s > {STALE_TICK_SECONDS:.0f}s)")
            if (tick.time - now).total_seconds() > FUTURE_TICK_SECONDS:
                problems.append(f"{symbol}: future-dated quote")
            if not (tick.bid > 0 and tick.ask > 0):
                problems.append(f"{symbol}: invalid quote values (bid {tick.bid}, ask {tick.ask})")
            quality = dm.quality(symbol)
            if quality != DatasetQuality.PRISTINE:
                problems.append(f"{symbol}: dataset quality {getattr(quality, 'value', quality)}")
        if problems:
            return self._degraded(COMPONENT_DATA, "; ".join(problems))
        return self._ok(COMPONENT_DATA, f"{len(symbols)} symbol(s) fresh")

    def check_market_sessions(self) -> ComponentHealth:
        """Market session availability (Section 14)."""
        broker = self._broker
        if broker is None:
            return self._none(COMPONENT_SESSIONS, "no broker adapter")
        try:
            caps = broker.discover()
        except BrokerError as exc:
            return self._error(COMPONENT_SESSIONS, f"broker unavailable: {exc}")
        sessions = tuple(caps.trading_sessions or ())
        if not sessions:
            return self._ok(COMPONENT_SESSIONS, "no session restrictions reported")
        return self._ok(COMPONENT_SESSIONS, f"sessions active: {', '.join(sessions)}")

    def check_strategies(self) -> ComponentHealth:
        """Strategy engine health (Section 14)."""
        orch = self._strategy_orchestrator
        if orch is None:
            return self._error(COMPONENT_STRATEGIES, "no strategy orchestrator")
        strategies = orch.catalogue.strategies
        if not strategies:
            return self._degraded(COMPONENT_STRATEGIES, "strategy catalogue is empty")
        return self._ok(COMPONENT_STRATEGIES, f"{len(strategies)} strategies loaded")

    def check_risk(self) -> ComponentHealth:
        """Risk engine health: hard ceilings intact, circuit breaker state (Section 14)."""
        risk = self._risk_engine
        if risk is None:
            return self._error(COMPONENT_RISK, "no risk engine")
        if risk.ceilings() != self._settings.risk:
            return self._degraded(COMPONENT_RISK, "risk ceilings diverged from settings")
        stop = risk.emergency_stop()
        if stop is not None and stop.is_engaged():
            reasons = "; ".join(stop.check()) or "engaged"
            return self._error(COMPONENT_RISK, f"emergency stop engaged: {reasons}")
        return self._ok(COMPONENT_RISK, "hard risk ceilings intact")

    def circuit_breaker_engaged(self) -> bool:
        """Whether the emergency stop (circuit breaker) is engaged."""
        risk = self._risk_engine
        if risk is None or risk.emergency_stop() is None:
            return False
        return risk.emergency_stop().is_engaged()

    def check_execution(self) -> ComponentHealth:
        """Execution gateway health + execution latency (Section 14)."""
        gateway = self._execution_gateway
        if gateway is None:
            return self._error(COMPONENT_EXECUTION, "no execution gateway")
        start = time.monotonic()
        try:
            gateway.reconcile()
        except BrokerError as exc:
            return self._degraded(COMPONENT_EXECUTION, f"reconciliation failed: {exc}")
        except Exception as exc:  # noqa: BLE001
            return self._error(COMPONENT_EXECUTION, f"execution pipeline error: {exc}")
        latency_ms = (time.monotonic() - start) * 1000.0
        if latency_ms > LATENCY_WARN_MS:
            return self._degraded(
                COMPONENT_EXECUTION, f"high execution pipeline latency ({latency_ms:.0f} ms)"
            )
        return self._ok(COMPONENT_EXECUTION, "gateway operational", latency_ms)

    def check_learning(self) -> ComponentHealth:
        """Learning engine health: store counts (Section 14)."""
        store = self._learning_store
        if store is None:
            return self._error(COMPONENT_LEARNING, "no learning store")
        try:
            records = store.count()
            store.health_all()
        except Exception as exc:  # noqa: BLE001
            return self._error(COMPONENT_LEARNING, f"learning store error: {exc}")
        return self._ok(COMPONENT_LEARNING, f"{records} learning record(s) stored")

    def check_database(self) -> ComponentHealth:
        """Database availability (Section 14)."""
        store = self._learning_store
        if store is None:
            return self._none(COMPONENT_DATABASE, "no learning store configured")
        try:
            rows = store.health_all()
        except Exception as exc:  # noqa: BLE001
            return self._error(COMPONENT_DATABASE, f"database unavailable: {exc}")
        return self._ok(COMPONENT_DATABASE, f"{len(rows)} health record(s) readable")

    def check_loop(self) -> ComponentHealth:
        """Autonomous loop health (Section 14)."""
        loop = self._autonomous_loop
        if loop is None:
            return self._none(COMPONENT_LOOP, "no autonomous loop")
        if not bool(getattr(loop, "running", True)):
            return self._degraded(COMPONENT_LOOP, "autonomous loop stopped")
        return self._ok(COMPONENT_LOOP, "autonomous loop running")

    def _exposure_summary(self):
        exposure = self._exposure_monitor
        if exposure is None:
            return None
        equity = free_margin = 0.0
        if self._broker is not None:
            try:
                caps = self._broker.discover()
                if caps.account is not None:
                    equity = caps.account.equity
                    free_margin = caps.account.free_margin
            except BrokerError:
                pass  # the broker check reports it
        return exposure.summary(equity, free_margin)

    def check_exposure(self) -> ComponentHealth:
        """Open positions and exposure (Section 10, 14)."""
        summary = self._exposure_summary()
        if summary is None:
            return self._none(COMPONENT_EXPOSURE, "no exposure monitor")
        ceilings = self._settings.risk
        details = (
            f"open_positions={summary.open_positions}, open_risk={summary.open_risk_usd:.2f} USD, "
            f"daily_pnl={summary.daily_pnl_usd:+.2f}, weekly_pnl={summary.weekly_pnl_usd:+.2f} USD"
        )
        if summary.open_positions > ceilings.max_simultaneous_positions:
            return self._degraded(
                COMPONENT_EXPOSURE,
                details + f" (positions exceed ceiling {ceilings.max_simultaneous_positions})",
            )
        return self._ok(COMPONENT_EXPOSURE, details)

    def check_losses(self) -> ComponentHealth:
        """Daily and weekly losses against the hard ceilings (Section 10, 14)."""
        summary = self._exposure_summary()
        if summary is None:
            return self._none(COMPONENT_LOSSES, "no exposure monitor")
        ceilings = self._settings.risk
        problems = []
        if summary.daily_loss_exceeded:
            problems.append(f"daily loss ceiling exceeded ({ceilings.max_daily_loss_pct}%)")
        if summary.weekly_loss_exceeded:
            problems.append(f"weekly loss ceiling exceeded ({ceilings.max_weekly_loss_pct}%)")
        if problems:
            return self._degraded(COMPONENT_LOSSES, "; ".join(problems))
        return self._ok(
            COMPONENT_LOSSES,
            f"daily {summary.daily_pnl_usd:+.2f}, weekly {summary.weekly_pnl_usd:+.2f} USD",
        )

    # -- order rejections and abnormal errors -------------------------------------------------------------------

    def record_order_rejection(self, symbol: str, reason: str) -> None:
        """Record an order rejection (Section 14)."""
        self._record(COMPONENT_REJECTIONS, HEALTH_DEGRADED, f"order rejected: {symbol}: {reason}")

    def recent_rejections(self, limit: int = 20) -> list[dict]:
        """Recent order rejections (Section 14)."""
        store = self._learning_store
        if store is None:
            return []
        records = [
            r for r in store.health_all(limit=100)
            if r["component"] == COMPONENT_REJECTIONS and "order rejected" in (r["details"] or "")
        ]
        return records[:limit]

    def check_order_rejections(self) -> ComponentHealth:
        store = self._learning_store
        if store is None:
            return self._none(COMPONENT_REJECTIONS, "no learning store")
        records = [
            r for r in store.health_all(limit=100)
            if r["component"] == COMPONENT_REJECTIONS and "order rejected" in (r["details"] or "")
        ]
        if records:
            last = records[0]["details"] or ""
            return self._degraded(COMPONENT_REJECTIONS, f"{len(records)} recent order rejection(s): {last}")
        return self._ok(COMPONENT_REJECTIONS, "no recent order rejections")

    def check_abnormal_errors(self) -> ComponentHealth:
        """Abnormal errors: ERROR-status records in the monitoring history (Section 13, 14).

        Reporting component: records from the current cycle are shown first,
        then recent history. Blocking of new entries uses `blocks_new_entries`.
        """
        current = [h for h in self._last_results if h.status == HEALTH_ERROR]
        if current:
            details = "; ".join(f"{h.component}: {h.details}" for h in current)
            return self._error(COMPONENT_ERRORS, f"{len(current)} error component(s) in the last check cycle: {details}")
        store = self._learning_store
        if store is None:
            return self._none(COMPONENT_ERRORS, "no learning store")
        try:
            errors = [r for r in store.health_all(limit=100) if r["status"] == HEALTH_ERROR]
        except Exception:  # noqa: BLE001
            return self._error(COMPONENT_ERRORS, "monitoring data unavailable")
        if errors:
            latest = errors[0]["details"] or ""
            return self._error(COMPONENT_ERRORS, f"{len(errors)} recent error record(s); latest: {latest}")
        return self._ok(COMPONENT_ERRORS, "no abnormal errors recorded")

    # -- heartbeat, watchdog, recovery --------------------------------------------------------------------------------

    def heartbeat(self) -> list[ComponentHealth]:
        """Run all component checks, persist records, return results (Section 14)."""
        checks = [
            self.check_broker,
            self.check_data,
            self.check_market_sessions,
            self.check_strategies,
            self.check_risk,
            self.check_execution,
            self.check_learning,
            self.check_database,
            self.check_loop,
            self.check_exposure,
            self.check_losses,
            self.check_order_rejections,
        ]
        results: list[ComponentHealth] = []
        for check in checks:
            try:
                results.append(check())
            except Exception as exc:  # noqa: BLE001 - monitoring must not crash the system
                component = check.__name__.removeprefix("check_")
                results.append(self._error(component, f"check error: {exc}"))
        self._last_results = results
        return results

    @staticmethod
    def _aggregate(results: list[ComponentHealth]) -> str:
        if any(h.status == HEALTH_ERROR for h in results):
            return "CRITICAL"
        if any(h.status == HEALTH_DEGRADED for h in results):
            return "DEGRADED"
        return "HEALTHY"

    def verdict(self) -> str:
        """Aggregate health verdict: HEALTHY | DEGRADED | CRITICAL."""
        return self._aggregate(self.heartbeat())

    def watchdog(self) -> dict:
        """Watchdog report: aggregate verdict with critical/degraded components (Section 14)."""
        results = self.heartbeat()
        verdict = self._aggregate(results)
        return {
            "verdict": verdict,
            "critical_components": [h.component for h in results if h.status == HEALTH_ERROR],
            "degraded_components": [h.component for h in results if h.status == HEALTH_DEGRADED],
        }

    def summary(self) -> SystemHealthSummary:
        """System health summary (Section 14)."""
        results = self.heartbeat()
        store = self._learning_store
        records = len(store.health_all(limit=100)) if store is not None else 0
        return SystemHealthSummary(
            verdict=self._aggregate(results),
            components=results,
            health_records=records,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    # -- controlled recovery --------------------------------------------------------------------------------------------

    def begin_recovery(self) -> dict:
        """Controlled recovery: risk controls verified before entries resume (Section 14).

        Never bypass risk controls during recovery: a recovery is allowed only
        when every component reports OK/DEGRADED and the hard ceilings are
        intact and loss ceilings are not exceeded.
        """
        self.heartbeat()
        blockers: list[str] = []
        for health in self._last_results:
            # Abnormal-errors is a reporting component (historical records);
            # current-cycle failures of all other components block recovery.
            if health.status == HEALTH_ERROR and health.component != COMPONENT_ERRORS:
                blockers.append(f"{health.component}: {health.details}")
        risk = self._risk_engine
        if risk is not None:
            if risk.ceilings() != self._settings.risk:
                blockers.append("risk ceilings diverged")
            stop = risk.emergency_stop()
            if stop is not None and stop.is_engaged():
                blockers.append(f"emergency stop engaged: {'; '.join(stop.check())}")
        summary = self._exposure_summary()
        if summary is not None:
            if summary.daily_loss_exceeded:
                blockers.append("daily loss ceiling exceeded")
            if summary.weekly_loss_exceeded:
                blockers.append("weekly loss ceiling exceeded")
            if summary.open_positions > self._settings.risk.max_simultaneous_positions:
                blockers.append("simultaneous position ceiling exceeded")
        report = {
            "allowed": not blockers,
            "blockers": blockers,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if blockers:
            self._record(COMPONENT_RISK, HEALTH_ERROR, "recovery blocked: " + "; ".join(blockers))
        return report

    def shutdown(self) -> None:
        """Graceful shutdown: record the shutdown event."""
        log_event("monitoring.shutdown")
