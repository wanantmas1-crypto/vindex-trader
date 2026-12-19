"""Market structure analysis (Milestone 5).

Simplified but meaningful implementations: swing points (higher highs /
lower lows), break of structure, change of character, liquidity sweeps,
support/resistance levels, supply/demand zones (order blocks) and fair
value gaps. All functions are pure over candle lists (no look-ahead).

CHoCH is approximated (documented in change_of_character): the most
recent same-type structure break while the trend direction still holds.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from vindex.models import Candle


class SwingKind(Enum):
    HIGH = "HIGH"
    LOW = "LOW"


@dataclass
class SwingPoint:
    index: int  # index in the input list
    price: float
    kind: SwingKind


@dataclass
class BreakOfStructure:
    direction: str  # "bullish" (new higher high) | "bearish" (new lower low)
    level: float
    at_index: int  # index (into the swings list) of the breaking swing


@dataclass
class ChangeOfCharacter:
    direction: str  # "bullish" | "bearish" — market turned character
    level: float
    at_index: int


@dataclass
class LiquiditySweep:
    direction: str  # "short" (swept below recent lows) | "long" (swept above)
    at_index: int
    level: float


@dataclass
class SupplyDemandZone:
    direction: str  # "bull" (demand) | "bear" (supply)
    top: float
    bottom: float
    at_index: int


@dataclass
class FairValueGap:
    direction: str  # "bull" | "bear"
    top: float
    bottom: float
    at_index: int


@dataclass
class StructureResult:
    """Aggregated structure analysis over a candle series."""

    swings: list[SwingPoint]
    break_of_structure: Optional[BreakOfStructure]
    change_of_character: Optional[ChangeOfCharacter]
    liquidity_sweeps: list[LiquiditySweep]
    support_levels: list[float]
    resistance_levels: list[float]
    supply_zones: list[SupplyDemandZone]
    demand_zones: list[SupplyDemandZone]
    fair_value_gaps: list[FairValueGap]


def find_swing_points(highs: list[float], lows: list[float], lookback: int = 2) -> list[SwingPoint]:
    """Local extrema as swing points (alternating highs/lows).

    A swing HIGH at i: highs[i] >= highs[i-lookback..i] and >= highs[i+1..i+lookback].
    A swing LOW at i: lows[i] <= the equivalent neighbour window.
    """
    if lookback < 1:
        raise ValueError("lookback must be >= 1")
    swings: list[SwingPoint] = []
    n = len(highs)
    for i in range(lookback, n - lookback):
        is_high = all(highs[i] >= highs[j] for j in range(i - lookback, i)) and all(
            highs[i] >= highs[j] for j in range(i + 1, i + lookback + 1)
        )
        if is_high:
            swings.append(SwingPoint(i, highs[i], SwingKind.HIGH))
            continue
        is_low = all(lows[i] <= lows[j] for j in range(i - lookback, i)) and all(
            lows[i] <= lows[j] for j in range(i + 1, i + lookback + 1)
        )
        if is_low:
            swings.append(SwingPoint(i, lows[i], SwingKind.LOW))
    return swings


def higher_highs(swings: list[SwingPoint]) -> list[SwingPoint]:
    """HIGH swings that form a strictly increasing price sequence."""
    result: list[SwingPoint] = []
    last_price: Optional[float] = None
    for swing in swings:
        if swing.kind is not SwingKind.HIGH:
            continue
        if last_price is None or swing.price > last_price:
            result.append(swing)
            last_price = swing.price
    return result


def lower_lows(swings: list[SwingPoint]) -> list[SwingPoint]:
    """LOW swings that form a strictly decreasing price sequence."""
    result: list[SwingPoint] = []
    last_price: Optional[float] = None
    for swing in swings:
        if swing.kind is not SwingKind.LOW:
            continue
        if last_price is None or swing.price < last_price:
            result.append(swing)
            last_price = swing.price
    return result


def break_of_structure(swings: list[SwingPoint]) -> Optional[BreakOfStructure]:
    """Latest structure break: the latest same-type swing that is a new
    extreme of its type (new higher high or new lower low)."""
    if len(swings) < 2:
        return None
    latest = swings[-1]
    series = higher_highs(swings) if latest.kind is SwingKind.HIGH else lower_lows(swings)
    if len(series) < 2:
        return None
    new, old = series[-1], series[-2]
    if latest.kind is SwingKind.HIGH:
        if new.price > old.price:
            return BreakOfStructure("bullish", new.price, new.index)
    elif new.price < old.price:
        return BreakOfStructure("bearish", new.price, new.index)
    return None


def change_of_character(swings: list[SwingPoint]) -> Optional[ChangeOfCharacter]:
    """Simplified CHoCH: with the latest swing HIGH (uptrend continuing), a
    break of a previous lower low is a bearish change of character; symmetrically
    for the other side."""
    if not swings:
        return None
    series_low = lower_lows(swings)
    series_high = higher_highs(swings)
    latest = swings[-1]
    if latest.kind is SwingKind.HIGH and len(series_low) >= 2:
        return ChangeOfCharacter("bearish", series_low[-1].price, series_low[-1].index)
    if latest.kind is SwingKind.LOW and len(series_high) >= 2 and series_high[-1].price < series_high[-2].price:
        return ChangeOfCharacter("bullish", series_high[-1].price, series_high[-1].index)
    return None


def detect_liquidity_sweeps(candles: list[Candle], lookback: int = 3, tolerance: float = 0.005) -> list[LiquiditySweep]:
    """Simplified liquidity sweeps: a candle breaks beyond the extreme of
    the last `lookback` candles, then moves back inside it."""
    sweeps: list[LiquiditySweep] = []
    n = len(candles)
    for i in range(1, n):
        if i < lookback:
            continue
        window = candles[i - lookback : i]
        if not window:
            continue
        low_min = min(c.low for c in window)
        high_max = max(c.high for c in window)
        candle = candles[i]
        if candle.low < low_min * (1 - tolerance) and candle.close > low_min * (1 - tolerance):
            sweeps.append(LiquiditySweep("short", i, candle.low))
        if candle.high > high_max * (1 + tolerance) and candle.close < high_max * (1 + tolerance):
            sweeps.append(LiquiditySweep("long", i, candle.high))
    return sweeps


def _dedupe_levels(values: list[float], tolerance: float) -> list[float]:
    result: list[float] = []
    for value in sorted(values):
        if not result or abs(value - result[-1]) > tolerance:
            result.append(value)
    return result


def detect_support_resistance(swings: list[SwingPoint], tolerance: float = 0.005):
    """Support levels (from swing lows) and resistance levels (from swing highs)."""
    support = _dedupe_levels([s.price for s in swings if s.kind is SwingKind.LOW], tolerance)
    resistance = _dedupe_levels([s.price for s in swings if s.kind is SwingKind.HIGH], tolerance)
    return support, resistance


def detect_supply_demand_zones(candles: list[Candle], swing_lookback: int = 2) -> list[SupplyDemandZone]:
    """Simplified supply/demand zones: between consecutive swing pairs of
    alternating types, the zone between the two extremes (order-block
    approximation)."""
    swings = find_swing_points([c.high for c in candles], [c.low for c in candles], swing_lookback)
    zones: list[SupplyDemandZone] = []
    for j in range(1, len(swings)):
        previous, current = swings[j - 1], swings[j]
        if previous.kind is current.kind:
            continue
        if current.kind is SwingKind.HIGH:
            zones.append(SupplyDemandZone("bull", top=current.price, bottom=previous.price, at_index=current.index))
        else:
            zones.append(SupplyDemandZone("bear", top=previous.price, bottom=current.price, at_index=current.index))
    return zones


def detect_fair_value_gaps(candles: list[Candle]) -> list[FairValueGap]:
    """Simplified FVGs: when candle[i] is fully overlapped by candle[i+2],
    the unfilled range between them is a gap (bull or bear)."""
    gaps: list[FairValueGap] = []
    n = len(candles)
    for i in range(n - 2):
        if candles[i].high < candles[i + 2].low * (1 - 1e-6):
            gaps.append(FairValueGap("bull", top=candles[i + 2].low, bottom=candles[i].high, at_index=i + 2))
        elif candles[i].low > candles[i + 2].high * (1 + 1e-6):
            gaps.append(FairValueGap("bear", top=candles[i].low, bottom=candles[i + 2].high, at_index=i + 2))
    return gaps


def analyse_structure(candles: list[Candle]) -> StructureResult:
    """Run the full structure analysis over candles (Milestone 5 convenience)."""
    swings = find_swing_points([c.high for c in candles], [c.low for c in candles], 2)
    bos = break_of_structure(swings)
    choch = change_of_character(swings)
    sweeps = detect_liquidity_sweeps(candles)
    support, resistance = detect_support_resistance(swings)
    zones = detect_supply_demand_zones(candles)
    bull_zones = [z for z in zones if z.direction == "bull"]
    bear_zones = [z for z in zones if z.direction == "bear"]
    gaps = detect_fair_value_gaps(candles)
    return StructureResult(
        swings=swings,
        break_of_structure=bos,
        change_of_character=choch,
        liquidity_sweeps=sweeps,
        support_levels=support,
        resistance_levels=resistance,
        supply_zones=bull_zones,
        demand_zones=bear_zones,
        fair_value_gaps=gaps,
    )
