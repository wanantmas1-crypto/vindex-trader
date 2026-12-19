"""M15.29 Vidollar-inspired XAUUSD breakout-retest strategy (authoritative spec).

Implements the supplied M15.29 strategy specification. This is the primary
authoritative strategy logic for XAUUSD in the autonomous DEMO pipeline.
Other modules may provide supporting data, but must not veto a valid signal
under this specification except stated strategy conditions or protected
execution/risk rules.

The strategy is market-structure driven: support/resistance, breakout,
retest, confirmation, weighted scoring, and structure-based SL/TP.
No random/fixed-indicator-only entries. Missed trade > unconfirmed entry.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from vindex.intelligence import Regime
from vindex.intelligence.indicators import ema
from vindex.models import Direction
from vindex.strategies.base import Confirmation, Evidence, Hypothesis, Strategy
from vindex.strategies.context import MarketContext


@dataclass
class SetupScore:
    total: float
    components: dict
    threshold: float
    passed: bool
    decision: str  # BUY/SELL/WAIT/NO_TRADE
    reason: str


def _atr(context: MarketContext) -> float:
    v = getattr(context, "latest_atr", None)
    try:
        return float(v) if v and float(v) > 0 else 0.0
    except Exception:
        return 0.0


def _ema_context(candles):
    """M15.37: EMA20/50 supporting evidence (not a veto)."""
    closes = [c.close for c in candles] if candles else []
    if len(closes) < 50:
        return {"ema20": None, "ema50": None, "alignment": "unknown", "supporting_buy": 0.0, "supporting_sell": 0.0}
    e20s = ema(closes, 20)
    e50s = ema(closes, 50)
    e20 = e20s[-1] if e20s else None
    e50 = e50s[-1] if e50s else None
    e20_prev = e20s[-2] if len(e20s) > 1 else None
    e50_prev = e50s[-2] if len(e50s) > 1 else None
    if e20 is None or e50 is None:
        return {"ema20": e20, "ema50": e50, "alignment": "unknown", "supporting_buy": 0.0, "supporting_sell": 0.0}
    slope20 = (e20 - e20_prev) if e20_prev is not None else 0.0
    slope50 = (e50 - e50_prev) if e50_prev is not None else 0.0
    price = closes[-1]
    buy = 0.0; sell = 0.0
    if e20 > e50: buy += 0.04
    if e20 < e50: sell += 0.04
    if price >= e20 and slope20 >= 0: buy += 0.03
    if price <= e20 and slope20 <= 0: sell += 0.03
    if price >= e50 and slope50 >= 0: buy += 0.03
    if price <= e50 and slope50 <= 0: sell += 0.03
    alignment = "bullish" if e20 > e50 else "bearish" if e20 < e50 else "neutral"
    return {
        "ema20": e20, "ema50": e50, "ema20_slope": slope20, "ema50_slope": slope50,
        "alignment": alignment, "distance_20_50": abs(e20-e50),
        "price_distance_ema20": price - e20, "price_distance_ema50": price - e50,
        "supporting_buy": buy, "supporting_sell": sell,
    }


def _swings(candles, lookback: int = 3):
    highs, lows = [], []
    for i in range(lookback, len(candles) - lookback):
        h = candles[i].high
        l = candles[i].low
        if all(h >= candles[i - j].high and h >= candles[i + j].high for j in range(1, lookback + 1)):
            highs.append((i, h))
        if all(l <= candles[i - j].low and l <= candles[i + j].low for j in range(1, lookback + 1)):
            lows.append((i, l))
    return highs, lows


def _market_structure(candles):
    highs, lows = _swings(candles, lookback=2)
    hh = len(highs) >= 2 and highs[-1][1] > highs[-2][1]
    hl = len(lows) >= 2 and lows[-1][1] > lows[-2][1]
    lh = len(highs) >= 2 and highs[-1][1] < highs[-2][1]
    ll = len(lows) >= 2 and lows[-1][1] < lows[-2][1]
    if hh and hl:
        return "BULLISH", {"HH": hh, "HL": hl, "LH": lh, "LL": ll}
    if lh and ll:
        return "BEARISH", {"HH": hh, "HL": hl, "LH": lh, "LL": ll}
    return "RANGE", {"HH": hh, "HL": hl, "LH": lh, "LL": ll}


def _sr_zones(candles, atr_value: float):
    highs, lows = _swings(candles, lookback=2)
    tol = max(atr_value * 0.5, (candles[-1].close * 0.001 if candles else 0.1))
    res, sup = [], []
    for _, p in highs[-12:]:
        if not any(abs(p - x) <= tol for x in res):
            res.append(p)
    for _, p in lows[-12:]:
        if not any(abs(p - x) <= tol for x in sup):
            sup.append(p)
    res.sort(); sup.sort()
    return sup, res


def _breakout_retest(candles, zone: float, direction: Direction, atr_value: float):
    if len(candles) < 6:
        return False, False, 0.0
    recent = candles[-6:]
    closes = [c.close for c in recent]
    tol = max(atr_value * 0.1, zone * 0.0003)
    if direction == Direction.BUY:
        broke = any(c.close > zone + tol and c.open <= zone + tol for c in recent[-4:-1])
        retest = broke and any(abs(c.low - zone) <= max(atr_value * 0.4, zone * 0.001) and c.close >= zone - tol for c in recent[-2:])
        strength = max(0.0, min(1.0, (closes[-2] - zone) / max(atr_value, 1e-9)))
        return broke, retest, strength
    broke = any(c.close < zone - tol and c.open >= zone - tol for c in recent[-4:-1])
    retest = broke and any(abs(c.high - zone) <= max(atr_value * 0.4, zone * 0.001) and c.close <= zone + tol for c in recent[-2:])
    strength = max(0.0, min(1.0, (zone - closes[-2]) / max(atr_value, 1e-9)))
    return broke, retest, strength


def _confirmation_candle(candles, direction: Direction):
    if len(candles) < 2:
        return False, "no_candle"
    c = candles[-1]
    body = abs(c.close - c.open)
    rng = max(c.high - c.low, 1e-9)
    bullish = c.close > c.open
    bearish = c.close < c.open
    engulf = False
    p = candles[-2]
    if direction == Direction.BUY:
        engulf = bullish and c.close >= max(p.open, p.close) and c.open <= min(p.open, p.close)
        reject = (c.close - c.low) / rng >= 0.55 and bullish
        return (engulf or reject), ("engulfing" if engulf else "rejection" if reject else "none")
    engulf = bearish and c.close <= min(p.open, p.close) and c.open >= max(p.open, p.close)
    reject = (c.high - c.close) / rng >= 0.55 and bearish
    return (engulf or reject), ("engulfing" if engulf else "rejection" if reject else "none")


def _false_breakout(candles, zone: float, direction: Direction, atr_value: float):
    if len(candles) < 3:
        return False
    c = candles[-1]
    tol = max(atr_value * 0.1, zone * 0.0003)
    if direction == Direction.BUY:
        return c.high > zone + tol and c.close < zone  # broke up but closed back inside
    return c.low < zone - tol and c.close > zone


class VidollarPriceActionStrategy(Strategy):
    """M15.37 Vidollar-only XAUUSD strategy with EMA20/50 supporting evidence."""

    id = "vidollar_price_action"
    name = "Vidollar price action + EMA20/50 (M15.37)"
    regimes = frozenset({
        Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.WEAK_TREND,
        Regime.SIDEWAYS, Regime.BREAKOUT, Regime.REVERSAL, Regime.LOW_VOLATILITY,
        Regime.HIGH_VOLATILITY, Regime.UNCERTAIN,
    })

    def __init__(self, min_score: float = 0.62):
        self.min_score = float(min_score)

    def score_setup(self, context: MarketContext, direction: Direction, zone: float) -> SetupScore:
        candles = context.candles or []
        price = context.current_price
        atr_value = _atr(context)
        structure_state, flags = _market_structure(candles) if candles else ("RANGE", {})
        regime = context.regime.regime if context.regime else Regime.UNCERTAIN
        broke, retest, strength = _breakout_retest(candles, zone, direction, atr_value)
        confirmed, conf_type = _confirmation_candle(candles, direction)
        false_brk = _false_breakout(candles, zone, direction, atr_value)

        htf_ok = (direction == Direction.BUY and structure_state in ("BULLISH", "RANGE")) or (direction == Direction.SELL and structure_state in ("BEARISH", "RANGE"))
        if regime in (Regime.STRONG_BULLISH_TREND,) and direction == Direction.SELL:
            htf_ok = False
        if regime in (Regime.STRONG_BEARISH_TREND,) and direction == Direction.BUY:
            htf_ok = False

        ema_ctx = _ema_context(candles)
        ema_support = ema_ctx["supporting_buy"] if direction == Direction.BUY else ema_ctx["supporting_sell"]

        components = {
            "htf_alignment": 0.15 if htf_ok else 0.0,
            "market_structure": 0.12 if (direction == Direction.BUY and structure_state == "BULLISH") or (direction == Direction.SELL and structure_state == "BEARISH") or structure_state == "RANGE" else 0.04,
            "sr_quality": 0.10 if zone else 0.0,
            "breakout_strength": 0.12 * max(0.0, min(1.0, strength)),
            "retest_quality": 0.16 if retest else 0.0,
            "candle_confirmation": 0.11 if confirmed else 0.0,
            "momentum": 0.05 if broke else 0.0,
            "volatility_suitability": 0.04 if atr_value > 0 else 0.02,
            "rr_available": 0.05,
            "execution_conditions": 0.03,
            "ema20_50_support": float(ema_support),  # M15.37 supporting evidence, not veto
        }
        total = sum(components.values())
        if false_brk:
            return SetupScore(total=0.0, components=components, threshold=self.min_score, passed=False, decision="NO_TRADE", reason="false_breakout_detected")
        if not broke:
            return SetupScore(total=total, components=components, threshold=self.min_score, passed=False, decision="WAIT", reason="breakout_not_confirmed")
        if not retest:
            return SetupScore(total=total, components=components, threshold=self.min_score, passed=False, decision="WAIT", reason="retest_not_confirmed")
        if not confirmed:
            return SetupScore(total=total, components=components, threshold=self.min_score, passed=False, decision="WAIT", reason="candlestick_confirmation_missing")
        if not htf_ok:
            return SetupScore(total=total, components=components, threshold=self.min_score, passed=False, decision="NO_TRADE", reason="higher_timeframe_conflict")
        passed = total >= self.min_score
        return SetupScore(total=total, components=components, threshold=self.min_score, passed=passed, decision=(direction.value if passed else "WAIT"), reason=("setup_qualified" if passed else "score_below_threshold"))

    def _build_hypothesis(self, context: MarketContext, direction: Direction, zone: float, score: SetupScore) -> Optional[Hypothesis]:
        price = context.current_price
        if price is None:
            return None
        atr_value = _atr(context)
        buffer = max(atr_value * 0.3, price * 0.0005)
        if direction == Direction.BUY:
            sl = min(zone - buffer, price - max(atr_value * 0.8, price * 0.001))
            risk = price - sl
            tp = price + max(risk * 2.0, atr_value * 1.5)
        else:
            sl = max(zone + buffer, price + max(atr_value * 0.8, price * 0.001))
            risk = sl - price
            tp = price - max(risk * 2.0, atr_value * 1.5)
        if risk <= 0:
            return None
        rr = abs(tp - price) / abs(risk)
        if rr < 1.5:
            return None
        evidence = [Evidence(f"vidollar_{k}", direction.value.lower(), min(1.0, v / 0.2), "vidollar.score") for k, v in score.components.items() if v > 0]
        return Hypothesis(
            strategy_id=self.id, direction=direction, entry_price=price,
            stop_loss=sl, target_price=tp, confidence=max(0.0, min(1.0, score.total)),
            evidence=evidence,
            rationale=f"Vidollar M15.29 {direction.value} breakout-retest zone={zone:.2f} score={score.total:.2f} rr={rr:.2f} reason={score.reason}",
        )

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        candles = context.candles or []
        if len(candles) < 20 or context.current_price is None:
            return []
        atr_value = _atr(context)
        supports, resistances = _sr_zones(candles, atr_value)
        out: list[Hypothesis] = []
        # BUY: resistance breakout retest
        for zone in resistances[-3:]:
            score = self.score_setup(context, Direction.BUY, zone)
            if score.passed:
                h = self._build_hypothesis(context, Direction.BUY, zone, score)
                if h:
                    out.append(h)
        # SELL: support breakout retest
        for zone in supports[:3]:
            score = self.score_setup(context, Direction.SELL, zone)
            if score.passed:
                h = self._build_hypothesis(context, Direction.SELL, zone, score)
                if h:
                    out.append(h)
        # Dedup
        seen = set(); dedup = []
        for h in out:
            k = (h.direction.value, round(h.stop_loss or 0, 2), round(h.target_price or 0, 2))
            if k in seen: continue
            seen.add(k); dedup.append(h)
        return dedup

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        # Confirm only if structure/zone still supports the direction and RR is valid.
        rr = hypothesis.reward_risk_ratio
        if rr is None or rr < 1.5:
            return Confirmation(False, 0.1, "invalid_rr")
        candles = context.candles or []
        structure_state, _ = _market_structure(candles) if candles else ("RANGE", {})
        if hypothesis.direction == Direction.BUY and structure_state == "BEARISH":
            return Confirmation(False, 0.2, "structure_conflict")
        if hypothesis.direction == Direction.SELL and structure_state == "BULLISH":
            return Confirmation(False, 0.2, "structure_conflict")
        return Confirmation(True, max(0.55, min(1.0, hypothesis.confidence)), f"vidollar_confirmed_rr={rr:.2f}")

    def evaluate(self, context: MarketContext) -> dict:
        """Rich decision payload for dashboard/logging (BUY/SELL/WAIT/NO_TRADE)."""
        candles = context.candles or []
        ema_ctx = _ema_context(candles)
        base = {"strategy": self.id, "ema20": ema_ctx.get("ema20"), "ema50": ema_ctx.get("ema50"), "ema_alignment": ema_ctx.get("alignment"), "ema20_slope": ema_ctx.get("ema20_slope"), "ema50_slope": ema_ctx.get("ema50_slope")}
        if len(candles) < 20 or context.current_price is None:
            return {**base, "decision": "NO_TRADE", "reason": "insufficient_data"}
        atr_value = _atr(context)
        supports, resistances = _sr_zones(candles, atr_value)
        candidates = []
        for zone in resistances[-3:]:
            candidates.append((Direction.BUY, zone, self.score_setup(context, Direction.BUY, zone)))
        for zone in supports[:3]:
            candidates.append((Direction.SELL, zone, self.score_setup(context, Direction.SELL, zone)))
        if not candidates:
            return {**base, "decision": "NO_TRADE", "reason": "no_zones"}
        candidates.sort(key=lambda x: x[2].total, reverse=True)
        d, z, s = candidates[0]
        ema_ctx = _ema_context(candles)
        return {
            "decision": s.decision,
            "direction": d.value,
            "zone": z,
            "score": s.total,
            "components": s.components,
            "reason": s.reason,
            "threshold": s.threshold,
            "strategy": self.id,
            "ema20": ema_ctx.get("ema20"),
            "ema50": ema_ctx.get("ema50"),
            "ema_alignment": ema_ctx.get("alignment"),
            "ema20_slope": ema_ctx.get("ema20_slope"),
            "ema50_slope": ema_ctx.get("ema50_slope"),
        }