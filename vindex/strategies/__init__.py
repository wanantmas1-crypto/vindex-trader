"""VINDEX strategies package (Milestones 7+).

Adaptive strategy engine: strategy catalogue, hypotheses and the central
strategy orchestrator (Section 6). Strategies never submit orders directly —
the orchestrator produces BUY / SELL / WAIT recommendations, and the risk and
execution layers handle the rest.
"""

from vindex.strategies.base import Confirmation, Evidence, Hypothesis, Strategy
from vindex.strategies.catalogue import (
    AdaptiveHybridStrategy,
    LiquiditySweepReversalStrategy,
    MeanReversionStrategy,
    MomentumContinuationStrategy,
    MarketStructureShiftStrategy,
    MultiTimeframeConfirmationStrategy,
    SessionOpportunityStrategy,
    StrategyCatalogue,
    SupportResistanceReactionStrategy,
    TrendContinuationStrategy,
    VolatilityExpansionStrategy,
)
from vindex.strategies.scalping import (
    GoldScalpBreakoutRetestStrategy,
    GoldScalpMomentumStrategy,
    GoldScalpPullbackStrategy,
)
from vindex.strategies.vidollar import VidollarPriceActionStrategy
from vindex.strategies.context import MarketContext, build_market_context
from vindex.strategies.orchestrator import TradeDecision, StrategyOrchestrator

__all__ = [
    "Confirmation",
    "Evidence",
    "Hypothesis",
    "Strategy",
    "AdaptiveHybridStrategy",
    "LiquiditySweepReversalStrategy",
    "MeanReversionStrategy",
    "MomentumContinuationStrategy",
    "MarketStructureShiftStrategy",
    "MultiTimeframeConfirmationStrategy",
    "SessionOpportunityStrategy",
    "StrategyCatalogue",
    "SupportResistanceReactionStrategy",
    "TrendContinuationStrategy",
    "VolatilityExpansionStrategy",
    "GoldScalpMomentumStrategy",
    "GoldScalpPullbackStrategy",
    "GoldScalpBreakoutRetestStrategy",
    "VidollarPriceActionStrategy",
    "MarketContext",
    "build_market_context",
    "TradeDecision",
    "StrategyOrchestrator",
]
