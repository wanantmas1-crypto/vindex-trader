"""Smart Scalp v3 (XAUUSD, DEMO) - trend/range mode switch, not default.

Safety layer unchanged: SL/TP mandatory, normalizer/gateway/risk ceilings remain authoritative.
No indicators beyond EMA20/50, ATR14, Efficiency Ratio, and session/swing levels.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Optional

from vindex.intelligence.indicators import atr, ema
from vindex.models import Direction
from vindex.strategies.base import Confirmation, Evidence, Hypothesis, Strategy
from vindex.strategies.context import MarketContext


@dataclass
class SSv3Config:
    er_period: int = 30
    er_trend_threshold: float = 0.35
    sweep_buffer_atr: float = 0.1
    sweep_sl_atr: float = 0.2
    range_tp_cap_r: float = 1.5
    range_min_tp_r: float = 1.0
    range_time_stop_bars: int = 10
    cooldown_minutes: int = 30
    cost_move_mult: float = 6.0
    asian_start_h: int = 0
    asian_end_h: int = 7
    prime_mult: float = 1.0  # 1.0-1.25 allowed by session
    offhours_mult: float = 0.5
    against_m15_mult: float = 0.6


@dataclass
class ModeDecision:
    mode: str  # TREND or RANGE
    er: float
    reason: str


def efficiency_ratio(closes: list[float], period: int = 30) -> float:
    if len(closes) < period + 1:
        return 0.0
    window = closes[-(period + 1):]
    direction = abs(window[-1] - window[0])
    volatility = sum(abs(window[i] - window[i + 1]) for i in range(period))
    if volatility <= 0:
        return 0.0
    return direction / volatility


def detect_mode(m5_closes: list[float], cfg: SSv3Config | None = None) -> ModeDecision:
    cfg = cfg or SSv3Config()
    er = efficiency_ratio(m5_closes, cfg.er_period)
    if er >= cfg.er_trend_threshold:
        return ModeDecision('TREND', er, 'ER_TREND')
    return ModeDecision('RANGE', er, 'ER_RANGE')


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def asian_session_levels(m1_candles: list, now: datetime) -> tuple[Optional[float], Optional[float]]:
    now = _to_utc(now)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    asian_end = day_start.replace(hour=7)
    # use today's asian session if available, else previous day's
    bars = [c for c in m1_candles if day_start <= _to_utc(c.time) < asian_end]
    if not bars:
        prev_start = day_start - timedelta(days=1)
        prev_end = asian_end - timedelta(days=1)
        bars = [c for c in m1_candles if prev_start <= _to_utc(c.time) < prev_end]
    if not bars:
        return None, None
    return max(c.high for c in bars), min(c.low for c in bars)


def prev_day_levels(m1_candles: list, now: datetime) -> tuple[Optional[float], Optional[float]]:
    now = _to_utc(now)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    prev_start = day_start - timedelta(days=1)
    bars = [c for c in m1_candles if prev_start <= _to_utc(c.time) < day_start]
    if not bars:
        return None, None
    return max(c.high for c in bars), min(c.low for c in bars)


def last60_swing_levels(m1_candles: list) -> tuple[Optional[float], Optional[float]]:
    bars = m1_candles[-60:] if len(m1_candles) >= 60 else m1_candles
    if not bars:
        return None, None
    return max(c.high for c in bars), min(c.low for c in bars)


def reference_levels(m1_candles: list, now: datetime) -> dict:
    ah, al = asian_session_levels(m1_candles, now)
    ph, pl = prev_day_levels(m1_candles, now)
    sh, sl = last60_swing_levels(m1_candles)
    levels = {}
    if ah is not None: levels['asian_high'] = ah
    if al is not None: levels['asian_low'] = al
    if ph is not None: levels['prev_day_high'] = ph
    if pl is not None: levels['prev_day_low'] = pl
    if sh is not None: levels['swing60_high'] = sh
    if sl is not None: levels['swing60_low'] = sl
    return levels


@dataclass
class RangeSetup:
    ok: bool
    direction: Optional[Direction] = None
    level_name: str = ''
    level: float = 0.0
    reason: str = 'NO_TRIGGER'
    sl: float = 0.0
    tp1: float = 0.0
    entry_ref: float = 0.0


def detect_sweep_reclaim(m1_candles: list, atr_m1: float, now: datetime, cfg: SSv3Config | None = None) -> RangeSetup:
    cfg = cfg or SSv3Config()
    if len(m1_candles) < 3 or atr_m1 <= 0:
        return RangeSetup(False, reason='NO_TRIGGER')
    levels = reference_levels(m1_candles[:-1], now)  # use closed bars only, exclude forming? m1_candles should be closed
    last = m1_candles[-1]
    prev = m1_candles[-2]
    buf = cfg.sweep_buffer_atr * atr_m1

    # BUY: pierce below reference low, close back above
    for name, lvl in levels.items():
        if not name.endswith('_low'):
            continue
        pierced = last.low <= (lvl - buf) or prev.low <= (lvl - buf)
        reclaimed = last.close > lvl or (prev.close <= lvl and last.close > lvl)
        # same bar or next one closes back above
        same_bar = last.low <= (lvl - buf) and last.close > lvl
        next_bar = prev.low <= (lvl - buf) and last.close > lvl
        if same_bar or next_bar:
            entry = last.close  # ref; actual entry at next open in live/replay
            sl = min(last.low, prev.low) - (cfg.sweep_sl_atr * atr_m1)
            # TP1 opposite side of local range, capped at 1.5R
            opp = None
            for n2, l2 in levels.items():
                if n2.endswith('_high'):
                    opp = l2 if opp is None else min(opp, l2) if l2 > entry else opp
            if opp is None:
                opp = max(c.high for c in m1_candles[-60:])
            rdist = abs(entry - sl)
            if rdist <= 0:
                continue
            tp1 = min(opp, entry + cfg.range_tp_cap_r * rdist)
            if (tp1 - entry) < cfg.range_min_tp_r * rdist:
                return RangeSetup(False, reason='RANGE_TOO_SMALL', level_name=name, level=lvl)
            return RangeSetup(True, Direction.BUY, name, lvl, 'SWEEP_RECLAIM_BUY', sl, tp1, entry)

    # SELL mirror
    for name, lvl in levels.items():
        if not name.endswith('_high'):
            continue
        same_bar = last.high >= (lvl + buf) and last.close < lvl
        next_bar = prev.high >= (lvl + buf) and last.close < lvl
        if same_bar or next_bar:
            entry = last.close
            sl = max(last.high, prev.high) + (cfg.sweep_sl_atr * atr_m1)
            opp = None
            for n2, l2 in levels.items():
                if n2.endswith('_low'):
                    opp = l2 if opp is None else max(opp, l2) if l2 < entry else opp
            if opp is None:
                opp = min(c.low for c in m1_candles[-60:])
            rdist = abs(sl - entry)
            if rdist <= 0:
                continue
            tp1 = max(opp, entry - cfg.range_tp_cap_r * rdist)
            if (entry - tp1) < cfg.range_min_tp_r * rdist:
                return RangeSetup(False, reason='RANGE_TOO_SMALL', level_name=name, level=lvl)
            return RangeSetup(True, Direction.SELL, name, lvl, 'SWEEP_RECLAIM_SELL', sl, tp1, entry)
    return RangeSetup(False, reason='NO_TRIGGER')


class SmartScalpV3Strategy(Strategy):
    id = "smart_scalp_v3"
    name = "Smart Scalp v3 (Mode Switch: Trend Pullback / Range Sweep-Reclaim)"
    regimes = frozenset()

    def __init__(self, cfg: SSv3Config | None = None):
        self.cfg = cfg or SSv3Config()
        self._level_cooldowns: dict[str, datetime] = {}

    def mode(self, m5_closes: list[float]) -> ModeDecision:
        return detect_mode(m5_closes, self.cfg)

    def cooldown_active(self, level_name: str, now: datetime) -> bool:
        ts = self._level_cooldowns.get(level_name)
        if ts is None:
            return False
        return (_to_utc(now) - _to_utc(ts)).total_seconds() < self.cfg.cooldown_minutes * 60

    def mark_cooldown(self, level_name: str, now: datetime) -> None:
        self._level_cooldowns[level_name] = _to_utc(now)

    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        # Lightweight: full decisioning happens in selector/replay where M5/M1/cost context is available.
        # This method provides compatibility with Strategy interface.
        m1 = context.candles or []
        details = context.details or {}
        m5 = details.get('m5_candles') or []
        if len(m1) < 60 or len(m5) < 35:
            return []
        m5_closes = [c.close for c in m5]
        mode = self.mode(m5_closes)
        m1_closes = [c.close for c in m1]; m1_highs = [c.high for c in m1]; m1_lows = [c.low for c in m1]
        atr_vals = atr(m1_highs, m1_lows, m1_closes, 14)
        atr_m1 = float(atr_vals[-1]) if atr_vals and atr_vals[-1] is not None else 0.0
        now = _to_utc(m1[-1].time) if getattr(m1[-1], 'time', None) else datetime.now(timezone.utc)
        if mode.mode == 'RANGE':
            setup = detect_sweep_reclaim(m1, atr_m1, now, self.cfg)
            if not setup.ok or setup.direction is None:
                return []
            if self.cooldown_active(setup.level_name, now):
                return []
            price = context.current_price or m1[-1].close
            return [Hypothesis(
                strategy_id=self.id, direction=setup.direction, entry_price=price,
                stop_loss=setup.sl, target_price=setup.tp1, confidence=0.6,
                evidence=[Evidence('mode', 'range', 0.7, f'ER={mode.er:.2f}'), Evidence('sweep_reclaim', setup.direction.value.lower(), 0.8, setup.level_name)],
                rationale=f'SSv3 RANGE {setup.reason} {setup.level_name} ER={mode.er:.2f}'
            )]
        # TREND mode: delegate to TPS-like trigger via context details (selector wires full TPS logic)
        return []

    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        if hypothesis.stop_loss is None or hypothesis.target_price is None or hypothesis.entry_price is None:
            return Confirmation(False, 0.0, 'invalid_sl_tp')
        if hypothesis.direction == Direction.BUY and not (hypothesis.stop_loss < hypothesis.entry_price < hypothesis.target_price):
            return Confirmation(False, 0.0, 'invalid_geometry')
        if hypothesis.direction == Direction.SELL and not (hypothesis.target_price < hypothesis.entry_price < hypothesis.stop_loss):
            return Confirmation(False, 0.0, 'invalid_geometry')
        return Confirmation(True, 0.6, 'ssv3_confirmed')
