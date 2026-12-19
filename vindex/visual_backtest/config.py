"""Configuration and state for visual backtesting (M15.21.1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class Timeframe(str, Enum):
    """Supported chart timeframes for visual backtesting."""
    M1 = "M1"
    M5 = "M5"
    M15 = "M15"


class PlaybackSpeed(str, Enum):
    """Playback speed multipliers."""
    X1 = "1x"
    X2 = "2x"
    X5 = "5x"
    X10 = "10x"
    X20 = "20x"
    X50 = "50x"

    @property
    def multiplier(self) -> float:
        return float(self.value.replace("x", ""))


@dataclass
class VisualBacktestConfig:
    """Configuration for a visual backtest session."""
    symbol: str = "XAUUSD"
    timeframe: Timeframe = Timeframe.M15
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    max_candles: int = 5000
    initial_balance: float = 275.60  # Updated from MT5 account
    playback_speed: PlaybackSpeed = PlaybackSpeed.X1
    auto_start: bool = False
    show_indicators: bool = True
    show_regime: bool = True
    show_sr_levels: bool = True
    show_breakout_zones: bool = True
    show_pullback_zones: bool = True


@dataclass
class VisualBacktestState:
    """Runtime state of a visual backtest session."""
    config: VisualBacktestConfig
    is_running: bool = False
    is_paused: bool = False
    current_index: int = 0
    total_candles: int = 0
    current_candle_time: Optional[datetime] = None
    current_price: float = 0.0
    equity: float = 0.0
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0
    open_position: Optional[dict] = None
    notes: list[str] = field(default_factory=list)

    def progress_pct(self) -> float:
        if self.total_candles == 0:
            return 0.0
        return (self.current_index / self.total_candles) * 100.0