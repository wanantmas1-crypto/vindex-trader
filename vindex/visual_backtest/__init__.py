"""Visual Backtesting Module (M15.21.1)

Interactive visual backtesting with live candlestick playback,
real trading engine integration, and comprehensive visualization.
"""

from __future__ import annotations

from .engine import VisualBacktestEngine, VisualBacktestConfig, VisualBacktestState
from .playback import PlaybackController, PlaybackState
from .chart import ChartDataManager, CandleData
from .events import TradeEventLogger, TradeEvent
from .performance import PerformanceTracker, PerformanceSnapshot

__all__ = [
    "VisualBacktestEngine",
    "VisualBacktestConfig",
    "VisualBacktestState",
    "PlaybackController",
    "PlaybackState",
    "ChartDataManager",
    "CandleData",
    "TradeEventLogger",
    "TradeEvent",
    "PerformanceTracker",
    "PerformanceSnapshot",
]