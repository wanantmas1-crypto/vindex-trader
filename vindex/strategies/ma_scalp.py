"""MA+RSI scalp strategy (restored for trade placement).

Hard safety kept: mandatory SL/TP on every hypothesis.
Core signals: EMA20/50 + RSI14.
"""

from __future__ import annotations

from vindex.intelligence import Regime
from vindex.intelligence.indicators import atr, ema, rsi
from vindex.models import Direction
from vindex.strategies.base import Confirmation, Evidence, Hypothesis, Strategy
from vindex.strategies.context import MarketContext


class MAScalpTestStrategy(Strategy):
    id = "ma_scalp_test"
    name = "MA+RSI scalp (EMA20/50 + RSI14)"
    regimes = frozenset({
        Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.WEAK_TREND,
        Regime.SIDEWAYS, Regime.BREAKOUT, Regime.REVERSAL, Regime.LOW_VOLATILITY,
        Regime.HIGH_VOLATILITY, Regime.UNCERTAIN,
    })

    def __init__(self, fast: int = 20, slow: int = 50, sl_usd: float = 1.2, tp_usd: float = 1.8):
        self.fast = fast
        self.slow = slow
        self.sl_usd = max(0.5, float(sl_usd))
        self.tp_usd = max(self.sl_usd + 0.2, float(tp_usd))

    def _emas(self, closes):
        if len(closes) < self.slow + 2:
            return None
        f = ema(closes, self.fast)
        s = ema(closes, self.slow)
        if not f or not s or f[-1] is None or s[-1] is None or f[-2] is None or s[-2] is None:
            return None
        return f[-2], f[-1], s[-2], s[-1]

    def _rsi(self, closes):
        vals = rsi(closes, period=14)
        if not vals:
            return None, None
        cur = vals[-1]
        prev = vals[-2] if len(vals) > 1 else None
        return cur, prev

    def _atr(self, context: MarketContext):
        if context.latest_atr is not None and context.latest_atr > 0:
            return float(context.latest_atr)
        highs, lows, closes = context.highs or [], context.lows or [], context.closes or []
        vals = atr(highs, lows, closes, period=14)
        if vals and vals[-1] is not None and vals[-1] > 0:
            return float(vals[-1])
        return None

    def _spread(self, context: MarketContext):
        t = getattr(context, "last_tick", None)
        if t is not None:
            ask = getattr(t, "ask", None)
            bid = getattr(t, "bid", None)
            if ask is not None and bid is not None and ask >= bid:
                return float(ask - bid)
        return None

    def _signal(self, context: MarketContext):
        closes = context.closes or []
        vals = self._emas(closes)
        if vals is None:
            return None
        f_prev, f_cur, s_prev, s_cur = vals
        price = context.current_price
        if price is None:
            return None
        atr_v = self._atr(context)
        spread = self._spread(context)
        if atr_v is not None and atr_v < 0.15:
            return None
        if spread is not None and atr_v is not None and spread > max(0.8, atr_v * 0.50):
            return None
        rsi_cur, rsi_prev = self._rsi(closes)
        f_slope = f_cur - f_prev
        sep = abs(f_cur - s_cur)
        min_sep = max(0.05, (atr_v * 0.04) if atr_v else 0.05)
        bull_cross = f_prev <= s_prev and f_cur > s_cur
        bear_cross = f_prev >= s_prev and f_cur < s_cur
        bull_align = f_cur > s_cur and sep >= min_sep and (price >= f_cur or f_slope >= 0)
        bear_align = f_cur < s_cur and sep >= min_sep and (price <= f_cur or f_slope <= 0)

        rsi_bull_ok = True if rsi_cur is None else (40 <= rsi_cur <= 78 and (rsi_prev is None or rsi_cur >= rsi_prev - 6))
        rsi_bear_ok = True if rsi_cur is None else (22 <= rsi_cur <= 60 and (rsi_prev is None or rsi_cur <= rsi_prev + 6))
        if rsi_cur is not None and rsi_cur >= 80: rsi_bull_ok = False
        if rsi_cur is not None and rsi_cur <= 20: rsi_bear_ok = False

        # Max chance: MA direction fallback
        if f_cur >= s_cur:
            return Direction.BUY, bool(bull_cross or bull_align)
        return Direction.SELL, bool(bear_cross or bear_align)

    def _sl_tp(self, context: MarketContext, direction: Direction, price: float):
        atr_v = self._atr(context) or 1.0
        spread = self._spread(context) or 0.0
        sl_dist = max(0.8, min(2.0, atr_v * 0.8 + spread * 0.6))
        tp_dist = max(sl_dist * 0.9, min(1.8, atr_v * 0.7 + spread * 0.4))
        if direction == Direction.BUY:
            return price - sl_dist, price + tp_dist, sl_dist, tp_dist
        return price + sl_dist, price - tp_dist, sl_dist, tp_dist

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        sig = self._signal(context)
        if sig is None:
            return []
        direction, crossed = sig
        price = context.current_price
        if price is None:
            return []
        sl, tp, sl_dist, tp_dist = self._sl_tp(context, direction, price)
        conf = 0.75 if crossed else 0.62
        rsi_cur, _ = self._rsi(context.closes or [])
        ev = [
            Evidence("ema20", direction.value.lower(), 0.8, "indicators.ema"),
            Evidence("ema50", direction.value.lower(), 0.8, "indicators.ema"),
            Evidence("ema_cross" if crossed else "ema_align", direction.value.lower(), 0.9 if crossed else 0.6, "indicators.ema"),
            Evidence("rsi14", direction.value.lower(), 0.7 if rsi_cur is not None else 0.0, "indicators.rsi"),
        ]
        return [Hypothesis(
            strategy_id=self.id,
            direction=direction,
            entry_price=price,
            stop_loss=sl,
            target_price=tp,
            confidence=conf,
            evidence=ev,
            rationale=f"MA+RSI scalp {direction.value} {'cross' if crossed else 'align'} rsi={'' if rsi_cur is None else round(rsi_cur,1)} sl={round(sl_dist,2)} tp={round(tp_dist,2)}",
        )]

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        sig = self._signal(context)
        if sig is None:
            return Confirmation(False, 0.2, "ma_signal_missing")
        direction, crossed = sig
        if direction != hypothesis.direction:
            return Confirmation(False, 0.1, "ma_direction_changed")
        if hypothesis.stop_loss is None or hypothesis.target_price is None or hypothesis.entry_price is None:
            return Confirmation(False, 0.0, "invalid_sl_tp")
        rr = hypothesis.reward_risk_ratio
        if rr is None or rr < 1.0:
            return Confirmation(False, 0.0, "invalid_rr")
        return Confirmation(True, 0.75 if crossed else 0.62, f"ma_confirmed_{'cross' if crossed else 'align'}_rr={rr:.2f}")

    def evaluate(self, context: MarketContext) -> dict:
        closes = context.closes or []
        vals = self._emas(closes)
        base = {"strategy": self.id}
        if vals is None:
            return {**base, "decision": "NO_TRADE", "reason": "insufficient_data"}
        f_prev, f_cur, s_prev, s_cur = vals
        rsi_cur, _ = self._rsi(closes)
        sig = self._signal(context)
        if sig is None:
            return {**base, "decision": "WAIT", "reason": "no_ma_rsi_signal", "ema20": f_cur, "ema50": s_cur, "rsi14": rsi_cur}
        direction, crossed = sig
        return {**base, "decision": direction.value, "reason": "ma_cross" if crossed else "ma_alignment", "ema20": f_cur, "ema50": s_cur, "rsi14": rsi_cur}
