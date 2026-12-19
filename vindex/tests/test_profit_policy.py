"""Tests for M12 profitability/performance policy."""

from __future__ import annotations

from datetime import datetime, timezone

from vindex.autonomous.selector import AdaptiveSelectionEngine
from vindex.learning.store import LearningStore
from vindex.micro import ProfitTargetManager
from vindex.models import Direction, TradeRecord


def _trade(ticket, symbol, direction, volume, entry, exit_price, risk, strategy_id, profit=None):
    record = TradeRecord(
        record_id=f"t{ticket}",
        timestamp=datetime.now(timezone.utc),
        symbol=symbol,
        direction=direction,
        volume=volume,
        entry_price=entry,
        ticket=ticket,
        stop_loss=entry - 0.05 if direction is Direction.BUY else entry + 0.05,
        take_profit=entry + 0.10 if direction is Direction.BUY else entry - 0.10,
        risk_usd=risk,
        strategy_id=strategy_id,
        regime="TEST",
    )
    record.exit_price = exit_price
    record.exit_time = datetime.now(timezone.utc)
    record.gross_profit = (
        (exit_price - entry) * volume if direction is Direction.BUY
        else (entry - exit_price) * volume
    )
    record.net_profit = profit if profit is not None else record.gross_profit
    return record


class TestStrategyPerformanceAndProfitPolicy:
    def _engine(self, tmp_path):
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
        store = LearningStore(settings.db_path)
        store.init_schema()
        engine = AdaptiveSelectionEngine(
            broker, settings, dm, risk, exposure, gateway, store=store,
            orchestrator=None,
        )
        return engine

    def test_validated_positive_strategy_performance(self, tmp_path):
        engine = self._engine(tmp_path)
        engine._store.journal_add(_trade(1, "XAUUSD", Direction.BUY, 1.0, 1800.0, 1810.0, 5.0, "strat", profit=10.0))
        perf = engine.strategy_performance("XAUUSD", "strat")
        assert perf is not None
        assert perf["win_rate"] == 1.0
        assert perf["profit_factor"] > 1
        assert perf["net_profit_usd"] == 10.0
        assert perf["risk_adjusted_return"] > 1
        assert perf["validated_profit"] is True
        assert perf["underperforming"] is False

    def test_underperforming_strategy_flagged(self, tmp_path):
        engine = self._engine(tmp_path)
        for i, profit in enumerate([-10.0, -10.0, -10.0]):
            engine._store.journal_add(_trade(i + 1, "XAUUSD", Direction.BUY, 1.0, 1800.0, 1780.0, 5.0, "strat", profit=profit))
        perf = engine.strategy_performance("XAUUSD", "strat")
        assert perf is not None
        assert perf["win_rate"] == 0.0
        assert perf["validated_profit"] is False
        assert perf["underperforming"] is True

    def test_profit_target_grows_with_validated_performance(self):
        manager = ProfitTargetManager()
        weak = manager.compute(1000.0, [{"validated_profit": False, "underperforming": False}])
        strong = manager.compute(1000.0, [{"validated_profit": True, "underperforming": False}])
        assert strong.target_percent > weak.target_percent
        assert weak.basis in {"base", "validated_performance"}
        assert strong.target_usd(1000.0) > 0

    def test_profit_target_penalised_when_underperforming(self):
        manager = ProfitTargetManager()
        base = manager.compute(1000.0, [])
        underperforming = manager.compute(1000.0, [{"validated_profit": False, "underperforming": True}])
        assert underperforming.target_percent < base.target_percent
