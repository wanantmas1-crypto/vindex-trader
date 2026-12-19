"""Market regime detection (Milestone 5: Section 6).

Combines independent evidence into a market regime (Section 6 of the
specification): strong/weak trends, sideways/consolidating, volatile,
quiet, breakout, reversal and uncertain conditions. Uses completed candles;
confirmed candle signals only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from vindex.intelligence.indicators import adx
from vindex.intelligence.structure import StructureResult
from vindex.intelligence.volatility import VolatilityStats
from vindex.models import Candle


class Regime(Enum):
    STRONG_BULLISH_TREND = "strong_bullish_trend"
    STRONG_BEARISH_TREND = "strong_bearish_trend"
    WEAK_TREND = "weak_trend"
    SIDEWAYS = "sideways"
    HIGH_VOLATILITY = "high_volatility"
    LOW_VOLATILITY = "low_volatility"
    BREAKOUT = "breakout"
    REVERSAL = "reversal"
    UNCERTAIN = "uncertain"


@dataclass
class Evidence:
    name: str
    direction: str  # "bullish" | "bearish" | "neutral"
    strength: float  # 0.0..1.0


@dataclass
class RegimeDetection:
    regime: Regime
    confidence: float
    evidence: list[Evidence]
    metrics: dict = field(default_factory=dict)


class RegimeDetector:
    """Deterministic regime classifier from structure and volatility evidence."""

    def __init__(
        self,
        strong_adx: float = 35.0,
        weak_adx: float = 15.0,
        min_confidence: float = 0.6,
        trend_lookback: int = 10,
    ):
        self.strong_adx = strong_adx
        self.weak_adx = weak_adx
        self.min_confidence = min_confidence
        self.trend_lookback = trend_lookback

    def detect(
        self, candles: list[Candle], structure: StructureResult, volatility: VolatilityStats
    ) -> RegimeDetection:
        evidence: list[Evidence] = []
        metrics: dict = {}

        if len(candles) < 20:
            evidence.append(Evidence("insufficient_data", "neutral", 0.2))

        closes = [c.close for c in candles]
        highs = [c.high for c in candles]
        lows = [c.low for c in candles]
        adx_values = adx(highs, lows, closes, period=14)
        adx_latest = None
        for value in reversed(adx_values):
            if value is not None:
                adx_latest = value
                break
        metrics["adx"] = adx_latest

        if len(closes) >= self.trend_lookback:
            trend_dir = "bullish" if closes[-1] > closes[-self.trend_lookback] else "bearish"
        else:
            trend_dir = "neutral"
        metrics["trend_direction"] = trend_dir

        strong = adx_latest is not None and adx_latest >= self.strong_adx
        if strong and trend_dir != "neutral":
            evidence.append(Evidence(f"strong_trend_{trend_dir}", trend_dir, 1.0))
        elif adx_latest is not None and adx_latest >= self.weak_adx and trend_dir != "neutral":
            evidence.append(Evidence(f"weak_trend_{trend_dir}", trend_dir, 0.6))
        elif adx_latest is not None or len(closes) >= self.trend_lookback:
            evidence.append(Evidence("sideways", "neutral", 1.0))

        # Breakout: close beyond the most recent resistance/support level.
        if structure.resistance_levels and closes[-1] > structure.resistance_levels[-1] + 1e-9:
            evidence.append(Evidence("breakout_bullish", "bullish", 0.9))
        if structure.support_levels and closes[-1] < structure.support_levels[-1] - 1e-9:
            evidence.append(Evidence("breakout_bearish", "bearish", 0.9))

        # Change of character (market turned).
        if structure.change_of_character is not None:
            evidence.append(
                Evidence(
                    f"change_of_character_{structure.change_of_character.direction}",
                    structure.change_of_character.direction,
                    0.8,
                )
            )

        # Volatility evidence.
        if volatility.atr_mean:
            if volatility.compression_ratio is not None and volatility.compression_ratio > 1.5:
                evidence.append(Evidence("volatility_expansion", "neutral", 0.7))
            if volatility.compressed:
                evidence.append(Evidence("low_volatility", "neutral", 0.4))

        bull = sum(e.strength for e in evidence if e.direction == "bullish")
        bear = sum(e.strength for e in evidence if e.direction == "bearish")
        total = bull + bear
        names = {e.name for e in evidence}

        if total <= 0:
            regime = Regime.SIDEWAYS if "sideways" in names else Regime.UNCERTAIN
            metrics["bull_strength"] = 0.0
            metrics["bear_strength"] = 0.0
            return RegimeDetection(regime, 0.0, evidence, metrics)

        confidence = max(bull, bear) / total
        direction = "bullish" if bull > bear else "bearish"
        metrics["bull_strength"] = bull
        metrics["bear_strength"] = bear

        if confidence < self.min_confidence:
            regime = Regime.UNCERTAIN
        elif "breakout_bullish" in names:
            regime = Regime.BREAKOUT
        elif "breakout_bearish" in names:
            regime = Regime.BREAKOUT
        elif any(name.startswith("change_of_character") for name in names):
            regime = Regime.REVERSAL
        elif direction == "bullish" and strong:
            regime = Regime.STRONG_BULLISH_TREND
        elif direction == "bearish" and strong:
            regime = Regime.STRONG_BEARISH_TREND
        elif direction == "bullish":
            regime = Regime.WEAK_TREND
        elif direction == "bearish":
            regime = Regime.WEAK_TREND
        else:
            regime = Regime.SIDEWAYS
        return RegimeDetection(regime, confidence, evidence, metrics)
