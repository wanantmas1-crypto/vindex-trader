from __future__ import annotations
from datetime import datetime, timedelta, timezone
from vindex.vei.service import scan_shadow_opportunities

class C:
    def __init__(self,t,o,h,l,c):
        self.time=t; self.open=o; self.high=h; self.low=l; self.close=c; self.volume=0

class DM:
    def __init__(self, candles):
        self._candles=candles
    def historical(self, symbol, tf, n):
        return self._candles[-n:]
    def latest_tick(self, symbol):
        c=self._candles[-1]
        return type('T', (), {'bid':c.close-0.05,'ask':c.close+0.05,'time':c.time})()

def make_trend(up=True,n=120,start=2000.0,step=0.5):
    out=[]; t=datetime(2026,1,1,tzinfo=timezone.utc); p=start
    for i in range(n):
        o=p; c=p+(step if up else -step); h=max(o,c)+0.2; l=min(o,c)-0.2
        out.append(C(t,o,h,l,c)); t+=timedelta(minutes=15); p=c
    return out

def test_scan_shadow_generates_candidates_buy_trend():
    dm=DM(make_trend(up=True))
    res=scan_shadow_opportunities(data_manager=dm, symbol='XAUUSD')
    assert isinstance(res, list)
    # should produce at least one decision
    assert len(res) >= 1
    assert all('decision' in r for r in res)
    models = { (r.get('original_vidollar',{}).get('raw',{}) or {}).get('model') for r in res }
    # at least trend continuation should appear
    assert 'ema_trend_continuation' in models

def test_scan_shadow_generates_candidates_sell_trend():
    dm=DM(make_trend(up=False))
    res=scan_shadow_opportunities(data_manager=dm, symbol='XAUUSD')
    assert len(res) >= 1
    models = { (r.get('original_vidollar',{}).get('raw',{}) or {}).get('model') for r in res }
    assert 'ema_trend_continuation' in models
    assert any(r.get('direction')=='SELL' for r in res)

def test_all_12_model_names_present_in_code():
    # static guard: ensures all requested model names exist in implementation
    import inspect, vindex.vei.service as svc
    src=inspect.getsource(svc)
    needed=['ema_trend_continuation','ema_pullback_reclaim','fibonacci_retracement_continuation','fibonacci_structure_confluence','bos_retest','choch_reversal','liquidity_sweep_reclaim','failed_breakout_reversal','range_breakout_retest','momentum_displacement_continuation','support_resistance_rejection','volatility_expansion']
    for n in needed:
        assert n in src
