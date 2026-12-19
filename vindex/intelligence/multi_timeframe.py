"""Multi-timeframe alignment (Milestone 5, Section 6).

Analyzes the consistency of regime detections across timeframes: aligned
means the same directional evidence across timeframes (with at least one
directional timeframe).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from vindex.intelligence.regime import Regime, RegimeDetection


@dataclass
class MTFAlignment:
    aligned: bool
    directions: dict[str, str] = field(default_factory=dict)  # timeframe -> "bullish"/"bearish"/"neutral"


def _detection_direction(detection: RegimeDetection) -> str:
    bull = sum(e.strength for e in detection.evidence if e.direction == "bullish")
    bear = sum(e.strength for e in detection.evidence if e.direction == "bearish")
    if bull > bear + 1e-9:
        return "bullish"
    if bear > bull + 1e-9:
        return "bearish"
    return "neutral"


def align_timeframes(detections: dict[str, RegimeDetection]) -> MTFAlignment:
    """Aligned: every timeframe has a directional evidence and they all
    agree (neutral timeframes break alignment)."""
    directions = {tf: _detection_direction(detection) for tf, detection in detections.items()}
    values = list(directions.values())
    if not values or any(direction == "neutral" for direction in values):
        return MTFAlignment(aligned=False, directions=directions)
    return MTFAlignment(aligned=all(direction == values[0] for direction in values), directions=directions)
