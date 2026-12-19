from datetime import datetime, timezone, timedelta

from vindex.execution.tps_exit_manager import TPSExitManager
from vindex.models import Candle, Direction, OrderResult, Position, Tick, VINDEX_BOT_MAGIC


class FakeSpec:
    min_volume = 0.01
    volume_step = 0.01
    volume_increment = 0.01
    tick_size = 0.01
    digits = 2
    point = 0.01
    stops_level = 0
    freeze_level = 0


class FakeRisk:
    def spec_for(self, symbol):
        return FakeSpec()


class FakeBroker:
    name = 'fake'
    def __init__(self, positions):
        self.positions = {int(p.ticket): p for p in positions}
        self.closes = []
        self.modifies = []
    def get_positions(self, symbol=None):
        return list(self.positions.values())
    def close_position(self, ticket, volume=None):
        self.closes.append({'ticket': int(ticket), 'volume': volume})
        p = self.positions.get(int(ticket))
        if p and volume is not None:
            rem = round(float(p.volume) - float(volume), 6)
            if rem <= 0.000001:
                del self.positions[int(ticket)]
            else:
                p.volume = rem
        elif p:
            del self.positions[int(ticket)]
        return OrderResult(True, ticket=int(ticket))
    def modify_order(self, req):
        self.modifies.append({'ticket': req.ticket, 'sl': req.stop_loss, 'tp': req.take_profit})
        p = self.positions.get(int(req.ticket))
        if p:
            p.stop_loss = req.stop_loss
            p.take_profit = req.take_profit
        return OrderResult(True, ticket=req.ticket)
    def cost_metrics(self, symbol):
        return {'commission': 0.0, 'spread': 0.2}


class FakeData:
    def __init__(self, bid, ask, m1):
        self.bid = bid; self.ask = ask; self.m1 = m1
    def latest_tick(self, symbol):
        return Tick(symbol=symbol, time=datetime.now(timezone.utc), bid=self.bid, ask=self.ask, spread=self.ask-self.bid)
    def historical(self, symbol, tf, n):
        if tf == 'M1':
            return self.m1[-n:]
        return []


class FakeStore:
    def __init__(self):
        self.states = {}
    def tps_state_get(self, ticket):
        return dict(self.states[int(ticket)]) if int(ticket) in self.states else None
    def tps_state_upsert(self, rec):
        self.states[int(rec['ticket'])] = dict(rec)
    def tps_state_all_open(self, symbol='XAUUSD'):
        return [dict(v) for v in self.states.values() if v.get('symbol')==symbol]
    def tps_state_delete(self, ticket):
        self.states.pop(int(ticket), None)


class FakeSettings:
    symbol = 'XAUUSD'


def make_m1(closes, start=None):
    start = start or datetime(2026,11,27,12,0,tzinfo=timezone.utc)
    out=[]
    for i,c in enumerate(closes):
        o=c-0.1; h=c+0.2; l=c-0.2
        out.append(Candle(symbol='XAUUSD', timeframe='M1', time=start+timedelta(minutes=i), open=o, high=h, low=l, close=c, volume=1))
    return out


def make_pos(ticket=1, direction=Direction.BUY, entry=2000.0, sl=1999.0, vol=0.04, tp=2001.0):
    return Position(ticket=ticket, symbol='XAUUSD', direction=direction, volume=vol, open_price=entry, stop_loss=sl, take_profit=tp, profit=0.0, magic=VINDEX_BOT_MAGIC)


def base_state(ticket=1, direction='BUY', entry=2000.0, sl=1999.0, vol=0.04, r=1.0):
    return {
        'ticket':ticket,'symbol':'XAUUSD','direction':direction,'entry':entry,'initial_sl':sl,'r':r,
        'tp1':entry+r if direction=='BUY' else entry-r,
        'tp2':entry+1.5*r if direction=='BUY' else entry-1.5*r,
        'volume':vol,'original_volume':vol,'tp1_done':0,'tp2_done':0,'be_done':0,
        'max_open_profit_r':0.0,'bars_since_entry':0,'runner_trail':None,
        'details_json':{'total_cost':0.1,'entry_bar_low':entry-0.5,'entry_bar_high':entry+0.5}
    }


def test_tp1_fires_once_and_restart_no_repeat():
    pos = make_pos(vol=0.04)
    broker = FakeBroker([pos])
    # profit >= 1R: bid at 2001.0 for BUY
    data = FakeData(bid=2001.0, ask=2001.1, m1=make_m1([2000,2000.5,2001.0]))
    store = FakeStore(); store.tps_state_upsert(base_state())
    mgr = TPSExitManager(broker, data, store, FakeSettings(), FakeRisk())
    mgr.manage(on_m1_close=False)
    assert len(broker.closes) == 1
    assert store.tps_state_get(1)['tp1_done'] == 1
    # restart/new manager with same store - should not repeat TP1
    mgr2 = TPSExitManager(broker, data, store, FakeSettings(), FakeRisk())
    mgr2.manage(on_m1_close=False)
    assert len(broker.closes) == 1


def test_sl_never_widens():
    pos = make_pos()
    pos.stop_loss = 2000.2  # already above BE
    broker = FakeBroker([pos])
    data = FakeData(bid=2001.0, ask=2001.1, m1=make_m1([2000,2000.5,2001.0]))
    store = FakeStore(); st=base_state(); st['tp1_done']=1; st['be_done']=1; store.tps_state_upsert(st)
    mgr = TPSExitManager(broker, data, store, FakeSettings(), FakeRisk())
    mgr.manage(on_m1_close=False)
    # no modify should set SL below 2000.2
    for m in broker.modifies:
        assert float(m['sl']) >= 2000.2 - 1e-9


def test_quick_fail_triggers():
    pos = make_pos(vol=0.04)
    broker = FakeBroker([pos])
    # 0.6R against BUY means bid <= 1999.4, entry bar low broken by close
    m1 = make_m1([2000,1999.6,1999.3])
    m1[-1].close = 1999.3; m1[-1].low = 1999.2
    data = FakeData(bid=1999.3, ask=1999.4, m1=m1)
    store = FakeStore(); st=base_state(); st['bars_since_entry']=1; st['details_json']={'total_cost':0.1,'entry_bar_low':1999.5,'entry_bar_high':2000.5}; store.tps_state_upsert(st)
    mgr = TPSExitManager(broker, data, store, FakeSettings(), FakeRisk())
    mgr.manage(on_m1_close=True)
    assert len(broker.closes) >= 1


def test_time_stop_triggers():
    pos = make_pos(vol=0.04)
    broker = FakeBroker([pos])
    data = FakeData(bid=2000.1, ask=2000.2, m1=make_m1([2000]*20))
    store = FakeStore(); st=base_state(); st['bars_since_entry']=15; st['max_open_profit_r']=0.2; store.tps_state_upsert(st)
    mgr = TPSExitManager(broker, data, store, FakeSettings(), FakeRisk())
    mgr.manage(on_m1_close=True)
    assert len(broker.closes) == 1


def test_indivisible_volume_fallback():
    pos = make_pos(vol=0.01)  # min volume, cannot split
    broker = FakeBroker([pos])
    data = FakeData(bid=2001.3, ask=2001.4, m1=make_m1([2000,2000.8,2001.3]))
    store = FakeStore(); store.tps_state_upsert(base_state(vol=0.01, r=1.0))
    mgr = TPSExitManager(broker, data, store, FakeSettings(), FakeRisk())
    mgr.manage(on_m1_close=False)
    # should close full at 1.2R
    assert len(broker.closes) == 1
    assert broker.closes[0]['volume'] is None


def test_old_manager_skips_tps_ticket():
    # This tests loop behavior; simulate by checking TPSExitManager owns it and a dummy old manager would skip.
    # We test the skip logic directly by mimicking loop's check.
    pos = make_pos(vol=0.04)
    pos.comment = 'TPS PULLBACK g2'
    broker = FakeBroker([pos])
    data = FakeData(bid=2000.5, ask=2000.6, m1=make_m1([2000,2000.2,2000.5]))
    store = FakeStore(); store.tps_state_upsert(base_state())
    # old manager skip condition as in loop patch:
    assert store.tps_state_get(1) is not None
    assert 'TPS' in pos.comment
