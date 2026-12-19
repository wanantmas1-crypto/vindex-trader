"""Adaptive gold scalping strategies (M15.7).

These are hypothesis generators only; they never submit orders. They use
short-term, cost-aware risk/reward ratios and adaptive thresholds so higher
timeframes provide context without being mandatory confirmation.
"""

from __future__ import annotations

from vindex.intelligence import macd, atr, Regime
from vindex.intelligence.indicators import ema
from vindex.intelligence.indicators import rsi
from vindex.models import Direction
from vindex.strategies.base import Confirmation, Evidence, Hypothesis, Strategy
from vindex.strategies.context import MarketContext


def _levels_scalp(entry: float, risk: float, direction: Direction) -> tuple[float, float]:
    """Cost-aware stop/target for a short-term reel: 1.5x risk stop, 2x risk target."""
    if direction is Direction.BUY:
        return entry - 1.5 * risk, entry + 2.0 * risk
    return entry + 1.5 * risk, entry - 2.0 * risk


class GoldScalpMomentumStrategy(Strategy):
    """Momentum scalp using MACD histogram + RSI acceleration."""

    id = "gold_scalp_momentum"
    name = "Gold momentum scalp"
    regimes = frozenset({Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.WEAK_TREND, Regime.BREAKOUT})

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        if not context.candles or len(context.candles) < 40:
            return []
        closes = [c.close for c in context.candles]
        highs = [c.high for c in context.candles]
        lows = [c.low for c in context.candles]
        macd_line, signal_line, hist = macd(closes, 12, 26, 9)
        if len(hist) < 3 or hist[-1] is None or hist[-2] is None:
            return []
        hist_slope = hist[-1] - hist[-2]
        atr_vals = atr(highs, lows, closes, 14)
        atr_value = atr_vals[-1] if atr_vals and atr_vals[-1] is not None else 0.0
        if atr_value <= 0:
            return []
        price = context.current_price
        if price is None:
            return []
        direction = Direction.BUY if hist_slope > 0 and hist[-1] > 0 else Direction.SELL
        risk = 2 * atr_value
        stop, target = _levels_scalp(price, risk, direction)
        # Scalping requires positive expected net after costs: target > stop.
        if (target - price) <= (price - stop):
            return []
        return [
            Hypothesis(
                strategy_id=self.id,
                direction=direction,
                entry_price=price,
                stop_loss=stop,
                target_price=target,
                confidence=0.65 if hist_slope > 0 else 0.6,
                evidence=[
                    Evidence("macd_hist_slope", "bullish" if direction is Direction.BUY else "bearish", 0.8, "macd.histogram"),
                    Evidence("atr_volatility", direction.value.lower(), 0.6, "volatility.atr"),
                ],
                rationale=f"macd hist slope={hist_slope:.4f} at ATR={atr_value:.4f}",
            )
        ]

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        closes = [c.close for c in context.candles]
        macd_line, _signal, hist = macd(closes, 12, 26, 9)
        if not hist or hist[-1] is None:
            return Confirmation(False, 0.2, "no macd history")
        ok = (hypothesis.direction is Direction.BUY and hist[-1] > 0) or (
            hypothesis.direction is Direction.SELL and hist[-1] < 0
        )
        return Confirmation(ok, 0.6 if ok else 0.2, f"macd hist {hist[-1]:.4f}")


class GoldScalpPullbackStrategy(Strategy):
    """EMA-pullback scalp on H1/H4 contexts with M5-style risk ratios."""

    id = "gold_scalp_pullback"
    name = "Gold pullback scalp"
    regimes = frozenset({Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.WEAK_TREND, Regime.SIDEWAYS})

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        if not context.candles or len(context.candles) < 120:
            return []
        closes = [c.close for c in context.candles]
        ema50 = ema(closes, 50)[-1]
        if ema50 is None:
            return []
        rsi_values = rsi(closes, 14)
        rsi_value = rsi_values[-1] if rsi_values and rsi_values[-1] is not None else None
        atr_vals = atr([c.high for c in context.candles], [c.low for c in context.candles], closes, 14)
        atr_value = atr_vals[-1] if atr_vals and atr_vals[-1] is not None else 0.0
        if atr_value <= 0:
            return []
        price = context.current_price
        if price is None:
            return []
        hysteresis = 1.0 * atr_value
        hypotheses = []
        if price < ema50 and rsi_value is not None and rsi_value < 60:
            hypotheses.append(
                Hypothesis(
                    strategy_id=self.id, direction=Direction.BUY, entry_price=price,
                    stop_loss=max(ema50 - hysteresis, price - 1.5 * atr_value),
                    target_price=ema50 + 1.5 * atr_value, confidence=0.65,
                    evidence=[Evidence("ema50_pullback", "bullish", 0.7, "indicators.ema")],
                    rationale=f"pullback to EMA50 ({ema50:.4f}) with RSI {rsi_value:.1f}",
                )
            )
        if price > ema50 and rsi_value is not None and rsi_value > 40:
            hypotheses.append(
                Hypothesis(
                    strategy_id=self.id, direction=Direction.SELL, entry_price=price,
                    stop_loss=min(ema50 + hysteresis, price + 1.5 * atr_value),
                    target_price=ema50 - 1.5 * atr_value, confidence=0.65,
                    evidence=[Evidence("ema50_rally", "bearish", 0.7, "indicators.ema")],
                    rationale=f"rally to EMA50 ({ema50:.4f}) with RSI {rsi_value:.1f}",
                )
            )
        return hypotheses

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        closes = [c.close for c in context.candles]
        ema50 = ema(closes, 50)[-1]
        ok = (hypothesis.direction is Direction.BUY and ema50 is not None and context.current_price <= ema50) or (
            hypothesis.direction is Direction.SELL and ema50 is not None and context.current_price >= ema50
        )
        return Confirmation(ok, 0.55 if ok else 0.2, "price on/above EMA50 for targeted direction")


class GoldScalpBreakoutRetestStrategy(Strategy):
    """Breakout-retest scalp: break level, wait for retest in next candle."""

    id = "gold_scalp_breakout_retest"
    name = "Gold breakout retest"
    regimes = frozenset({Regime.BREAKOUT, Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.WEAK_TREND})

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        if not context.candles or len(context.candles) < 50:
            return []
        resistances = context.structure.resistance_levels
        supports = context.structure.support_levels
        price = context.current_price
        if price is None or not context.candles:
            return []
        atr_vals = atr([c.high for c in context.candles], [c.low for c in context.candles], [c.close for c in context.candles], 14)
        atr_value = atr_vals[-1] if atr_vals and atr_vals[-1] is not None else 0.0
        if atr_value <= 0:
            return []
        hypotheses = []
        if resistances:
            level = resistances[-1]
            # Retest after breakout: current price is slightly above resistance.
            # Allow retest within 0.5% of resistance level for M1/M5, 0.75% for M15+
            retest_zone_pct = 0.005 if context.timeframe in ("M1", "M5") else 0.0075
            if 0 < (price - level) / max(level, 1e-6) < retest_zone_pct:
                stop = level - atr_value
                target = level + 2 * atr_value
                hypotheses.append(
                    Hypothesis(
                        strategy_id=self.id, direction=Direction.BUY, entry_price=price,
                        stop_loss=stop, target_price=target, confidence=0.7,
                        evidence=[Evidence("breakout_retest", "bullish", 0.9, "structure.resistance")],
                        rationale=f"breakout above resistance {level:.4f} in retest zone",
                    )
                )
        if supports:
            level = supports[0]
            # Retest after breakdown: current price is slightly below support.
            retest_zone_pct = 0.005 if context.timeframe in ("M1", "M5") else 0.0075
            if 0 < (level - price) / max(level, 1e-6) < retest_zone_pct:
                stop = level + atr_value
                target = level - 2 * atr_value
                hypotheses.append(
                    Hypothesis(
                        strategy_id=self.id, direction=Direction.SELL, entry_price=price,
                        stop_loss=stop, target_price=target, confidence=0.7,
                        evidence=[Evidence("support_break_retest", "bearish", 0.9, "structure.support")],
                        rationale=f"breakdown below support {level:.4f} in retest zone",
                    )
                )
        return hypotheses

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        level = (context.structure.resistance_levels[-1] if hypothesis.direction is Direction.BUY
                 else context.structure.support_levels[0] if context.structure.support_levels else None)
        if level is None or context.current_price is None:
            return Confirmation(False, 0.2, "no breakout level")
        price = context.current_price
        if hypothesis.direction is Direction.BUY:
            ok = price > level
        else:
            ok = price < level
        return Confirmation(ok, 0.6 if ok else 0.2, "retest of breakout level confirmed" if ok else "no retest yet")
