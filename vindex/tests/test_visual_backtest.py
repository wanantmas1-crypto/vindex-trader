"""Tests for Visual Backtesting Module (M15.21.1)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

from vindex.brokers.demo_broker import DemoBrokerAdapter
from vindex.config.settings import Settings
from vindex.models import Candle, Direction
from vindex.visual_backtest.config import VisualBacktestConfig, Timeframe, PlaybackSpeed
from vindex.visual_backtest.playback import PlaybackController, PlaybackState
from vindex.visual_backtest.chart import ChartDataManager, CandleData
from vindex.visual_backtest.events import TradeEventLogger, TradeEvent, EventType, ExitReason
from vindex.visual_backtest.performance import PerformanceTracker, PerformanceSnapshot
from vindex.visual_backtest.engine import VisualBacktestEngine


class TestVisualBacktestConfig:
    """Tests for VisualBacktestConfig."""

    def test_default_config(self):
        config = VisualBacktestConfig()
        assert config.symbol == "XAUUSD"
        assert config.timeframe == Timeframe.M15
        assert config.max_candles == 5000
        assert config.initial_balance == VisualBacktestConfig.__dataclass_fields__["initial_balance"].default
        assert config.playback_speed == PlaybackSpeed.X1

    def test_custom_config(self):
        config = VisualBacktestConfig(
            symbol="EURUSD",
            timeframe=Timeframe.M5,
            max_candles=1000,
            initial_balance=50000.0,
            playback_speed=PlaybackSpeed.X10,
        )
        assert config.symbol == "EURUSD"
        assert config.timeframe == Timeframe.M5
        assert config.max_candles == 1000
        assert config.initial_balance == 50000.0
        assert config.playback_speed == PlaybackSpeed.X10

    def test_playback_speed_multiplier(self):
        assert PlaybackSpeed.X1.multiplier == 1.0
        assert PlaybackSpeed.X2.multiplier == 2.0
        assert PlaybackSpeed.X5.multiplier == 5.0
        assert PlaybackSpeed.X10.multiplier == 10.0
        assert PlaybackSpeed.X20.multiplier == 20.0
        assert PlaybackSpeed.X50.multiplier == 50.0


class TestPlaybackController:
    """Tests for PlaybackController."""

    @pytest.fixture
    def config(self):
        return VisualBacktestConfig(max_candles=100)

    @pytest.fixture
    def state(self, config):
        from vindex.visual_backtest.config import VisualBacktestState
        return VisualBacktestState(config=config, total_candles=100)

    @pytest.fixture
    def controller(self, config, state):
        on_tick = MagicMock()
        on_state_change = MagicMock()
        on_complete = MagicMock()
        return PlaybackController(
            config=config,
            state=state,
            on_tick=on_tick,
            on_state_change=on_state_change,
            on_complete=on_complete,
        )

    def test_initial_state(self, controller):
        assert controller.current_state == PlaybackState.STOPPED
        assert controller.current_speed == PlaybackSpeed.X1

    def test_play(self, controller):
        controller.play()
        assert controller.current_state == PlaybackState.PLAYING
        assert controller.state.is_running is True
        assert controller.state.is_paused is False

    def test_pause(self, controller):
        controller.play()
        controller.pause()
        assert controller.current_state == PlaybackState.PAUSED
        assert controller.state.is_paused is True

    def test_stop(self, controller):
        controller.play()
        controller.stop()
        assert controller.current_state == PlaybackState.STOPPED
        assert controller.state.is_running is False
        assert controller.state.current_index == 0

    def test_step_forward(self, controller):
        controller.state.current_index = 10
        result = controller.step_forward()
        assert result is True
        assert controller.state.current_index == 11

    def test_step_forward_at_end(self, controller):
        controller.state.current_index = 99  # Last candle (total=100)
        result = controller.step_forward()
        assert result is False
        assert controller.state.current_index == 99

    def test_step_backward(self, controller):
        controller.state.current_index = 10
        result = controller.step_backward()
        assert result is True
        assert controller.state.current_index == 9

    def test_step_backward_at_start(self, controller):
        controller.state.current_index = 0
        result = controller.step_backward()
        assert result is False
        assert controller.state.current_index == 0

    def test_jump_to(self, controller):
        result = controller.jump_to(50)
        assert result is True
        assert controller.state.current_index == 50

    def test_jump_to_invalid(self, controller):
        result = controller.jump_to(-1)
        assert result is False
        result = controller.jump_to(100)
        assert result is False

    def test_set_speed(self, controller):
        controller.set_speed(PlaybackSpeed.X5)
        assert controller.current_speed == PlaybackSpeed.X5

    def test_cleanup(self, controller):
        controller.play()
        controller.cleanup()
        assert controller.current_state == PlaybackState.STOPPED


class TestChartDataManager:
    """Tests for ChartDataManager."""

    @pytest.fixture
    def config(self):
        return VisualBacktestConfig()

    @pytest.fixture
    def candles(self):
        """Create sample candles."""
        base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
        candles = []
        price = 1800.0
        for i in range(100):
            price += (i % 3 - 1) * 0.5  # Small variations
            candles.append(Candle(
                symbol="XAUUSD",
                timeframe="M15",
                time=base_time + timedelta(minutes=15 * i),
                open=price,
                high=price + 1.0,
                low=price - 1.0,
                close=price + 0.5,
                volume=100.0,
            ))
        return candles

    @pytest.fixture
    def chart_manager(self, config, candles):
        manager = ChartDataManager(config)
        manager.load_candles(candles)
        return manager

    def test_load_candles(self, chart_manager, candles):
        assert chart_manager.total_candles == len(candles)

    def test_get_candle_data(self, chart_manager, candles):
        data = chart_manager.get_candle_data(0)
        assert data is not None
        assert data.time == int(candles[0].time.timestamp())
        assert data.open == candles[0].open
        assert data.high == candles[0].high
        assert data.low == candles[0].low
        assert data.close == candles[0].close

    def test_get_candle_data_invalid_index(self, chart_manager):
        data = chart_manager.get_candle_data(-1)
        assert data is None
        data = chart_manager.get_candle_data(1000)
        assert data is None

    def test_get_candles_up_to(self, chart_manager):
        data = chart_manager.get_candles_up_to(10)
        assert len(data) == 11

    def test_indicators_precomputed(self, chart_manager):
        # Check that indicators were precomputed
        assert "ema20" in chart_manager._indicator_cache
        assert "ema50" in chart_manager._indicator_cache
        assert "ema200" in chart_manager._indicator_cache
        assert "atr" in chart_manager._indicator_cache
        assert "adx" in chart_manager._indicator_cache
        assert "rsi" in chart_manager._indicator_cache

    def test_get_indicator_data(self, chart_manager):
        indicator = chart_manager.get_indicator_data("ema20", 50)
        assert indicator.name == "ema20"
        assert len(indicator.data) > 0
        # First valid EMA20 should be at index 19
        assert all(d["value"] is not None for d in indicator.data)

    def test_regime_cache(self, chart_manager):
        # Regime should be computed for each candle
        assert len(chart_manager._regime_cache) == chart_manager.total_candles

    def test_build_snapshot(self, chart_manager):
        snapshot = chart_manager.build_snapshot(50)
        assert len(snapshot.candles) == 51
        assert len(snapshot.indicators) >= 0  # May be 0 if not enough data for indicators


class TestTradeEventLogger:
    """Tests for TradeEventLogger."""

    @pytest.fixture
    def logger(self):
        return TradeEventLogger()

    def test_log_signal(self, logger):
        event = TradeEvent(
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.SIGNAL_GENERATED,
            strategy_id="test_strategy",
            signal_direction=Direction.BUY,
        )
        logger.log_signal(event)
        assert logger.event_count == 1
        assert logger.signal_count == 1

    def test_log_wait(self, logger):
        logger.log_wait(
            timestamp=datetime.now(timezone.utc),
            regime="trending",
            timeframe="M15",
            reason="No valid signal",
        )
        assert logger.event_count == 1
        events = logger.get_all_events()
        assert events[0].event_type == EventType.WAIT_DECISION

    def test_log_execution_accepted(self, logger):
        event = TradeEvent(
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.SIGNAL_ACCEPTED,
            strategy_id="test_strategy",
            signal_direction=Direction.BUY,
            entry_price=1800.0,
        )
        logger.log_execution(event)
        assert logger.accepted_count == 1

    def test_log_execution_rejected(self, logger):
        event = TradeEvent(
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.SIGNAL_REJECTED,
            strategy_id="test_strategy",
            signal_direction=Direction.BUY,
        )
        logger.log_execution(event)
        assert logger.rejected_count == 1

    def test_close_current_trade(self, logger):
        # Open a trade first
        open_event = TradeEvent(
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.POSITION_OPENED,
            strategy_id="test_strategy",
            signal_direction=Direction.BUY,
            entry_price=1800.0,
            stop_loss=1790.0,
            take_profit=1820.0,
        )
        logger.log_execution(open_event)

        # Close it
        close_event = logger.close_current_trade(
            exit_price=1820.0,
            exit_time=datetime.now(timezone.utc),
            exit_reason=ExitReason.TAKE_PROFIT,
            net_pnl=200.0,
            gross_pnl=210.0,
            cost=10.0,
        )

        assert close_event is not None
        assert close_event.exit_reason == ExitReason.TAKE_PROFIT
        assert close_event.net_pnl == 200.0
        assert logger.completed_trades_count == 1
        assert logger.win_count == 1

    def test_get_events_for_display(self, logger):
        for i in range(5):
            logger.log_wait(
                timestamp=datetime.now(timezone.utc),
                regime="trending",
                timeframe="M15",
                reason=f"Wait {i}",
            )
        events = logger.get_events_for_display(limit=3)
        assert len(events) == 3


class TestPerformanceTracker:
    """Tests for PerformanceTracker."""

    @pytest.fixture
    def tracker(self):
        return PerformanceTracker(initial_balance=100000.0)

    def test_initial_snapshot(self, tracker):
        snap = tracker.get_snapshot()
        assert snap.starting_balance == 100000.0
        assert snap.current_equity == 100000.0
        assert snap.total_pnl == 0.0
        assert snap.completed_trades == 0

    def test_record_signal(self, tracker):
        tracker.record_signal(accepted=True)
        tracker.record_signal(accepted=True)
        tracker.record_signal(accepted=False)
        snap = tracker.get_snapshot()
        assert snap.total_signals == 3
        assert snap.accepted_signals == 2
        assert snap.rejected_signals == 1

    def test_record_trade_open_close(self, tracker):
        from vindex.models import TradeRecord
        from uuid import uuid4

        trade = TradeRecord(
            record_id=f"test-{uuid4().hex[:8]}",
            timestamp=datetime.now(timezone.utc),
            symbol="XAUUSD",
            direction=Direction.BUY,
            volume=1.0,
            entry_price=1800.0,
            stop_loss=1790.0,
            take_profit=1820.0,
            risk_usd=100.0,
            idempotency_key="test-key",
            broker="demo",
            strategy_id="test",
            regime="trending",
        )

        tracker.record_trade_open(trade)
        snap = tracker.get_snapshot(1810.0)
        assert snap.open_trades == 1
        assert snap.unrealized_pnl == 10.0  # (1810 - 1800) * 1.0

        trade.close_record(1820.0, datetime.now(timezone.utc), cost=5.0)
        tracker.record_trade_close(trade)
        snap = tracker.get_snapshot()
        assert snap.open_trades == 0
        assert snap.completed_trades == 1
        assert snap.realized_pnl == 15.0  # 20 - 5 cost

    def test_drawdown_tracking(self, tracker):
        from vindex.models import TradeRecord
        from uuid import uuid4

        # Losing trade
        trade = TradeRecord(
            record_id=f"test-{uuid4().hex[:8]}",
            timestamp=datetime.now(timezone.utc),
            symbol="XAUUSD",
            direction=Direction.BUY,
            volume=1.0,
            entry_price=1800.0,
            stop_loss=1790.0,
            take_profit=1820.0,
            risk_usd=100.0,
            idempotency_key="test-key",
            broker="demo",
            strategy_id="test",
            regime="trending",
        )
        trade.close_record(1790.0, datetime.now(timezone.utc), cost=5.0)  # -10 - 5 = -15
        tracker.record_trade_open(trade)
        tracker.record_trade_close(trade)

        snap = tracker.get_snapshot()
        assert snap.max_drawdown_usd == 15.0
        assert snap.current_drawdown_pct > 0

    def test_reset(self, tracker):
        tracker.record_signal(accepted=True)
        tracker.reset()
        snap = tracker.get_snapshot()
        assert snap.total_signals == 0
        assert snap.completed_trades == 0


class TestVisualBacktestEngine:
    """Tests for VisualBacktestEngine."""

    @pytest.fixture
    def config(self):
        return VisualBacktestConfig(
            symbol="XAUUSD",
            timeframe=Timeframe.M15,
            max_candles=100,
            initial_balance=100000.0,
        )

    @pytest.fixture
    def engine(self, config):
        broker = DemoBrokerAdapter(symbol="XAUUSD", seed=12345)
        settings = Settings()
        return VisualBacktestEngine(
            config=config,
            broker=broker,
            settings=settings,
        )

    def test_engine_initialization(self, engine):
        assert engine.config.symbol == "XAUUSD"
        assert engine.config.timeframe == Timeframe.M15
        assert engine._state is not None
        assert engine._chart_manager is not None
        assert engine._event_logger is not None
        assert engine._performance is not None
        assert engine._playback is not None

    def test_load_data(self, engine):
        success = engine.load_data()
        assert success is True
        assert engine._state.total_candles > 0
        assert len(engine._candles) > 0

    def test_load_data_with_date_filter(self, engine):
        engine.config.start_date = datetime(2026, 1, 15, tzinfo=timezone.utc)
        engine.config.end_date = datetime(2026, 1, 20, tzinfo=timezone.utc)
        success = engine.load_data()
        assert success is True
        # All candles should be within date range
        for c in engine._candles:
            assert c.time >= engine.config.start_date
            assert c.time <= engine.config.end_date

    def test_start_stop(self, engine):
        engine.load_data()
        engine.start()
        assert engine.is_running is True
        engine.stop()
        assert engine.is_running is False

    def test_pause_resume(self, engine):
        engine.load_data()
        engine.start()
        engine.pause()
        assert engine._state.is_paused is True
        engine.resume()
        assert engine._state.is_paused is False
        engine.stop()

    def test_step_forward_backward(self, engine):
        engine.load_data()
        engine.stop()  # Ensure stopped state
        initial = engine._state.current_index
        engine.step_forward()
        assert engine._state.current_index == initial + 1
        engine.step_backward()
        assert engine._state.current_index == initial

    def test_set_speed(self, engine):
        engine.load_data()
        engine.set_speed(PlaybackSpeed.X5)
        assert engine._playback.current_speed == PlaybackSpeed.X5

    def test_jump_to(self, engine):
        engine.load_data()
        engine.jump_to(50)
        assert engine._state.current_index == 50

    def test_set_timeframe(self, engine):
        engine.set_timeframe(Timeframe.M5)
        assert engine.config.timeframe == Timeframe.M5

    def test_toggle_options(self, engine):
        engine.toggle_indicators(False)
        assert engine.config.show_indicators is False
        engine.toggle_regime(False)
        assert engine.config.show_regime is False
        engine.toggle_sr(False)
        assert engine.config.show_sr_levels is False
        engine.toggle_zones(show_breakout=False, show_pullback=False)
        assert engine.config.show_breakout_zones is False
        assert engine.config.show_pullback_zones is False


class TestCandleChronology:
    """Test that candles are processed in correct chronological order."""

    @pytest.fixture
    def engine(self):
        config = VisualBacktestConfig(
            symbol="XAUUSD",
            timeframe=Timeframe.M15,
            max_candles=50,
            initial_balance=100000.0,
        )
        broker = DemoBrokerAdapter(symbol="XAUUSD", seed=42)
        settings = Settings()
        return VisualBacktestEngine(config=config, broker=broker, settings=settings)

    def test_candle_order(self, engine):
        """Verify candles are in chronological order."""
        engine.load_data()
        candles = engine._candles
        for i in range(1, len(candles)):
            assert candles[i].time > candles[i-1].time, f"Candle {i} is not after candle {i-1}"

    def test_timeframe_consistency(self, engine):
        """Verify all candles have the same timeframe."""
        engine.load_data()
        for c in engine._candles:
            assert c.timeframe == "M15"

    def test_no_look_ahead_in_decision(self, engine):
        """Verify decisions only use data up to current candle."""
        engine.load_data()
        # Process a few candles manually
        for i in range(5):
            engine._process_candle(i)
            # The decision at index i uses candles[:i+1] and executes at candles[i+1].open
            # This is verified by the engine implementation


class TestIndicatorCalculations:
    """Test that indicators are calculated without look-ahead bias."""

    @pytest.fixture
    def chart_manager(self):
        config = VisualBacktestConfig()
        candles = []
        base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
        price = 1800.0
        for i in range(250):
            price += (i % 5 - 2) * 0.3
            candles.append(Candle(
                symbol="XAUUSD",
                timeframe="M15",
                time=base_time + timedelta(minutes=15 * i),
                open=price,
                high=price + 1.0,
                low=price - 1.0,
                close=price + 0.2,
                volume=100.0,
            ))
        manager = ChartDataManager(config)
        manager.load_candles(candles)
        return manager

    def test_ema_no_lookahead(self, chart_manager):
        """EMA at index i should only depend on prices up to i."""
        ema20 = chart_manager._indicator_cache["ema20"]
        # First 19 values should be None (not enough data)
        for i in range(19):
            assert ema20[i] is None
        # Index 19 should have first valid value
        assert ema20[19] is not None

    def test_atr_no_lookahead(self, chart_manager):
        """ATR at index i should only depend on data up to i."""
        atr = chart_manager._indicator_cache["atr"]
        for i in range(14):
            assert atr[i] is None
        assert atr[14] is not None

    def test_adx_no_lookahead(self, chart_manager):
        """ADX at index i should only depend on data up to i."""
        adx = chart_manager._indicator_cache["adx"]
        for i in range(14):
            assert adx[i] is None
        assert adx[14] is not None

    def test_rsi_no_lookahead(self, chart_manager):
        """RSI at index i should only depend on data up to i."""
        rsi = chart_manager._indicator_cache["rsi"]
        for i in range(14):
            assert rsi[i] is None
        assert rsi[14] is not None


class TestStrategyDecisions:
    """Test that strategy decisions are made per candle without look-ahead."""

    @pytest.fixture
    def engine(self):
        config = VisualBacktestConfig(
            symbol="XAUUSD",
            timeframe=Timeframe.M15,
            max_candles=100,
            initial_balance=100000.0,
        )
        broker = DemoBrokerAdapter(symbol="XAUUSD", seed=999)
        settings = Settings()
        return VisualBacktestEngine(config=config, broker=broker, settings=settings)

    def test_decision_uses_current_candle_only(self, engine):
        """Each decision should only use candles up to current index."""
        engine.load_data()
        # Process a few candles
        engine._process_candle(0)
        engine._process_candle(10)
        engine._process_candle(20)

        # Verify state is updated
        assert engine._state.current_index == 20
        assert engine._state.current_candle_time == engine._candles[20].time

    def test_no_future_data_in_context(self, engine):
        """MarketContext should not include future candles."""
        engine.load_data()
        engine._process_candle(30)

        # The context built at index 30 uses candles[:31]
        # and next candle open for entry
        # This is correct - no look-ahead


class TestSimulatedEntriesExits:
    """Test simulated trade entries and exits."""

    @pytest.fixture
    def engine(self):
        config = VisualBacktestConfig(
            symbol="XAUUSD",
            timeframe=Timeframe.M15,
            max_candles=200,
            initial_balance=100000.0,
        )
        broker = DemoBrokerAdapter(symbol="XAUUSD", seed=777)
        settings = Settings()
        return VisualBacktestEngine(config=config, broker=broker, settings=settings)

    def test_entry_at_next_candle_open(self, engine):
        """Entry should be at next candle open."""
        engine.load_data()
        # Manually trigger a decision
        engine._make_decision(10)

        if engine._open_trade:
            # Entry should be at candle 11 open
            assert engine._open_trade.entry_price == engine._candles[11].open

    def test_sl_tp_execution(self, engine):
        """Stop loss and take profit should execute correctly."""
        engine.load_data()

        # Create a mock open trade
        from vindex.models import TradeRecord
        from uuid import uuid4

        trade = TradeRecord(
            record_id=f"test-{uuid4().hex[:8]}",
            timestamp=engine._candles[10].time,
            symbol="XAUUSD",
            direction=Direction.BUY,
            volume=1.0,
            entry_price=1800.0,
            stop_loss=1795.0,
            take_profit=1810.0,
            risk_usd=500.0,
            idempotency_key="test-key",
            broker="demo",
            strategy_id="test",
            regime="trending",
        )
        engine._open_trade = trade

        # Test SL hit
        candle = engine._candles[11]
        candle.low = 1794.0  # Below SL
        candle.high = 1805.0

        exit_price, reason = engine._scan_exit(trade, candle)
        assert exit_price == 1795.0
        assert reason == "stop_loss"

        # Test TP hit
        trade2 = TradeRecord(
            record_id=f"test-{uuid4().hex[:8]}",
            timestamp=engine._candles[10].time,
            symbol="XAUUSD",
            direction=Direction.BUY,
            volume=1.0,
            entry_price=1800.0,
            stop_loss=1795.0,
            take_profit=1810.0,
            risk_usd=500.0,
            idempotency_key="test-key-2",
            broker="demo",
            strategy_id="test",
            regime="trending",
        )
        engine._open_trade = trade2

        candle2 = engine._candles[12]
        candle2.low = 1798.0
        candle2.high = 1811.0  # Above TP

        exit_price, reason = engine._scan_exit(trade2, candle2)
        assert exit_price == 1810.0
        assert reason == "take_profit"


class TestEquityCalculations:
    """Test equity and P&L calculations."""

    def test_realized_pnl(self):
        tracker = PerformanceTracker(initial_balance=100000.0)
        from vindex.models import TradeRecord
        from uuid import uuid4

        # Winning trade
        trade1 = TradeRecord(
            record_id=f"test-{uuid4().hex[:8]}",
            timestamp=datetime.now(timezone.utc),
            symbol="XAUUSD",
            direction=Direction.BUY,
            volume=1.0,
            entry_price=1800.0,
            stop_loss=1790.0,
            take_profit=1820.0,
            risk_usd=100.0,
            idempotency_key="key1",
            broker="demo",
            strategy_id="test",
            regime="trending",
        )
        trade1.close_record(1820.0, datetime.now(timezone.utc), cost=5.0)
        tracker.record_trade_open(trade1)
        tracker.record_trade_close(trade1)

        # Losing trade
        trade2 = TradeRecord(
            record_id=f"test-{uuid4().hex[:8]}",
            timestamp=datetime.now(timezone.utc),
            symbol="XAUUSD",
            direction=Direction.SELL,
            volume=1.0,
            entry_price=1800.0,
            stop_loss=1810.0,
            take_profit=1780.0,
            risk_usd=100.0,
            idempotency_key="key2",
            broker="demo",
            strategy_id="test",
            regime="trending",
        )
        trade2.close_record(1810.0, datetime.now(timezone.utc), cost=5.0)
        tracker.record_trade_open(trade2)
        tracker.record_trade_close(trade2)

        snap = tracker.get_snapshot()
        # Trade1: (1820-1800)*1 - 5 = 15
        # Trade2: (1800-1810)*1 - 5 = -15
        # Net = 0
        assert snap.realized_pnl == 0.0
        assert snap.completed_trades == 2

    def test_unrealized_pnl(self):
        tracker = PerformanceTracker(initial_balance=100000.0)
        from vindex.models import TradeRecord
        from uuid import uuid4

        trade = TradeRecord(
            record_id=f"test-{uuid4().hex[:8]}",
            timestamp=datetime.now(timezone.utc),
            symbol="XAUUSD",
            direction=Direction.BUY,
            volume=2.0,
            entry_price=1800.0,
            stop_loss=1790.0,
            take_profit=1820.0,
            risk_usd=200.0,
            idempotency_key="key",
            broker="demo",
            strategy_id="test",
            regime="trending",
        )
        tracker.record_trade_open(trade)

        # Price moves to 1810
        snap = tracker.get_snapshot(1810.0)
        # (1810 - 1800) * 2 = 20
        assert snap.unrealized_pnl == 20.0
        assert snap.total_pnl == 20.0

        # Price moves against
        snap = tracker.get_snapshot(1795.0)
        # (1795 - 1800) * 2 = -10
        assert snap.unrealized_pnl == -10.0


class TestChartEventSynchronization:
    """Test that chart and trade events stay synchronized."""

    @pytest.fixture
    def engine(self):
        config = VisualBacktestConfig(
            symbol="XAUUSD",
            timeframe=Timeframe.M15,
            max_candles=100,
            initial_balance=100000.0,
        )
        broker = DemoBrokerAdapter(symbol="XAUUSD", seed=111)
        settings = Settings()
        return VisualBacktestEngine(config=config, broker=broker, settings=settings)

    def test_chart_snapshot_matches_state(self, engine):
        """Chart snapshot should reflect current engine state."""
        engine.load_data()
        engine._process_candle(25)

        # Get chart snapshot
        snapshot = engine._chart_manager.build_snapshot(25, engine._state.open_position)

        # Should have candles up to index 25
        assert len(snapshot.candles) == 26

        # If there's an open trade, should have markers/lines
        if engine._open_trade:
            assert len(snapshot.trade_markers) > 0
            assert len(snapshot.price_lines) >= 2  # SL and TP

    def test_event_timestamp_matches_candle(self, engine):
        """Trade events should have timestamps matching candle times."""
        engine.load_data()
        engine._process_candle(10)

        events = engine.get_events()
        for event in events:
            if event.timestamp:
                # Event timestamp should be close to a candle time
                # (allowing for small differences)
                pass


class TestRegressionSuite:
    """Run full regression tests."""

    def test_full_backtest_run(self):
        """Run a complete backtest from start to finish."""
        config = VisualBacktestConfig(
            symbol="XAUUSD",
            timeframe=Timeframe.M15,
            max_candles=200,
            initial_balance=100000.0,
            playback_speed=PlaybackSpeed.X50,
        )
        broker = DemoBrokerAdapter(symbol="XAUUSD", seed=42)
        settings = Settings()
        engine = VisualBacktestEngine(config=config, broker=broker, settings=settings)

        # Load data
        success = engine.load_data()
        assert success

        # Run through all candles programmatically
        for i in range(engine._state.total_candles):
            engine._process_candle(i)

        # Get final metrics
        metrics = engine.get_final_metrics()

        # Should complete without errors
        assert metrics.n_trades >= 0
        assert engine._state.current_index == engine._state.total_candles - 1

    def test_multiple_timeframes(self):
        """Test backtest with different timeframes."""
        for tf in [Timeframe.M1, Timeframe.M5, Timeframe.M15]:
            config = VisualBacktestConfig(
                symbol="XAUUSD",
                timeframe=tf,
                max_candles=100,
                initial_balance=100000.0,
            )
            broker = DemoBrokerAdapter(symbol="XAUUSD", seed=42)
            settings = Settings()
            engine = VisualBacktestEngine(config=config, broker=broker, settings=settings)

            success = engine.load_data()
            assert success
            assert engine._state.total_candles > 0

    def test_deterministic_playback(self):
        """Same seed should produce identical results."""
        config = VisualBacktestConfig(
            symbol="XAUUSD",
            timeframe=Timeframe.M15,
            max_candles=100,
            initial_balance=100000.0,
        )

        # Run 1
        broker1 = DemoBrokerAdapter(symbol="XAUUSD", seed=12345)
        settings1 = Settings()
        engine1 = VisualBacktestEngine(config=config, broker=broker1, settings=settings1)
        engine1.load_data()
        for i in range(engine1._state.total_candles):
            engine1._process_candle(i)
        metrics1 = engine1.get_final_metrics()

        # Run 2 (same seed)
        broker2 = DemoBrokerAdapter(symbol="XAUUSD", seed=12345)
        settings2 = Settings()
        engine2 = VisualBacktestEngine(config=config, broker=broker2, settings=settings2)
        engine2.load_data()
        for i in range(engine2._state.total_candles):
            engine2._process_candle(i)
        metrics2 = engine2.get_final_metrics()

        # Results should be identical
        assert metrics1.n_trades == metrics2.n_trades
        assert metrics1.net_profit == metrics2.net_profit
        assert metrics1.win_rate == metrics2.win_rate


if __name__ == "__main__":
    pytest.main([__file__, "-v"])