"""Tests for the adaptive selection engine (M15.1)."""

from __future__ import annotations

from datetime import datetime, timezone

from vindex.autonomous.selector import AdaptiveSelectionEngine
from vindex.brokers.demo_broker import DemoBrokerAdapter
from vindex.config import Settings
from vindex.config.settings import RiskCeilings
from vindex.execution import ExecutionGateway
from vindex.learning.store import LearningStore
from vindex.market.data_manager import DataManager
from vindex.models import Direction
from vindex.risk import ExposureMonitor, RiskEngine
from vindex.strategies.base import Hypothesis
from vindex.strategies.orchestrator import TradeDecision


class FixedBuyOrchestrator:
    """Deterministic BUY hypothesis used to test selection and risk gating."""

    def __init__(self, stop_offset=10.0, target_offset=1000.0):
        # Live ticks can advance; the fixed orchestrator must set a target far
        # above the stop so the adaptive feasibility check is not flaky.
        self._stop_offset = stop_offset
        self._target_offset = target_offset

    def decide(self, context):
        ask = context.last_tick.ask if context.last_tick else 1800.5
        hypothesis = Hypothesis(
            strategy_id="adaptive_test",
            direction=Direction.BUY,
            entry_price=ask,
            stop_loss=ask - self._stop_offset,
            target_price=ask + self._target_offset,
            confidence=0.8,
            rationale="adaptive test",
        )
        return TradeDecision("BUY", "adaptive test", [hypothesis], hypothesis)


def _build_engine(tmp_path, broker, settings, orchestrator):
    data_manager = DataManager(broker, settings)
    data_manager.start()
    data_manager.on_tick(broker.tick())
    risk = RiskEngine(settings, broker)
    exposure = ExposureMonitor(settings)
    gateway = ExecutionGateway(broker, risk, exposure, data_manager=data_manager, settings=settings)
    store = LearningStore(settings.db_path)
    store.init_schema()
    engine = AdaptiveSelectionEngine(
        broker, settings, data_manager, risk, exposure, gateway, store=store,
        orchestrator=orchestrator,
    )
    return engine


class TestAdaptiveSelectionEngine:
    def test_selects_candidate_when_affordable(self, tmp_path):
        settings = Settings()
        settings.adaptive_selection_enabled = True
        settings.db_path = tmp_path / "vindex.sqlite"
        settings.risk = RiskCeilings(max_initial_risk_pct=0.5, max_simultaneous_positions=2, max_combined_open_risk_pct=1.0, max_daily_loss_pct=1.5, max_weekly_loss_pct=4.0, max_margin_allocation_pct=25.0)  # approved 2026-12-01
        engine = _build_engine(tmp_path, DemoBrokerAdapter(), settings, FixedBuyOrchestrator())
        try:
            candidates = engine.scan()
            assert candidates, "expected an executable candidate with DemoBroker equity"
            best = candidates[0]
            assert best.symbol == "XAUUSD"
            assert best.direction is Direction.BUY
            assert best.volume > 0
            assert best.risk_usd + best.cost_usd <= 100000.0 * 0.005 + 1e-6
        finally:
            engine._data_manager.stop()

    def test_rejects_candidate_when_risk_budget_too_small(self, tmp_path):
        class VeryLowEquityDemo(DemoBrokerAdapter):
            def discover(self, symbol=None):
                capabilities = super().discover(symbol)
                capabilities.account.equity = 10.0
                capabilities.account.free_margin = 10.0
                return capabilities

        settings = Settings()
        settings.adaptive_selection_enabled = True
        settings.db_path = tmp_path / "vindex.sqlite"
        engine = _build_engine(tmp_path, VeryLowEquityDemo(), settings, FixedBuyOrchestrator())
        try:
            assert engine.scan() == []
            assert engine.select_best() is None
            assert engine.execute_best() is None
        finally:
            engine._data_manager.stop()

    def test_candidate_respects_hard_risk_ceiling(self, tmp_path):
        settings = Settings()
        settings.adaptive_selection_enabled = True
        settings.db_path = tmp_path / "vindex.sqlite"
        settings.risk = RiskCeilings(max_initial_risk_pct=0.5, max_simultaneous_positions=2, max_combined_open_risk_pct=1.0, max_daily_loss_pct=1.5, max_weekly_loss_pct=4.0, max_margin_allocation_pct=25.0)  # approved 2026-12-01
        engine = _build_engine(tmp_path, DemoBrokerAdapter(), settings, FixedBuyOrchestrator())
        try:
            for candidate in engine.scan():
                assert candidate.risk_usd + candidate.cost_usd <= 100000.0 * 0.005 + 1e-6
        finally:
            engine._data_manager.stop()
