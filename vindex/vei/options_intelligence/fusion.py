from __future__ import annotations
from datetime import datetime, timezone
from .contracts import OptionsIntelligenceResult
from .greeks_engine import summarize_greeks
from .volatility_engine import analyze_volatility
from .gamma_engine import analyze_gamma
from .positioning_engine import analyze_positioning
from .liquidity_engine import analyze_liquidity

def build_options_intelligence(summary: dict | None) -> OptionsIntelligenceResult:
    res = OptionsIntelligenceResult()
    if not summary:
        res.options_limitations.append('No options snapshot available (GLD_OPTIONS_PROXY indicative).')
        res.options_limitations.append('Options context is supplementary only; XAUUSD analysis must continue without options context.')
        res.warnings.append('Options data unavailable; XAUUSD analysis must continue without options context.')
        return res
    contracts = summary.get('contracts') or []
    fetched_at = summary.get('fetched_at')
    if fetched_at:
        try:
            dt = datetime.fromisoformat(str(fetched_at).replace('Z','+00:00'))
            res.options_data_age_seconds = max(0.0, (datetime.now(timezone.utc)-dt).total_seconds())
        except Exception:
            pass
    greeks = summarize_greeks(contracts)
    vol = analyze_volatility(contracts)
    gamma = analyze_gamma(contracts)
    pos = analyze_positioning(contracts)
    liq = analyze_liquidity(contracts)

    res.metrics = {'greeks':greeks,'volatility':vol,'gamma':gamma,'positioning':pos,'liquidity':liq}
    res.options_evidence_quality = liq.get('quality','UNAVAILABLE')
    # Directional context: neutral by default (no dealer positioning / no direct XAUUSD mapping)
    res.options_directional_context = 'NEUTRAL_CONTEXT_ONLY'
    res.options_gamma_regime = gamma.get('regime','UNAVAILABLE') if gamma.get('available') else 'UNAVAILABLE'
    res.options_volatility_regime = 'IV_AVAILABLE' if vol.get('available') else 'UNAVAILABLE'
    res.options_skew = {'rr25_put_minus_call': vol.get('rr25_put_minus_call'), 'matched_expiry': vol.get('rr25_matched_expiry'), 'call25': vol.get('call25'), 'put25': vol.get('put25')}
    res.options_term_structure = {'expiries': (vol.get('term_structure') or [])[:8]}
    res.options_expiry_pressure = 'UNKNOWN'
    res.options_positioning_context = pos
    res.options_confidence = None  # not calibrated probability
    res.options_limitations = [
        'GLD options are ETF-proxy context only (GLD_OPTIONS_PROXY, indicative). Not COMEX GC / not direct XAUUSD options.',
        'No dealer net gamma/gamma flip claimed; OI/positioning direction unavailable in snapshot.',
        'No IV rank/percentile without sufficient historical baseline.',
        'Options context is supplementary evidence only; never triggers BUY/SELL alone.'
    ]
    if not greeks.get('available'): res.warnings.append('Greeks unavailable in snapshot subset.')
    if not vol.get('available'): res.warnings.append('IV unavailable in snapshot subset.')
    if res.options_evidence_quality in ('STALE','INCOMPLETE'): res.warnings.append(f'Options data quality {res.options_evidence_quality}.')
    return res
