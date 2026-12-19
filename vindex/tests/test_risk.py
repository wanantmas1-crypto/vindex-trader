"""Tests for the risk engine, exposure monitor, portfolio manager, emergency stop and validation (Milestone 8)."""

from __future__ import annotations

from pathlib import Path

import pytest

from vindex.brokers import BrokerUnavailable, DemoBrokerAdapter
from vindex.config import Settings
from vindex.config.settings import RiskCeilings
from vindex.market.data_manager import DataManager
from vindex.models import Direction, OrderRequest, Position
from vindex.risk import (
    EmergencyStop,
    ExposureMonitor,
    PortfolioManager,
    PreTradeValidator,
    RiskEngine,
)


@pytest.fixture()
def broker():
    return DemoBrokerAdapter()


def _test_risk_ceilings():
    # Explicit legacy-style ceilings for stable test expectations (all below hard caps)
    return RiskCeilings(
        max_initial_risk_pct=0.5,
        max_simultaneous_positions=2,
        max_combined_open_risk_pct=1.0,
        max_daily_loss_pct=1.5,
        max_weekly_loss_pct=4.0,
        max_margin_allocation_pct=25.0,
    )


@pytest.fixture()
def risk_engine(broker):
    s = Settings()
    s.risk = _test_risk_ceilings()
    return RiskEngine(s, broker)


@pytest.fixture()
def exposure_monitor():
    s = Settings()
    s.risk = _test_risk_ceilings()
    return ExposureMonitor(s)


class TestRiskEngine:
    def test_ceilings_defaults(self, risk_engine):
        ceilings = risk_engine.ceilings()
        assert ceilings.max_initial_risk_pct == 0.5
        assert ceilings.max_simultaneous_positions == 2
        assert ceilings.max_combined_open_risk_pct == 1.0
        assert ceilings.max_daily_loss_pct == 1.5
        assert ceilings.max_weekly_loss_pct == 4.0
        assert ceilings.max_margin_allocation_pct == 25.0

    def test_calculate_position_risk_usd(self, risk_engine, broker):
        # entry 100, stop 95, BUY: risk = |(95 - 100)| / 0.1 * 1.0 * 1.0 = 50
        risk = risk_engine.calculate_position_risk_usd("XAUUSD", 100.0, 95.0, 1.0, Direction.BUY)
        assert risk == pytest.approx(50.0)

    def test_calculate_position_risk_usd_requires_stop_loss(self, risk_engine):
        with pytest.raises(ValueError):
            risk_engine.calculate_position_risk_usd("XAUUSD", 100.0, None, 1.0, Direction.BUY)

    def test_calculate_position_risk_usd_rejects_zero_risk(self, risk_engine):
        with pytest.raises(ValueError):
            risk_engine.calculate_position_risk_usd("XAUUSD", 100.0, 100.0, 1.0, Direction.BUY)

    def test_calculate_margin_usd(self, risk_engine, broker):
        # DemoBroker: volume * price * contract_size / leverage = 1 * 1800 * 100 / 500 = 360
        margin = risk_engine.calculate_margin_usd("XAUUSD", 1.0, 1800.0, Direction.BUY)
        assert margin == pytest.approx(360.0)

    def test_expected_costs_usd(self, risk_engine):
        # DemoBroker spec: tick_size 0.1, tick_value 1.0 → slippage = 2 ticks * volume * tick_value.
        costs = risk_engine.expected_costs_usd("XAUUSD", 1.0, Direction.BUY, spread_usd=0.2)
        assert costs == pytest.approx(0.2 + 0.2)

    # -- dynamic sizing ------------------------------------------------------------------
    def test_size_position_risk_budget(self, risk_engine, broker):
        spec = broker.spec_for("XAUUSD")
        # equity 100000 → budget 0.5% = 500; risk per unit = 20 → 25 units
        volume = risk_engine.size_position(
            spec, equity=100000.0, risk_usd_per_unit=20.0, margin_usd_per_unit=20.0,
            free_margin=100000.0, open_exposure_usd=0.0,
        )
        assert volume == pytest.approx(25.0)

    def test_size_position_rounds_down_to_step(self, risk_engine, broker):
        spec = broker.spec_for("XAUUSD")
        # Risk budget 500 / 30 = 16.666... → floor to 0.01 steps → 16.66
        volume = risk_engine.size_position(
            spec, equity=100000.0, risk_usd_per_unit=30.0, margin_usd_per_unit=20.0,
            free_margin=100000.0, open_exposure_usd=0.0,
        )
        assert volume == pytest.approx(16.66)

    def test_size_position_combined_open_risk_headroom(self, risk_engine, broker):
        spec = broker.spec_for("XAUUSD")
        # 1% equity ceiling = 1000; open exposure 980 → headroom 20 → volume = 20 / 20 = 1
        volume = risk_engine.size_position(
            spec, equity=100000.0, risk_usd_per_unit=20.0, margin_usd_per_unit=20.0,
            free_margin=100000.0, open_exposure_usd=980.0,
        )
        assert volume == pytest.approx(1.0)

    def test_size_position_zero_when_no_headroom(self, risk_engine, broker):
        spec = broker.spec_for("XAUUSD")
        volume = risk_engine.size_position(
            spec, equity=100000.0, risk_usd_per_unit=20.0, margin_usd_per_unit=20.0,
            free_margin=100000.0, open_exposure_usd=2000.0,
        )
        assert volume == 0.0

    def test_size_position_margin_ceiling(self, risk_engine, broker):
        spec = broker.spec_for("XAUUSD")
        # margin headroom = 25000; margin per unit = 36000 → volume = 25000/36000 = 0.6944 → floor 0.69
        volume = risk_engine.size_position(
            spec, equity=100000.0, risk_usd_per_unit=20.0, margin_usd_per_unit=36000.0,
            free_margin=100000.0, open_exposure_usd=0.0,
        )
        assert volume == pytest.approx(0.69)


class TestExposureMonitor:
    def test_record_new_and_closed_position(self, exposure_monitor):
        assert exposure_monitor.open_risk_usd() == 0.0
        exposure_monitor.record_new_position(50.0, idempotency_key="k1")
        assert exposure_monitor.open_risk_usd() == pytest.approx(50.0)
        assert exposure_monitor.open_positions() == 1
        assert exposure_monitor.has_open_key("k1") is True
        exposure_monitor.record_closed_position(30.0, idempotency_key="k1")
        assert exposure_monitor.open_risk_usd() == pytest.approx(20.0)
        assert exposure_monitor.open_positions() == 0
        assert exposure_monitor.has_open_key("k1") is False

    def test_daily_and_weekly_pnl_and_limits(self, exposure_monitor):
        settings = Settings()
        settings.risk = _test_risk_ceilings()
        monitor = ExposureMonitor(settings)
        assert monitor.summary(equity=100000.0, free_margin=100000.0).daily_loss_exceeded is False
        monitor.record_pnl(-1400.0)
        assert monitor.daily_pnl_usd() == pytest.approx(-1400.0)
        assert monitor.summary(equity=100000.0, free_margin=100000.0).daily_loss_exceeded is False
        monitor.record_pnl(-200.0)  # total -1600 < -1500 (1.5% of 100000)
        summary = monitor.summary(equity=100000.0, free_margin=100000.0)
        assert summary.daily_pnl_usd == pytest.approx(-1600.0)
        assert summary.daily_loss_exceeded is True

    def test_weekly_pnl_tracked(self, exposure_monitor):
        monitor = exposure_monitor
        monitor.record_pnl(-10.0)
        monitor.record_pnl(5.0)
        assert monitor.weekly_pnl_usd() == pytest.approx(-5.0)


class TestPortfolioManager:
    def _positions(self):
        return [
            Position(ticket=1, symbol="XAUUSD", direction=Direction.BUY, volume=1.0, open_price=1800.0, profit=10.0),
            Position(ticket=2, symbol="XAUUSD", direction=Direction.SELL, volume=1.0, open_price=1800.0, profit=-20.0),
        ]

    def test_total_exposure(self):
        assert PortfolioManager().total_exposure(self._positions()) == pytest.approx(30.0)

    def test_exposure_by_symbol(self):
        exposures = PortfolioManager().exposure_by_symbol(self._positions())
        assert exposures["XAUUSD"] == pytest.approx(30.0)

    def test_exposure_by_broker(self):
        exposures = PortfolioManager().exposure_by_broker(self._positions())
        assert set(exposures) == {"unknown"}
        assert exposures["unknown"] == pytest.approx(30.0)


class TestEmergencyStop:
    def test_engage_and_check(self, tmp_path):
        stop = EmergencyStop(tmp_path / "emergency_stop.json")
        assert stop.is_engaged() is False
        stop.engage("test reason")
        assert stop.is_engaged() is True
        assert stop.check() == ["test reason"]
        stop.release()
        assert stop.is_engaged() is False
        assert stop.check() == []

    def test_persists_across_instances(self, tmp_path):
        path = tmp_path / "emergency_stop.json"
        stop = EmergencyStop(path)
        stop.engage("portfolio drawdown")
        reloaded = EmergencyStop(path)
        assert reloaded.is_engaged() is True
        assert reloaded.check() == ["portfolio drawdown"]
        reloaded.release()
        assert EmergencyStop(path).is_engaged() is False


class TestPreTradeValidator:
    def _validator(self, broker, exposure_monitor, settings=None, data_manager=None):
        if settings is None:
            settings = Settings()
            settings.risk = _test_risk_ceilings()
        return PreTradeValidator(RiskEngine(settings, broker), exposure_monitor, broker, settings, data_manager)

    def _dm(self, broker):
        """DataManager with a fresh tick so validation has an entry price."""
        data_manager = DataManager(broker)
        data_manager._setup_symbol("XAUUSD")
        data_manager.on_tick(broker.tick())
        return data_manager

    def test_approved_request(self, broker, exposure_monitor):
        data_manager = self._dm(broker)
        validator = self._validator(broker, exposure_monitor, data_manager=data_manager)
        request = OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0)
        validation = validator.validate(request)
        assert validation.approved is True
        assert validation.reasons == []
        assert validation.risk_usd > 0
        assert validation.margin_usd > 0

    def test_reject_market_order_without_stop_loss(self, broker, exposure_monitor):
        validator = self._validator(broker, exposure_monitor)
        validation = validator.validate(OrderRequest("XAUUSD", Direction.BUY, 1.0))
        assert validation.approved is False
        assert any("stop-loss" in reason for reason in validation.reasons)

    def test_reject_unknown_instrument(self, broker, exposure_monitor):
        validator = self._validator(broker, exposure_monitor)
        validation = validator.validate(OrderRequest("EURUSD", Direction.BUY, 1.0, stop_loss=1.0))
        assert validation.approved is False

    def test_reject_initial_risk_above_ceiling(self, broker, exposure_monitor):
        validator = self._validator(broker, exposure_monitor, data_manager=self._dm(broker))
        # DemoBroker risk per unit ≈ 21.5 → volume 100 → risk ≈ 2150 > 0.5% of 100000 = 500
        request = OrderRequest("XAUUSD", Direction.BUY, 100.0, stop_loss=1780.0)
        validation = validator.validate(request)
        assert validation.approved is False
        assert any("initial risk" in reason for reason in validation.reasons)

    def test_reject_duplicate_order_key(self, broker, exposure_monitor):
        exposure_monitor.record_new_position(20.0, idempotency_key="dup-key")
        validator = self._validator(broker, exposure_monitor, data_manager=self._dm(broker))
        request = OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0, idempotency_key="dup-key")
        validation = validator.validate(request)
        assert validation.approved is False
        assert any("duplicate order key" in reason for reason in validation.reasons)

    def test_reject_when_combined_open_risk_exceeded(self, broker, exposure_monitor):
        exposure_monitor.record_new_position(990.0)  # 1% equity = 1000; risk ≈ 21.5 → 1011.5 > 1000
        validator = self._validator(broker, exposure_monitor, data_manager=self._dm(broker))
        request = OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0)
        validation = validator.validate(request)
        assert validation.approved is False
        assert any("combined open risk" in reason for reason in validation.reasons)

    def test_reject_when_daily_loss_limit_exceeded(self, broker, exposure_monitor):
        exposure_monitor.record_pnl(-2000.0)  # -2000 < -1.5% of 100000 = -1500
        validator = self._validator(broker, exposure_monitor, data_manager=self._dm(broker))
        request = OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0)
        validation = validator.validate(request)
        assert validation.approved is False
        assert any("daily loss limit" in reason for reason in validation.reasons)

    def test_reject_when_emergency_stop_engaged(self, broker, exposure_monitor, tmp_path):
        # Use a temp stop file: the real user's emergency-stop file must never
        # be mutated by tests (Section 14).
        settings = Settings()
        settings.emergency_stop_file = tmp_path / "emergency_stop.json"
        data_manager = self._dm(broker)
        risk_engine = RiskEngine(settings, broker)
        risk_engine.emergency_stop().engage("portfolio drawdown")
        validator = PreTradeValidator(risk_engine, exposure_monitor, broker, settings, data_manager)
        validation = validator.validate(OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0))
        assert validation.approved is False
        assert any("emergency stop" in reason for reason in validation.reasons)
        risk_engine.emergency_stop().release()
        assert validator.validate(OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0)).approved is True

    def test_reject_when_broker_unavailable(self, exposure_monitor):
        class UnavailableBroker(DemoBrokerAdapter):
            def discover(self, symbol=None):
                raise BrokerUnavailable("terminal not connected")

        validator = PreTradeValidator(RiskEngine(Settings(), UnavailableBroker()), exposure_monitor, UnavailableBroker(), Settings())
        validation = validator.validate(OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1798.0))
        assert validation.approved is False

    def test_size_position_includes_execution_costs(self, risk_engine, broker):
        spec = broker.spec_for("XAUUSD")
        # Risk 100/lot + costs 40/lot; 0.5% of 10000 = 50 -> 50/140 = 0.357
        # -> rounded down to the 0.01 volume step = 0.35.
        volume = risk_engine.size_position(
            spec, equity=10000.0, risk_usd_per_unit=100.0, margin_usd_per_unit=360.0,
            free_margin=10000.0, open_exposure_usd=0.0, cost_usd_per_unit=40.0,
        )
        assert volume == pytest.approx(0.35)

    def test_calc_costs_default_components(self, broker):
        # DemoBroker: spread 0.2 * contract 100 = 20; slippage 2 ticks
        # (2 * 0.1 * 100) = 20; commission and financing are zero.
        assert broker.calc_costs("XAUUSD", 1.0, Direction.BUY) == pytest.approx(40.0)

    def test_reject_when_costs_push_risk_over_ceiling(self, broker, exposure_monitor):
        validator = self._validator(broker, exposure_monitor, data_manager=self._dm(broker))
        # Risk 20/lot + costs 40/lot; volume 10 -> 600 > 0.5% of 100000 = 500.
        request = OrderRequest("XAUUSD", Direction.BUY, 10.0, stop_loss=1798.0)
        validation = validator.validate(request)
        assert validation.approved is False
        assert any("initial risk" in reason and "costs" in reason for reason in validation.reasons)

    def test_reject_when_margin_allocation_exceeds_25_percent(self, exposure_monitor):
        class HighMarginBroker(DemoBrokerAdapter):
            def calc_margin(self, symbol, volume, price, direction):
                return float(volume) * 100000.0

        broker = HighMarginBroker()
        validator = self._validator(broker, exposure_monitor, data_manager=self._dm(broker))
        # Risk 0.1 + costs 40 = 40.1 <= 500, but margin 100000 > 25% of
        # 100000 free margin (25000).
        request = OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1799.99)
        validation = validator.validate(request)
        assert validation.approved is False
        assert any("margin allocation" in reason for reason in validation.reasons)
