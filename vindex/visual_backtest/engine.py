"""Visual Backtest Engine (M15.21.1).

Main engine that coordinates historical data playback, strategy execution,
trade simulation, and real-time visualization updates.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Optional

from vindex.backtest.engine import BacktestEngine
from vindex.brokers.base import BrokerAdapter
from vindex.brokers.demo_broker import DemoBrokerAdapter
from vindex.config.settings import Settings
from vindex.intelligence import RegimeDetector, analyse_structure, volatility_stats
from vindex.log import log_event
from vindex.market.data_validation import record_issues, validate_candles
from vindex.models import Candle, Direction, OrderRequest, TradeRecord
from vindex.risk import ExposureMonitor, PreTradeValidator, RiskEngine
from vindex.strategies import MarketContext, StrategyOrchestrator

from .chart import ChartDataManager, ChartSnapshot
from .config import VisualBacktestConfig, VisualBacktestState, Timeframe
from .events import TradeEvent, TradeEventLogger, EventType, ExitReason
from .performance import PerformanceTracker, PerformanceSnapshot
from .playback import PlaybackController, PlaybackState


@dataclass
class VisualBacktestEngine:
    """Main visual backtest engine coordinating all components."""

    config: VisualBacktestConfig
    broker: Optional[BrokerAdapter] = None
    settings: Optional[Settings] = None

    # Callbacks for UI updates
    on_state_change: Optional[Callable[[VisualBacktestState], None]] = None
    on_chart_update: Optional[Callable[[ChartSnapshot], None]] = None
    on_performance_update: Optional[Callable[[PerformanceSnapshot], None]] = None
    on_event_logged: Optional[Callable[[TradeEvent], None]] = None
    on_playback_state_change: Optional[Callable[[PlaybackState], None]] = None
    on_complete: Optional[Callable[[], None]] = None

    # Internal components
    _state: VisualBacktestState = field(init=False, repr=False)
    _chart_manager: ChartDataManager = field(init=False, repr=False)
    _event_logger: TradeEventLogger = field(init=False, repr=False)
    _performance: PerformanceTracker = field(init=False, repr=False)
    _playback: PlaybackController = field(init=False, repr=False)
    _backtest_engine: BacktestEngine = field(init=False, repr=False)
    _candles: list[Candle] = field(init=False, repr=False)
    _open_trade: Optional[TradeRecord] = field(init=False, default=None, repr=False)
    _equity0: float = field(init=False, default=0.0, repr=False)
    _free_margin0: float = field(init=False, default=0.0, repr=False)

    def __post_init__(self):
        # Initialize components
        self._state = VisualBacktestState(config=self.config)
        self._event_logger = TradeEventLogger()
        self._performance = PerformanceTracker(self.config.initial_balance)
        self._chart_manager = ChartDataManager(self.config)

        # Initialize broker and backtest engine
        if self.broker is None:
            self.broker = DemoBrokerAdapter(symbol=self.config.symbol)
        if self.settings is None:
            self.settings = Settings()

        self._backtest_engine = BacktestEngine(
            broker=self.broker,
            settings=self.settings,
        )

        # Initialize playback controller
        self._playback = PlaybackController(
            config=self.config,
            state=self._state,
            on_tick=self._on_candle_tick,
            on_state_change=self._on_playback_state_change,
            on_complete=self._on_playback_complete,
        )

    def load_data(self) -> bool:
        """Load historical data from broker."""
        try:
            # Get candles from broker
            count = self.config.max_candles
            timeframe = self.config.timeframe.value

            candles = self.broker.get_historical(self.config.symbol, timeframe, count)
            record_issues(validate_candles(candles))

            # Filter by date range if specified
            if self.config.start_date:
                candles = [c for c in candles if c.time >= self.config.start_date]
            if self.config.end_date:
                candles = [c for c in candles if c.time <= self.config.end_date]

            self._candles = candles
            self._state.total_candles = len(candles)

            # Get initial account info
            try:
                account = self.broker.discover().account
                self._equity0 = float(account.equity) if account else self.config.initial_balance
                self._free_margin0 = float(account.free_margin) if account else self.config.initial_balance
            except Exception:
                self._equity0 = self.config.initial_balance
                self._free_margin0 = self.config.initial_balance

            # Precompute chart data
            self._chart_manager.load_candles(candles)

            # Reset performance tracker
            self._performance.reset()
            self._performance.initial_balance = self._equity0

            # Reset event logger
            self._event_logger.clear()

            # Reset state
            self._state.current_index = 0
            self._state.equity = self._equity0
            self._state.current_candle_time = candles[0].time if candles else None
            self._state.current_price = candles[0].close if candles else 0.0

            log_event("visual_backtest.data_loaded", candles=len(candles), timeframe=timeframe)
            return True

        except Exception as e:
            log_event("visual_backtest.data_load_failed", error=str(e))
            self._state.notes.append(f"Data load failed: {e}")
            return False

    def start(self) -> bool:
        """Start the visual backtest."""
        if not self._candles:
            if not self.load_data():
                return False

        if self.config.auto_start:
            self._playback.play()
        else:
            # Just show first candle
            self._update_display(0)

        self._state.is_running = True
        self._notify_state_change()
        return True

    def stop(self) -> None:
        """Stop the visual backtest."""
        self._playback.stop()
        self._state.is_running = False
        self._notify_state_change()

    def pause(self) -> None:
        """Pause playback."""
        self._playback.pause()

    def resume(self) -> None:
        """Resume playback."""
        self._playback.play()

    def step_forward(self) -> bool:
        """Step forward one candle."""
        return self._playback.step_forward()

    def step_backward(self) -> bool:
        """Step backward one candle (review only)."""
        return self._playback.step_backward()

    def set_speed(self, speed) -> None:
        """Set playback speed."""
        self._playback.set_speed(speed)

    def jump_to(self, index: int) -> bool:
        """Jump to specific candle index."""
        return self._playback.jump_to(index)

    def set_timeframe(self, timeframe: Timeframe) -> bool:
        """Change timeframe and reload data."""
        was_running = self._playback.current_state == PlaybackState.PLAYING
        self.stop()
        self.config.timeframe = timeframe
        success = self.load_data()
        if success and was_running:
            self._playback.play()
        return success

    def set_date_range(self, start: Optional[datetime], end: Optional[datetime]) -> bool:
        """Set date range and reload data."""
        was_running = self._playback.current_state == PlaybackState.PLAYING
        self.stop()
        self.config.start_date = start
        self.config.end_date = end
        success = self.load_data()
        if success and was_running:
            self._playback.play()
        return success

    def toggle_indicators(self, show: bool) -> None:
        """Toggle indicator display."""
        self.config.show_indicators = show
        self._update_display(self._state.current_index)

    def toggle_regime(self, show: bool) -> None:
        """Toggle regime background display."""
        self.config.show_regime = show
        self._update_display(self._state.current_index)

    def toggle_sr(self, show: bool) -> None:
        """Toggle support/resistance display."""
        self.config.show_sr_levels = show
        self._update_display(self._state.current_index)

    def toggle_zones(self, show_breakout: bool = None, show_pullback: bool = None) -> None:
        """Toggle zone display."""
        if show_breakout is not None:
            self.config.show_breakout_zones = show_breakout
        if show_pullback is not None:
            self.config.show_pullback_zones = show_pullback
        self._update_display(self._state.current_index)

    # -- Internal callbacks ---------------------------------------------------------

    def _on_candle_tick(self, index: int) -> None:
        """Called on each candle advance during playback."""
        self._process_candle(index)
        self._update_display(index)

    def _on_playback_state_change(self, state: PlaybackState) -> None:
        """Handle playback state changes."""
        self._state.is_paused = (state == PlaybackState.PAUSED)
        self._state.is_running = (state == PlaybackState.PLAYING)
        if self.on_playback_state_change:
            self.on_playback_state_change(state)
        self._notify_state_change()

    def _on_playback_complete(self) -> None:
        """Handle playback completion."""
        self._state.is_running = False
        self._state.notes.append("Playback completed")
        self._notify_state_change()
        if self.on_complete:
            self.on_complete()

    # -- Candle processing ----------------------------------------------------------

    def _process_candle(self, index: int) -> None:
        """Process a single candle through the full trading engine."""
        if index >= len(self._candles):
            return

        candle = self._candles[index]
        self._state.current_index = index
        self._state.current_candle_time = candle.time
        self._state.current_price = candle.close

        # Check emergency stop
        if self._backtest_engine._risk_engine.emergency_stop().is_engaged():
            self._state.notes.append("Emergency stop engaged")
            self._playback.stop()
            return

        # Check daily/weekly loss limits
        summary = self._backtest_engine._exposure_monitor.summary(self._equity0, self._free_margin0)
        if summary.daily_loss_exceeded:
            self._state.notes.append("Daily loss limit reached")
            self._playback.stop()
            return
        if summary.weekly_loss_exceeded:
            self._state.notes.append("Weekly loss limit reached")
            self._playback.stop()
            return

        # 1. Exit simulation: check SL/TP on current candle
        if self._open_trade is not None:
            exit_price, reason = self._scan_exit(self._open_trade, candle)
            if exit_price is not None:
                self._close_trade(exit_price, candle.time, reason)
                self._open_trade = None

        # 2. New decision (no look-ahead - execute at NEXT candle open)
        if self._open_trade is None and index + 1 < len(self._candles):
            self._make_decision(index)

        # Update unrealized P&L
        unrealized = 0.0
        if self._open_trade and self._state.current_price > 0:
            if self._open_trade.direction is Direction.BUY:
                unrealized = (self._state.current_price - self._open_trade.entry_price) * self._open_trade.volume
            else:
                unrealized = (self._open_trade.entry_price - self._state.current_price) * self._open_trade.volume

        self._performance.update_unrealized_pnl(unrealized)
        self._state.unrealized_pnl = unrealized
        self._state.realized_pnl = sum(t.net_profit for t in self._performance.completed_trades)
        self._state.equity = self._performance.get_snapshot().current_equity

        # Update open position display
        if self._open_trade:
            self._state.open_position = {
                "direction": self._open_trade.direction.value,
                "entry_price": self._open_trade.entry_price,
                "stop_loss": self._open_trade.stop_loss,
                "take_profit": self._open_trade.take_profit,
                "volume": self._open_trade.volume,
                "entry_time": self._open_trade.timestamp,
                "unrealized_pnl": unrealized,
            }
        else:
            self._state.open_position = None

    def _make_decision(self, index: int) -> None:
        """Make trading decision at current candle (for next candle open)."""
        candles_up_to_now = self._candles[:index + 1]
        next_candle = self._candles[index + 1]
        entry_price = next_candle.open

        # Build market context (no look-ahead)
        structure = analyse_structure(candles_up_to_now)
        volatility = volatility_stats(candles_up_to_now)
        regime = RegimeDetector().detect(candles_up_to_now, structure, volatility)

        context = MarketContext(
            symbol=self.config.symbol,
            timeframe=self.config.timeframe.value,
            candles=candles_up_to_now,
            regime=regime,
            structure=structure,
            volatility=volatility,
        )

        # Get decision from orchestrator
        decision = self._backtest_engine._orchestrator.decide(context)

        # Log signal
        signal_event = TradeEvent(
            timestamp=self._candles[index].time,
            event_type=EventType.SIGNAL_GENERATED,
            candle_timeframe=self.config.timeframe.value,
            market_regime=regime.regime.value,
            strategy_id=decision.best.strategy_id if decision.best else "none",
            signal_direction=decision.best.direction if decision.best else None,
            notes=decision.reason,
        )
        self._event_logger.log_signal(signal_event)
        self._performance.record_signal(accepted=(decision.decision in ("BUY", "SELL")))

        if self.on_event_logged:
            self.on_event_logged(signal_event)

        if decision.decision in ("BUY", "SELL") and decision.best:
            hypothesis = decision.best

            # Validate through risk engine
            request = OrderRequest(
                symbol=self.config.symbol,
                direction=hypothesis.direction,
                volume=1.0,  # will be sized
                stop_loss=hypothesis.stop_loss,
                take_profit=hypothesis.target_price,
                action="market",
                limit_price=entry_price,
                idempotency_key=uuid.uuid4().hex[:16],
                comment=hypothesis.rationale,
            )

            validation = self._backtest_engine._validator.validate(request)

            if not validation.approved:
                # Rejected
                reject_event = TradeEvent(
                    timestamp=self._candles[index].time,
                    event_type=EventType.SIGNAL_REJECTED,
                    candle_timeframe=self.config.timeframe.value,
                    market_regime=regime.regime.value,
                    strategy_id=hypothesis.strategy_id,
                    signal_direction=hypothesis.direction,
                    entry_price=entry_price,
                    stop_loss=hypothesis.stop_loss,
                    take_profit=hypothesis.target_price,
                    notes=f"Rejected: {validation.reasons}",
                )
                self._event_logger.log_signal(reject_event)
                if self.on_event_logged:
                    self.on_event_logged(reject_event)
                return

            # Size position
            spec = self._backtest_engine._risk_engine.spec_for(self.config.symbol)
            risk_per_unit = self._backtest_engine._risk_engine.calculate_position_risk_usd(
                self.config.symbol, entry_price, request.stop_loss, 1.0, request.direction
            )
            margin_per_unit = self._backtest_engine._risk_engine.calculate_margin_usd(
                self.config.symbol, 1.0, entry_price, request.direction
            )
            summary = self._backtest_engine._exposure_monitor.summary(self._equity0, self._free_margin0)
            cost_per_unit = self._backtest_engine._risk_engine.expected_costs_usd(
                self.config.symbol, 1.0, request.direction
            )

            volume = self._backtest_engine._risk_engine.size_position(
                spec, self._equity0, risk_per_unit, margin_per_unit,
                self._free_margin0, summary.open_risk_usd, cost_per_unit
            )

            if volume <= 0:
                return

            request.volume = volume

            # Create trade record
            trade = TradeRecord(
                record_id=f"vbt-{uuid.uuid4().hex[:8]}",
                timestamp=self._candles[index].time,
                symbol=self.config.symbol,
                direction=request.direction,
                volume=float(volume),
                entry_price=entry_price,
                stop_loss=request.stop_loss,
                take_profit=request.take_profit,
                risk_usd=risk_per_unit * float(volume),
                idempotency_key=request.idempotency_key,
                broker=self.broker.name,
                strategy_id=hypothesis.strategy_id,
                regime=regime.regime.value,
                notes=hypothesis.rationale,
                contract_size=float(getattr(spec, "contract_size", 1.0) or 1.0),
            )

            # Record in exposure monitor
            self._backtest_engine._exposure_monitor.record_new_position(trade.risk_usd, trade.idempotency_key)
            self._open_trade = trade
            self._performance.record_trade_open(trade)

            # Log accepted signal
            accept_event = TradeEvent(
                timestamp=self._candles[index].time,
                event_type=EventType.SIGNAL_ACCEPTED,
                candle_timeframe=self.config.timeframe.value,
                market_regime=regime.regime.value,
                strategy_id=hypothesis.strategy_id,
                signal_direction=hypothesis.direction,
                entry_price=entry_price,
                stop_loss=hypothesis.stop_loss,
                take_profit=hypothesis.target_price,
                risk_pct=(trade.risk_usd / self._equity0) * 100 if self._equity0 > 0 else 0,
                risk_usd=trade.risk_usd,
                position_size=volume,
                estimated_cost=cost_per_unit * volume,
                execution_status="pending",
            )
            self._event_logger.log_execution(accept_event)
            if self.on_event_logged:
                self.on_event_logged(accept_event)

            # Log position opened
            open_event = TradeEvent(
                timestamp=next_candle.time,  # opens at next candle
                event_type=EventType.POSITION_OPENED,
                candle_timeframe=self.config.timeframe.value,
                market_regime=regime.regime.value,
                strategy_id=hypothesis.strategy_id,
                signal_direction=hypothesis.direction,
                entry_price=entry_price,
                stop_loss=hypothesis.stop_loss,
                take_profit=hypothesis.target_price,
                risk_pct=(trade.risk_usd / self._equity0) * 100 if self._equity0 > 0 else 0,
                risk_usd=trade.risk_usd,
                position_size=volume,
                estimated_cost=cost_per_unit * volume,
                execution_status="filled",
            )
            self._event_logger.log_execution(open_event)
            if self.on_event_logged:
                self.on_event_logged(open_event)

            log_event("visual_backtest.trade_opened",
                      ticket=trade.idempotency_key,
                      direction=trade.direction.value,
                      volume=volume)

    def _scan_exit(self, trade: TradeRecord, candle: Candle) -> tuple[Optional[float], Optional[str]]:
        """Check if stop-loss or take-profit hit on this candle."""
        if trade.direction is Direction.BUY:
            if trade.stop_loss is not None and candle.low <= trade.stop_loss:
                return trade.stop_loss, "stop_loss"
            if trade.take_profit is not None and candle.high >= trade.take_profit:
                return trade.take_profit, "take_profit"
        else:
            if trade.stop_loss is not None and candle.high >= trade.stop_loss:
                return trade.stop_loss, "stop_loss"
            if trade.take_profit is not None and candle.low <= trade.take_profit:
                return trade.take_profit, "take_profit"
        return None, None

    def _close_trade(self, exit_price: float, exit_time: datetime, reason: str) -> None:
        """Close the current open trade."""
        if not self._open_trade:
            return

        trade = self._open_trade
        cost = self._backtest_engine._exit_cost(trade, self.config.symbol)

        # Determine exit reason
        exit_reason = ExitReason.STOP_LOSS if reason == "stop_loss" else ExitReason.TAKE_PROFIT

        trade.close_record(exit_price, exit_time, cost=cost, notes=f"exit: {reason}")

        # Update exposure monitor
        self._backtest_engine._exposure_monitor.record_closed_position(trade.risk_usd, trade.idempotency_key)
        self._backtest_engine._exposure_monitor.record_pnl(trade.net_profit)

        # Record in performance
        self._performance.record_trade_close(trade)

        # Log exit event
        exit_event = TradeEvent(
            timestamp=exit_time,
            event_type=EventType.STOP_LOSS_HIT if reason == "stop_loss" else EventType.TAKE_PROFIT_HIT,
            candle_timeframe=self.config.timeframe.value,
            market_regime=trade.regime,
            strategy_id=trade.strategy_id,
            signal_direction=trade.direction,
            entry_price=trade.entry_price,
            stop_loss=trade.stop_loss,
            take_profit=trade.take_profit,
            risk_pct=(trade.risk_usd / self._equity0) * 100 if self._equity0 > 0 else 0,
            risk_usd=trade.risk_usd,
            position_size=trade.volume,
            estimated_cost=cost,
            execution_status="closed",
            exit_reason=exit_reason,
            exit_price=exit_price,
            exit_time=exit_time,
            net_pnl=trade.net_profit,
            gross_pnl=trade.gross_profit,
        )
        self._event_logger.log_execution(exit_event)
        if self.on_event_logged:
            self.on_event_logged(exit_event)

        log_event("visual_backtest.trade_closed",
                  ticket=trade.idempotency_key,
                  reason=reason,
                  net_profit=trade.net_profit)

    # -- Display updates ------------------------------------------------------------

    def _update_display(self, index: int) -> None:
        """Update all display components."""
        # Build chart snapshot
        open_trade_dict = None
        if self._open_trade:
            open_trade_dict = {
                "direction": self._open_trade.direction.value,
                "entry_price": self._open_trade.entry_price,
                "stop_loss": self._open_trade.stop_loss,
                "take_profit": self._open_trade.take_profit,
                "volume": self._open_trade.volume,
                "entry_time": self._open_trade.timestamp,
            }

        snapshot = self._chart_manager.build_snapshot(index, open_trade_dict)
        if self.on_chart_update:
            self.on_chart_update(snapshot)

        # Update performance
        perf_snapshot = self._performance.get_snapshot(self._state.current_price)
        if self.on_performance_update:
            self.on_performance_update(perf_snapshot)

        # Notify state change
        self._notify_state_change()

    def _notify_state_change(self) -> None:
        """Notify UI of state change."""
        if self.on_state_change:
            self.on_state_change(self._state)

    # -- Public getters -------------------------------------------------------------

    def get_state(self) -> VisualBacktestState:
        return self._state

    def get_events(self) -> list[TradeEvent]:
        return self._event_logger.get_all_events()

    def get_recent_events(self, limit: int = 100) -> list[dict]:
        return self._event_logger.get_events_for_display(limit)

    def get_performance(self) -> PerformanceSnapshot:
        return self._performance.get_snapshot(self._state.current_price)

    def get_final_metrics(self):
        return self._performance.get_final_metrics()

    @property
    def playback_state(self) -> PlaybackState:
        return self._playback.current_state

    @property
    def is_running(self) -> bool:
        return self._state.is_running

    def cleanup(self) -> None:
        """Clean up resources."""
        self._playback.cleanup()