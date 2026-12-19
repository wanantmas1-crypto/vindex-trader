from datetime import datetime, timedelta, timezone
from vindex.vei.tp_discovery import discover_take_profits


class C:
    def __init__(self,t,o,h,l,c):
        self.time=t; self.open=o; self.high=h; self.low=l; self.close=c; self.volume=0


def make_two_day():
    out=[]; t=datetime(2026,1,1,0,0,tzinfo=timezone.utc); p=2000.0
    # day 1
    for i in range(24):
        o=p; c=p+0.2; h=max(o,c)+0.5; l=min(o,c)-0.5
        out.append(C(t,o,h,l,c)); t+=timedelta(hours=1); p=c
    # day 2
    for i in range(24):
        o=p; c=p+0.1; h=max(o,c)+0.2; l=min(o,c)-0.2
        out.append(C(t,o,h,l,c)); t+=timedelta(hours=1); p=c
    return out


def test_pdh_pdl_and_session_levels_emitted_when_timestamps_exist():
    candles = make_two_day()
    # entry below prior-day/session highs so levels are valid BUY targets
    res = discover_take_profits(direction='BUY', entry=2001.0, stop_loss=1998.0, candles_by_tf={'H1': candles}, atr=2.0, tick={'age_seconds':1,'spread':0.2})
    kinds = {str(t.get('kind')) for t in res.get('targets',[])}
    assert any(k in kinds for k in ('PDH','PDL','PWH','PWL')) or any('SESSION_' in k for k in kinds)
    assert all(t['price'] > 2001.0 for t in res['targets'])
