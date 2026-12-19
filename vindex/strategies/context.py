"""Market context (Milestone 7): the single assembled view strategies receive.

Aggregates what a strategy needs: candles per timeframe, the detected regime,
structure analysis, volatility stats, multi-timeframe alignment and the latest
quote. Candidates are computed from completed candles (Section 6).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from vindex.intelligence import (
    MTFAlignment,
    RegimeDetection,
    StructureResult,
    VolatilityStats,
)
from vindex.models import Candle, Tick


@dataclass
class MarketContext:
    """Assembled market view passed to strategies (Section 6)."""

    symbol: str
    timeframe: str
    candles: list[Candle]
    regime: RegimeDetection
    structure: StructureResult
    volatility: VolatilityStats
    mtf: Optional[MTFAlignment] = None
    last_tick: Optional[Tick] = None
    broker: str = ""

    @property
    def closes(self) -> list[float]:
        return [candle.close for candle in self.candles]

    @property
    def highs(self) -> list[float]:
        return [candle.high for candle in self.candles]

    @property
    def lows(self) -> list[float]:
        return [candle.low for candle in self.candles]

    @property
    def current_price(self) -> Optional[float]:
        """Last completed candle close (confirmed price, not provisional)."""
        return self.candles[-1].close if self.candles else None

    @property
    def latest_atr(self) -> Optional[float]:
        for value in reversed(self.volatility.atr_series):
            if value is not None:
                return value
        return None

    def current_hour(self) -> Optional[int]:
        """Hour of the latest candle (UTC) — for session strategies."""
        return self.candles[-1].time.hour if self.candles else None


def build_market_context(
    symbol: str,
    candles: list[Candle],
    regime: RegimeDetection,
    structure: StructureResult,
    volatility: VolatilityStats,
    mtf: Optional[MTFAlignment] = None,
    last_tick: Optional[Tick] = None,
    timeframe: str = "H1",
    broker: str = "",
) -> MarketContext:
    return MarketContext(
        symbol=symbol,
        timeframe=timeframe,
        candles=candles,
        regime=regime,
        structure=structure,
        volatility=volatility,
        mtf=mtf,
        last_tick=last_tick,
        broker=broker,
    )
