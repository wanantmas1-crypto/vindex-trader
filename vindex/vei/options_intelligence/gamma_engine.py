from __future__ import annotations

def analyze_gamma(contracts: list[dict]) -> dict:
    rows=[c for c in contracts if c.get('gamma') is not None]
    if not rows:
        return {'available': False, 'reason': 'no_gamma'}
    by_strike={}; by_expiry={}
    for c in rows:
        s=c.get('strike'); e=c.get('expiry') or 'unknown'; g=float(c.get('gamma') or 0.0)
        by_strike[s]=by_strike.get(s,0.0)+g
        by_expiry[e]=by_expiry.get(e,0.0)+g
    top_strikes=sorted(by_strike.items(), key=lambda x: abs(x[1]), reverse=True)[:10]
    top_exp=sorted(by_expiry.items(), key=lambda x: abs(x[1]), reverse=True)[:10]
    return {
        'available': True,
        'source': 'provider_gamma',
        'gamma_concentration_by_strike': [{'strike':k,'gamma_sum':v} for k,v in top_strikes],
        'gamma_concentration_by_expiry': [{'expiry':k,'gamma_sum':v} for k,v in top_exp],
        'regime': 'HIGH_GAMMA_CONCENTRATION' if (top_strikes and abs(top_strikes[0][1])>0.5) else 'NORMAL',
        'assumptions': ['Unsigned gamma concentration only. No dealer net gamma / gamma flip claimed (OI positioning direction unknown).'],
    }
