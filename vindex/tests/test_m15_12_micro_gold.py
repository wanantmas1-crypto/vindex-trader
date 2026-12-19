"""Tests for the M15.12/M15.13 mock micro-gold adapter (broker-independent compat layer).

Supports both the original micro spec (XAUUSD-M, 0.001 min volume) and a 10-ounce
gold contract variant (XAUUSD-10OZ, 10 oz per lot, 0.01 min volume) for M15.13
broker verification testing.
"""

from __future__ import annotations

import pytest

from vindex.autonomous import AdaptiveSelectionEngine
from vindex.brokers.mock_micro_gold import (
    MOCK_MICRO_GOLD_SPEC,
    MOCK_10OUNCE_GOLD_SPEC,
    MockMicroGoldAdapter,
)
from vindex.config import Settings
from vindex.execution import ExecutionGateway
from vindex.instruments.universe import InstrumentUniverseManager
from vindex.learning.store import LearningStore
from vindex.market.data_manager import DataManager
from vindex.micro.broker_suitability import BrokerSuitabilityEvaluator
from vindex.models import Direction
from vindex.risk import ExposureMonitor, RiskEngine
from vindex.tests.test_adaptive_selector import FixedBuyOrchestrator

MICRO_SYMBOL = MOCK_MICRO_GOLD_SPEC.symbol
OUNCE_SYMBOL = MOCK_10OUNCE_GOLD_SPEC.symbol


class TestMockMicroGoldAdapter:
    def test_discovery_returns_micro_spec(self):
        broker = MockMicroGoldAdapter()
        caps = broker.discover()
        spec = caps.specs[MICRO_SYMBOL]
        assert spec.symbol == MICRO_SYMBOL
        assert spec.contract_size == MOCK_MICRO_GOLD_SPEC.contract_size
        assert spec.min_volume == MOCK_MICRO_GOLD_SPEC.min_volume
        assert spec.volume_increment == MOCK_MICRO_GOLD_SPEC.volume_increment
        assert caps.account.equity == 250.6
        assert caps.account.account_type == "DEMO"

    def test_discovery_returns_10ounce_spec(self):
        broker = MockMicroGoldAdapter(spec=MOCK_10OUNCE_GOLD_SPEC)
        caps = broker.discover()
        spec = caps.specs[OUNCE_SYMBOL]
        assert spec.symbol == OUNCE_SYMBOL
        assert spec.contract_size == MOCK_10OUNCE_GOLD_SPEC.contract_size
        assert spec.min_volume == MOCK_10OUNCE_GOLD_SPEC.min_volume
        assert spec.volume_increment == MOCK_10OUNCE_GOLD_SPEC.volume_increment
        assert caps.account.equity == 250.6
        assert caps.account.account_type == "DEMO"

    def test_spec_for_and_available_symbols_micro(self):
        broker = MockMicroGoldAdapter()
        assert broker.available_symbols() == [MICRO_SYMBOL]
        assert broker.live_status(MICRO_SYMBOL) is True
        assert broker.live_status("XAUUSD") is False
        with pytest.raises(Exception):
            broker.spec_for("XAUUSD")

    def test_spec_for_and_available_symbols_10oz(self):
        broker = MockMicroGoldAdapter(spec=MOCK_10OUNCE_GOLD_SPEC)
        assert broker.available_symbols() == [OUNCE_SYMBOL]
        assert broker.live_status(OUNCE_SYMBOL) is True
        assert broker.live_status("XAUUSD") is False
        with pytest.raises(Exception):
            broker.spec_for("XAUUSD")

    def test_universe_manager_ranks_micro_gold(self):
        manager = InstrumentUniverseManager(MockMicroGoldAdapter(), Settings())
        instruments = manager.ranked()
        assert len(instruments) == 1
        inst = instruments[0]
        assert inst.symbol == MICRO_SYMBOL
        assert inst.available is True
        assert inst.micro_candidate is True
        assert inst.affordability > 0

    def test_universe_manager_ranks_10oz_gold(self):
        manager = InstrumentUniverseManager(
            MockMicroGoldAdapter(spec=MOCK_10OUNCE_GOLD_SPEC), Settings()
        )
        instruments = manager.ranked()
        assert len(instruments) == 1
        inst = instruments[0]
        assert inst.symbol == OUNCE_SYMBOL
        assert inst.available is True
        assert inst.micro_candidate is False  # min volume 0.01 > 0.001 tolerance
        assert inst.affordability > 0

    def test_broker_suitability_evaluator_micro(self):
        results = BrokerSuitabilityEvaluator(MockMicroGoldAdapter(), Settings()).evaluate()
        assert len(results) == 1
        result = results[0]
        assert result.symbol == MICRO_SYMBOL
        assert result.can_trade_at_equity is True
        assert result.min_volume == MOCK_MICRO_GOLD_SPEC.min_volume

    def test_broker_suitability_evaluator_10oz(self):
        results = BrokerSuitabilityEvaluator(
            MockMicroGoldAdapter(spec=MOCK_10OUNCE_GOLD_SPEC), Settings()
        ).evaluate()
        assert len(results) == 1
        result = results[0]
        assert result.symbol == OUNCE_SYMBOL
        assert result.can_trade_at_equity is True
        assert result.min_volume == MOCK_10OUNCE_GOLD_SPEC.min_volume

    def test_risk_engine_micro_spec_sizes_within_ceiling(self):
        """At a technical stop of 0.05, the micro-gold contract fits the ceiling."""
        broker = MockMicroGoldAdapter()
        settings = Settings()
        risk = RiskEngine(settings, broker)
        spec = broker.spec_for(MICRO_SYMBOL)
        tick = broker.tick()
        risk_per_unit = risk.calculate_position_risk_usd(
            MICRO_SYMBOL, tick.ask, tick.ask - 0.05, 1.0, Direction.BUY
        )
        margin_per_unit = risk.calculate_margin_usd(MICRO_SYMBOL, 1.0, tick.ask, Direction.BUY)
        cost_per_unit = broker.calc_costs(MICRO_SYMBOL, 1.0, Direction.BUY)
        volume = risk.size_position(
            spec, broker.discover().account.equity, risk_per_unit, margin_per_unit,
            broker.discover().account.free_margin, 0.0, cost_usd_per_unit=cost_per_unit,
        )
        assert 0.0 < volume < 1.0
        # Volume is rounded down to the broker's volume step, never up past the ceiling.
        assert volume % spec.volume_increment <= 1e-6 or volume < spec.volume_increment

    def test_risk_engine_10oz_within_ceiling(self):
        """10-oz contract: size_position returns volume whose risk+cost fits 0.5% ceiling."""
        broker = MockMicroGoldAdapter(spec=MOCK_10OUNCE_GOLD_SPEC)
        settings = Settings()
        risk = RiskEngine(settings, broker)
        spec = broker.spec_for(OUNCE_SYMBOL)
        tick = broker.tick()
        risk_per_unit = risk.calculate_position_risk_usd(
            OUNCE_SYMBOL, tick.ask, tick.ask - 0.02, 0.01, Direction.BUY
        )
        margin_per_unit = risk.calculate_margin_usd(OUNCE_SYMBOL, 0.01, tick.ask, Direction.BUY)
        cost_per_unit = broker.calc_costs(OUNCE_SYMBOL, 0.01, Direction.BUY)
        volume = risk.size_position(
            spec, broker.discover().account.equity, risk_per_unit, margin_per_unit,
            broker.discover().account.free_margin, 0.0, cost_usd_per_unit=cost_per_unit,
        )
        # The returned volume should be at least min_volume when budget allows,
        # and its risk + cost must fit the 0.5% ceiling (never round up past budget).
        max_risk = broker.discover().account.equity * settings.risk.max_initial_risk_pct / 100.0
        assert volume == 0.0 or (volume >= spec.min_volume - 1e-9 and volume <= spec.max_volume + 1e-9)
        # Verify risk + cost at the returned volume fits the ceiling.
        # Re-calculate using the returned volume.
        actual_risk = risk.calculate_position_risk_usd(
            OUNCE_SYMBOL, tick.ask, tick.ask - 0.02, max(volume, spec.min_volume), Direction.BUY
        )
        actual_cost = broker.calc_costs(OUNCE_SYMBOL, max(volume, spec.min_volume), Direction.BUY)
        assert actual_risk + actual_cost <= max_risk + 1e-6