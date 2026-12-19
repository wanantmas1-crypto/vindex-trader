"""Trade event logger for visual backtesting (M15.21.1).

Records and displays all trading decisions, executions, and outcomes
with full historical context.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

from vindex.models import Direction


class EventType(str, Enum):
    """Types of trade events."""
    SIGNAL_GENERATED = "signal_generated"
    SIGNAL_ACCEPTED = "signal_accepted"
    SIGNAL_REJECTED = "signal_rejected"
    POSITION_OPENED = "position_opened"
    POSITION_UPDATED = "position_updated"
    POSITION_CLOSED = "position_closed"
    STOP_LOSS_HIT = "stop_loss_hit"
    TAKE_PROFIT_HIT = "take_profit_hit"
    MANUAL_CLOSE = "manual_close"
    WAIT_DECISION = "wait_decision"


class ExitReason(str, Enum):
    """Reasons for position exit."""
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"
    MANUAL = "manual"
    END_OF_DATA = "end_of_data"
    EMERGENCY_STOP = "emergency_stop"
    RISK_LIMIT = "risk_limit"


@dataclass
class TradeEvent:
    """A single trade event in the backtest."""
    event_id: str = field(default_factory=lambda: uuid4().hex[:12])
    timestamp: datetime = field(default_factory=datetime.now)
    event_type: EventType = EventType.SIGNAL_GENERATED
    candle_timeframe: str = "M15"
    market_regime: str = "unknown"
    strategy_id: str = ""
    signal_direction: Optional[Direction] = None
    entry_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    risk_pct: Optional[float] = None
    risk_usd: Optional[float] = None
    position_size: Optional[float] = None
    estimated_cost: Optional[float] = None
    execution_status: str = "pending"
    exit_reason: Optional[ExitReason] = None
    exit_price: Optional[float] = None
    exit_time: Optional[datetime] = None
    net_pnl: Optional[float] = None
    gross_pnl: Optional[float] = None
    notes: str = ""

    def to_dict(self) -> dict:
        """Convert to dictionary for display/serialization."""
        return {
            "event_id": self.event_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else "",
            "candle_time": self.timestamp.isoformat() if self.timestamp else "",
            "candle_timeframe": self.candle_timeframe,
            "market_regime": self.market_regime,
            "strategy": self.strategy_id,
            "signal_direction": self.signal_direction.value if self.signal_direction else "WAIT",
            "entry_price": self.entry_price,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "risk_pct": self.risk_pct,
            "risk_usd": self.risk_usd,
            "position_size": self.position_size,
            "estimated_cost": self.estimated_cost,
            "execution_status": self.execution_status,
            "exit_reason": self.exit_reason.value if self.exit_reason else "",
            "exit_price": self.exit_price,
            "exit_time": self.exit_time.isoformat() if self.exit_time else "",
            "net_pnl": self.net_pnl,
            "gross_pnl": self.gross_pnl,
            "notes": self.notes,
        }


class TradeEventLogger:
    """Manages trade event logging and retrieval."""

    def __init__(self):
        self._events: list[TradeEvent] = []
        self._current_trade_event: Optional[TradeEvent] = None

    def log_signal(self, event: TradeEvent) -> None:
        """Log a signal generation event."""
        self._events.append(event)
        if event.event_type in (EventType.SIGNAL_ACCEPTED, EventType.POSITION_OPENED):
            self._current_trade_event = event

    def log_execution(self, event: TradeEvent) -> None:
        """Log an execution event (open/update/close)."""
        self._events.append(event)
        if event.event_type == EventType.POSITION_OPENED:
            self._current_trade_event = event
        elif event.event_type in (EventType.POSITION_CLOSED, EventType.STOP_LOSS_HIT, EventType.TAKE_PROFIT_HIT):
            self._current_trade_event = None

    def log_wait(self, timestamp: datetime, regime: str, timeframe: str, reason: str) -> None:
        """Log a WAIT decision."""
        event = TradeEvent(
            timestamp=timestamp,
            event_type=EventType.WAIT_DECISION,
            candle_timeframe=timeframe,
            market_regime=regime,
            notes=reason,
        )
        self._events.append(event)

    def update_current_trade(self, **kwargs) -> None:
        """Update the currently open trade event."""
        if self._current_trade_event:
            for key, value in kwargs.items():
                if hasattr(self._current_trade_event, key):
                    setattr(self._current_trade_event, key, value)

    def close_current_trade(
        self,
        exit_price: float,
        exit_time: datetime,
        exit_reason: ExitReason,
        net_pnl: float,
        gross_pnl: float,
        cost: float = 0.0,
    ) -> Optional[TradeEvent]:
        """Close the current trade and return the completed event."""
        if not self._current_trade_event:
            return None

        self._current_trade_event.exit_price = exit_price
        self._current_trade_event.exit_time = exit_time
        self._current_trade_event.exit_reason = exit_reason
        self._current_trade_event.net_pnl = net_pnl
        self._current_trade_event.gross_pnl = gross_pnl
        self._current_trade_event.estimated_cost = cost
        self._current_trade_event.execution_status = "closed"

        # Create a closing event
        close_event = TradeEvent(
            timestamp=exit_time,
            event_type=EventType.POSITION_CLOSED,
            candle_timeframe=self._current_trade_event.candle_timeframe,
            market_regime=self._current_trade_event.market_regime,
            strategy_id=self._current_trade_event.strategy_id,
            signal_direction=self._current_trade_event.signal_direction,
            entry_price=self._current_trade_event.entry_price,
            stop_loss=self._current_trade_event.stop_loss,
            take_profit=self._current_trade_event.take_profit,
            risk_pct=self._current_trade_event.risk_pct,
            risk_usd=self._current_trade_event.risk_usd,
            position_size=self._current_trade_event.position_size,
            estimated_cost=cost,
            execution_status="closed",
            exit_reason=exit_reason,
            exit_price=exit_price,
            exit_time=exit_time,
            net_pnl=net_pnl,
            gross_pnl=gross_pnl,
        )
        self._events.append(close_event)
        self._current_trade_event = None
        return close_event

    def get_all_events(self) -> list[TradeEvent]:
        """Get all events."""
        return self._events.copy()

    def get_events_for_display(self, limit: int = 100) -> list[dict]:
        """Get recent events formatted for display."""
        return [e.to_dict() for e in self._events[-limit:]]

    def get_open_trade(self) -> Optional[TradeEvent]:
        """Get the currently open trade event."""
        return self._current_trade_event

    def get_completed_trades(self) -> list[TradeEvent]:
        """Get all completed trades."""
        return [e for e in self._events if e.event_type in (
            EventType.POSITION_CLOSED,
            EventType.STOP_LOSS_HIT,
            EventType.TAKE_PROFIT_HIT,
        )]

    def clear(self) -> None:
        """Clear all events."""
        self._events.clear()
        self._current_trade_event = None

    @property
    def event_count(self) -> int:
        return len(self._events)

    @property
    def signal_count(self) -> int:
        return len([e for e in self._events if e.event_type == EventType.SIGNAL_GENERATED])

    @property
    def accepted_count(self) -> int:
        return len([e for e in self._events if e.event_type == EventType.SIGNAL_ACCEPTED])

    @property
    def rejected_count(self) -> int:
        return len([e for e in self._events if e.event_type == EventType.SIGNAL_REJECTED])

    @property
    def completed_trades_count(self) -> int:
        return len(self.get_completed_trades())

    @property
    def win_count(self) -> int:
        return len([e for e in self.get_completed_trades() if e.net_pnl and e.net_pnl > 0])

    @property
    def loss_count(self) -> int:
        return len([e for e in self.get_completed_trades() if e.net_pnl and e.net_pnl <= 0])