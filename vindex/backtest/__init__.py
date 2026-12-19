"""VINDEX backtest package (Milestone 9).

Realistic event-driven backtesting and validation (Section 12): avoid
look-ahead bias and data leakage; chronological training/validation;
realistic fills, costs, rejections, gaps, stop execution, variable
conditions; walk-forward testing (the Learning engine drives refinement).
"""

from vindex.backtest.engine import BacktestEngine, BacktestResult
from vindex.backtest.metrics import Metrics, compute_metrics

__all__ = [
    "BacktestEngine",
    "BacktestResult",
    "Metrics",
    "compute_metrics",
]
