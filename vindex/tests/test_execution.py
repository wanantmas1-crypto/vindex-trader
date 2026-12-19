"""Tests for the execution gateway: validation, duplicate prevention, reconciliation, position manager (Milestone 10)."""

from __future__ import annotations

import pytest

from vindex.brokers import DemoBrokerAdapter
from vindex.config import Settings
from vindex.execution import ExecutionGateway, PositionManager, Reconciler
from vindex.market.data_manager import DataManager
from vindex.models import Direction, ExecutionResult, OrderRequest
from vindex.risk import ExposureMonitor, RiskEngine


@pytest.fixture()
def broker():
    return DemoBrokerAdapter()


@pytest.fixture()
def data_manager(broker):
    manager = DataManager(broker)
    manager._setup_symbol("XAUUSD")
    manager.on_tick(broker.tick())
    return manager


@pytest.fixture()
def gateway(broker, data_manager, tmp_path):
    # Use a temp emergency-stop file: the real user's file must never be
    # mutated by tests (Section 14).
    settings = Settings()
    settings.emergency_stop_file = tmp_path / "emergency_stop.json"
    exposure = ExposureMonitor(settings)
    risk = RiskEngine(settings, broker)
    return ExecutionGateway(broker, risk, exposure, data_manager=data_manager)


class TestExecutionGateway:
    def test_execute_approved(self, gateway):
        request = OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0, take_profit=1805.0, idempotency_key="k-1", bar_time="2026-12-01T00:00:00Z")
        result = gateway.execute(request)
        assert result.success is True
        assert isinstance(result.ticket, int)
        assert result.error == ""
        # Exposure registered (Section 12).
        assert gateway._exposure_monitor.open_risk_usd() > 0

    def test_execute_rejected_without_stop_loss(self, gateway):
        result = gateway.execute(OrderRequest("XAUUSD", Direction.BUY, 1.0, take_profit=1805.0, bar_time="2026-12-01T00:00:01Z"))
        assert result.success is False
        assert ("stop-loss" in result.error.lower()) or ("missing_sl" in result.error.lower())

    def test_execute_blocked_when_emergency_stop_engaged(self, gateway):
        gateway._risk_engine.emergency_stop().engage("drawdown limit")
        result = gateway.execute(OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0, take_profit=1805.0, bar_time="2026-12-01T00:00:09Z"))
        assert result.success is False

    def test_execute_duplicate_key_blocked(self, gateway):
        first = gateway.execute(
            OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0, take_profit=1805.0, idempotency_key="dup-key", bar_time="2026-12-01T00:00:02Z")
        )
        assert first.success is True
        second = gateway.execute(
            OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0, take_profit=1805.0, idempotency_key="dup-key", bar_time="2026-12-01T00:00:03Z")
        )
        assert second.success is False
        assert "duplicate order key" in second.error

    def test_validate_reports_reasons(self, gateway):
        validation = gateway.validate(OrderRequest("XAUUSD", Direction.BUY, 1.0))
        assert validation.approved is False
        assert validation.reasons

    def test_20_thread_race_exactly_one_entry_succeeds(self, gateway):
        import threading
        results = []
        lock = threading.Lock()
        bar_time = "2026-12-01T00:05:00Z"
        def worker(i):
            req = OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0, take_profit=1805.0, idempotency_key=f"race-{i}", bar_time=bar_time)
            r = gateway.execute(req)
            with lock:
                results.append(r.success)
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
        for t in threads: t.start()
        for t in threads: t.join(timeout=30)
        assert sum(1 for r in results if r) == 1, f"expected exactly 1 success, got {results}"


class TestReconciler:
    def test_reconcile_adds_untracked_positions(self, broker, data_manager):
        exposure = ExposureMonitor(Settings())
        reconciler = Reconciler(broker, exposure)
        # Create a broker position without internal tracking (e.g., after reconnection).
        broker.place_order(OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0))
        assert exposure.open_risk_usd() == 0.0
        summary = reconciler.reconcile()
        assert summary["unknown_added"] == 1
        assert exposure.open_risk_usd() > 0

    def test_reconcile_reports_reconciled(self, broker, data_manager, tmp_path):
        settings = Settings()
        settings.emergency_stop_file = tmp_path / "emergency_stop.json"
        exposure = ExposureMonitor(settings)
        reconciler = Reconciler(broker, exposure)
        gateway = ExecutionGateway(broker, RiskEngine(settings, broker), exposure, data_manager=data_manager)
        gateway.execute(OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0, take_profit=1805.0, idempotency_key="k-r", bar_time="2026-12-01T00:01:00Z"))
        summary = reconciler.reconcile()
        assert summary["reconciled"] == 1


class TestPositionManager:
    def test_open_positions_and_dynamic_stop(self, broker, gateway):
        gateway.execute(OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0, take_profit=1805.0, idempotency_key="k-m", bar_time="2026-12-01T00:02:00Z"))
        manager = PositionManager(broker, gateway._risk_engine, gateway._exposure_monitor)
        positions = manager.open_positions()
        assert len(positions) == 1
        new_stop = positions[0].open_price - 0.5
        result = manager.place_dynamic_stop(positions[0].ticket, new_stop)
        assert result.success is True
        assert manager.open_positions()[0].stop_loss == pytest.approx(new_stop)

    def test_place_dynamic_stop_rejects_invalid_stop(self, broker, gateway):
        gateway.execute(OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0, take_profit=1805.0, idempotency_key="k-m2", bar_time="2026-12-01T00:02:01Z"))
        manager = PositionManager(broker, gateway._risk_engine, gateway._exposure_monitor)
        positions = manager.open_positions()
        # BUY: stop at/above entry is invalid.
        result = manager.place_dynamic_stop(positions[0].ticket, positions[0].open_price + 5.0)
        assert result.success is False

    def test_close_partial(self, broker, gateway):
        gateway.execute(OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0, take_profit=1805.0, idempotency_key="k-m3", bar_time="2026-12-01T00:02:02Z"))
        manager = PositionManager(broker, gateway._risk_engine, gateway._exposure_monitor)
        ticket = manager.open_positions()[0].ticket
        result = manager.close_partial(ticket, 0.5)
        assert result.success is True
        remaining = manager.open_positions()
        assert len(remaining) == 1
        assert remaining[0].volume == pytest.approx(0.5)

    def test_close_partial_rejects_bad_fraction(self, broker, gateway):
        gateway.execute(OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0, take_profit=1805.0, idempotency_key="k-m4", bar_time="2026-12-01T00:02:03Z"))
        manager = PositionManager(broker, gateway._risk_engine, gateway._exposure_monitor)
        ticket = manager.open_positions()[0].ticket
        assert manager.close_partial(ticket, 0.0).success is False
        assert manager.close_partial(ticket, 1.5).success is False

    def test_close_unknown_ticket(self, broker, gateway):
        manager = PositionManager(broker, gateway._risk_engine, gateway._exposure_monitor)
        assert manager.close_partial(999999, 0.5).success is False
        assert manager.place_dynamic_stop(999999, 1790.0).success is False
