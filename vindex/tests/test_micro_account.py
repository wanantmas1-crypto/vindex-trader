"""Tests for micro-account adaptation (M15.3)."""

from __future__ import annotations

import pytest

from vindex.autonomous import AdaptiveSelectionEngine
from vindex.brokers.base import BrokerAccount, BrokerCapabilities, BrokerSpec
from vindex.brokers.demo_broker import DemoBrokerAdapter
from vindex.config import Settings
from vindex.execution import ExecutionGateway
from vindex.instruments.universe import InstrumentUniverseManager
from vindex.learning.store import LearningStore
from vindex.market.data_manager import DataManager
from vindex.micro.account_size import (
    account_size_for_equity,
    required_equity_for_min_volume,
    risk_ceilings_for_equity,
)
from vindex.micro.broker_suitability import BrokerSuitabilityEvaluator
from vindex.models import Direction
from vindex.risk import ExposureMonitor, RiskEngine
from vindex.strategies.base import Hypothesis
from vindex.strategies.orchestrator import TradeDecision


class MicroDemoBroker(DemoBrokerAdapter):
    """Demo broker with a broker-supported 0.001-lot micro instrument."""

    def __init__(self, equity=20.0):
        super().__init__(symbol="MICROUSD")
        self._equity = equity
        self._micro_spec = BrokerSpec(
            symbol="MICROUSD",
            contract_size=100.0,
            tick_size=0.01,
            tick_value=0.05,
            min_volume=0.001,
            max_volume=1.0,
            volume_increment=0.001,
            precision_digits=2,
            extras={"spread_usd": 0.1},
        )

    def discover(self, symbol=None):
        account = BrokerAccount(
            account_number="MICRO-TEST",
            account_type="DEMO",
            equity=self._equity,
            free_margin=self._equity,
        )
        caps = super().discover(symbol or self._symbol)
        caps.account = account
        caps.specs = {self._symbol: self._micro_spec}
        caps.spreads_usd = {self._symbol: 0.1}
        return caps

    def spec_for(self, symbol):
        return self._micro_spec

    def available_symbols(self):
        return [self._symbol]

    def live_status(self, symbol):
        return symbol == self._symbol

    def cost_metrics(self, symbol):
        return {"spread": 0.0, "commission": 0.0, "swap_long": 0.0, "swap_short": 0.0}

    def calc_costs(self, symbol, volume, direction):
        return 0.0

    def calc_margin(self, symbol, volume, price, direction):
        return float(volume) * 1.0

    def calc_profit(self, symbol, volume, entry, exit, direction):
        delta_ticks = abs(exit - entry) / self._micro_spec.tick_size
        profit = delta_ticks * self._micro_spec.tick_value * volume
        return -profit if direction is Direction.SELL else profit

    def calc_margin(self, symbol, volume, price, direction):
        return float(volume) * float(price) * self._micro_spec.contract_size / self._leverage


class MicroBuyOrchestrator:
    def __init__(self, stop_offset=0.1, target_spread=1000.0):
        self._stop_offset = stop_offset
        self._target_spread = target_spread

    def decide(self, context):
        entry = (
            context.last_tick.ask
            if context.last_tick is not None
            else (context.candles[-1].close if context.candles else 100.10)
        )
        hyp = Hypothesis(
            strategy_id="micro_test",
            direction=Direction.BUY,
            entry_price=entry,
            stop_loss=entry - self._stop_offset,
            target_price=entry + self._target_spread,
            confidence=0.8,
            rationale="micro test",
        )
        return TradeDecision("BUY", "micro test", [hyp], hyp)


class TestAccountSizeClassification:
    def test_classification_buckets(self):
        assert account_size_for_equity(19.99).label == "Micro"
        assert account_size_for_equity(20.0).label == "Micro"
        assert account_size_for_equity(49.99).label == "Micro"
        assert account_size_for_equity(50.0).label == "Small"
        assert account_size_for_equity(99.99).label == "Small"
        assert account_size_for_equity(100.0).label == "Developing"
        assert account_size_for_equity(249.99).label == "Developing"
        assert account_size_for_equity(250.0).label == "Standard"
        assert account_size_for_equity(999.99).label == "Standard"
        assert account_size_for_equity(1000.0).label == "Larger"
        assert account_size_for_equity(10_000.0).label == "Larger"

    def test_hard_risk_ceilings_per_equity(self):
        expected = {
            20: 0.60, 30: 0.90, 50: 1.50, 100: 3.00, 200: 6.00,
            500: 15.00, 1000: 30.00,
        }  # approved 2026-12-01 (3.0% initial risk)
        ceilings = risk_ceilings_for_equity(20.0)
        assert ceilings.max_initial_risk_pct == 3.0  # approved 2026-12-01
        for equity, ceiling in expected.items():
            assert equity * ceilings.max_initial_risk_pct / 100.0 == pytest.approx(ceiling)
        for ceilings in [risk_ceilings_for_equity(e) for e in expected]:
            assert ceilings.max_initial_risk_pct == 3.0  # approved 2026-12-01
            assert ceilings.max_simultaneous_positions == 2  # approved 2026-12-01
            assert ceilings.max_combined_open_risk_pct == 4.0  # approved 2026-12-01
            assert ceilings.max_daily_loss_pct == 5.0  # approved 2026-12-01
            assert ceilings.max_weekly_loss_pct == 10.0  # approved 2026-12-01
            assert ceilings.max_margin_allocation_pct == 25.0

    def test_required_equity_for_min_volume(self):
        assert required_equity_for_min_volume(0.0, 100.0) == 0.0
        # 0.001 lot * (0.1 risk + 0.1 cost) / 0.5% = 0.04
        assert required_equity_for_min_volume(0.001, 0.2) == pytest.approx(0.04)


class TestMicroAccountAdaptive:
    def test_universe_reports_micro_candidate_and_min_equity(self):
        broker = MicroDemoBroker(equity=20.0)
        manager = InstrumentUniverseManager(broker, Settings())
        instruments = manager.ranked()
        assert len(instruments) == 1
        assert instruments[0].micro_candidate is True
        assert instruments[0].spec_min_volume == 0.001
        assert instruments[0].minimum_equity_for_min_volume == pytest.approx(0.0002 * 0.5 / 3.0)  # approved 2026-12-01

    def test_broker_suitability_evaluator(self):
        broker = MicroDemoBroker(equity=20.0)
        results = BrokerSuitabilityEvaluator(broker, Settings()).evaluate()
        assert len(results) == 1
        result = results[0]
        assert result.can_trade_at_equity is True
        assert result.min_volume == 0.001
        assert result.volume_increment == 0.001
        assert result.reasons == []
        assert result.min_executable_risk_usd > 0

    def test_adaptive_selector_micro_position(self):
        """Verify XAUUSD-only enforcement with micro broker.

        With permanent XAUUSD-only restriction (2026-11-21), a MICROUSD-only
        broker should not produce XAUUSD adaptive candidates. The system must
        WAIT (no candidates) rather than produce invalid opportunities.
        """
        settings = Settings()
        settings.adaptive_selection_enabled = True
        settings.micro_account_adaptive = True
        data_manager = DataManager(MicroDemoBroker(equity=20.0), settings)
        data_manager.start()
        data_manager.on_tick(data_manager._broker.tick())
        risk = RiskEngine(settings, data_manager._broker)
        exposure = ExposureMonitor(settings)
        gateway = ExecutionGateway(
            data_manager._broker, risk, exposure,
            data_manager=data_manager, settings=settings,
        )
        store = LearningStore(settings.db_path)
        store.init_schema()
        engine = AdaptiveSelectionEngine(
            data_manager._broker, settings, data_manager, risk, exposure,
            gateway, store=store, orchestrator=MicroBuyOrchestrator(),
        )
        try:
            candidates = engine.scan()
            # XAUUSD-only enforcement: MICROUSD broker yields no XAUUSD candidates
            assert not candidates, (
                "micro broker with MICROUSD should not yield XAUUSD candidates "
                "under XAUUSD-only enforcement; WAIT is correct"
            )
        finally:
            data_manager.stop()
