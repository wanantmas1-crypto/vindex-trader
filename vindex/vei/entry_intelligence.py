from __future__ import annotations
from typing import Any
from .entry_hypothesis import EntryHypothesis


def _f(v, d=None):
    try:
        if v is None:
            return d
        return float(v)
    except Exception:
        return d


def _swings(candles, left=2, right=2):
    out = []
    if len(candles) < left + right + 1:
        return out
    for i in range(left, len(candles) - right):
        w = candles[i - left:i + right + 1]
        h = max(float(c.high) for c in w)
        l = min(float(c.low) for c in w)
        c0 = candles[i]
        if float(c0.high) == h:
            out.append({'idx': i, 'kind': 'high', 'price': float(c0.high)})
        if float(c0.low) == l:
            out.append({'idx': i, 'kind': 'low', 'price': float(c0.low)})
    return out


def build_entry_hypotheses(*, symbol='XAUUSD', direction_hint=None, candles_by_tf: dict[str, list[Any]], tick: dict | None = None, atr: float | None = None) -> list[dict]:
    """Build independent XAUUSD entry hypotheses from available candle evidence.

    Evidence-driven, no orders, no fabricated data. Returns WAIT/NO_TRADE when evidence insufficient.
    Confidence is heuristic evidence score (not calibrated probability).
    """
    m15 = candles_by_tf.get('M15') or candles_by_tf.get('H1') or []
    hyps: list[EntryHypothesis] = []
    price = _f((tick or {}).get('mid')) or (float(m15[-1].close) if m15 else None)
    spread = _f((tick or {}).get('spread'))
    if price is None or len(m15) < 10:
        return [EntryHypothesis(id='no_data', model='entry_intelligence', direction='NO_TRADE', symbol=symbol,
                                rejection_reasons=['insufficient_market_data'], confidence=0.0,
                                confidence_basis='insufficient_data').to_dict()]

    swings = _swings(m15)
    highs = [s for s in swings if s['kind'] == 'high']
    lows = [s for s in swings if s['kind'] == 'low']
    last_high = highs[-1]['price'] if highs else None
    last_low = lows[-1]['price'] if lows else None
    prev_high = highs[-2]['price'] if len(highs) > 1 else None
    prev_low = lows[-2]['price'] if len(lows) > 1 else None
    atrv = atr or 1.0

    def add(model, direction, entry_zone, inv, evidence, conf, rr=None, wait=None, reject=None):
        hyps.append(EntryHypothesis(
            id=f"{symbol}_{model}_{direction}",
            model=model, direction=direction, symbol=symbol, timeframe='M15',
            entry_zone=entry_zone, invalidation=inv, structural_stop=inv,
            expected_costs={'spread': spread, 'cost_estimate_available': spread is not None},
            risk_reward=rr, evidence=evidence, confidence=conf,
            confidence_basis='heuristic_evidence_score_not_probability',
            wait_conditions=wait or [], rejection_reasons=reject or [],
            status='CANDIDATE' if not reject else 'REJECTED'
        ))

    # A. breakout / retest
    if last_high is not None and price > last_high:
        retest = abs(price - last_high) <= atrv * 0.5
        inv = last_low if last_low is not None else (price - atrv)
        add('breakout_retest', 'BUY', {'min': round(last_high, 2), 'max': round(last_high + atrv * 0.2, 2)}, round(inv, 2),
            [f'price {price:.2f} above last_high {last_high:.2f}', f'retest_zone={retest}'], 0.58 if retest else 0.45,
            rr=round((atrv * 2) / max(abs(price - inv), 0.01), 3), wait=[] if retest else ['wait_for_retest_of_broken_level'])

    # B. liquidity sweep and reclaim
    if last_low is not None and len(m15) >= 3:
        c = m15[-1]
        swept = float(c.low) < last_low and float(c.close) > last_low
        if swept:
            inv = float(c.low) - atrv * 0.1
            add('liquidity_sweep_reclaim', 'BUY', {'min': round(last_low, 2), 'max': round(price, 2)}, round(inv, 2),
                [f'swept below last_low {last_low:.2f} and reclaimed close {float(c.close):.2f}'], 0.6,
                rr=round((last_high - price) / max(abs(price - inv), 0.01), 3) if last_high and price < last_high else None)

    # C. BOS pullback buy (HH/HL)
    if prev_high and last_high and prev_low and last_low and last_high > prev_high and last_low >= prev_low:
        inv = last_low
        add('bos_pullback', 'BUY', {'min': round(last_low, 2), 'max': round(price, 2)}, round(inv, 2),
            [f'higher_high {last_high:.2f}>{prev_high:.2f}', f'higher_low {last_low:.2f}>={prev_low:.2f}'], 0.62,
            rr=round((atrv * 2) / max(abs(price - inv), 0.01), 3))

    # D. CHoCH / breakdown
    if prev_low and last_low and price < last_low and last_high and prev_high and last_high <= prev_high:
        inv = last_high
        add('choch_breakdown', 'SELL', {'min': round(price, 2), 'max': round(last_low, 2)}, round(inv, 2),
            [f'price broke below last_low {last_low:.2f}', f'lower_high context {last_high:.2f}<={prev_high:.2f}'], 0.55,
            rr=round((atrv * 2) / max(abs(price - inv), 0.01), 3), wait=['wait_for_retest_confirmation'])

    # E/F. resistance rejection
    if last_high and abs(price - last_high) / max(atrv, 0.01) < 0.3 and len(m15) >= 2 and float(m15[-1].close) < float(m15[-1].open):
        inv = last_high + atrv * 0.2
        add('resistance_rejection', 'SELL', {'min': round(price, 2), 'max': round(last_high, 2)}, round(inv, 2),
            [f'rejection near last_high {last_high:.2f}', 'bearish close near resistance'], 0.5)

    # G/H. range wait
    if last_high and last_low and (last_high - last_low) > 0 and last_low <= price <= last_high:
        add('range_wait', 'WAIT', {'min': round(last_low, 2), 'max': round(last_high, 2)}, None,
            [f'price inside range {last_low:.2f}-{last_high:.2f}'], 0.3, wait=['wait_for_breakout_or_sweep'])

    # I. failed breakout reversal
    if last_high and len(m15) >= 2:
        c = m15[-1]
        if float(c.high) > last_high and float(c.close) < last_high:
            inv = float(c.high) + atrv * 0.1
            add('failed_breakout_reversal', 'SELL', {'min': round(float(c.close), 2), 'max': round(last_high, 2)}, round(inv, 2),
                [f'probe above {last_high:.2f} rejected, close back inside {float(c.close):.2f}'], 0.57,
                rr=round((price - last_low) / max(abs(price - inv), 0.01), 3) if last_low else None)

    for h in hyps:
        if direction_hint and h.direction in ('BUY', 'SELL') and h.direction != direction_hint:
            h.notes.append(f'conflicts_with_direction_hint_{direction_hint}')
            h.confidence = round((h.confidence or 0) * 0.85, 4)

    if not hyps:
        hyps.append(EntryHypothesis(id='no_hypothesis', model='entry_intelligence', direction='WAIT', symbol=symbol,
                                    wait_conditions=['no_confirmed_setup'], confidence=0.0, confidence_basis='no_evidence'))

    seen = set()
    out = []
    for h in hyps:
        k = (h.model, h.direction, round(float(h.invalidation), 3) if h.invalidation is not None else None)
        if k in seen:
            continue
        seen.add(k)
        out.append(h.to_dict())
    return out
