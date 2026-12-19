"""Tests for adaptive scalping, adaptive thresholds, and execution management."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from vindex.autonomous.selector import AdaptiveSelectionEngine
from vindex.brokers.demo_broker import DemoBrokerAdapter
from vindex.config import Settings
from vindex.execution import ExecutionGateway, PositionManager
from vindex.market.data_manager import DataManager
from vindex.models import Direction
from vindex.risk import ExposureMonitor, RiskEngine
from vindex.strategies import StrategyOrchestrator
from vindex.strategies.catalogue import StrategyCatalogue
from vindex.strategies.context import MarketContext, build_market_context
from vindex.strategies.scalping import (
    GoldScalpBreakoutRetestStrategy,
    GoldScalpMomentumStrategy,
    GoldScalpPullbackStrategy,
)


class TestAdaptiveThresholds:
    def test_orchestrator_thresholds_are_restored(self):
        context = MarketContext(symbol="XAUUSD", timeframe="H1", candles=[], regime=None, structure=None, volatility=None)
        context.regime = None
        orchestrator = StrategyOrchestrator()
        prev_c, prev_s = orchestrator.min_confidence, orchestrator.min_score
        orchestrator.decide_with_thresholds(context, min_confidence=0.11, min_score=0.12)
        assert orchestrator.min_confidence == prev_c
        assert orchestrator.min_score == prev_s

    def test_adaptive_threshold_ranges(self, tmp_path):
        from vindex.intelligence import RegimeDetector, analyse_structure, volatility_stats
        from vindex.autonomous.selector import AdaptiveSelectionEngine
        from vindex.brokers.demo_broker import DemoBrokerAdapter
        from vindex.config import Settings
        from vindex.execution import ExecutionGateway
        from vindex.market.data_manager import DataManager
        from vindex.risk import ExposureMonitor, RiskEngine
        broker = DemoBrokerAdapter()
        settings = Settings()
        settings.db_path = tmp_path / "vindex.sqlite"
        dm = DataManager(broker, settings)
        dm.start()
        dm.on_tick(broker.tick())
        risk = RiskEngine(settings, broker)
        exposure = ExposureMonitor(settings)
        gateway = ExecutionGateway(broker, risk, exposure, data_manager=dm, settings=settings)
        engine = AdaptiveSelectionEngine(broker, settings, dm, risk, exposure, gateway)
        _tf, candles, structure, volatility, regime, _mtf = engine._market_context("XAUUSD", type("I", (), {"symbol": "XAUUSD"})())
        context = build_market_context(symbol="XAUUSD", candles=candles, regime=regime, structure=structure, volatility=volatility, timeframe="H1")
        account = broker.discover().account
        min_conf, min_score = engine._adaptive_thresholds("XAUUSD", "H1", context, account)
        assert min_conf <= 0.42 and min_conf >= 0.20
        assert min_score <= 0.22 and min_score >= 0.05
        dm.stop()


class TestScalpingStrategies:
    def test_momentum_no_data_returns_empty(self):
        context = MarketContext(symbol="XAUUSD", timeframe="M1", candles=[], regime=None, structure=None, volatility=None)
        assert GoldScalpMomentumStrategy().generate_hypotheses(context) == []

    def test_pullback_no_data_returns_empty(self):
        context = MarketContext(symbol="XAUUSD", timeframe="H1", candles=[], regime=None, structure=None, volatility=None)
        assert GoldScalpPullbackStrategy().generate_hypotheses(context) == []

    def test_breakout_no_data_returns_empty(self):
        context = MarketContext(symbol="XAUUSD", timeframe="H1", candles=[], regime=None, structure=None, volatility=None)
        assert GoldScalpBreakoutRetestStrategy().generate_hypotheses(context) == []

    def test_scalping_catalogue_exports(self):
        catalogue = StrategyCatalogue(
            StrategyCatalogue().strategies + [GoldScalpMomentumStrategy(), GoldScalpPullbackStrategy(), GoldScalpBreakoutRetestStrategy()]
        )
        assert catalogue.by_id("gold_scalp_momentum") is not None
        assert catalogue.by_id("gold_scalp_pullback") is not None
        assert catalogue.by_id("gold_scalp_breakout_retest") is not None


class TestPositionManagerTrailingStop:
    def test_trailing_stop_busy_position(self, tmp_path):
        from vindex.models import Position, TradeRecord
        broker = DemoBrokerAdapter()
        settings = Settings()
        risk = RiskEngine(settings, broker)
        exposure = ExposureMonitor(settings)
        position_manager = PositionManager(broker, risk, exposure, settings)
        now = datetime.now(timezone.utc)
        from vindex.models import VINDEX_BOT_MAGIC
        position = Position(
            ticket=123, symbol="XAUUSD", direction=Direction.BUY, volume=1.0,
            open_price=1800.0, stop_loss=1790.0, take_profit=1810.0, time_open=now,
            magic=VINDEX_BOT_MAGIC,
        )
        broker._positions[123] = position
        result = position_manager.trailing_stop(123, 0.5)
        # DemoBroker modify_order should return success for a valid higher stop.
        assert result.success or not result.error

    def test_trailing_stop_no_position_rejected(self):
        from vindex.models import Position
        broker = DemoBrokerAdapter()
        settings = Settings()
        risk = RiskEngine(settings, broker)
        exposure = ExposureMonitor(settings)
        manager = PositionManager(broker, risk, exposure, settings)
        result = manager.trailing_stop(999, 1.0)
        assert not result.success
        assert "no open position" in result.error


class TestScalpingBacktest:
    def test_m15_7_backtest_preview_runs(self, tmp_path):
        from vindex.backtest.engine import BacktestEngine
        broker = DemoBrokerAdapter()
        settings = Settings()
        settings.db_path = tmp_path / "vindex.sqlite"
        catalogue = StrategyCatalogue(
            StrategyCatalogue().strategies
            + [GoldScalpMomentumStrategy(), GoldScalpPullbackStrategy(), GoldScalpBreakoutRetestStrategy()]
        )
        engine = BacktestEngine(broker, settings, orchestrator=StrategyOrchestrator(catalogue=catalogue))
        result = engine.run(symbol="XAUUSD", timeframe="H1", count=100)
        assert result.symbol == "XAUUSD"
        assert isinstance(result.final_equity, float)
        assert isinstance(result.metrics.profit_factor, (float, type(None)))
