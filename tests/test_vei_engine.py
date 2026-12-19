from __future__ import annotations
from datetime import datetime, timedelta, timezone
from pathlib import Path

from vindex.vei.engine import VEIEngine
from vindex.vei.store import VEIStore


class C:
    def __init__(self, t, o,h,l,c):
        self.time=t; self.open=o; self.high=h; self.low=l; self.close=c; self.volume=0


def make_candles(n=80, start=2000.0, step=0.2, up=True):
    out=[]; t=datetime(2026,1,1,tzinfo=timezone.utc)
    price=start
    for i in range(n):
        o=price
        c=price + (step if up else -step)
        h=max(o,c)+0.1
        l=min(o,c)-0.1
        out.append(C(t,o,h,l,c))
        t += timedelta(minutes=5)
        price=c
    return out


def base_setup(direction='BUY'):
    return {'setup_id':'s1','strategy':'vidollar','symbol':'XAUUSD','direction':direction,'entry_price':2010.0,'stop_loss':2005.0 if direction=='BUY' else 2015.0,'take_profit':2020.0 if direction=='BUY' else 2000.0}


def market(candles_by_tf):
    return {'symbol':'XAUUSD'}


def test_structure_bullish_bias():
    eng=VEIEngine()
    candles={'M5':make_candles(up=True),'M15':make_candles(up=True),'H1':make_candles(up=True)}
    d=eng.evaluate_vidollar_setup(setup=base_setup('BUY'), market={'symbol':'XAUUSD'}, candles_by_tf=candles, tick={'bid':2010.0,'ask':2010.2,'spread':0.2,'mid':2010.1,'timestamp':'2026-01-01T00:00:00Z','age_seconds':1}, account={'equity':1000,'free_margin':1000}, affordability={'affordable':True})
    assert d['decision'] in ('ACCEPT','WAIT')
    assert d['quality_breakdown']['structure_alignment'] >= 0.5
    assert d['calibrated_probability'] is None


def test_structure_bearish_conflict_for_buy():
    eng=VEIEngine()
    candles={'M5':make_candles(up=False),'M15':make_candles(up=False),'H1':make_candles(up=False)}
    d=eng.evaluate_vidollar_setup(setup=base_setup('BUY'), market={'symbol':'XAUUSD'}, candles_by_tf=candles, tick={'bid':2010.0,'ask':2010.2,'spread':0.2,'mid':2010.1,'timestamp':'2026-01-01T00:00:00Z','age_seconds':1}, account={'equity':1000,'free_margin':1000}, affordability={'affordable':True})
    assert d['decision'] in ('WAIT','REJECT')


def test_missing_optional_evidence_is_unavailable_not_fabricated():
    eng=VEIEngine()
    candles={'M5':make_candles(up=True)}
    d=eng.evaluate_vidollar_setup(setup=base_setup('BUY'), market={'symbol':'XAUUSD'}, candles_by_tf=candles, tick={'bid':2010.0,'ask':2010.2,'spread':0.2,'mid':2010.1,'timestamp':'2026-01-01T00:00:00Z','age_seconds':1}, account={}, affordability={'affordable':True})
    names = {e['name']:e for e in d['evidence_bundle']}
    assert names['order_flow']['availability'] == 'UNAVAILABLE'
    assert names['options_gex_oi_iv']['availability'] == 'UNAVAILABLE'
    assert names['volume_profile_poc_vah_val']['availability'] == 'UNAVAILABLE'
    assert d['calibrated_probability'] is None


def test_stale_tick_rejects():
    eng=VEIEngine()
    candles={'M5':make_candles(up=True)}
    d=eng.evaluate_vidollar_setup(setup=base_setup('BUY'), market={'symbol':'XAUUSD'}, candles_by_tf=candles, tick={'bid':2010.0,'ask':2010.2,'spread':0.2,'mid':2010.1,'timestamp':'2026-01-01T00:00:00Z','age_seconds':999}, account={}, affordability={'affordable':True})
    assert d['decision'] == 'REJECT'
    assert 'TICK_STALE' in d['execution_blockers']


def test_unaffordable_is_not_executable_accept():
    eng=VEIEngine()
    candles={'M5':make_candles(up=True),'M15':make_candles(up=True)}
    d=eng.evaluate_vidollar_setup(setup=base_setup('BUY'), market={'symbol':'XAUUSD'}, candles_by_tf=candles, tick={'bid':2010.0,'ask':2010.2,'spread':0.2,'mid':2010.1,'timestamp':'2026-01-01T00:00:00Z','age_seconds':1}, account={'equity':64,'free_margin':64}, affordability={'affordable':False,'reason':'min_lot_exceeds_risk'})
    assert d['decision'] in ('WAIT','REJECT')
    assert d['execution_affordable'] is False


def test_late_entry_waits():
    eng=VEIEngine()
    candles={'M5':make_candles(up=True),'M15':make_candles(up=True)}
    setup=base_setup('BUY'); setup['entry_price']=2000.0
    d=eng.evaluate_vidollar_setup(setup=setup, market={'symbol':'XAUUSD'}, candles_by_tf=candles, tick={'bid':2010.0,'ask':2010.2,'spread':0.2,'mid':2010.1,'timestamp':'2026-01-01T00:00:00Z','age_seconds':1}, account={}, affordability={'affordable':True})
    assert d['decision'] == 'WAIT'
    assert any('late' in str(x).lower() or 'pullback' in str(x).lower() for x in d['wait_conditions'] + d['contradicting_factors'])


def test_store_persists_and_lists(tmp_path: Path):
    store=VEIStore(tmp_path/'vei.sqlite')
    eng=VEIEngine(store=store)
    candles={'M5':make_candles(up=True)}
    d=eng.evaluate_vidollar_setup(setup=base_setup('BUY'), market={'symbol':'XAUUSD'}, candles_by_tf=candles, tick={'bid':2010.0,'ask':2010.2,'spread':0.2,'mid':2010.1,'timestamp':'2026-01-01T00:00:00Z','age_seconds':1}, account={}, affordability={'affordable':True})
    rows=store.list_decisions()
    assert len(rows)==1
    assert rows[0]['decision_id']==d['decision_id']
    summary=store.summary()
    assert summary['total_decisions']==1
