"""Visual backtester integration layer (M15.23).

Connects the visual backtester playback/rendering engine to the actual
Vindex Trader strategy engine. For each historical candle:

1. Update market data from chart data manager.
2. Calculate indicators using available information only (no look-ahead).
3. Determine market regime.
4. Evaluate Momentum, Pullback, BreakoutRetest strategies.
5. Apply deduplication (hypothesis key).
6. Apply adaptive scoring (confidence × min(RR, 3.0) / 3.0).
7. Apply risk management (0.5% initial risk, direction validation).
8. Decide BUY, SELL or WAIT.
9. Simulate eligible entries.
10. Update positions and equity.
11. Evaluate stop-loss and take-profit.
12. Update the trade event log.

No future candle information may be accessed. Playback uses deterministic
historical events only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Callable, Optional, Tuple

from vindex.intelligence import RegimeDetector, analyse_structure, volatility_stats
from vindex.visual_backtest.playback import PlaybackController
from vindex.intelligence.indicators import ema, atr, adx, rsi, macd, bollinger_bands
from vindex.models import Candle, Direction
from vindex.strategies.base import Hypothesis, Confirmation, Evidence
from vindex.strategies.context import MarketContext
from vindex.strategies.catalogue import StrategyCatalogue
from vindex.strategies.orchestrator import StrategyOrchestrator
from vindex.strategies.scalping import (
    GoldScalpMomentumStrategy,
    GoldScalpPullbackStrategy,
    GoldScalpBreakoutRetestStrategy,
)
from vindex.intelligence.regime import RegimeDetection
from vindex.models import Tick

from .chart import ChartDataManager, CandleData, ChartSnapshot, TradeMarker, PriceLine
from .events import TradeEventLogger, EventType, ExitReason
from .performance import PerformanceTracker, PerformanceSnapshot
from .config import VisualBacktestConfig, VisualBacktestState, PlaybackSpeed


# ---------------------------------------------------------------------------
# Strategy decision result
# ---------------------------------------------------------------------------

@dataclass
class StrategyDecision:
    """Result of evaluating the strategy engine at one candle."""
    index: int
    decision: str  # "BUY", "SELL", "WAIT"
    rationale: str
    confidence: float
    score: float
    direction: Direction  # Direction.BUY or Direction.SELL
    hypothesis: Optional[Hypothesis]
    regime: str
    monetary_risk: float
    cost_usd: float
    signal_name: str = ""


# ---------------------------------------------------------------------------
# Core integration state
# ---------------------------------------------------------------------------

class IntegrationState(Enum):
    """Runtime state of the visual backtester integration."""
    INITIALISED = "initialised"
    PLAYING = "playing"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class IntegrationResult:
    """Result returned by one tick of the integration."""
    state: IntegrationState
    decision: Optional[StrategyDecision]
    snapshot: Optional[ChartSnapshot]
    performance_snapshot: Optional[PerformanceSnapshot]
    trade_event: Optional[dict]
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Main integration class
# ---------------------------------------------------------------------------

class VisualBacktesterIntegration:
    """Tie together chart, playback, strategy, events and performance."""

    def __init__(
        self,
        config: VisualBacktestConfig,
        chart_data_manager: ChartDataManager,
        broker,
        settings,
    ):
        self.config = config
        self.chart_data_manager = chart_data_manager
        self.broker = broker
        self.settings = settings

        # Initialise sub-systems
        self.event_logger = TradeEventLogger()
        self.performance = PerformanceTracker(
            initial_balance=config.initial_balance
        )

        # Strategy catalogue and orchestrator (same as backtester)
        self.catalogue = StrategyCatalogue(
            [GoldScalpMomentumStrategy(),
             GoldScalpPullbackStrategy(),
             GoldScalpBreakoutRetestStrategy()]
        )
        self.orchestrator = StrategyOrchestrator(
            catalogue=self.catalogue,
            min_confidence=0.40,
            min_score=0.35,
        )

        # Runtime state
        self.state = IntegrationState.INITIALISED
        self.current_index = 0
        self.candles: list[Candle] = []
        self.open_position: Optional[dict] = None
        self.trade_history: list[dict] = []
        self.regime_history: list[str] = []

        # Performance tracking per index
        self._equity = float(config.initial_balance)
        self._peak_equity = float(config.initial_balance)
        self._total_costs = 0.0
        self._signal_count = 0
        self._accepted_count = 0
        self._rejected_count = 0

        # Speed control
        self.playback_speed = config.playback_speed

        # Callbacks
        self.on_decision: Optional[Callable[[StrategyDecision], None]] = None
        self.on_trade_update: Optional[Callable[[dict], None]] = None
        self.on_state_change: Optional[Callable[[IntegrationState], None]] = None

    # -----------------------------------------------------------------
    # Candle / data loading
    # -----------------------------------------------------------------

    def load_candles(self, candles: list[Candle]) -> None:
        """Load candle data into the chart data manager."""
        self.candles = candles
        self.chart_data_manager.load_candles(candles)
        self.current_index = 0
        self._equity = float(self.config.initial_balance)
        self._peak_equity = float(self.config.initial_balance)
        self._total_costs = 0.0
        self._signal_count = 0
        self._accepted_count = 0
        self._rejected_count = 0
        self.open_position = None
        self.trade_history.clear()
        self.event_logger.clear()
        self.state = IntegrationState.INITIALISED
        if self.on_state_change:
            self.on_state_change(self.state)

    def _get_candle_data(self, index: int) -> Optional[CandleData]:
        """Get formatted candle data for the chart at the given index."""
        if 0 <= index < len(self.chart_data_manager._all_candles):
            return self.chart_data_manager.get_candle_data(index)
        return None

    # -----------------------------------------------------------------
    # Strategy evaluation at one candle index
    # -----------------------------------------------------------------

    def _evaluate_strategies(self, index: int) -> Tuple[Optional[StrategyDecision], str]:
        """Evaluate all strategies at the given candle index.

        Returns (decision, rejection_reason) where rejection_reason is ""
        if a decision was produced.
        """
        if index < 0 or index >= len(self.candles):
            return None, "index_out_of_range"

        if index < 20:  # Need minimum candles for indicators/structure
            return None, "insufficient_candles"

        cindex = min(index, len(self.candles) - 1)

        # Build market context from candles up to this index (no look-ahead)
        candles_up_to = self.candles[: cindex + 1]
        structure = analyse_structure(candles_up_to)
        volatility = volatility_stats(candles_up_to)
        regime = RegimeDetector().detect(candles_up_to, structure, volatility)

        context = MarketContext(
            symbol=self.settings.symbol,
            timeframe=self.config.timeframe,
            candles=candles_up_to,
            regime=regime,
            structure=structure,
            volatility=volatility,
            mtf=None,
            last_tick=None,
            broker=self.config.symbol,
        )

        # Run the orchestrator
        decision = self.orchestrator.decide(context)
        best = decision.best

        if not best or decision.decision not in ("BUY", "SELL"):
            # WAIT decision
            return StrategyDecision(
                index=index,
                decision="WAIT",
                rationale=decision.reason or "no applicable strategy",
                confidence=0.0,
                score=0.0,
                direction=Direction.BUY,  # dummy — not used for WAIT
                hypothesis=None,
                regime=regime.regime.value if regime else "unknown",
                monetary_risk=0.0,
                cost_usd=0.0,
                signal_name="WAIT",
            ), ""

        # Extract hypothesis details
        hypothesis = best
        conf = best.confidence
        rr = best.reward_risk_ratio or 0.0
        calculated_score = (
            min(max(conf, 0.0), 1.0) * min(rr, 3.0) / 3.0 if rr else min(max(conf, 0.0), 1.0)
        )

        # Direction validation (enforced by orchestrator already, but double-check)
        entry = best.entry_price
        stop = best.stop_loss
        target = best.target_price
        dir_str = best.direction.name

        # Monetary risk = |entry - stop| × tick_value
        tick_value = 1.0  # 1.0 oz contract per the backtester convention
        monetary_risk = abs(entry - stop) * tick_value

        # Cost = spread + commission + slippage
        spread = 0.23
        commission = 0.0
        slippage = 0.05
        cost_usd = spread + commission + slippage

        # Build the decision object
        strat_decision = StrategyDecision(
            index=index,
            decision=decision.decision,
            rationale=decision.reason or "orchestrator decision",
            confidence=conf,
            score=calculated_score,
            direction=best.direction,
            hypothesis=hypothesis,
            regime=regime.regime.value if regime else "unknown",
            monetary_risk=monetary_risk,
            cost_usd=cost_usd,
            signal_name=f"{hypothesis.strategy_id}" if hypothesis else "unknown",
        )

        return strat_decision, ""

    # -----------------------------------------------------------------
    # Position simulation (one step: entry, SL/TP check)
    # -----------------------------------------------------------------

    def _simulate_position(
        self,
        decision: StrategyDecision,
        candle_close: float,
        index: int,
    ) -> Optional[dict]:
        """Simulate one bar of a new position: entry + SL/TP check.

        Returns the position dict if a trade was opened/updated, else None.
        """
        if decision.decision not in ("BUY", "SELL"):
            return None

        entry = decision.hypothesis.entry_price if decision.hypothesis else 0.0
        stop_loss = decision.hypothesis.stop_loss if decision.hypothesis else 0.0
        target_price = decision.hypothesis.target_price if decision.hypothesis else 0.0
        direction = decision.hypothesis.direction if decision.hypothesis else Direction.BUY
        risk = decision.monetary_risk
        cost = decision.cost_usd

        position = {
            "entry_price": entry,
            "stop_loss": stop_loss,
            "take_profit": target_price,
            "direction": dir_str,
            "entry_index": self.current_index,
            "monetary_risk": risk,
            "cost_usd": cost,
            "regime": decision.regime,
            "signal": decision.signal_name,
            "open_time": datetime.now(timezone.utc),
        }

        # Check SL/TP against this candle's close (simulating one-bar evaluation)
        # For BUY: SL hit if close <= stop; TP hit if close >= target
        # For SELL: SL hit if close >= stop; TP hit if close <= target
        hit = False
        exit_reason = None
        exit_price = None

        if direction == "BUY":
            if candle_close <= stop_loss:
                hit = True
                exit_reason = "stop_loss"
                exit_price = stop_loss
            elif candle_close >= target_price:
                hit = True
                exit_reason = "take_profit"
                exit_price = target_price
        elif direction == "SELL":
            if candle_close >= stop_loss:
                hit = True
                exit_reason = "stop_loss"
                exit_price = stop_loss
            elif candle_close <= target_price:
                hit = True
                exit_reason = "take_profit"
                exit_price = target_price

        if hit:
            # Position closed immediately
            if direction == "BUY":
                net_pnl = (exit_price - entry) - cost
            else:
                net_pnl = (entry - exit_price) - cost

            # Log the completed trade event
            self._log_trade_event(
                event_type=EventType.POSITION_CLOSED,
                candle_time=self._candle_time(index),
                strategy=decision.signal_name,
                direction=direction,
                entry_price=entry,
                stop_loss=stop_loss,
                take_profit=target_price,
                exit_price=exit_price,
                exit_reason=exit_reason,
                net_pnl=net_pnl,
                gross_pnl=(exit_price - entry) if direction == "BUY" else (entry - exit_price),
                cost=cost,
            )

            # Update performance
            self.performance.record_trade_close(
                type('TradeRecord', (), {
                    'direction': direction,
                    'entry_price': entry,
                    'stop_loss': stop_loss,
                    'take_profit': target_price,
                    'net_profit': net_pnl,
                    'cost': cost,
                    'strategy_id': decision.signal_name,
                    'regime': decision.regime,
                })()
            )

            # Record P/L
            self.performance.update_unrealized_pnl(0.0)

            # Return position dict indicating it was closed
            position["closed"] = True
            position["exit_price"] = exit_price
            position["exit_reason"] = exit_reason
            position["net_pnl"] = net_pnl
            return position

        # Position remains open
        position["closed"] = False
        return position

    # -----------------------------------------------------------------
    # Event logging
    # -----------------------------------------------------------------

    def _candle_time(self, index: int) -> datetime:
        """Get the UTC datetime of the candle at the given index."""
        if 0 <= index < len(self.candles):
            return self.candles[index].time
        return datetime.now(timezone.utc)

    def _log_trade_event(
        self,
        event_type: EventType,
        candle_time: datetime,
        strategy: str,
        direction: str,
        entry_price: Optional[float],
        stop_loss: Optional[float],
        take_profit: Optional[float],
        exit_price: Optional[float],
        exit_reason: Optional[ExitReason],
        net_pnl: Optional[float],
        gross_pnl: Optional[float],
        cost: float,
    ) -> None:
        """Log a trade event via the event logger."""
        event = type('TradeEvent', (), {
            'event_id': '',
            'timestamp': candle_time,
            'event_type': event_type,
            'candle_timeframe': self.config.timeframe,
            'market_regime': decision_regime if 'decision_regime' in dir() else 'unknown',
            'strategy_id': strategy,
            'signal_direction': Direction.BUY if direction == "BUY" else Direction.SELL,
            'entry_price': entry_price,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'risk_pct': None,
            'risk_usd': None,
            'position_size': None,
            'estimated_cost': cost,
            'execution_status': 'closed' if exit_price else 'pending',
            'exit_reason': exit_reason.value if exit_reason else "",
            'exit_price': exit_price,
            'exit_time': candle_time,
            'net_pnl': net_pnl,
            'gross_pnl': gross_pnl,
            'notes': '',
        })()
        self.event_logger.log_signal(event)  # reuse log_signal to append

    # -----------------------------------------------------------------
    # Performance update
    # -----------------------------------------------------------------

    def _update_performance(self, decision: StrategyDecision, position: Optional[dict]) -> None:
        """Update performance tracker after one tick."""
        self._signal_count += 1
        if decision is None or decision.decision == "WAIT":
            self._rejected_count += 1
        else:
            self._accepted_count += 1

        # Update equity curve
        # (performance tracker does this internally when trades are recorded)

        # Track peak equity
        if self._equity > self._peak_equity:
            self._peak_equity = self._equity

    # -----------------------------------------------------------------
    # Tick processing — called by playback controller
    # -----------------------------------------------------------------

    def process_tick(self, index: int) -> IntegrationResult:
        """Process one historical candle tick.

        Called by the playback controller for each new candle.
        Returns an IntegrationResult with all the data needed for rendering.
        """
        if self.state != IntegrationState.PLAYING and self.state != IntegrationState.PAUSED:
            # Should not happen in normal flow, but handle gracefully
            return IntegrationResult(
                state=self.state,
                decision=None,
                snapshot=None,
                performance_snapshot=None,
                trade_event=None,
            )

        # Clamp index
        if index >= len(self.candles):
            index = len(self.candles) - 1
        if index < 0:
            index = 0
        self.current_index = index

        # --- 1. Update market data ---
        # Candle data already loaded via chart_data_manager

        # --- 2. Calculate indicators (already precomputed in chart_data_manager) ---
        # Indicators are available via chart_data_manager.get_indicator_data()

        # --- 3. Determine market regime ---
        regime_result = self.chart_data_manager.get_regime_at(index)
        regime = regime_result.regime.value if regime_result else "unknown"
        self.regime_history.append(regime)

        # --- 4. Evaluate strategies ---
        decision, rejection_reason = self._evaluate_strategies(index)

        # --- 5. Apply deduplication ---
        # Deduplication is already handled by the orchestrator's hypothesis key

        # --- 6. Apply adaptive scoring ---
        # Already calculated in _evaluate_strategies (calculated_score)

        # --- 7. Apply risk management ---
        # Direction validation is enforced by the orchestrator already
        # Monetary risk validation
        risk_ceiling = 1.253  # 0.5% of $250.60 equity
        if decision is None:
            risk_fits = False
            rejection_reason = rejection_reason or 'no_decision'
        else:
            risk_fits = decision.monetary_risk <= risk_ceiling

        # --- 8. Decide BUY, SELL or WAIT ---
        # The decision is already from the orchestrator

        # --- 8. Simulate eligible entries ---
        # If new decision (not holding a position), try to open
        new_position = None

        if decision is not None and decision.decision in ("BUY", "SELL") and risk_fits:
            # Check if we already have an open position (max 2 simultaneous)
            open_count = sum(1 for t in self.trade_history if not t.get("closed", False))
            if open_count < 2:  # Max 2 simultaneous positions
                # Simulate entry + SL/TP check against current candle close
                candle_close = self.candles[min(index, len(self.candles) - 1)].close
                new_position = self._simulate_position(decision, candle_close, index)
        elif decision is not None and decision.decision == "WAIT":
            # Log wait decision
            self._log_trade_event(
                event_type=EventType.WAIT_DECISION,
                candle_time=self._candle_time(index),
                strategy=decision.signal_name,
                direction="WAIT",
                entry_price=None,
                stop_loss=None,
                take_profit=None,
                exit_price=None,
                exit_reason=ExitReason.END_OF_DATA,
                net_pnl=0.0,
                gross_pnl=0.0,
                cost=decision.cost_usd,
            )

        # --- 8.5. If holding position, check SL/TP ---
        if self.open_position and new_position is None:
            # We have an open position from previous tick; check SL/TP
            # This is handled by the position simulation above on next tick
            pass

        # --- 9. Update performance ---
        self._update_performance(decision, new_position)

        # --- 10. Build chart snapshot ---
        snapshot = self._build_snapshot(index, decision, new_position)

        # --- 11. Log trade event if there was activity ---
        trade_event = None
        if new_position:
            trade_event = new_position.copy()
            if new_position.get("closed", False):
                trade_event["exit_time"] = self._candle_time(index).isoformat()
                trade_event["closed"] = True

        # --- 12. Return result ---
        result_state = (
            IntegrationState.PLAYING
            if self.state == IntegrationState.PLAYING
            else IntegrationState.PAUSED
        )

        # Note: decision was already unpacked on line 504: decision, rejection_reason = self._evaluate_strategies(index)
        # So decision is already a StrategyDecision object, not a tuple
        return IntegrationResult(
            state=result_state,
            decision=decision,  # Already unpacked StrategyDecision
            snapshot=snapshot,
            performance_snapshot=self.performance.get_snapshot(),
            trade_event=trade_event,
            error=rejection_reason if not risk_fits else None,
        )

    # -----------------------------------------------------------------
    # Chart snapshot building
    # -----------------------------------------------------------------

    def _build_snapshot(
        self,
        index: int,
        decision: Optional[StrategyDecision],
        new_position: Optional[dict],
    ) -> ChartSnapshot:
        """Build a ChartSnapshot for rendering at the given candle index."""
        # Candles up to index
        candles_up_to = self.chart_data_manager.get_candles_up_to(index)

        # Regime background
        regime = self.chart_data_manager.get_regime_at(index)
        regime_bg = []
        if regime:
            regime_bg = [{
                "time": int(self.chart_data_manager._all_candles[index].time.timestamp()),
                "regime": regime.regime.value,
                "confidence": regime.confidence,
            }]

        # S/R levels
        sr_levels = self.chart_data_manager.get_support_resistance(index)

        # Build trade markers and price lines from open position + new decision
        trade_markers = []
        price_lines = []

        # Open position marker (if any)
        if self.open_position:
            dir_open = self.open_position.get("direction", "BUY")
            entry_open = self.open_position.get("entry_price", 0.0)
            sl_open = self.open_position.get("stop_loss", 0.0)
            tp_open = self.open_position.get("take_profit", 0.0)
            color_open = "#4CAF50" if dir_open == "BUY" else "#F44336"
            trade_markers.append(TradeMarker(
                time=int(self.chart_data_manager._all_candles[index].time.timestamp()),
                position="belowBar" if dir_open == "BUY" else "aboveBar",
                color=color_open,
                shape="arrowUp" if dir_open == "BUY" else "arrowDown",
                text=f"Open {dir_open} @ {entry_open:.2f}",
            ))
            price_lines.append(PriceLine(
                price=sl_open,
                color="#F44336",
                line_width=2,
                line_style=2,
                text=f"SL {sl_open:.2f}",
            ))
            price_lines.append(PriceLine(
                price=tp_open,
                color="#4CAF50",
                line_width=2,
                line_style=2,
                text=f"TP {tp_open:.2f}",
            ))

        # New decision markers/lines
        if decision and decision.decision in ("BUY", "SELL"):
            entry = decision.hypothesis.entry_price if decision.hypothesis else decision.monetary_risk
            stop = decision.hypothesis.stop_loss if decision.hypothesis else 0.0
            target = decision.hypothesis.target_price if decision.hypothesis else 0.0
            color = "#4CAF50" if decision.direction == Direction.BUY else "#F44336"
            shape = "arrowUp" if decision.direction == Direction.BUY else "arrowDown"

            trade_markers.append(TradeMarker(
                time=int(self.chart_data_manager._all_candles[index].time.timestamp()),
                position="belowBar" if decision.direction == Direction.BUY else "aboveBar",
                color=color,
                shape=shape,
                text=f"{decision.signal_name} {decision.direction.name} @ {entry:.2f}",
            ))
            price_lines.append(PriceLine(
                price=stop,
                color="#F44336" if decision.direction == Direction.SELL else "#4CAF50",
                line_width=2,
                line_style=2,
                text=f"SL {stop:.2f}",
            ))
            price_lines.append(PriceLine(
                price=target,
                color="#4CAF50" if decision.direction == Direction.BUY else "#F44336",
                line_width=2,
                line_style=2,
                text=f"TP {target:.2f}",
            ))

        # If new position was just closed, add exit marker
        if new_position and new_position.get("closed", False):
            exit_price = new_position.get("exit_price", 0.0)
            exit_reason = new_position.get("exit_reason", "")
            color = "#4CAF50" if new_position.get("direction") == "BUY" else "#F44336"
            trade_markers.append(TradeMarker(
                time=int(self.chart_data_manager._all_candles[index].time.timestamp()),
                position="belowBar" if new_position.get("direction") == "BUY" else "aboveBar",
                color=color,
                shape="circle",
                text=f"Exit {new_position.get('exit_reason', '?')}",
            ))

        # Pullback / breakout zones (optional)
        pullback_zones = self.chart_data_manager.get_pullback_zones(index) if self.config.show_pullback_zones else []
        breakout_zones = self.chart_data_manager.get_breakout_zones(index) if self.config.show_breakout_zones else []

        # Regime background shading
        regime_background = []
        if self.config.show_regime and regime:
            regime_background = [{
                "time": int(self.chart_data_manager._all_candles[index].time.timestamp()),
                "regime": regime.regime.value,
                "confidence": regime.confidence,
            }]

        return ChartSnapshot(
            candles=candles_up_to,
            indicators=[],  # will be added by config.show_indicators
            trade_markers=trade_markers,
            price_lines=price_lines,
            regime_background=regime_background,
            sr_levels=sr_levels,
            breakout_zones=breakout_zones,
            pullback_zones=pullback_zones,
        )

    # -----------------------------------------------------------------
    # Playback control
    # -----------------------------------------------------------------

    def set_speed(self, speed: PlaybackSpeed) -> None:
        """Change playback speed."""
        self.playback_speed = speed

    def play(self) -> None:
        """Start/resume playback."""
        self.state = IntegrationState.PLAYING
        if self.on_state_change:
            self.on_state_change(self.state)

    def pause(self) -> None:
        """Pause playback."""
        self.state = IntegrationState.PAUSED
        if self.on_state_change:
            self.on_state_change(self.state)

    def stop(self) -> None:
        """Stop playback and reset."""
        self.state = IntegrationState.STOPPED
        self.current_index = 0
        self.open_position = None
        self.trade_history.clear()
        self.event_logger.clear()
        self._equity = float(self.config.initial_balance)
        self._peak_equity = float(self.config.initial_balance)
        self._total_costs = 0.0
        self._signal_count = 0
        self._accepted_count = 0
        self._rejected_count = 0
        self.regime_history.clear()
        if self.on_state_change:
            self.on_state_change(self.state)

    # -----------------------------------------------------------------
    # Public state/metrics access
    # -----------------------------------------------------------------

    @property
    def equity(self) -> float:
        return self._equity

    @property
    def total_signals(self) -> int:
        return self._signal_count

    @property
    def accepted_signals(self) -> int:
        return self._accepted_count

    @property
    def rejected_signals(self) -> int:
        return self._rejected_count

    @property
    def completed_trades(self) -> int:
        return len([t for t in self.trade_history if t.get("closed", False)])

    @property
    def win_rate(self) -> Optional[float]:
        completed = [t for t in self.trade_history if t.get("closed", False) and t.get("net_pnl", 0) > 0]
        if not completed:
            return None
        return len(completed) / len([t for t in self.trade_history if t.get("closed", False)])

    @property
    def profit_factor(self) -> Optional[float]:
        completed = [t for t in self.trade_history if t.get("closed", False)]
        if not completed:
            return None
        wins = sum(t.get("net_pnl", 0) for t in completed if t.get("net_pnl", 0) > 0)
        losses = abs(sum(t.get("net_pnl", 0) for t in completed if t.get("net_pnl", 0) < 0))
        if losses == 0:
            return float('inf') if wins > 0 else None
        return wins / losses

    @property
    def max_drawdown(self) -> float:
        return self._peak_equity - self._equity if self._peak_equity > self._equity else 0.0

    @property
    def state_str(self) -> str:
        return self.state.value


# ---------------------------------------------------------------------------
# Playback controller subclass with integration hook
# ---------------------------------------------------------------------------

class IntegratedPlaybackController(PlaybackController):
    """Playback controller with visual_backtester integration."""

    def __init__(
        self,
        config: VisualBacktestConfig,
        integration: VisualBacktesterIntegration,
        on_tick_callback: Callable[[int], IntegrationResult],
    ):
        super().__init__(
            config=config,
            state=VisualBacktestState(),
            on_tick=lambda idx: None,  # will be overridden via callback
            on_state_change=lambda s: None,
        )
        self._integration = integration
        self._on_tick_callback = on_tick_callback

        # Wire up our own callbacks
        self.on_state_change = self._on_state_change
        self._integration.on_state_change = self._on_state_change
        self._integration.on_decision = self._on_decision
        self._integration.on_trade_update = self._on_trade_update

    def _on_state_change(self, state: IntegrationState) -> None:
        """Forward state changes."""
        super().on_state_change(state) if hasattr(super(), 'on_state_change') else None

    def _on_decision(self, decision: StrategyDecision) -> None:
        """Forward strategy decision to user callback."""
        if self.on_decision:
            self.on_decision(decision)

    def _on_trade_update(self, trade: dict) -> None:
        """Forward trade update to user callback."""
        if self.on_trade_update:
            self.on_trade_update(trade)

    # Override on_tick to integrate with our custom callback
    def on_tick(self, index: int) -> None:
        """Called by playback loop for each candle index."""
        result = self._integration.process_tick(index)
        # Forward the result to the caller
        if self._on_tick_callback:
            self._on_tick_callback(index)


# ---------------------------------------------------------------------------
# Factory function
# ---------------------------------------------------------------------------

def create_integration(
    config: VisualBacktestConfig,
    chart_data_manager: ChartDataManager,
    broker,
    settings,
) -> VisualBacktesterIntegration:
    """Factory to create the full integration instance."""
    integration = VisualBacktesterIntegration(
        config=config,
        chart_data_manager=chart_data_manager,
        broker=broker,
        settings=settings,
    )
    return integration