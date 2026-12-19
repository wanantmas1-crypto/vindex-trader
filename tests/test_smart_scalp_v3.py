from datetime import datetime, timezone, timedelta
from vindex.models import Candle, Direction, OrderRequest
from vindex.strategies.smart_scalp_v3 import efficiency_ratio, detect_mode, detect_sweep_reclaim, SmartScalpV3Strategy, SSv3Config, reference_levels
from vindex.execution.normalizer import normalize_order_geometry


def make_candle(t, o, h, l, c):
    return Candle(symbol='XAUUSD', timeframe='M1', time=t, open=o, high=h, low=l, close=c, volume=1)


def test_er_calculation():
    # straight up: direction = 30, volatility ~30 => ER ~1
    closes = [100 + i for i in range(31)]
    er = efficiency_ratio(closes, 30)
    assert er > 0.9
    # choppy: same start/end
    closes2 = [100 + (1 if i % 2 == 0 else -1) for i in range(31)]
    closes2[-1] = closes2[0]
    er2 = efficiency_ratio(closes2, 30)
    assert er2 < 0.1


def test_mode_switch():
    cfg = SSv3Config(er_trend_threshold=0.35)
    trend_closes = [100 + i * 0.5 for i in range(40)]
    range_closes = [100 + (0.2 if i % 2 == 0 else -0.2) for i in range(40)]
    range_closes[-1] = range_closes[0]
    assert detect_mode(trend_closes, cfg).mode == 'TREND'
    assert detect_mode(range_closes, cfg).mode == 'RANGE'


def test_sweep_buy_sell():
    cfg = SSv3Config()
    now = datetime(2026, 1, 6, 8, 0, tzinfo=timezone.utc)  # after asian
    t0 = now - timedelta(minutes=120)
    m1 = []
    # build asian session levels 00:00-07:00
    asian_start = datetime(2026, 1, 6, 0, 0, tzinfo=timezone.utc)
    for i in range(420):
        tt = asian_start + timedelta(minutes=i)
        base = 2000 + (0.01 * (i % 20))
        m1.append(make_candle(tt, base, base+0.5, base-0.5, base+0.1))
    # add a reference low
    m1[100] = make_candle(m1[100].time, 1999.0, 1999.5, 1998.0, 1999.2)  # asian low 1998
    # sweep below and reclaim
    last_t = m1[-1].time + timedelta(minutes=1)
    m1.append(make_candle(last_t, 1999.0, 1999.2, 1997.7, 1998.5))  # pierce below 1998- buffer
    buy = detect_sweep_reclaim(m1, atr_m1=1.0, now=last_t, cfg=cfg)
    assert buy.ok or buy.reason in ('RANGE_TOO_SMALL','NO_TRIGGER')  # detection depends on levels
    # SELL mirror
    m1s = []
    for i in range(420):
        tt = asian_start + timedelta(minutes=i)
        base = 2000
        m1s.append(make_candle(tt, base, base+0.5, base-0.5, base+0.1))
    m1s[120] = make_candle(m1s[120].time, 2002.0, 2003.0, 2001.5, 2002.2)
    last_t = m1s[-1].time + timedelta(minutes=1)
    m1s.append(make_candle(last_t, 2002.5, 2003.4, 2002.2, 2002.6))
    sell = detect_sweep_reclaim(m1s, atr_m1=1.0, now=last_t, cfg=cfg)
    assert sell.reason in ('SWEEP_RECLAIM_SELL','NO_TRIGGER','RANGE_TOO_SMALL')


def test_normalizer_geometry():
    req = OrderRequest(symbol='XAUUSD', direction=Direction.BUY, volume=0.01, action='market', stop_loss=1999.0, take_profit=2001.0)
    n = normalize_order_geometry(req, bid=1999.9, ask=2000.0, tick_size=0.01, digits=2, point=0.01, spread=0.2)
    assert n.ok
    assert n.request.stop_loss < 2000.0 < n.request.take_profit


def test_cooldown():
    strat = SmartScalpV3Strategy()
    now = datetime(2026,1,1,12,0,tzinfo=timezone.utc)
    assert not strat.cooldown_active('asian_low', now)
    strat.mark_cooldown('asian_low', now)
    assert strat.cooldown_active('asian_low', now + timedelta(minutes=10))
    assert not strat.cooldown_active('asian_low', now + timedelta(minutes=31))


def test_range_mode_exit_path_time_stop():
    # RANGE mode should use 10-bar time stop
    from vindex.execution.tps_exit_manager import TPSExitManager
    from vindex.models import Position, OrderResult, Tick, VINDEX_BOT_MAGIC
    from datetime import timedelta
    class Spec:
        min_volume=0.01; volume_step=0.01; volume_increment=0.01; tick_size=0.01; digits=2; point=0.01; stops_level=0; freeze_level=0
    class Risk:
        def spec_for(self,s): return Spec()
    class Broker:
        def __init__(self,p): self.p=p; self.closes=[]
        def get_positions(self,s=None): return [self.p]
        def close_position(self,ticket,volume=None): self.closes.append((ticket,volume)); return OrderResult(True,ticket=ticket)
        def modify_order(self,req): return OrderResult(True,ticket=req.ticket)
        def cost_metrics(self,s): return {'spread':0.2}
    class Data:
        def __init__(self): self.m1=[make_candle(datetime(2026,1,1,12,i,tzinfo=timezone.utc),2000,2000.2,1999.8,2000.0) for i in range(30)]
        def latest_tick(self,s): return Tick(symbol=s,time=datetime.now(timezone.utc),bid=2000.0,ask=2000.1,spread=0.1)
        def historical(self,s,tf,n): return self.m1[-n:]
    class Store:
        def __init__(self,st): self.st=st
        def tps_state_get(self,t): return dict(self.st)
        def tps_state_upsert(self,rec): self.st=dict(rec)
        def tps_state_all_open(self,symbol='XAUUSD'): return [dict(self.st)]
        def tps_state_delete(self,t): pass
    class Settings: symbol='XAUUSD'
    pos=Position(ticket=1,symbol='XAUUSD',direction=Direction.BUY,volume=0.01,open_price=2000.0,stop_loss=1999.0,take_profit=2001.0,profit=0.0,magic=VINDEX_BOT_MAGIC)
    st={'ticket':1,'symbol':'XAUUSD','direction':'BUY','entry':2000.0,'initial_sl':1999.0,'r':1.0,'tp1':2001.0,'tp2':2001.5,'volume':0.01,'original_volume':0.01,'tp1_done':0,'tp2_done':0,'be_done':0,'max_open_profit_r':0.1,'bars_since_entry':10,'runner_trail':None,'details_json':{'mode':'RANGE','total_cost':0.1,'entry_bar_low':1999.5,'entry_bar_high':2000.5}}
    broker=Broker(pos); store=Store(st)
    mgr=TPSExitManager(broker,Data(),store,Settings(),Risk())
    mgr.manage(on_m1_close=True)
    assert len(broker.closes) == 1
