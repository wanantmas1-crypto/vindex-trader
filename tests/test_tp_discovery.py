from datetime import datetime, timedelta, timezone
from vindex.vei.tp_discovery import discover_take_profits

class C:
    def __init__(self,t,o,h,l,c):
        self.time=t; self.open=o; self.high=h; self.low=l; self.close=c; self.volume=0

def make_candles(n=120, start=2000.0, step=0.3):
    out=[]; t=datetime(2026,1,1,tzinfo=timezone.utc); p=start
    for i in range(n):
        o=p; c=p+step; h=max(o,c)+0.4; l=min(o,c)-0.4
        out.append(C(t,o,h,l,c)); t+=timedelta(minutes=15); p=c
    return out

def test_buy_targets_discovered_no_fixed_cap():
    candles={'M15': make_candles(), 'H1': make_candles(step=0.5)}
    res = discover_take_profits(direction='BUY', entry=2030.0, stop_loss=2025.0, candles_by_tf=candles, atr=2.0, tick={'age_seconds':1})
    assert res['valid'] is True
    assert res['target_count'] > 3
    assert all(t['price'] > 2030.0 for t in res['targets'])
    assert all(t['rr'] is not None and t['rr'] > 0 for t in res['targets'])

def test_sell_targets_discovered():
    candles={'M15': make_candles(start=2100.0, step=-0.3), 'H1': make_candles(start=2100.0, step=-0.5)}
    res = discover_take_profits(direction='SELL', entry=2070.0, stop_loss=2075.0, candles_by_tf=candles, atr=2.0, tick={'age_seconds':1})
    assert res['valid'] is True
    assert res['target_count'] > 3
    assert all(t['price'] < 2070.0 for t in res['targets'])

def test_stale_tick_marks_targets_stale():
    candles={'M15': make_candles()}
    res = discover_take_profits(direction='BUY', entry=2030.0, stop_loss=2025.0, candles_by_tf=candles, atr=2.0, tick={'age_seconds':999})
    assert res['target_count'] > 0
    assert all(t['data_freshness']=='STALE' for t in res['targets'])
    assert all(t['valid'] is False for t in res['targets'])

def test_invalid_risk_returns_no_targets():
    res = discover_take_profits(direction='BUY', entry=2030.0, stop_loss=2030.0, candles_by_tf={}, atr=2.0)
    assert res['valid'] is False
    assert res['target_count'] == 0

def test_partial_exit_allocations_never_exceed_100():
    candles={'M15': make_candles(), 'H1': make_candles(step=0.5), 'H4': make_candles(step=0.8)}
    res = discover_take_profits(direction='BUY', entry=2030.0, stop_loss=2025.0, candles_by_tf=candles, atr=2.0, tick={'age_seconds':1})
    total = sum(float(t.get('recommended_exit_fraction') or 0) for t in res['targets'])
    assert total <= 1.0001
    assert all(0 <= float(t.get('recommended_exit_fraction') or 0) <= 1 for t in res['targets'])
    assert all('remaining_position_after' in t for t in res['targets'])

def test_targets_include_cost_and_net_reward_fields():
    candles={'M15': make_candles()}
    res = discover_take_profits(direction='BUY', entry=2030.0, stop_loss=2025.0, candles_by_tf=candles, atr=2.0, tick={'age_seconds':1,'spread':0.2})
    t=res['targets'][0]
    assert 'gross_reward' in t
    assert t['cost_estimate_available'] is True
    assert t['estimated_cost'] == 0.2
    assert t['net_reward'] == round(t['gross_reward'] - 0.2, 4)
    assert t['net_rr'] is not None
