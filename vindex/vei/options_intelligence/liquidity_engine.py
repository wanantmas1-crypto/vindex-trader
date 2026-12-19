from __future__ import annotations
from datetime import datetime, timezone

def analyze_liquidity(contracts: list[dict], now=None) -> dict:
    now = now or datetime.now(timezone.utc)
    if not contracts:
        return {'available': False, 'quality': 'UNAVAILABLE', 'reason': 'no_contracts'}
    stale=missing_quote=0
    for c in contracts:
        q=c.get('quote_time')
        if not q:
            missing_quote += 1
            continue
        try:
            dt = datetime.fromisoformat(str(q).replace('Z','+00:00'))
            age=(now-dt).total_seconds()
            if age>3600: stale+=1
        except Exception:
            missing_quote += 1
    quality='VALID'
    if missing_quote > len(contracts)*0.5: quality='INCOMPLETE'
    if stale > len(contracts)*0.5: quality='STALE'
    return {'available': True, 'quality': quality, 'total':len(contracts), 'stale_quotes':stale, 'missing_quote_time':missing_quote}
