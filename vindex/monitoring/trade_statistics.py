"""Trade statistics aggregator for M15.24.

Aggregates completed MT5 trades into performance statistics:
- Wins, losses, break-even trades
- Win rate, loss rate, break-even rate
- Gross/net profit, commissions, swaps
- Average/max winners and losers
- Profit factor
- Maximum drawdown

Calculations use broker-reported values via Mt5HistoryAdapter.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Optional

from vindex.models import Direction
from vindex.monitoring.mt5_history_adapter import Mt5HistoryAdapter, Mt5HistoryRecord


@dataclass
class TradeStats:
    """Aggregated trade statistics."""

    # Counts
    total_completed: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    break_even_trades: int = 0
    open_trades: int = 0  # From broker positions
    total_volume: float = 0.0

    # Performance percentages
    win_rate: float = 0.0  # %
    loss_rate: float = 0.0  # %
    break_even_rate: float = 0.0  # %

    # Financial metrics
    gross_profit: float = 0.0
    gross_loss: float = 0.0
    net_profit: float = 0.0
    total_commission: float = 0.0
    total_swap: float = 0.0
    avg_winning_trade: float = 0.0
    avg_losing_trade: float = 0.0
    max_winning_trade: float = 0.0
    max_losing_trade: float = 0.0
    profit_factor: Optional[float] = None
    avg_trade_expectancy: float = 0.0
    max_drawdown: float = 0.0

    # Metadata
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    has_sufficient_data: bool = True


def calculate_trade_stats(
    trades: list[Mt5HistoryRecord],
    open_positions_count: int = 0,
    period_start: Optional[datetime] = None,
    period_end: Optional[datetime] = None,
) -> TradeStats:
    """Aggregate raw trade records into performance statistics.

    Args:
        trades: List of completed trades (from Mt5HistoryAdapter).
        open_positions_count: Number of currently open broker positions.
        period_start: Start of filtering period (None = all).
        period_end: End of filtering period (None = now).

    Returns:
        TradeStats with calculated aggregates.
    """
    if period_end is None:
        period_end = datetime.now(timezone.utc)
    if period_start is None:
        period_start = datetime.now(timezone.utc) - timedelta(days=365)

    # Filter by period
    filtered_trades = [t for t in trades if period_start <= t.entry_time <= period_end]

    stats = TradeStats(
        period_start=period_start,
        period_end=period_end,
    )

    if len(filtered_trades) == 0:
        stats.has_sufficient_data = False
        stats.open_trades = open_positions_count
        return stats

    # Classify trades
    wins = [t for t in filtered_trades if t.net_profit > 0.01]
    losses = [t for t in filtered_trades if t.net_profit < -0.01]
    break_even = [t for t in filtered_trades if abs(t.net_profit) <= 0.01]

    # Counts
    stats.total_completed = len(filtered_trades)
    stats.winning_trades = len(wins)
    stats.losing_trades = len(losses)
    stats.break_even_trades = len(break_even)
    stats.open_trades = open_positions_count
    stats.total_volume = sum(t.volume for t in filtered_trades)

    # Performance percentages (sum should be ~100%)
    if stats.total_completed > 0:
        stats.win_rate = (stats.winning_trades / stats.total_completed) * 100
        stats.loss_rate = (stats.losing_trades / stats.total_completed) * 100
        stats.break_even_rate = (stats.break_even_trades / stats.total_completed) * 100

    # Financial metrics
    stats.gross_profit = sum(t.gross_profit for t in wins)
    stats.gross_loss = abs(sum(t.gross_profit for t in losses))
    stats.net_profit = sum(t.net_profit for t in filtered_trades)
    stats.total_commission = sum(t.commission for t in filtered_trades)
    stats.total_swap = sum(t.swap for t in filtered_trades)
    stats.avg_winning_trade = stats.gross_profit / stats.winning_trades if stats.winning_trades > 0 else 0.0
    stats.avg_losing_trade = -stats.gross_loss / stats.losing_trades if stats.losing_trades > 0 else 0.0
    stats.max_winning_trade = max((t.net_profit for t in wins), default=0.0)
    stats.max_losing_trade = min((t.net_profit for t in losses), default=0.0)

    # Profit factor = gross_profit / |gross_loss|
    if stats.gross_loss > 0:
        stats.profit_factor = stats.gross_profit / stats.gross_loss
    else:
        stats.profit_factor = None

    # Average trade expectancy
    if stats.total_completed > 0:
        stats.avg_trade_expectancy = stats.net_profit / stats.total_completed

    # Maximum drawdown
    stats.max_drawdown = _calculate_max_drawdown(filtered_trades)

    return stats


def _calculate_max_drawdown(trades: list[Mt5HistoryRecord]) -> float:
    """Calculate maximum drawdown from a list of closed trades.

    Drawdown = peak_equity - current_equity
    Starting from 0 equity, track cumulative P/L.
    """
    if not trades:
        return 0.0

    # Sort by time (oldest first)
    sorted_trades = sorted(trades, key=lambda t: t.exit_time)

    cumulative_pnl = 0.0
    peak_pnl = 0.0
    max_drawdown = 0.0

    for trade in sorted_trades:
        cumulative_pnl += trade.net_profit
        if cumulative_pnl > peak_pnl:
            peak_pnl = cumulative_pnl
        drawdown = peak_pnl - cumulative_pnl
        if drawdown > max_drawdown:
            max_drawdown = drawdown

    return max_drawdown


def calculate_stats_by_period(
    trades: list[Mt5HistoryRecord],
    open_positions_count: int = 0,
    period_days: int = 1,  # 1 day, 7 days, 30 days
    period_type: str = "today",  # "today", "week", "month", "all"
) -> TradeStats:
    """Calculate trade statistics for a specific period.

    Args:
        trades: All completed trades.
        open_positions_count: Number of open positions.
        period_days: Number of days in period.
        period_type: "today", "week", "month", or "all".

    Returns:
        TradeStats for the specified period.
    """
    period_end = datetime.now(timezone.utc)
    period_start = datetime.now(timezone.utc) - timedelta(days=period_days)

    if period_type == "all":
        period_start = datetime.min.replace(tzinfo=timezone.utc)

    return calculate_trade_stats(
        trades,
        open_positions_count=open_positions_count,
        period_start=period_start,
        period_end=period_end,
    )


# Convenience functions
from datetime import timedelta


def calculate_daily_stats(
    trades: list[Mt5HistoryRecord],
    open_positions_count: int = 0,
) -> TradeStats:
    """Calculate today's trade statistics."""
    return calculate_stats_by_period(trades, open_positions_count, period_days=1, period_type="today")


def calculate_weekly_stats(
    trades: list[Mt5HistoryRecord],
    open_positions_count: int = 0,
) -> TradeStats:
    """Calculate last 7 days trade statistics."""
    return calculate_stats_by_period(trades, open_positions_count, period_days=7, period_type="week")


def calculate_monthly_stats(
    trades: list[Mt5HistoryRecord],
    open_positions_count: int = 0,
) -> TradeStats:
    """Calculate this month trade statistics."""
    period_end = datetime.now(timezone.utc)
    period_start = period_end.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return calculate_trade_stats(trades, open_positions_count, period_start, period_end)


def calculate_all_time_stats(
    trades: list[Mt5HistoryRecord],
    open_positions_count: int = 0,
) -> TradeStats:
    """Calculate all-time trade statistics."""
    return calculate_stats_by_period(trades, open_positions_count, period_days=36500, period_type="all")
