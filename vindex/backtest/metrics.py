"""Backtest performance metrics (Milestone 9, Section 11).

Metrics: win rate, net profit, expectancy, profit factor, maximum drawdown,
average reward-to-risk, average win/loss, maximum losing streak, recovery
factor, trading costs, exposure time, monthly/yearly/session/regime
performance. An insufficient sample must be classified INCONCLUSIVE — the
Learner (Milestone 6) classifies verdicts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import fmean
from typing import Optional

from vindex.models import TradeRecord


@dataclass
class Metrics:
    """Performance metrics of a backtest (Section 11)."""

    n_trades: int = 0
    win_rate: Optional[float] = None
    net_profit: float = 0.0
    expectancy: Optional[float] = None
    profit_factor: Optional[float] = None
    avg_win: Optional[float] = None
    avg_loss: Optional[float] = None
    max_drawdown_pct: Optional[float] = None
    max_losing_streak: int = 0
    recovery_factor: Optional[float] = None
    avg_reward_to_risk: Optional[float] = None
    trading_costs: float = 0.0
    exposure_time_pct: Optional[float] = None
    monthly_returns: dict = field(default_factory=dict)
    yearly_returns: dict = field(default_factory=dict)
    session_returns: dict = field(default_factory=dict)
    regime_returns: dict = field(default_factory=dict)


def _group(trades, key_fn):
    grouped: dict = {}
    for trade in trades:
        key = key_fn(trade)
        grouped[key] = grouped.get(key, 0.0) + trade.net_profit
    return grouped


def compute_metrics(
    trades, start_equity: float = 0.0, exposure_time_pct: Optional[float] = None
) -> Metrics:
    """Compute Section 11 performance metrics from a list of closed trades."""
    trades = list(trades)
    n = len(trades)
    wins = [t for t in trades if t.net_profit > 0]
    losses = [t for t in trades if t.net_profit <= 0]
    win_rate = len(wins) / n if n else None

    net_profit = float(sum(t.net_profit for t in trades))
    avg_win = fmean([t.net_profit for t in wins]) if wins else None
    avg_loss = fmean([-t.net_profit for t in losses]) if losses else None

    expectancy = None
    if win_rate is not None and avg_win is not None and avg_loss is not None and avg_loss > 0:
        expectancy = win_rate * avg_win - (1.0 - win_rate) * avg_loss

    gross_profit = sum(max(t.net_profit, 0.0) for t in trades)
    gross_loss = sum(max(-t.net_profit, 0.0) for t in trades)
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else None

    # Equity curve and maximum drawdown.
    equity_curve = []
    equity = 0.0
    for trade in trades:
        equity += trade.net_profit
        equity_curve.append(equity)
    peak = 0.0
    max_drawdown = 0.0
    for equity in equity_curve:
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, peak - equity)
    max_drawdown_pct = (max_drawdown / start_equity * 100.0) if (start_equity and max_drawdown) else None

    # Losing streak.
    losing_streak = 0
    max_losing_streak = 0
    for trade in trades:
        if trade.net_profit <= 0:
            losing_streak += 1
            max_losing_streak = max(max_losing_streak, losing_streak)
        else:
            losing_streak = 0

    # Recovery factor: net profit over maximum drawdown (Section 11).
    recovery_factor = (net_profit / max_drawdown) if (max_drawdown > 0 and net_profit != 0) else None

    # Average reward-to-risk from recorded risk.
    r_values = [t.net_profit / t.risk_usd for t in trades if t.risk_usd and t.risk_usd > 0 and t.net_profit != 0]
    avg_reward_to_risk = fmean(r_values) if r_values else None

    return Metrics(
        n_trades=n,
        win_rate=win_rate,
        net_profit=net_profit,
        expectancy=expectancy,
        profit_factor=profit_factor,
        avg_win=avg_win,
        avg_loss=avg_loss,
        max_drawdown_pct=max_drawdown_pct,
        max_losing_streak=max_losing_streak,
        recovery_factor=recovery_factor,
        avg_reward_to_risk=avg_reward_to_risk,
        trading_costs=float(sum(t.cost for t in trades)),
        exposure_time_pct=exposure_time_pct,
        monthly_returns=_group(trades, lambda t: t.timestamp.strftime("%Y-%m")),
        yearly_returns=_group(trades, lambda t: t.timestamp.strftime("%Y")),
        session_returns=_group(trades, lambda t: t.timestamp.strftime("%H")),
        regime_returns=_group(trades, lambda t: t.regime or "unknown"),
    )
