from __future__ import annotations
from datetime import datetime, timezone

def classify_snapshot_quality(summary: dict, *, now=None) -> dict:
    now = now or datetime.now(timezone.utc)
    issues = []
    status = 'VALID'
    contracts = summary.get('contracts') or []
    total = len(contracts)
    if total == 0:
        return {'status':'UNAVAILABLE','issues':['no_contracts'],'total':0}
    missing_ts = missing_greeks = bad_quote = expired = 0
    for c in contracts:
        if not c.get('provider_timestamp') and not c.get('quote_time'):
            missing_ts += 1
        if c.get('delta') is None or c.get('gamma') is None or c.get('implied_volatility') is None:
            missing_greeks += 1
        bid=c.get('bid'); ask=c.get('ask')
        if bid is not None and ask is not None and ask < bid:
            bad_quote += 1
        exp=c.get('expiry')
        try:
            if exp:
                dt=datetime.fromisoformat(str(exp)[:10]+'T00:00:00+00:00')
                if dt < now: expired += 1
        except Exception:
            pass
    if bad_quote>0: issues.append('invalid_bid_ask'); status='INVALID'
    if missing_ts > total*0.5: issues.append('missing_timestamps')
    if missing_greeks > total*0.5: issues.append('missing_greeks')
    if expired == total: issues.append('all_expired'); status='INVALID'
    # freshness
    fetched = summary.get('fetched_at')
    stale=False
    try:
        if fetched:
            dt=datetime.fromisoformat(str(fetched).replace('Z','+00:00'))
            stale = (now-dt).total_seconds() > 900
    except Exception:
        pass
    if stale:
        issues.append('stale_snapshot')
        if status == 'VALID': status='STALE'
    if issues and status=='VALID':
        status='DEGRADED'
    return {'status':status,'issues':issues,'total':total,'missing_timestamps':missing_ts,'missing_greeks':missing_greeks,'bad_quote':bad_quote,'expired':expired,'stale':stale}
