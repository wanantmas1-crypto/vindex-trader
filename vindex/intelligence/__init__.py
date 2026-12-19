"""VINDEX intelligence package (Milestones 5+).

Market intelligence: indicators, price structure, volatility, regime
detection and multi-timeframe alignment. All analysis is on completed
candles (Section 6).
"""

from vindex.intelligence.indicators import adx, atr, bollinger_bands, ema, macd, rsi, sma
from vindex.intelligence.multi_timeframe import MTFAlignment, align_timeframes
from vindex.intelligence.regime import Evidence, Regime, RegimeDetection, RegimeDetector
from vindex.intelligence.structure import (
    BreakOfStructure,
    ChangeOfCharacter,
    FairValueGap,
    LiquiditySweep,
    StructureResult,
    SwingKind,
    SwingPoint,
    SupplyDemandZone,
    analyse_structure,
    break_of_structure,
    change_of_character,
    detect_fair_value_gaps,
    detect_liquidity_sweeps,
    detect_support_resistance,
    detect_supply_demand_zones,
    find_swing_points,
    higher_highs,
    lower_lows,
)
from vindex.intelligence.volatility import VolatilityStats, volatility_stats

__all__ = [
    "adx",
    "atr",
    "bollinger_bands",
    "ema",
    "macd",
    "rsi",
    "sma",
    "MTFAlignment",
    "align_timeframes",
    "Evidence",
    "Regime",
    "RegimeDetection",
    "RegimeDetector",
    "BreakOfStructure",
    "ChangeOfCharacter",
    "FairValueGap",
    "LiquiditySweep",
    "StructureResult",
    "SwingKind",
    "SwingPoint",
    "SupplyDemandZone",
    "analyse_structure",
    "break_of_structure",
    "change_of_character",
    "detect_fair_value_gaps",
    "detect_liquidity_sweeps",
    "detect_support_resistance",
    "detect_supply_demand_zones",
    "find_swing_points",
    "higher_highs",
    "lower_lows",
    "VolatilityStats",
    "volatility_stats",
]
