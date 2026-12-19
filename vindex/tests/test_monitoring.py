"""Tests for the system health monitor (Milestone 12, Section 14)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from vindex.brokers import BrokerUnavailable, DemoBrokerAdapter
from vindex.config import Settings
from vindex.config.settings import RiskCeilings
from vindex.execution import ExecutionGateway
from vindex.learning import LearningStore
from vindex.market.data_manager import DataManager
from vindex.models import Tick
from vindex.monitoring.health import (
    COMPONENT_DATA,
    COMPONENT_EXPOSURE,
    COMPONENT_LOSSES,
    COMPONENT_REJECTIONS,
    COMPONENT_RISK,
    HEALTH_DEGRADED,
    HEALTH_ERROR,
    HEALTH_OK,
    HealthMonitor,
)
from vindex.risk import ExposureMonitor, RiskEngine
from vindex.strategies import StrategyOrchestrator


class UnavailableBroker(DemoBrokerAdapter):
    def discover(self, symbol=None):
        raise BrokerUnavailable("terminal not connected")


class TestHealthMonitorBroker:
    def test_broker_ok(self, tmp_path):
        monitor = make_monitor(tmp_path)
        health = monitor.check_broker()
        assert health.status == HEALTH_OK
        assert health.critical is False

    def test_broker_unavailable_is_critical(self, tmp_path):
        monitor = make_monitor(tmp_path, broker=UnavailableBroker())
        health = monitor.check_broker()
        assert health.status == HEALTH_ERROR
        assert "unavailable" in health.details

    def test_heartbeat_persists_records(self, tmp_path):
        monitor = make_monitor(tmp_path)
        results = monitor.heartbeat()
        assert results and len(results) >= 10
        records = monitor.recent_health()
        assert len(records) >= len(results)
        assert {r["component"] for r in records} >= {h.component for h in results}

    def test_verdict_healthy(self, tmp_path):
        monitor = make_monitor(tmp_path)
        assert monitor.verdict() == "HEALTHY"
        report = monitor.watchdog()
        assert report["verdict"] == "HEALTHY"
        assert report["critical_components"] == []

    def test_critical_verdict_when_broker_unavailable(self, tmp_path):
        monitor = make_monitor(tmp_path, broker=UnavailableBroker())
        assert monitor.verdict() == "CRITICAL"
        assert monitor.watchdog()["critical_components"]


class TestHealthMonitorData:
    def test_stale_quotes_are_degraded(self, tmp_path):
        broker = DemoBrokerAdapter()
        settings = Settings()
        settings.db_path = tmp_path / "vindex.sqlite"
        dm = DataManager(broker, settings)
        dm.start()
        monitor = make_monitor(tmp_path, broker=broker, data_manager=dm, settings=settings)
        try:
            stale_tick = Tick(
                symbol="XAUUSD",
                time=datetime.now(timezone.utc) - timedelta(minutes=5),
                bid=2000.0,
                ask=2000.2,
            )
            dm.on_tick(stale_tick)
            health = monitor.check_data()
            assert health.status == HEALTH_DEGRADED
        finally:
            dm.stop()

    def test_no_symbols_is_none(self, tmp_path):
        monitor = make_monitor(tmp_path)
        health = monitor.check_data()
        assert health.status == "NONE"


class TestHealthMonitorRisk:
    def test_risk_ok(self, tmp_path):
        monitor = make_monitor(tmp_path)
        assert monitor.check_risk().status == HEALTH_OK

    def test_circuit_breaker_blocks_new_entries(self, tmp_path):
        settings = Settings()
        settings.db_path = tmp_path / "vindex.sqlite"
        settings.emergency_stop_file = tmp_path / "emergency_stop.json"
        broker = DemoBrokerAdapter()
        risk = RiskEngine(settings, broker)
        monitor = make_monitor(tmp_path, broker=broker, risk_engine=risk)
        risk.emergency_stop().engage("test: ceiling reached")
        assert monitor.check_risk().status == HEALTH_ERROR
        assert monitor.circuit_breaker_engaged() is True

    def test_recovery_blocked_when_ceilings_exceeded(self, tmp_path):
        settings = Settings()
        settings.risk = RiskCeilings(max_initial_risk_pct=0.5, max_simultaneous_positions=2, max_combined_open_risk_pct=1.0, max_daily_loss_pct=1.5, max_weekly_loss_pct=4.0, max_margin_allocation_pct=25.0)
        monitor = make_monitor(tmp_path, settings=settings)
        monitor._exposure_monitor.record_pnl(-1600.0)  # daily ceiling is 1.5% of 100000
        report = monitor.begin_recovery()
        assert report["allowed"] is False
        assert any("daily loss" in b for b in report["blockers"])

    def test_recovery_allowed_when_clean(self, tmp_path):
        monitor = make_monitor(tmp_path)
        report = monitor.begin_recovery()
        assert report["allowed"] is True
        assert report["blockers"] == []


class TestHealthMonitorExecutionAndLearning:
    def test_execution_gateway_health(self, tmp_path):
        monitor = make_monitor(tmp_path)
        health = monitor.check_execution()
        assert health.status == HEALTH_OK

    def test_learning_engine_health(self, tmp_path):
        monitor = make_monitor(tmp_path)
        assert monitor.check_learning().status == HEALTH_OK
        assert monitor.check_database().status == HEALTH_OK

    def test_abnormal_errors_recorded(self, tmp_path):
        monitor = make_monitor(tmp_path)
        monitor._record("broker", HEALTH_ERROR, "simulated failure")
        health = monitor.check_abnormal_errors()
        assert health.status == HEALTH_ERROR


class TestHealthMonitorExposureAndLosses:
    def test_exposure_reports_positions(self, tmp_path):
        monitor = make_monitor(tmp_path)
        monitor._exposure_monitor.record_new_position(risk_usd=10.0)
        health = monitor.check_exposure()
        assert health.status == HEALTH_OK
        assert "open_positions=1" in health.details

    def test_exposure_over_ceiling_is_degraded(self, tmp_path):
        settings = Settings()
        settings.risk = RiskCeilings(max_initial_risk_pct=0.5, max_simultaneous_positions=2, max_combined_open_risk_pct=1.0, max_daily_loss_pct=1.5, max_weekly_loss_pct=4.0, max_margin_allocation_pct=25.0)
        settings.db_path = tmp_path / "vindex.sqlite"
        broker = DemoBrokerAdapter()
        exposure = ExposureMonitor(settings)
        # 2 simultaneous positions is the Section 10 ceiling; a 3rd exceeds it.
        exposure.record_new_position(risk_usd=10.0)
        exposure.record_new_position(risk_usd=10.0)
        exposure.record_new_position(risk_usd=10.0)
        monitor = make_monitor(tmp_path, broker=broker, exposure_monitor=exposure, settings=settings)
        health = monitor.check_exposure()
        assert health.status == HEALTH_DEGRADED
        assert "exceed ceiling 2" in health.details

    def test_losses_exceeded_is_degraded(self, tmp_path):
        settings = Settings()
        settings.risk = RiskCeilings(max_initial_risk_pct=0.5, max_simultaneous_positions=2, max_combined_open_risk_pct=1.0, max_daily_loss_pct=1.5, max_weekly_loss_pct=4.0, max_margin_allocation_pct=25.0)
        monitor = make_monitor(tmp_path, settings=settings)
        monitor._exposure_monitor.record_pnl(-1600.0)
        health = monitor.check_losses()
        assert health.status == HEALTH_DEGRADED
        assert "daily loss ceiling exceeded" in health.details

    def test_order_rejections_monitored(self, tmp_path):
        monitor = make_monitor(tmp_path)
        assert monitor.check_order_rejections().status == HEALTH_OK
        monitor.record_order_rejection("XAUUSD", "gateway rejected")
        assert len(monitor.recent_rejections()) == 1
        assert monitor.check_order_rejections().status == HEALTH_DEGRADED


class TestHealthMonitorSummary:
    def test_summary_and_shutdown(self, tmp_path):
        monitor = make_monitor(tmp_path)
        summary = monitor.summary()
        assert summary.verdict == "HEALTHY"
        assert summary.components
        assert summary.health_records >= len(summary.components)
        monitor.shutdown()  # must not raise

    def test_check_loop_without_loop_is_none(self, tmp_path):
        monitor = make_monitor(tmp_path)
        assert monitor.check_loop().status == "NONE"


def make_monitor(
    tmp_path,
    broker=None,
    data_manager=None,
    settings=None,
    risk_engine=None,
    exposure_monitor=None,
):
    """Build a HealthMonitor wired to demo components (Section 14)."""
    settings = settings or Settings()
    settings.db_path = tmp_path / "vindex.sqlite"
    broker = broker or DemoBrokerAdapter()
    store = LearningStore(settings.db_path)
    dm = data_manager
    risk = risk_engine or RiskEngine(settings, broker)
    exposure = exposure_monitor or ExposureMonitor(settings)
    gateway = ExecutionGateway(
        broker, risk, exposure, data_manager=dm, settings=settings
    )
    orchestrator = StrategyOrchestrator()
    return HealthMonitor(
        settings=settings,
        broker=broker,
        data_manager=dm,
        strategy_orchestrator=orchestrator,
        risk_engine=risk,
        exposure_monitor=exposure,
        execution_gateway=gateway,
        learning_store=store,
    )
