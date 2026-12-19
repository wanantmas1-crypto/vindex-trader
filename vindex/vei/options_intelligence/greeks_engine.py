from __future__ import annotations
from typing import Any
import math

def _f(v):
    try: return float(v)
    except Exception: return None

def summarize_greeks(contracts: list[dict]) -> dict:
    # Uses provider-supplied greeks only; no fabrication.
    rows = [c for c in contracts if c.get('delta') is not None]
    if not rows:
        return {'available': False, 'reason': 'no_greeks'}
    calls = [c for c in rows if c.get('option_type') == 'call']
    puts = [c for c in rows if c.get('option_type') == 'put']
    def stats(arr, key):
        vals=[_f(x.get(key)) for x in arr]
        vals=[v for v in vals if v is not None]
        if not vals: return None
        return {'count':len(vals),'min':min(vals),'max':max(vals),'mean':sum(vals)/len(vals)}
    return {
        'available': True,
        'source': 'provider',
        'counts': {'total':len(rows),'calls':len(calls),'puts':len(puts)},
        'delta': {'calls':stats(calls,'delta'),'puts':stats(puts,'delta')},
        'gamma': {'calls':stats(calls,'gamma'),'puts':stats(puts,'gamma')},
        'theta': {'calls':stats(calls,'theta'),'puts':stats(puts,'theta')},
        'vega': {'calls':stats(calls,'vega'),'puts':stats(puts,'vega')},
        'rho': {'calls':stats(calls,'rho'),'puts':stats(puts,'rho')},
        'notes': ['Provider-supplied Greeks only. No dealer direction inferred from Greeks alone.']
    }
