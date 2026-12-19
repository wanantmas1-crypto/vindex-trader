"""Trend Pullback Scalp (XAUUSD, DEMO) - single simple strategy.

M5 direction: EMA20>EMA50 and close>EMA50 = BUY bias, mirror SELL, else NO_BIAS.
M1 trigger: pullback to EMA20 and bullish close back above (last 3 closed bars),
fallback breakout of previous bar high/low after 10 bars without pullback.
SL = max(1.2*ATR14(M1), 5-bar swing) + spread buffer. TP1=1R/3*cost, TP2=1.5R, runner trail.
One reason code per bar. Safety layer remains mandatory.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from vindex.intelligence.indicators import atr, ema
from vindex.models import Direction
from vindex.strategies.base import Confirmation, Evidence, Hypothesis, Strategy
from vindex.strategies.context import MarketContext


@dataclass
class Bias:
    direction: Optional[Direction]
    reason: str
    ema20: float = 0.0
    ema50: float = 0.0
    atr_m5: float = 0.0


class TrendPullbackScalpStrategy(Strategy):
    id = "trend_pullback_scalp"
    name = "Trend Pullback Scalp (M5 bias, M1 pullback/breakout)"
    regimes = frozenset()  # no regime veto

    def __init__(self):
        self.last_entry_bar_ts: dict[str, datetime] = {}

    @staticmethod
    def _ema_vals(closes, period):
        v = ema(closes, period)
        if not v or v[-1] is None:
            return None
        return v

    def detect_bias(self, m5_closes: list[float], m5_highs: list[float], m5_lows: list[float]) -> Bias:
        e20 = self._ema_vals(m5_closes, 20)
        e50 = self._ema_vals(m5_closes, 50)
        if not e20 or not e50 or len(m5_closes) < 55:
            return Bias(None, "NO_BIAS")
        c = m5_closes[-1]
        a20, a50 = float(e20[-1]), float(e50[-1])
        atr_vals = atr(m5_highs, m5_lows, m5_closes, 14)
        atr_m5 = float(atr_vals[-1]) if atr_vals and atr_vals[-1] is not None else 0.0
        if a20 > a50 and c > a50:
            return Bias(Direction.BUY, "BIAS_BUY", a20, a50, atr_m5)
        if a20 < a50 and c < a50:
            return Bias(Direction.SELL, "BIAS_SELL", a20, a50, atr_m5)
        return Bias(None, "NO_BIAS", a20, a50, atr_m5)

    @staticmethod
    def _is_bullish(c):
        return c.close > c.open
    @staticmethod
    def _is_bearish(c):
        return c.close < c.open

    def find_trigger(self, m1_candles: list, bias: Direction, ema20_m1: list, atr_m1: float) -> tuple[bool, str, Optional[object]]:
        if len(m1_candles) < 12 or not ema20_m1 or ema20_m1[-1] is None:
            return False, "NO_TRIGGER", None
        last3 = m1_candles[-3:]
        latest = m1_candles[-1]
        e20_latest = float(ema20_m1[-1])
        # pullback trigger in last 3 closed bars
        if bias == Direction.BUY:
            touched = any((c.low <= float(ema20_m1[-(len(last3)-i)]) if len(ema20_m1) >= (len(last3)-i) and ema20_m1[-(len(last3)-i)] is not None else False) for i,c in enumerate(last3))
            # simpler: touched ema20 in last 3 bars using corresponding ema20 values
            touched = False
            for i in range(3):
                idx = -3 + i
                eidx = -3 + i
                if abs(idx) <= len(m1_candles) and abs(eidx) <= len(ema20_m1) and ema20_m1[eidx] is not None:
                    if m1_candles[idx].low <= float(ema20_m1[eidx]):
                        touched = True
            if touched and latest.close > e20_latest and self._is_bullish(latest):
                return True, "PULLBACK", latest
        else:
            touched = False
            for i in range(3):
                idx = -3 + i; eidx = -3 + i
                if abs(idx) <= len(m1_candles) and abs(eidx) <= len(ema20_m1) and ema20_m1[eidx] is not None:
                    if m1_candles[idx].high >= float(ema20_m1[eidx]):
                        touched = True
            if touched and latest.close < e20_latest and self._is_bearish(latest):
                return True, "PULLBACK", latest

        # fallback: no pullback for 10 closed bars, breakout of previous bar high/low
        look = m1_candles[-11:-1] if len(m1_candles) >= 12 else m1_candles[:-1]
        no_pullback = True
        for i, c in enumerate(look[-10:]):
            eidx = -(len(m1_candles)-1-i-(len(m1_candles)-len(look)))  # rough; simplify
        # simpler fallback check
        recent = m1_candles[-11:-1]
        if len(recent) >= 10:
            pb = False
            for j, c in enumerate(recent[-10:]):
                ei = -2 - (9-j)
                if abs(ei) <= len(ema20_m1) and ema20_m1[ei] is not None:
                    ev = float(ema20_m1[ei])
                    if bias == Direction.BUY and c.low <= ev: pb = True
                    if bias == Direction.SELL and c.high >= ev: pb = True
            if not pb:
                prev = m1_candles[-2]
                if bias == Direction.BUY and latest.close > prev.high and self._is_bullish(latest):
                    return True, "BREAKOUT_FALLBACK", latest
                if bias == Direction.SELL and latest.close < prev.low and self._is_bearish(latest):
                    return True, "BREAKOUT_FALLBACK", latest
        return False, "NO_TRIGGER", None

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        # Context should provide M1 candles in context.candles and M5 in context.details/mtf if wired.
        # For standalone use, use context.candles as M1 and require context.details['m5_candles'].
        m1 = context.candles or []
        m5 = (context.details or {}).get("m5_candles") or []
        if len(m1) < 60 or len(m5) < 55:
            return []
        m5_closes = [c.close for c in m5]
        m5_highs = [c.high for c in m5]
        m5_lows = [c.low for c in m5]
        bias = self.detect_bias(m5_closes, m5_highs, m5_lows)
        if bias.direction is None:
            return []
        m1_closes = [c.close for c in m1]
        m1_highs = [c.high for c in m1]
        m1_lows = [c.low for c in m1]
        e20 = self._ema_vals(m1_closes, 20)
        atr_vals = atr(m1_highs, m1_lows, m1_closes, 14)
        atr_m1 = float(atr_vals[-1]) if atr_vals and atr_vals[-1] is not None else 0.0
        if atr_m1 <= 0:
            return []
        ok, trigger_type, trig_bar = self.find_trigger(m1, bias.direction, e20 or [], atr_m1)
        if not ok or trig_bar is None:
            return []
        price = context.current_price or m1[-1].close
        spread = float((context.details or {}).get("spread", 0.0) or 0.0)
        # SL: max(1.2*ATR14(M1), 5-bar swing) + spread buffer
        last5 = m1[-5:]
        if bias.direction == Direction.BUY:
            swing = min(c.low for c in last5)
            sl = min(price - 1.2 * atr_m1, swing) - spread
            tp1 = price + max(1.0 * (price - sl), spread * 3)
        else:
            swing = max(c.high for c in last5)
            sl = max(price + 1.2 * atr_m1, swing) + spread
            tp1 = price - max(1.0 * (sl - price), spread * 3)
        # normalize basic side
        if bias.direction == Direction.BUY and not (sl < price < tp1): return []
        if bias.direction == Direction.SELL and not (tp1 < price < sl): return []
        conf = 0.65
        return [Hypothesis(
            strategy_id=self.id,
            direction=bias.direction,
            entry_price=price,
            stop_loss=sl,
            target_price=tp1,
            confidence=conf,
            evidence=[Evidence("m5_bias", bias.direction.value.lower(), 0.8, "ema20/50"), Evidence("m1_trigger", trigger_type.lower(), 0.8, "ema20_pullback")],
            rationale=f"TrendPullbackScalp {bias.direction.value} {trigger_type} atr={atr_m1:.2f}",
        )]

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        # No confirmation stacking; just ensure SL/TP valid
        if hypothesis.stop_loss is None or hypothesis.target_price is None or hypothesis.entry_price is None:
            return Confirmation(False, 0.0, "invalid_sl_tp")
        if hypothesis.direction == Direction.BUY and not (hypothesis.stop_loss < hypothesis.entry_price < hypothesis.target_price):
            return Confirmation(False, 0.0, "invalid_geometry")
        if hypothesis.direction == Direction.SELL and not (hypothesis.target_price < hypothesis.entry_price < hypothesis.stop_loss):
            return Confirmation(False, 0.0, "invalid_geometry")
        return Confirmation(True, 0.65, "trigger_confirmed")
