"""Tests for the autonomous loop and runner (Milestone 11)."""

from __future__ import annotations

import pytest

from vindex.autonomous import AutonomousRunner, TradingLoop, run_autonomous
from vindex.brokers import BrokerUnavailable, DemoBrokerAdapter
from vindex.config import Settings
from vindex.config.settings import RiskCeilings
from vindex.execution import ExecutionGateway
from vindex.learning import LearningStore
from vindex.market.data_manager import DataManager
from vindex.models import Direction
from vindex.risk import ExposureMonitor, RiskEngine
from vindex.strategies import StrategyOrchestrator
from vindex.strategies.base import Hypothesis
from vindex.strategies.orchestrator import TradeDecision


def _loop(tmp_path, broker=None, orchestrator=None):
    broker = broker or DemoBrokerAdapter()
    settings = Settings()
    settings.emergency_stop_file = tmp_path / "emergency_stop.json"
    settings.project_root = tmp_path
    settings.db_path = tmp_path / "vindex.sqlite"
    data_manager = DataManager(broker, settings)
    data_manager.start()
    risk = RiskEngine(settings, broker)
    exposure = ExposureMonitor(settings)
    gateway = ExecutionGateway(
        broker, risk, exposure, data_manager=data_manager, settings=settings
    )
    store = LearningStore(settings.db_path)
    store.init_schema()
    return TradingLoop(
        broker, settings, data_manager, orchestrator or StrategyOrchestrator(),
        risk, exposure, gateway, store,
    )


class TestTradingLoop:
    def test_run_once_valid_decision(self, tmp_path):
        loop = _loop(tmp_path)
        try:
            result = loop.run_once()
        finally:
            loop._data_manager.stop()
        assert result.decision in ("BUY", "SELL", "WAIT", "NO_TRADE")
        assert result.regime is None or isinstance(result.regime, str)

    def test_run_once_records_learning(self, tmp_path):
        loop = _loop(tmp_path)
        try:
            # Bypass stale synthetic-candle age in test environment; this test
            # verifies decision recording, not data-quality gating.
            loop._data_manager.analysis_ready = lambda symbol, timeframes: (True, [])
            result = loop.run_once()
        finally:
            loop._data_manager.stop()
        decisions = loop._store.decisions()
        assert len(decisions) >= 1
        assert decisions[0]["decision"] == result.decision

    def test_run_once_waits_when_broker_unavailable(self, tmp_path):
        class UnavailableBroker(DemoBrokerAdapter):
            def discover(self, symbol=None):
                raise BrokerUnavailable("terminal not connected")

        loop = _loop(tmp_path, UnavailableBroker())
        result = loop.run_once()
        assert result.decision == "WAIT"
        assert "broker unavailable" in result.reason

    def test_run_once_waits_when_data_quality_gate_closed(self, tmp_path):
        loop = _loop(tmp_path)
        try:
            loop._data_manager.analysis_ready = lambda symbol, timeframes: (
                False,
                ["M15: stale data: newest candle age 90000s > max 86400s"],
            )
            result = loop.run_once()
        finally:
            loop._data_manager.stop()
        assert result.decision == "WAIT"
        assert "quality gate closed" in result.reason

    def test_run_duration_completes(self, tmp_path):
        loop = _loop(tmp_path)
        try:
            loop.run(duration_seconds=1.0)
        finally:
            loop._data_manager.stop()
        assert loop._store is not None


class _LowEquityDemo(DemoBrokerAdapter):
    """Demo broker with equity low enough that a 1.0-lot request exceeds 0.5%."""

    def discover(self, symbol=None):
        capabilities = super().discover(symbol)
        capabilities.account.equity = 10000.0
        capabilities.account.balance = 10000.0
        capabilities.account.free_margin = 10000.0
        return capabilities


class _FixedBuyOrchestrator:
    """Deterministic BUY hypothesis for sizing/execution tests."""

    def decide(self, context):
        hypothesis = Hypothesis(
            strategy_id="fixed_buy",
            direction=Direction.BUY,
            entry_price=1800.0,
            stop_loss=1790.0,
            target_price=1820.0,
            confidence=0.9,
            rationale="fixed test hypothesis",
        )
        return TradeDecision("BUY", "fixed test", [hypothesis], hypothesis)


class TestLoopSizingAndExecution:
    def test_sizes_before_validation_and_executes(self, tmp_path):
        """A 1.0-lot request would breach 0.5%, but the sized request must pass.

        Regression guard for the M15 activation fix: the loop must size from
        monetary risk (including costs) before validating, not validate a
        notional 1.0-lot order first.
        """
        loop = _loop(tmp_path, _LowEquityDemo(), _FixedBuyOrchestrator())
        try:
            # approved 2026-12-01: explicit ceilings to preserve sizing math intent
            loop._settings.risk = RiskCeilings(max_initial_risk_pct=0.5, max_simultaneous_positions=2, max_combined_open_risk_pct=1.0, max_daily_loss_pct=1.5, max_weekly_loss_pct=4.0, max_margin_allocation_pct=25.0)
            loop._data_manager.analysis_ready = lambda symbol, timeframes: (True, [])
            # ensure bar_time/claim available
            from datetime import datetime, timezone
            from vindex.models import Candle
            c = Candle(symbol='XAUUSD', timeframe='M1', time=datetime(2026,12,1,0,0,tzinfo=timezone.utc), open=1800,high=1801,low=1799,close=1800.5,volume=1)
            try:
                loop._data_manager._candles['XAUUSD']['M1'] = [c]
            except Exception:
                pass
            result = loop.run_once()
        finally:
            loop._data_manager.stop()

        assert result.decision == "BUY"
        assert result.executed is True
        positions = loop._broker.get_positions("XAUUSD")
        assert len(positions) == 1
        # DemoBroker: risk 100/lot + costs 40/lot; 0.5% of 10000 = 50
        # -> 50 / 140 = 0.357 -> round down to 0.35.
        assert positions[0].volume == pytest.approx(0.35)


class TestAutonomousRunner:
    def test_run_autonomous_smoke(self, tmp_path):
        settings = Settings()
        settings.broker_name = "demo"
        settings.emergency_stop_file = tmp_path / "emergency_stop.json"
        settings.db_path = tmp_path / "vindex.sqlite"
        settings.log_file = tmp_path / "vindex.log"
        settings.project_root = tmp_path
        settings.loop_interval_seconds = 0.2
        exit_code = run_autonomous(settings, duration_seconds=1.0)
        assert exit_code == 0

    def test_runner_builds_components(self, tmp_path):
        settings = Settings()
        settings.broker_name = "demo"
        settings.emergency_stop_file = tmp_path / "emergency_stop.json"
        settings.db_path = tmp_path / "vindex.sqlite"
        settings.project_root = tmp_path
        components = AutonomousRunner(settings).build_components()
        assert components["loop"] is not None
        assert components["data_manager"] is not None
