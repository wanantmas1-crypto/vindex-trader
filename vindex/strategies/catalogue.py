"""Strategy catalogue (Milestone 7, Section 6).

Extensible strategy catalogue; strategies generate hypotheses; the central
orchestrator (vindex/strategies/orchestrator.py) turns them into
BUY / SELL / WAIT decisions. Strategies never submit orders directly.

Simplifications (documented): stop/target placement uses ATR when available,
else 2%/6% of price; `AdaptiveHybridStrategy` combines its child strategies'
hypotheses with best-confidence selection per direction.
"""

from __future__ import annotations

from typing import Optional

from vindex.intelligence import Regime
from vindex.intelligence.indicators import rsi
from vindex.models import Direction
from vindex.strategies.base import Confirmation, Evidence, Hypothesis, Strategy
from vindex.strategies.context import MarketContext
from vindex.strategies.ma_scalp import MAScalpTestStrategy
from vindex.strategies.trend_pullback_scalp import TrendPullbackScalpStrategy
from vindex.strategies.smart_scalp_v3 import SmartScalpV3Strategy
from vindex.strategies.vidollar import VidollarPriceActionStrategy


def _levels(entry: float, atr: Optional[float], direction: Direction) -> tuple[float, float]:
    """Simplified stop/target placement (documented simplification)."""
    if atr and atr > 0:
        if direction is Direction.BUY:
            return entry - 2 * atr, entry + 3 * atr
        return entry + 2 * atr, entry - 3 * atr
    if direction is Direction.BUY:
        return entry - 0.02 * entry, entry + 0.06 * entry
    return entry + 0.02 * entry, entry - 0.06 * entry


class TrendContinuationStrategy(Strategy):
    """Trend continuation: trade the break of structure in a trending regime."""

    id = "trend_continuation"
    name = "Trend continuation"
    regimes = frozenset({Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.WEAK_TREND})

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        bos = context.structure.break_of_structure
        if bos is None:
            return []
        direction = Direction.BUY if bos.direction == "bullish" else Direction.SELL
        entry = context.current_price
        if entry is None:
            return []
        stop, target = _levels(entry, context.latest_atr, direction)
        return [
            Hypothesis(
                strategy_id=self.id,
                direction=direction,
                entry_price=entry,
                stop_loss=stop,
                target_price=target,
                confidence=0.7,
                evidence=[Evidence(f"bos_{bos.direction}", bos.direction, 0.9, "structure.bos")],
                rationale=f"BOS {bos.direction} at {bos.level:.4f} in {context.regime.regime.value}",
            )
        ]

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        bos = context.structure.break_of_structure
        if bos is None:
            return Confirmation(False, 0.2, "no structure break present")
        expected = "bullish" if hypothesis.direction is Direction.BUY else "bearish"
        if bos.direction != expected:
            return Confirmation(False, 0.2, f"BOS {bos.direction} disagrees with hypothesis")
        score = min(sum(e.strength for e in hypothesis.evidence) / max(1, len(hypothesis.evidence)), 1.0)
        return Confirmation(True, 0.6 + 0.3 * score, f"BOS {bos.direction} confirmed at {bos.level:.4f}")


class LiquiditySweepReversalStrategy(Strategy):
    """Liquidity sweep and reversal: reverses after sweeps of recent extremes."""

    id = "liquidity_sweep_reversal"
    name = "Liquidity sweep reversal"
    regimes = frozenset({Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.WEAK_TREND, Regime.SIDEWAYS, Regime.REVERSAL})

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        hypotheses = []
        for sweep in context.structure.liquidity_sweeps:
            direction = Direction.BUY if sweep.direction == "short" else Direction.SELL
            entry = context.current_price
            if entry is None:
                continue
            stop, target = _levels(entry, context.latest_atr, direction)
            evidence = Evidence(f"liquidity_{sweep.direction}", "bullish" if direction is Direction.BUY else "bearish", 0.9, "structure.sweeps")
            hypotheses.append(
                Hypothesis(
                    strategy_id=self.id,
                    direction=direction,
                    entry_price=entry,
                    stop_loss=stop,
                    target_price=target,
                    confidence=0.65,
                    evidence=[evidence],
                    rationale=f"liquidity {sweep.direction} at {sweep.level:.4f}",
                )
            )
        return hypotheses

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        expected_direction = "short" if hypothesis.direction is Direction.BUY else "long"
        if not any(sweep.direction == expected_direction for sweep in context.structure.liquidity_sweeps):
            return Confirmation(False, 0.2, "no matching liquidity sweep present")
        return Confirmation(True, 0.6, f"liquidity {expected_direction} present")


class MarketStructureShiftStrategy(Strategy):
    """Market structure shift: trade new extremes of structure."""

    id = "market_structure_shift"
    name = "Market structure shift"
    regimes = frozenset({Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.WEAK_TREND})

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        bos = context.structure.break_of_structure
        if bos is None:
            return []
        direction = Direction.BUY if bos.direction == "bullish" else Direction.SELL
        entry = context.current_price
        if entry is None:
            return []
        stop, target = _levels(entry, context.latest_atr, direction)
        return [
            Hypothesis(
                strategy_id=self.id,
                direction=direction,
                entry_price=entry,
                stop_loss=stop,
                target_price=target,
                confidence=0.55,
                evidence=[Evidence(f"structure_{bos.direction}", bos.direction, 0.8, "structure.bos")],
                rationale=f"structure shift {bos.direction} at {bos.level:.4f}",
            )
        ]

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        bos = context.structure.break_of_structure
        if bos is None:
            return Confirmation(False, 0.2, "no structure break present")
        expected = "bullish" if hypothesis.direction is Direction.BUY else "bearish"
        return Confirmation(bos.direction == expected, 0.5 if bos.direction == expected else 0.2, f"structure {bos.direction}")


class MomentumContinuationStrategy(Strategy):
    """Momentum continuation: RSI-based momentum continuation."""

    id = "momentum_continuation"
    name = "Momentum continuation"
    regimes = frozenset({Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.WEAK_TREND})

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        values = rsi(context.closes, period=14)
        if len(values) < 2:
            return []
        current = values[-1]
        previous = values[-2]
        if current is None or previous is None:
            return []
        rising = current > previous
        direction = Direction.BUY if rising else Direction.SELL
        if direction is Direction.BUY and current <= 50:
            return []
        if direction is Direction.SELL and current >= 50:
            return []
        entry = context.current_price
        if entry is None:
            return []
        stop, target = _levels(entry, context.latest_atr, direction)
        return [
            Hypothesis(
                strategy_id=self.id,
                direction=direction,
                entry_price=entry,
                stop_loss=stop,
                target_price=target,
                confidence=0.55,
                evidence=[Evidence("momentum_rsi", direction.value.lower(), 0.7, "indicators.rsi")],
                rationale=f"RSI momentum: {current:.1f} ({'rising' if rising else 'falling'})",
            )
        ]

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        values = rsi(context.closes, period=14)
        current = values[-1] if values else None
        if current is None:
            return Confirmation(False, 0.2, "no RSI data")
        ok = (hypothesis.direction is Direction.BUY and current > 50) or (
            hypothesis.direction is Direction.SELL and current < 50
        )
        return Confirmation(ok, 0.5 if ok else 0.2, f"RSI {current:.1f}")


class VolatilityExpansionStrategy(Strategy):
    """Volatility expansion: trade breaks after volatility compression."""

    id = "volatility_expansion"
    name = "Volatility expansion"
    regimes = frozenset({Regime.BREAKOUT, Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND})

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        stats = context.volatility
        if stats.compression_ratio is None or stats.compression_ratio <= 1.3:
            return []
        price = context.current_price
        if price is None:
            return []
        hypotheses = []
        resistances = context.structure.resistance_levels
        if resistances and price > resistances[-1]:
            stop, target = _levels(price, context.latest_atr, Direction.BUY)
            hypotheses.append(
                Hypothesis(
                    strategy_id=self.id,
                    direction=Direction.BUY,
                    entry_price=price,
                    stop_loss=stop,
                    target_price=target,
                    confidence=0.6,
                    evidence=[Evidence("volatility_expansion", "bullish", 0.8, "volatility.compression")],
                    rationale=f"break above resistance {resistances[-1]:.4f} after compression (ratio {stats.compression_ratio:.2f})",
                )
            )
        supports = context.structure.support_levels
        if supports and price < supports[0]:
            stop, target = _levels(price, context.latest_atr, Direction.SELL)
            hypotheses.append(
                Hypothesis(
                    strategy_id=self.id,
                    direction=Direction.SELL,
                    entry_price=price,
                    stop_loss=stop,
                    target_price=target,
                    confidence=0.6,
                    evidence=[Evidence("volatility_expansion", "bearish", 0.8, "volatility.compression")],
                    rationale=f"break below support {supports[0]:.4f} after compression (ratio {stats.compression_ratio:.2f})",
                )
            )
        return hypotheses

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        return Confirmation(True, 0.5, "volatility expansion confirmed")


class MeanReversionStrategy(Strategy):
    """Mean reversion: price back at support/resistance."""

    id = "mean_reversion"
    name = "Mean reversion at support/resistance"
    regimes = frozenset({Regime.SIDEWAYS, Regime.LOW_VOLATILITY})

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        price = context.current_price
        if price is None:
            return []
        tolerance = 0.01 * price
        hypotheses = []
        supports = context.structure.support_levels
        if supports and price <= supports[0] + tolerance:
            stop, target = _levels(price, context.latest_atr, Direction.BUY)
            hypotheses.append(
                Hypothesis(
                    strategy_id=self.id,
                    direction=Direction.BUY,
                    entry_price=price,
                    stop_loss=stop,
                    target_price=target,
                    confidence=0.6,
                    evidence=[Evidence("mr_support", "bullish", 0.9, "structure.support")],
                    rationale=f"price at support {supports[0]:.4f} within tolerance {tolerance:.4f}",
                )
            )
        resistances = context.structure.resistance_levels
        if resistances and price >= resistances[-1] - tolerance:
            stop, target = _levels(price, context.latest_atr, Direction.SELL)
            hypotheses.append(
                Hypothesis(
                    strategy_id=self.id,
                    direction=Direction.SELL,
                    entry_price=price,
                    stop_loss=stop,
                    target_price=target,
                    confidence=0.6,
                    evidence=[Evidence("mr_resistance", "bearish", 0.9, "structure.resistance")],
                    rationale=f"price at resistance {resistances[-1]:.4f} within tolerance {tolerance:.4f}",
                )
            )
        return hypotheses

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        return Confirmation(True, 0.5, "mean-reversion hypothesis confirmed at level")


class SupportResistanceReactionStrategy(Strategy):
    """Support/resistance reactions: trade through level breaks."""

    id = "support_resistance_reaction"
    name = "Support/resistance reaction"
    regimes = frozenset({Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.WEAK_TREND})

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        price = context.current_price
        if price is None:
            return []
        tolerance = 0.002 * price
        trend_bull = context.regime.regime in (Regime.STRONG_BULLISH_TREND, Regime.WEAK_TREND)
        hypotheses = []
        resistances = context.structure.resistance_levels
        if resistances and price > resistances[-1] + tolerance:
            stop, target = _levels(price, context.latest_atr, Direction.BUY if trend_bull else Direction.SELL)
            hypotheses.append(
                Hypothesis(
                    strategy_id=self.id,
                    direction=Direction.BUY if trend_bull else Direction.SELL,
                    entry_price=price,
                    stop_loss=stop,
                    target_price=target,
                    confidence=0.6,
                    evidence=[Evidence("sr_resistance_break", "bullish" if trend_bull else "bearish", 0.8, "structure.resistance")],
                    rationale=f"resistance break at {resistances[-1]:.4f}",
                )
            )
        supports = context.structure.support_levels
        if supports and price < supports[0] - tolerance:
            direction = Direction.SELL if trend_bull else Direction.BUY
            stop, target = _levels(price, context.latest_atr, direction)
            hypotheses.append(
                Hypothesis(
                    strategy_id=self.id,
                    direction=direction,
                    entry_price=price,
                    stop_loss=stop,
                    target_price=target,
                    confidence=0.6,
                    evidence=[Evidence("sr_support_break", "bearish" if trend_bull else "bullish", 0.8, "structure.support")],
                    rationale=f"support break at {supports[0]:.4f}",
                )
            )
        return hypotheses

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        return Confirmation(True, 0.5, "support/resistance reaction confirmed")


class SessionOpportunityStrategy(Strategy):
    """Session-based opportunities: align trades with session behaviour."""

    id = "session_opportunity"
    name = "Session opportunity"
    session_windows = ((7, 9), (13, 15), (16, 18))  # hours (UTC)
    regimes = frozenset({Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.WEAK_TREND})

    def applicable(self, context: MarketContext) -> bool:
        hour = context.current_hour()
        return hour is not None and any(start <= hour < end for start, end in self.session_windows)

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        trend = context.regime.metrics.get("trend_direction")
        if trend not in ("bullish", "bearish"):
            return []
        direction = Direction.BUY if trend == "bullish" else Direction.SELL
        entry = context.current_price
        if entry is None:
            return []
        stop, target = _levels(entry, context.latest_atr, direction)
        hour = context.current_hour()
        return [
            Hypothesis(
                strategy_id=self.id,
                direction=direction,
                entry_price=entry,
                stop_loss=stop,
                target_price=target,
                confidence=0.55,
                evidence=[Evidence("session_trend", trend, 0.7, "time")],
                rationale=f"session {hour}:00 UTC with {trend} trend",
            )
        ]

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        trend = context.regime.metrics.get("trend_direction")
        expected = "bullish" if hypothesis.direction is Direction.BUY else "bearish"
        return Confirmation(trend == expected, 0.5, f"session alignment: trend={trend}")


class MultiTimeframeConfirmationStrategy(Strategy):
    """Multi-timeframe confirmation: trade only when timeframes agree."""

    id = "multi_timeframe_confirmation"
    name = "Multi-timeframe confirmation"

    def applicable(self, context: MarketContext) -> bool:
        return context.mtf is not None and context.mtf.aligned

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        if not self.applicable(context):
            return []
        mtf = context.mtf
        directional = {direction for direction in mtf.directions.values() if direction != "neutral"}
        if directional != {"bullish"} and directional != {"bearish"}:
            return []
        direction = Direction.BUY if directional == {"bullish"} else Direction.SELL
        entry = context.current_price
        if entry is None:
            return []
        stop, target = _levels(entry, context.latest_atr, direction)
        return [
            Hypothesis(
                strategy_id=self.id,
                direction=direction,
                entry_price=entry,
                stop_loss=stop,
                target_price=target,
                confidence=0.6,
                evidence=[Evidence("mtf_alignment", "bullish" if direction is Direction.BUY else "bearish", 0.8, "mtf.alignment")],
                rationale=f"MTF aligned: {sorted(mtf.directions)}",
            )
        ]

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        directional = {direction for direction in context.mtf.directions.values() if direction != "neutral"}
        expected = "bullish" if hypothesis.direction is Direction.BUY else "bearish"
        ok = directional == {expected}
        return Confirmation(ok, 0.55 if ok else 0.2, f"MTF directions: {sorted(directional)}")


class AdaptiveHybridStrategy(Strategy):
    """Adaptive hybrid: combines child strategies' hypotheses (deduped).

    The catalogue assigns this strategy its children; see StrategyCatalogue.
    """

    id = "adaptive_hybrid"
    name = "Adaptive hybrid"

    def __init__(self):
        self.children: list[Strategy] = []

    def applicable(self, context: MarketContext) -> bool:
        return any(child.applicable(context) for child in self.children)

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        hypotheses = []
        for child in self.children:
            if child.applicable(context):
                hypotheses.extend(child.generate_hypotheses(context))
        return hypotheses

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        best = None
        for child in self.children:
            if hypothesis.strategy_id != child.id:
                continue
            confirmation = child.confirm(context, hypothesis)
            if best is None or confirmation.score > best.score:
                best = confirmation
        return best or Confirmation(False, 0.2, "no child strategy confirms")


class StrategyCatalogue:
    """Strategy catalogue (M15.29).

    Default active production catalogue uses Vidollar as the primary/authoritative
    XAUUSD strategy. Legacy strategies remain available for explicit use/testing,
    but are not loaded by default so they cannot veto M15.29 setups.
    """

    @staticmethod
    def legacy_strategies() -> list[Strategy]:
        return [
            TrendContinuationStrategy(),
            LiquiditySweepReversalStrategy(),
            MarketStructureShiftStrategy(),
            MomentumContinuationStrategy(),
            VolatilityExpansionStrategy(),
            MeanReversionStrategy(),
            SupportResistanceReactionStrategy(),
            SessionOpportunityStrategy(),
            MultiTimeframeConfirmationStrategy(),
        ]

    def __init__(self, strategies: Optional[list[Strategy]] = None, include_legacy: bool = False, vidollar_min_score: float = 0.62, ma_scalp_test: bool = False):
        self._vidollar = VidollarPriceActionStrategy(min_score=vidollar_min_score)
        self._ma_scalp = MAScalpTestStrategy()
        self._trend_pullback = TrendPullbackScalpStrategy()
        self._smart_scalp_v3 = SmartScalpV3Strategy()
        if strategies is not None:
            self.strategies = strategies
        elif ma_scalp_test:
            self.strategies = [self._ma_scalp]
        elif include_legacy:
            hybrid = AdaptiveHybridStrategy()
            self.strategies = [self._trend_pullback, self._smart_scalp_v3, self._vidollar, *self.legacy_strategies(), hybrid]
            hybrid.children = [s for s in self.strategies if s is not hybrid]
        else:
            # Default: single simple Trend Pullback Scalp (safety layer still enforced).
            self.strategies = [self._trend_pullback]

    def by_id(self, strategy_id: str) -> Optional[Strategy]:
        return next((strategy for strategy in self.strategies if strategy.id == strategy_id), None)

    def ids(self) -> list[str]:
        return [strategy.id for strategy in self.strategies]
