from __future__ import annotations

def analyze_positioning(contracts: list[dict]) -> dict:
    rows=[c for c in contracts if c.get('delta') is not None]
    if not rows:
        return {'available': False, 'reason': 'no_contracts'}
    calls=[c for c in rows if c.get('option_type')=='call']
    puts=[c for c in rows if c.get('option_type')=='put']
    return {
        'available': True,
        'source': 'provider_greeks_proxy',
        'counts': {'calls':len(calls),'puts':len(puts),'total':len(rows)},
        'call_put_count_ratio': (len(calls)/len(puts)) if puts else None,
        'notes': ['Count-based context only. No OI in snapshot; no dealer positioning inferred.']
    }
