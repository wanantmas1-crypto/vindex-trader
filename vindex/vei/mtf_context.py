from __future__ import annotations
from typing import Any


def _f(v, d=None):
    try:
        if v is None:
            return d
        return float(v)
    except Exception:
        return d


def _trend(candles: list[Any]) -> dict:
    if len(candles) < 5:
        return {'trend': 'UNKNOWN', 'reason': 'insufficient_candles'}
    closes = [float(c.close) for c in candles[-20:]]
    highs = [float(c.high) for c in candles[-20:]]
    lows = [float(c.low) for c in candles[-20:]]
    if closes[-1] > closes[0] and max(highs) >= highs[0] and min(lows) >= lows[0]:
        t = 'uptrend'
    elif closes[-1] < closes[0] and min(lows) <= lows[0] and max(highs) <= highs[0]:
        t = 'downtrend'
    else:
        t = 'range'
    return {
        'trend': t,
        'last_close': closes[-1],
        'range_high': max(highs),
        'range_low': min(lows),
        'bars_used': len(closes),
        'closed_candles_only': True,
    }


def build_mtf_context(candles_by_tf: dict[str, list[Any]]) -> dict:
    """Build multi-timeframe context from available candles.
    Uses provided candle lists as-is; caller should pass closed candles for confirmation decisions.
    """
    tfs = ['D1', 'H4', 'H1', 'M30', 'M15', 'M5', 'M1']
    out = {}
    for tf in tfs:
        candles = candles_by_tf.get(tf) or []
        out[tf] = _trend(candles)
        out[tf]['available'] = len(candles) > 0
        out[tf]['count'] = len(candles)

    macro = out.get('D1', {}).get('trend') if out.get('D1', {}).get('available') else out.get('H4', {}).get('trend')
    intermediate = out.get('H1', {}).get('trend') if out.get('H1', {}).get('available') else out.get('M30', {}).get('trend')
    setup = out.get('M15', {}).get('trend')
    execution = out.get('M5', {}).get('trend') if out.get('M5', {}).get('available') else out.get('M1', {}).get('trend')

    trends = [v.get('trend') for k, v in out.items() if v.get('available') and v.get('trend') in ('uptrend', 'downtrend', 'range')]
    aligned = len(set(trends)) == 1 and len(trends) > 0
    conflicting = ('uptrend' in trends and 'downtrend' in trends)
    return {
        'timeframes': out,
        'macro_direction': macro or 'UNKNOWN',
        'intermediate_structure': intermediate or 'UNKNOWN',
        'setup_timeframe': setup or 'UNKNOWN',
        'execution_timeframe': execution or 'UNKNOWN',
        'aligned': aligned,
        'conflicting': conflicting,
        'available_timeframes': [tf for tf in tfs if out[tf].get('available')],
        'missing_timeframes': [tf for tf in tfs if not out[tf].get('available')],
        'note': 'Context derived from supplied candles only; no look-ahead. Caller must ensure closed-candle policy where required.',
    }
