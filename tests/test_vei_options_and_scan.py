from __future__ import annotations
from vindex.vei.adapters.options_intelligence import bs_greeks, OptionsIntelligenceAdapter
from vindex.vei.engine import VEIEngine
from datetime import datetime, timedelta, timezone

class C:
    def __init__(self,t,o,h,l,c):
        self.time=t; self.open=o; self.high=h; self.low=l; self.close=c; self.volume=0

def make_candles(n=80,start=2000.0,step=0.2,up=True):
    out=[]; t=datetime(2026,1,1,tzinfo=timezone.utc); price=start
    for i in range(n):
        o=price; c=price+(step if up else -step); h=max(o,c)+0.1; l=min(o,c)-0.1
        out.append(C(t,o,h,l,c)); t+=timedelta(minutes=15); price=c
    return out

def test_bs_greeks_fixture_call_put():
    call = bs_greeks(S=2000,K=2000,T=30/365,r=0.05,sigma=0.2,option_type='call',multiplier=100)
    put = bs_greeks(S=2000,K=2000,T=30/365,r=0.05,sigma=0.2,option_type='put',multiplier=100)
    assert 0.4 < call['delta'] < 0.7
    assert -0.6 < put['delta'] < -0.3
    assert call['gamma'] > 0
    assert put['gamma'] > 0
    assert call['vega_per_1pct_iv'] > 0
    assert call['theta_per_day'] < 0
    assert put['theta_per_day'] < 0
    assert call['assumptions']['model'] == 'black_scholes'

def test_options_adapter_unavailable_no_fabrication():
    a = OptionsIntelligenceAdapter()
    s = a.get_live_snapshot('XAUUSD')
    assert s['availability'] == 'UNAVAILABLE'
    assert s['provider'] is None
    assert 'No licensed' in s['reason']
