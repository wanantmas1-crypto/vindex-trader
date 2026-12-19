from __future__ import annotations

def _f(v):
    try: return float(v)
    except Exception: return None

def analyze_volatility(contracts: list[dict]) -> dict:
    rows=[c for c in contracts if c.get('implied_volatility') is not None and c.get('delta') is not None]
    if not rows:
        return {'available': False, 'reason': 'no_iv'}
    calls=[c for c in rows if c.get('option_type')=='call']
    puts=[c for c in rows if c.get('option_type')=='put']
    def nearest(arr,target):
        best=None; bd=1e9
        for c in arr:
            d=_f(c.get('delta')); 
            if d is None: continue
            dd=abs(abs(d)-target)
            if dd<bd: bd=dd; best=c
        return best
    c25=nearest(calls,0.25); p25=nearest(puts,0.25)
    rr=None; matched=False
    if c25 and p25 and c25.get('implied_volatility') is not None and p25.get('implied_volatility') is not None:
        matched = c25.get('expiry') == p25.get('expiry')
        rr = float(p25['implied_volatility']) - float(c25['implied_volatility'])
    # term structure by expiry (avg IV)
    by_exp={}
    for c in rows:
        e=c.get('expiry') or 'unknown'
        by_exp.setdefault(e,[]).append(float(c['implied_volatility']))
    term=[{'expiry':k,'avg_iv':sum(v)/len(v),'count':len(v)} for k,v in sorted(by_exp.items())]
    return {
        'available': True,
        'source': 'provider_iv',
        'rr25_put_minus_call': rr,
        'rr25_matched_expiry': matched,
        'call25': {'expiry':(c25 or {}).get('expiry'),'strike':(c25 or {}).get('strike'),'iv':(c25 or {}).get('implied_volatility'),'delta':(c25 or {}).get('delta')} if c25 else None,
        'put25': {'expiry':(p25 or {}).get('expiry'),'strike':(p25 or {}).get('strike'),'iv':(p25 or {}).get('implied_volatility'),'delta':(p25 or {}).get('delta')} if p25 else None,
        'term_structure': term[:12],
        'notes': ['Matched-expiry RR only when call25/put25 expiries match; otherwise RR is flagged unmatched. IV rank/percentile unavailable without sufficient history.']
    }
