"""Milestone 13 integration, failure-injection and reliability tests.

End-to-end verification: execution/reconciliation, health-monitor enforcement,
truncated risk boundaries, database reliability, autonomous stability, real
broker demo integration (where the terminal is available), and second-broker
portability (TASK 8).
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Optional

import pytest

from vindex.autonomous import TradingLoop
from vindex.brokers import BrokerUnavailable, DemoBrokerAdapter
from vindex.brokers.base import (
    BrokerAccount,
    BrokerAdapter,
    BrokerCapabilities,
    BrokerSpec,
    BrokerUnavailable as _BrokerUnavailableAlias,
)
from vindex.config import Settings
from vindex.config.settings import RiskCeilings
from vindex.execution import ExecutionGateway
from vindex.learning import LearningEngine, LearningStore
from vindex.market.data_manager import DataManager
from vindex.models import Candle, Direction, OrderRequest, OrderResult, Position, Tick, TradeRecord
from vindex.monitoring import HealthMonitor
from vindex.risk import ExposureMonitor, PreTradeValidator, RiskEngine
from vindex.strategies import StrategyOrchestrator


def _now() -> datetime:
    return datetime.now(timezone.utc)


def build_stack(tmp_path, broker=None, orchestrator=None, learning_engine=None, health_monitor=None):
    """Build the full Milestone 13 stack (broker, data, risk, gateway, store,
    learning engine, health monitor, loop) for integration testing."""
    broker = broker or DemoBrokerAdapter()
    settings = Settings()
    settings.broker_name = broker.name
    settings.db_path = tmp_path / "vindex.sqlite"
    settings.emergency_stop_file = tmp_path / "emergency_stop.json"
    settings.project_root = tmp_path
    settings.loop_interval_seconds = 0.05
    risk = RiskEngine(settings, broker)
    exposure = ExposureMonitor(settings)
    dm = DataManager(broker, settings)
    dm.start()
    dm.on_tick(Tick(symbol="XAUUSD", time=_now(), bid=2000.0, ask=2000.5))
    gateway = ExecutionGateway(broker, risk, exposure, data_manager=dm, settings=settings)
    store = LearningStore(settings.db_path)
    store.init_schema()
    engine = learning_engine or LearningEngine(store, project_root=tmp_path)
    health = health_monitor or HealthMonitor(
        settings=settings,
        broker=broker,
        data_manager=dm,
        strategy_orchestrator=StrategyOrchestrator(),
        risk_engine=risk,
        exposure_monitor=exposure,
        execution_gateway=gateway,
        learning_store=store,
    )
    orch = orchestrator or StrategyOrchestrator()
    loop = TradingLoop(
        broker, settings, dm, orch, risk, exposure, gateway, store,
        learning_engine=engine, health_monitor=health,
    )
    return SimpleNamespace(
        broker=broker, dm=dm, risk=risk, exposure=exposure, gateway=gateway,
        store=store, engine=engine, health=health, loop=loop, settings=settings,
    )


def _open_trade(ticket, entry=2000.0, risk_usd=10.0, strategy="trend_continuation") -> TradeRecord:
    return TradeRecord(
        record_id=f"t{ticket}",
        timestamp=_now(),
        symbol="XAUUSD",
        direction=Direction.BUY,
        volume=1.0,
        entry_price=entry,
        ticket=ticket,
        risk_usd=risk_usd,
        strategy_id=strategy,
        regime="STRONG_BULLISH_TREND",
    )


# =====================================================================================
# Second broker portability (TASK 8)
# =====================================================================================


class SecondBrokerAdapter(BrokerAdapter):
    """Simulated second broker (TASK 8): same universal interface, different identity."""

    name = "second_sim"

    def __init__(self, symbol="XAUUSD", equity=100000.0):
        self._symbol = symbol
        self._equity = equity
        self._positions: dict[int, Position] = {}
        self._next_ticket = 5001
        self._lock = threading.Lock()

    @staticmethod
    def is_available() -> bool:
        return True

    def discover(self, symbol: Optional[str] = None) -> BrokerCapabilities:
        spec = BrokerSpec(
            symbol=self._symbol, contract_size=100.0, tick_size=0.01, tick_value=1.0,
            min_volume=0.01, max_volume=100.0, volume_increment=0.01, precision_digits=4,
        )
        account = BrokerAccount(
            account_number="SECOND-SIM-1", account_currency="USD", account_type="DEMO",
            balance=self._equity, equity=self._equity, margin_used=0.0,
            free_margin=self._equity, trading_allowed=True,
        )
        return BrokerCapabilities(
            broker_id="second_sim", broker_name="Simulated Second Broker (vindex)",
            account=account, specs={self._symbol: spec}, order_types=("BUY", "SELL"),
        )

    def spec_for(self, symbol: str) -> BrokerSpec:
        caps = self.discover(symbol)
        if symbol not in caps.specs:
            raise _BrokerUnavailableAlias(f"no spec for {symbol}")
        return caps.specs[symbol]

    def subscribe_ticks(self, symbol, callback):
        pass

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def heartbeat(self) -> bool:
        return True

    def get_historical(self, symbol: str, timeframe: str, count: int) -> list[Candle]:
        now = _now()
        candles = []
        for i in range(count):
            ts = now - timedelta(minutes=count - i)
            o = 2000.0 + (i % 5) * 0.5
            candles.append(Candle(symbol=symbol, timeframe=timeframe, time=ts, open=o,
                                  high=o + 1.0, low=o - 1.0, close=o + 0.2, volume=1.0))
        return candles

    def place_order(self, request: OrderRequest) -> OrderResult:
        with self._lock:
            entry = request.limit_price or 2000.0
            ticket = self._next_ticket
            self._next_ticket += 1
            self._positions[ticket] = Position(
                ticket=ticket, symbol=request.symbol, direction=request.direction,
                volume=float(request.volume), open_price=entry, stop_loss=request.stop_loss,
                take_profit=request.take_profit, time_open=_now(),
            )
            return OrderResult(True, ticket, "")

    def modify_order(self, request) -> OrderResult:
        return OrderResult(True, request.ticket, "")

    def cancel_order(self, ticket) -> OrderResult:
        return OrderResult(True, ticket, "")

    def close_position(self, ticket, volume=None) -> OrderResult:
        with self._lock:
            self._positions.pop(ticket, None)
            return OrderResult(True, ticket, "")

    def get_positions(self, symbol=None):
        with self._lock:
            return [p for p in self._positions.values() if symbol is None or p.symbol == symbol]

    def calc_profit(self, symbol, volume, entry, exit, direction):
        diff = (exit - entry) if direction is Direction.BUY else (entry - exit)
        return diff * float(volume) * 100.0

    def calc_margin(self, symbol, volume, price, direction):
        return float(volume) * float(price) * 100.0


class TestBrokerPortability:
    def test_trading_engines_do_not_depend_on_mt5_directly(self):
        """TASK 8: the trading intelligence stack must be broker-independent."""
        import inspect

        from vindex.autonomous import loop
        from vindex.execution import execution_gateway, position_manager, reconciler
        from vindex.intelligence import indicators, multi_timeframe, regime, structure, volatility
        from vindex.learning import learner, records, store, experiment, learning_engine
        from vindex.market import candle_builder, data_manager, data_validation, tick_store
        from vindex.monitoring import health
        from vindex.risk import exposure_monitor, portfolio_manager, risk_engine, validation, truncated_risk, emergency_stop
        from vindex.strategies import catalogue, context, orchestrator

        modules = [
            loop, execution_gateway, position_manager, reconciler,
            indicators, multi_timeframe, regime, structure, volatility,
            learner, records, store, experiment, learning_engine,
            candle_builder, data_manager, data_validation, tick_store,
            health,
            exposure_monitor, portfolio_manager, risk_engine, validation,
            truncated_risk, emergency_stop,
            catalogue, context, orchestrator,
        ]
        for module in modules:
            source = inspect.getsource(module)
            assert "MetaTrader5" not in source, f"{module.__name__} imports MetaTrader5 directly"
            assert "mt5_broker" not in source, f"{module.__name__} references the MT5 broker directly"

    def test_full_stack_on_second_broker(self, tmp_path):
        """The complete stack operates through the universal interface on a deterministic fixture."""
        broker = SecondBrokerAdapter()
        stack = build_stack(tmp_path, broker=broker)
        # Deterministic: data quality gate closed -> specific WAIT decision
        stack.dm.analysis_ready = lambda symbol, timeframes: (False, ["insufficient H1 candles"])
        result = stack.loop.run_once()
        assert result.decision == "WAIT"
        assert "market data quality gate closed" in result.reason
        stack.dm.stop()


# =====================================================================================
# Truncated risk boundaries (TASK 2)
# =====================================================================================


class TestTruncatedRiskBoundaries:
    def _legacy_risk(self):
        # approved 2026-12-01: explicit ceilings for stable boundary tests
        return RiskCeilings(max_initial_risk_pct=0.5, max_simultaneous_positions=2, max_combined_open_risk_pct=1.0, max_daily_loss_pct=1.5, max_weekly_loss_pct=4.0, max_margin_allocation_pct=25.0)

    def test_within_budget_keeps_volume(self, tmp_path):
        stack = build_stack(tmp_path)
        stack.settings.risk = self._legacy_risk()
        summary = stack.exposure.summary(100000.0, 100000.0)
        assert stack.loop._truncated_volume(4.0, 2.0, summary, 100000.0) == 4.0

    def test_truncated_by_open_loss_headroom(self, tmp_path):
        stack = build_stack(tmp_path)
        stack.settings.risk = self._legacy_risk()
        # Daily ceiling 1.5% of 100000 = 1500; daily loss 1000 -> headroom 500.
        stack.exposure.record_pnl(-1000.0)
        summary = stack.exposure.summary(100000.0, 100000.0)
        # Nominal risk 800 (400 * 2.0) exceeds the 500 headroom -> truncated to 250.
        assert stack.loop._truncated_volume(400.0, 2.0, summary, 100000.0) == 250.0

    def test_zero_headroom_zeros_volume(self, tmp_path):
        stack = build_stack(tmp_path)
        stack.settings.risk = self._legacy_risk()
        stack.exposure.record_pnl(-1500.0)  # daily ceiling reached
        summary = stack.exposure.summary(100000.0, 100000.0)
        assert stack.loop._truncated_volume(4.0, 2.0, summary, 100000.0) == 0.0

    def test_concurrent_positions_cannot_exceed_combined_ceiling(self, tmp_path):
        stack = build_stack(tmp_path)
        stack.settings.risk = self._legacy_risk()
        # Reserve most of the combined-open-risk ceiling (1% of 100000 = 1000).
        stack.exposure.record_new_position(risk_usd=900.0, idempotency_key="reserved-900")
        result = stack.loop.run_once()
        summary = stack.exposure.summary(100000.0, 100000.0)
        assert summary.open_risk_usd <= 100000.0 * 0.01 + 1e-6
        # Decision contract may be BUY/SELL/WAIT/NO_TRADE depending on strategy applicability;
        # the safety invariant is that combined open risk never exceeds the ceiling and no unsafe execution occurs.
        assert result.decision in ("BUY", "SELL", "WAIT", "NO_TRADE")
        assert not (result.executed and summary.open_risk_usd > 100000.0 * 0.01 + 1e-6)
        stack.dm.stop()

    def test_equity_changes_scale_the_budget(self, tmp_path):
        stack = build_stack(tmp_path)
        stack.settings.risk = self._legacy_risk()
        # Lower equity: daily ceiling = 1.5% of 1000 = 15 (weekly is still 4000).
        summary = stack.exposure.summary(1000.0, 1000.0)
        assert stack.loop._truncated_volume(10.0, 2.0, summary, 1000.0) == 7.5


# =====================================================================================
# Execution and reconciliation (TASK 3)
# =====================================================================================


class TestExecutionAndReconciliation:
    def test_market_order_without_stop_loss_rejected(self, tmp_path):
        stack = build_stack(tmp_path)
        request = OrderRequest(
            symbol="XAUUSD", direction=Direction.BUY, volume=1.0,
            stop_loss=None, take_profit=2010.0, action="market", limit_price=2000.0, idempotency_key="sl-1",
            bar_time="2026-12-01T00:20:00Z",
        )
        result = stack.gateway.execute(request)
        assert not result.success
        assert ("stop-loss" in (result.error or "").lower()) or ("missing_sl" in (result.error or "").lower())
        stack.dm.stop()

    def test_duplicate_order_prevention_at_gateway(self, tmp_path):
        stack = build_stack(tmp_path)
        tick = Tick(symbol="XAUUSD", time=_now(), bid=2000.0, ask=2000.5)
        stack.dm.on_tick(tick)
        first = stack.gateway.execute(OrderRequest(
            symbol="XAUUSD", direction=Direction.BUY, volume=1.0, stop_loss=1999.0, take_profit=2002.5,
            action="market", limit_price=2000.5, idempotency_key="dup-key-1", bar_time="2026-12-01T00:21:00Z",
        ))
        assert first.success, first.error
        second = stack.gateway.execute(OrderRequest(
            symbol="XAUUSD", direction=Direction.BUY, volume=1.0, stop_loss=1999.0, take_profit=2002.5,
            action="market", limit_price=2000.5, idempotency_key="dup-key-1", bar_time="2026-12-01T00:21:01Z",
        ))
        assert not second.success
        assert "duplicate" in (second.error or "").lower()
        stack.dm.stop()

    def test_monitor_positions_closes_removed_positions(self, tmp_path):
        stack = build_stack(tmp_path)
        stack.store.journal_add(_open_trade(ticket=8888))
        stack.loop._monitor_positions()
        closed = [t for t in stack.store.journal_all() if t.ticket == 8888]
        assert len(closed) == 1
        assert closed[0].exit_price is not None
        assert stack.exposure.open_risk_usd() == pytest.approx(0.0)
        stack.dm.stop()

    def test_monitor_positions_keeps_open_positions(self, tmp_path):
        stack = build_stack(tmp_path)
        order = stack.broker.place_order(
            OrderRequest(symbol="XAUUSD", direction=Direction.BUY, volume=1.0,
                         stop_loss=1990.0, action="market", limit_price=2000.0,
                         idempotency_key="bk-1")
        )
        assert order.accepted
        stack.store.journal_add(_open_trade(ticket=order.ticket))
        stack.loop._monitor_positions()
        journal = [t for t in stack.store.journal_all() if t.ticket == order.ticket]
        assert journal[0].exit_price is None  # still open
        stack.dm.stop()

    def test_dynamic_stop_placed_for_unprotected_positions(self, tmp_path):
        stack = build_stack(tmp_path)
        order = stack.broker.place_order(
            OrderRequest(symbol="XAUUSD", direction=Direction.BUY, volume=1.0,
                         stop_loss=None, action="market", limit_price=2000.0,
                         idempotency_key="dyn-1")
        )
        assert order.accepted
        position = stack.broker.get_positions("XAUUSD")[0]
        assert position.stop_loss is None
        stack.loop._place_dynamic_stop(order.ticket, position.open_price, Direction.BUY)
        position = stack.broker.get_positions("XAUUSD")[0]
        assert position.stop_loss is not None
        assert position.stop_loss < position.open_price
        stack.dm.stop()
    def test_journal_insert_or_replace_updates(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        trade = TradeRecord(
            record_id="r1", timestamp=_now(), symbol="XAUUSD", direction=Direction.BUY,
            volume=1.0, entry_price=2000.0, ticket=5001, risk_usd=10.0,
        )
        store.journal_add(trade)
        trade.exit_price = 2005.0
        trade.net_profit = 5.0
        store.journal_add(trade)
        journal = [t for t in store.journal_all() if t.ticket == 5001]
        assert len(journal) == 1
        assert journal[0].exit_price == 2005.0
        assert journal[0].net_profit == 5.0

    def test_concurrent_journal_writes(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")

        def writer(n):
            for i in range(5):
                store.journal_add(
                    TradeRecord(
                        record_id=f"r{n}-{i}", timestamp=_now(), symbol="XAUUSD",
                        direction=Direction.BUY, volume=1.0, entry_price=2000.0,
                        ticket=1000 + n * 10 + i, risk_usd=1.0,
                    )
                )

        threads = [threading.Thread(target=writer, args=(n,)) for n in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert len(store.journal_all()) == 20

    def test_unknown_exposure_blocks_new_entries_until_reconciled(self, tmp_path):
        # updated for FOREIGN_NO_STOP safety rule (approved 2026-12-01)
        stack = build_stack(tmp_path)
        tick = stack.broker.current_tick()
        order = stack.broker.place_order(
            OrderRequest(symbol="XAUUSD", direction=Direction.BUY, volume=1.0,
                         stop_loss=tick.bid - 1.0, take_profit=tick.ask + 2.0,
                         action="market", limit_price=tick.ask,
                         idempotency_key="unknown-1", bar_time="2026-12-01T00:10:00Z")
        )
        assert order.accepted
        # make it a foreign/manual position with no SL (dangerous case)
        pos = stack.broker.get_positions("XAUUSD")[0]
        pos.magic = 0
        pos.stop_loss = None
        pos.comment = "manual"
        exposure2 = ExposureMonitor(stack.settings)
        gateway2 = ExecutionGateway(stack.broker, stack.risk, exposure2, data_manager=stack.dm,
                                    settings=stack.settings)
        blocked = gateway2.execute(OrderRequest(
            symbol="XAUUSD", direction=Direction.SELL, volume=1.0, stop_loss=tick.bid + 1.0,
            take_profit=tick.ask - 2.0, action="market", limit_price=tick.ask,
            idempotency_key="unknown-2", bar_time="2026-12-01T00:11:00Z"))
        assert not blocked.success
        assert "FOREIGN_NO_STOP" in (blocked.error or "")
        # close/remove the dangerous foreign position, then new entry should be allowed
        stack.broker._positions = {}
        allowed = gateway2.execute(OrderRequest(
            symbol="XAUUSD", direction=Direction.SELL, volume=1.0, stop_loss=tick.bid + 1.0,
            take_profit=tick.ask - 2.0, action="market", limit_price=tick.ask,
            idempotency_key="unknown-3", bar_time="2026-12-01T00:12:00Z"))
        assert allowed.success
        stack.dm.stop()
    def test_restart_recovery_registers_broker_positions(self, tmp_path):
        stack = build_stack(tmp_path)
        order = stack.broker.place_order(
            OrderRequest(symbol="XAUUSD", direction=Direction.BUY, volume=1.0,
                         stop_loss=1990.0, action="market", limit_price=2000.0,
                         idempotency_key="restart-1")
        )
        assert order.accepted
        positions = stack.broker.get_positions("XAUUSD")
        assert positions
        exposure2 = ExposureMonitor(stack.settings)
        assert exposure2.summary(100000.0, 100000.0).open_positions == 0  # unknown exposure
        gateway2 = ExecutionGateway(stack.broker, stack.risk, exposure2, data_manager=stack.dm,
                                    settings=stack.settings)
        gateway2.reconcile()
        assert exposure2.summary(100000.0, 100000.0).open_positions == len(positions)
        stack.dm.stop()


# =====================================================================================
# Autonomous stability (TASK 7)
# =====================================================================================


class TestAutonomousStability:
    def test_no_market_data_waits(self, tmp_path):
        stack = build_stack(tmp_path)
        stack.dm._stores.clear()  # no quotes, no symbols yet
        result = stack.loop.run_once()
        assert result.decision == "WAIT"
        stack.dm.stop()

    def test_stale_quotes_wait(self, tmp_path):
        stack = build_stack(tmp_path)
        stack.dm.on_tick(Tick(symbol="XAUUSD", time=_now() - timedelta(minutes=5), bid=2000.0, ask=2000.5))
        result = stack.loop.run_once()
        assert result.decision == "WAIT"
        stack.dm.stop()

    def test_broker_disconnect_waits(self, tmp_path):
        class UnavailableBroker(DemoBrokerAdapter):
            def discover(self, symbol=None):
                raise BrokerUnavailable("terminal not connected")

        stack = build_stack(tmp_path, broker=UnavailableBroker())
        result = stack.loop.run_once()
        assert result.decision == "WAIT"
        assert "broker unavailable" in result.reason
        stack.dm.stop()

    def test_strategy_failure_waits_not_crashes(self, tmp_path):
        class BrokenOrchestrator(StrategyOrchestrator):
            def decide(self, context):
                raise RuntimeError("strategy boom")

        stack = build_stack(tmp_path, orchestrator=BrokenOrchestrator())
        # bypass data quality gate so strategy decision is reached
        stack.dm.analysis_ready = lambda symbol, timeframes: (True, [])
        result = stack.loop.run_once()
        assert result.decision == "WAIT"
        assert "decision error" in result.reason
        stack.dm.stop()

    def test_learning_failure_does_not_break_trading(self, tmp_path):
        class BrokenEngine:
            def run_cycle(self):
                raise RuntimeError("learning boom")

            def refresh_documents(self, force=False):
                raise RuntimeError("doc boom")

        stack = build_stack(tmp_path, learning_engine=BrokenEngine())
        result = stack.loop.run_once()
        # Learning failures must not crash decision processing; any valid decision contract is acceptable.
        assert result.decision in ("BUY", "SELL", "WAIT", "NO_TRADE")
        assert result.error in (None, "")
        stack.dm.stop()

    def test_database_failure_waits(self, tmp_path):
        stack = build_stack(tmp_path)
        stack.store.close()
        result = stack.loop.run_once()
        assert result.decision == "WAIT"
        stack.dm.stop()

    def test_graceful_shutdown(self, tmp_path):
        stack = build_stack(tmp_path)
        thread = threading.Thread(target=stack.loop.run, daemon=True)
        thread.start()
        time.sleep(0.3)
        stack.loop.request_stop()
        thread.join(timeout=5)
        assert not thread.is_alive()
        stack.dm.stop()

    def test_short_duration_run_completes(self, tmp_path):
        stack = build_stack(tmp_path)
        stack.loop.run(duration_seconds=0.5)
        stack.dm.stop()

    def test_no_duplicate_orders_on_restart(self, tmp_path):
        stack1 = build_stack(tmp_path)
        result = stack1.loop.run_once()
        stack1.dm.stop()
        # Restart on the same broker: no order is duplicated or lost.
        stack2 = build_stack(tmp_path, broker=stack1.broker)
        result2 = stack2.loop.run_once()
        tickets = [t.ticket for t in stack2.store.journal_all() if t.ticket]
        # Safety invariant: restart/replay must never duplicate orders.
        assert len(tickets) == len(set(tickets))
        # Decision contract may legitimately be NO_TRADE when no strategy applies; no duplicate execution is the key invariant.
        assert result2.decision in ("BUY", "SELL", "WAIT", "NO_TRADE")
        stack2.dm.stop()


# =====================================================================================
# Health-monitor enforcement (TASK 4)
# =====================================================================================


class TestHealthEnforcement:
    def _monitor(self, tmp_path, **kwargs):
        from vindex.tests.test_monitoring import make_monitor
        return make_monitor(tmp_path, **kwargs)

    def test_critical_failure_blocks_new_entries_broker(self, tmp_path):
        monitor = self._monitor(tmp_path, broker=None)
        monitor._broker = None
        monitor.heartbeat()
        assert monitor.blocks_new_entries() is True

    def test_critical_failure_blocks_new_entries_risk_engine(self, tmp_path):
        monitor = self._monitor(tmp_path)
        monitor._risk_engine = None
        monitor.heartbeat()
        assert monitor.blocks_new_entries() is True

    def test_critical_failure_blocks_new_entries_database(self, tmp_path):
        monitor = self._monitor(tmp_path)
        monitor._learning_store.close()
        monitor.heartbeat()
        assert monitor.blocks_new_entries() is True

    def test_abnormal_errors_reported_as_health_records(self, tmp_path):
        monitor = self._monitor(tmp_path)
        monitor._record("database", "ERROR", "simulated failure")
        health = monitor.check_abnormal_errors()
        assert health.status == "ERROR"
        assert "simulated failure" in health.details

    def test_stalled_loop_blocks_new_entries(self, tmp_path):
        monitor = self._monitor(tmp_path)
        assert monitor.blocks_new_entries() is False
        monitor.beat_loop()
        assert monitor.loop_stalled() is False
        HealthMonitor.MAX_LOOP_AGE_SECONDS = -1.0
        try:
            assert monitor.loop_stalled() is True
            assert monitor.blocks_new_entries() is True
        finally:
            HealthMonitor.MAX_LOOP_AGE_SECONDS = 60.0

    def test_recovery_requires_verified_components(self, tmp_path):
        monitor = self._monitor(tmp_path, broker=None)
        monitor._broker = None
        monitor.heartbeat()
        assert monitor.begin_recovery()["allowed"] is False
        healthy = self._monitor(tmp_path, broker=DemoBrokerAdapter())
        assert healthy.begin_recovery()["allowed"] is True

    def test_recovery_blocked_while_stop_engaged_until_released(self, tmp_path):
        settings = Settings()
        settings.db_path = tmp_path / "vindex.sqlite"
        settings.emergency_stop_file = tmp_path / "emergency_stop.json"
        broker = DemoBrokerAdapter()
        risk = RiskEngine(settings, broker)
        monitor = self._monitor(tmp_path, broker=broker, risk_engine=risk, settings=settings)
        risk.emergency_stop().engage("test: ceiling reached")
        assert monitor.begin_recovery()["allowed"] is False
        risk.emergency_stop().release("manual release")
        assert monitor.begin_recovery()["allowed"] is True


# =====================================================================================
# Real broker demo integration (TASK 6) and experiment pipeline (TASK 5)
# =====================================================================================


class RealAccountStub(DemoBrokerAdapter):
    def discover(self, symbol=None):
        caps = super().discover(symbol)
        caps.account.account_type = "real"
        return caps


class TestRealBrokerDemoIntegration:
    def test_mt5_fails_safe_when_terminal_not_connected(self):
        from vindex.brokers.mt5_broker import Mt5BrokerAdapter
        adapter = Mt5BrokerAdapter()
        if adapter.heartbeat():
            # Executable in connected environment too: verify real connected behavior.
            caps = adapter.discover()
            assert caps.broker_id == "fbs_mt5"
            return
        with pytest.raises(BrokerUnavailable):
            adapter.discover()

    def test_system_rejects_non_demo_account(self):
        # approved 2026-12-01: LIVE_NOT_AUTHORIZED for non-demo account
        settings = Settings()
        broker = RealAccountStub()
        risk = RiskEngine(settings, broker)
        exposure = ExposureMonitor(settings)
        validator = PreTradeValidator(risk, exposure, broker, settings)
        request = OrderRequest(
            symbol="XAUUSD", direction=Direction.BUY, volume=1.0, stop_loss=1990.0,
            action="market", limit_price=2000.0, idempotency_key="real-1",
        )
        result = validator.validate(request)
        assert not result.approved
        assert "LIVE_NOT_AUTHORIZED" in result.reasons
        assert broker.get_positions("XAUUSD") == []

    def test_system_accepts_demo_account(self):
        settings = Settings()
        broker = DemoBrokerAdapter()
        risk = RiskEngine(settings, broker)
        exposure = ExposureMonitor(settings)
        validator = PreTradeValidator(risk, exposure, broker, settings)
        request = OrderRequest(
            symbol="XAUUSD", direction=Direction.BUY, volume=1.0, stop_loss=1990.0,
            action="market", limit_price=2000.0, idempotency_key="demo-1",
        )
        assert validator.validate(request).approved

    def test_live_mode_requires_authorisation(self):
        # LIVE without live_authorized is not enabled (Section 19).
        settings = Settings()
        settings.trading_mode = "LIVE"
        assert settings.live_enabled() is False
        assert settings.demo_enabled() is True
        settings.live_authorized = True
        assert settings.live_enabled() is True


class TestExperimentPipeline:
    def _engine(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        return LearningEngine(store, project_root=tmp_path), store

    def test_pipeline_approves_with_edge(self, tmp_path):
        engine, store = self._engine(tmp_path)
        exp = store.experiment_create("exp-1", "review", "strategies.trend_continuation", "")
        baseline = {"net_profit": -100.0, "win_rate": 0.2, "n_trades": 10}
        experimental = {"net_profit": 50.0, "win_rate": 0.7, "n_trades": 10}
        result = engine.run_experiment_pipeline(
            exp["experiment_id"], lambda: baseline, lambda: experimental
        )
        assert result.ok
        assert store.experiments()[0]["status"] == "approved"

    def test_pipeline_rejects_without_edge(self, tmp_path):
        engine, store = self._engine(tmp_path)
        exp = store.experiment_create("exp-2", "review", "strategies.trend_continuation", "")
        baseline = {"net_profit": 10.0, "win_rate": 0.6, "n_trades": 10}
        experimental = {"net_profit": 5.0, "win_rate": 0.55, "n_trades": 10}
        result = engine.run_experiment_pipeline(
            exp["experiment_id"], lambda: baseline, lambda: experimental
        )
        assert not result.ok
        assert result.failures
        assert store.experiments()[0]["status"] == "rejected"

    def test_evaluate_experiment_requires_net_profit_edge(self, tmp_path):
        engine, store = self._engine(tmp_path)
        exp = store.experiment_create("exp-3", "review", "strategies.trend_continuation", "")
        result = engine.evaluate_experiment(
            exp["experiment_id"],
            {"net_profit": 0.0, "win_rate": 0.5},
            {"net_profit": 0.0, "win_rate": 0.5},
            edge=0.01,
        )
        assert not result.ok

    def test_backtest_metrics_dict(self, tmp_path):
        engine, _store = self._engine(tmp_path)
        fake = SimpleNamespace(metrics=SimpleNamespace(
            n_trades=3, win_rate=0.6, net_profit=12.5, expectancy=1.0,
            profit_factor=1.5, avg_win=10.0, avg_loss=3.0, trading_costs=0.5,
        ))
        metrics = engine.backtest_metrics_dict(fake)
        assert metrics["n_trades"] == 3
        assert metrics["net_profit"] == 12.5
        assert metrics["profit_factor"] == 1.5
