"""Performance tracker for visual backtesting (M15.21.1).

Tracks and displays comprehensive performance metrics during
visual backtest playback.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from vindex.backtest.metrics import Metrics, compute_metrics
from vindex.models import TradeRecord


@dataclass
class PerformanceSnapshot:
    """Current performance snapshot during backtest."""
    starting_balance: float = 0.0
    current_equity: float = 0.0
    realized_pnl: float = 0.0
    unrealized_pnl: float = 0.0
    total_pnl: float = 0.0
    total_pnl_pct: float = 0.0

    # Trade counts
    total_signals: int = 0
    accepted_signals: int = 0
    rejected_signals: int = 0
    completed_trades: int = 0
    open_trades: int = 0

    # Performance metrics
    win_rate: Optional[float] = None
    profit_factor: Optional[float] = None
    max_drawdown_pct: Optional[float] = None
    avg_reward_to_risk: Optional[float] = None
    expectancy: Optional[float] = None
    total_costs: float = 0.0

    # Drawdown tracking
    peak_equity: float = 0.0
    current_drawdown_pct: float = 0.0
    max_drawdown_usd: float = 0.0

    def to_dict(self) -> dict:
        """Convert to dictionary for display."""
        return {
            "starting_balance": self.starting_balance,
            "current_equity": self.current_equity,
            "realized_pnl": self.realized_pnl,
            "unrealized_pnl": self.unrealized_pnl,
            "total_pnl": self.total_pnl,
            "total_pnl_pct": self.total_pnl_pct,
            "total_signals": self.total_signals,
            "accepted_signals": self.accepted_signals,
            "rejected_signals": self.rejected_signals,
            "completed_trades": self.completed_trades,
            "open_trades": self.open_trades,
            "win_rate": self.win_rate,
            "profit_factor": self.profit_factor,
            "max_drawdown_pct": self.max_drawdown_pct,
            "avg_reward_to_risk": self.avg_reward_to_risk,
            "expectancy": self.expectancy,
            "total_costs": self.total_costs,
            "peak_equity": self.peak_equity,
            "current_drawdown_pct": self.current_drawdown_pct,
            "max_drawdown_usd": self.max_drawdown_usd,
        }


class PerformanceTracker:
    """Tracks performance metrics during visual backtest."""

    def __init__(self, initial_balance: float = 100000.0):
        self.initial_balance = initial_balance
        self._completed_trades: list[TradeRecord] = []
        self._open_trade: Optional[TradeRecord] = None
        self._equity_curve: list[float] = [initial_balance]
        self._peak_equity = initial_balance
        self._max_drawdown_usd = 0.0
        self._total_costs = 0.0
        self._signal_count = 0
        self._accepted_count = 0
        self._rejected_count = 0

    def record_signal(self, accepted: bool = True) -> None:
        """Record a signal generation."""
        self._signal_count += 1
        if accepted:
            self._accepted_count += 1
        else:
            self._rejected_count += 1

    def record_trade_open(self, trade: TradeRecord) -> None:
        """Record a new open trade."""
        self._open_trade = trade

    def record_trade_close(self, trade: TradeRecord) -> None:
        """Record a closed trade."""
        self._completed_trades.append(trade)
        self._open_trade = None
        self._total_costs += trade.cost
        # Update max drawdown USD from closed trade P/L
        if trade.net_profit < 0 and abs(trade.net_profit) > self._max_drawdown_usd:
            self._max_drawdown_usd = abs(trade.net_profit)

    def update_unrealized_pnl(self, unrealized_pnl: float) -> None:
        """Update unrealized P&L from open position."""
        current_equity = self.initial_balance + sum(t.net_profit for t in self._completed_trades) + unrealized_pnl
        self._equity_curve.append(current_equity)

        # Update peak and drawdown
        if current_equity > self._peak_equity:
            self._peak_equity = current_equity

        drawdown = self._peak_equity - current_equity
        if drawdown > self._max_drawdown_usd:
            self._max_drawdown_usd = drawdown

    def get_snapshot(self, current_price: float = 0.0) -> PerformanceSnapshot:
        """Get current performance snapshot."""
        realized_pnl = sum(t.net_profit for t in self._completed_trades)
        unrealized_pnl = 0.0

        if self._open_trade and current_price > 0:
            if self._open_trade.direction.name == "BUY":
                unrealized_pnl = (current_price - self._open_trade.entry_price) * self._open_trade.volume
            else:
                unrealized_pnl = (self._open_trade.entry_price - current_price) * self._open_trade.volume

        current_equity = self.initial_balance + realized_pnl + unrealized_pnl
        total_pnl = current_equity - self.initial_balance
        total_pnl_pct = (total_pnl / self.initial_balance) * 100 if self.initial_balance > 0 else 0.0

        current_drawdown = self._peak_equity - current_equity
        current_drawdown_pct = (current_drawdown / self._peak_equity) * 100 if self._peak_equity > 0 else 0.0
        max_drawdown_pct = (self._max_drawdown_usd / self._peak_equity) * 100 if self._peak_equity > 0 else 0.0

        # Compute metrics from completed trades
        metrics = compute_metrics(
            self._completed_trades,
            start_equity=self.initial_balance,
        ) if self._completed_trades else Metrics()

        return PerformanceSnapshot(
            starting_balance=self.initial_balance,
            current_equity=current_equity,
            realized_pnl=realized_pnl,
            unrealized_pnl=unrealized_pnl,
            total_pnl=total_pnl,
            total_pnl_pct=total_pnl_pct,
            total_signals=self._signal_count,
            accepted_signals=self._accepted_count,
            rejected_signals=self._rejected_count,
            completed_trades=len(self._completed_trades),
            open_trades=1 if self._open_trade else 0,
            win_rate=metrics.win_rate,
            profit_factor=metrics.profit_factor,
            max_drawdown_pct=max_drawdown_pct,
            avg_reward_to_risk=metrics.avg_reward_to_risk,
            expectancy=metrics.expectancy,
            total_costs=self._total_costs,
            peak_equity=self._peak_equity,
            current_drawdown_pct=current_drawdown_pct,
            max_drawdown_usd=self._max_drawdown_usd,
        )

    def get_final_metrics(self) -> Metrics:
        """Get final computed metrics."""
        return compute_metrics(
            self._completed_trades,
            start_equity=self.initial_balance,
        ) if self._completed_trades else Metrics()

    def reset(self) -> None:
        """Reset tracker for new backtest."""
        self._completed_trades.clear()
        self._open_trade = None
        self._equity_curve = [self.initial_balance]
        self._peak_equity = self.initial_balance
        self._max_drawdown_usd = 0.0
        self._total_costs = 0.0
        self._signal_count = 0
        self._accepted_count = 0
        self._rejected_count = 0

    @property
    def completed_trades(self) -> list[TradeRecord]:
        return self._completed_trades.copy()

    @property
    def open_trade(self) -> Optional[TradeRecord]:
        return self._open_trade