"""Volatility analysis (Milestone 5).

Simplified ATR-based stats: average/max/min ATR, compression ratio (latest
ATR vs mean ATR) and a compressed flag.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from vindex.intelligence.indicators import atr
from vindex.models import Candle


@dataclass
class VolatilityStats:
    atr_series: list[Optional[float]]
    atr_mean: Optional[float]
    atr_max: Optional[float]
    atr_min: Optional[float]
    compression_ratio: Optional[float]  # latest ATR / mean ATR (None when no data)
    compressed: bool  # compression_ratio < threshold


def volatility_stats(
    candles: list[Candle], period: int = 14, compression_threshold: float = 0.7
) -> VolatilityStats:
    """Compute simplified volatility stats over candles."""
    highs = [c.high for c in candles]
    lows = [c.low for c in candles]
    closes = [c.close for c in candles]
    atr_values = atr(highs, lows, closes, period)
    valid = [value for value in atr_values if value is not None]
    if not valid:
        return VolatilityStats([], None, None, None, None, False)
    mean = sum(valid) / len(valid)
    latest = atr_values[-1] if atr_values else None
    ratio = (latest / mean) if (mean > 0 and latest is not None) else None
    compressed = ratio is not None and ratio < compression_threshold
    return VolatilityStats(atr_values, mean, max(valid), min(valid), ratio, compressed)
