from datetime import datetime, timezone, timedelta
import os, tempfile

from vindex.storage.sqlite_store import SQLiteStore
from vindex.models import Candle, Tick, Direction


class FakeSpec:
    min_volume=0.01; volume_step=0.01; volume_increment=0.01; tick_size=0.01; digits=2; point=0.01; stops_level=0; freeze_level=0
class FakeRisk:
    def spec_for(self,s): return FakeSpec()
    def calculate_position_risk_usd(self,sym,entry,sl,vol,direction): return abs(entry-sl)*100*vol
    def calculate_margin_usd(self,sym,vol,entry,direction): return vol*100
    def size_position(self,*a,**k): return 0.01
class FakeAcct:
    equity=10000.0; free_margin=10000.0; balance=10000.0
class FakeCaps:
    account=FakeAcct()
class FakeBroker:
    name='fake'
    def discover(self): return FakeCaps()
    def get_positions(self,symbol=None): return []
    def cost_metrics(self,symbol): return {'commission':0.0,'spread':0.2}
    def calc_costs(self,sym,vol,direction): return 0.0
class FakeDM:
    def __init__(self,m1,m5):
        self.m1=m1; self.m5=m5
    def latest_tick(self,sym):
        c=self.m1[-1]
        return Tick(symbol=sym,time=datetime.now(timezone.utc),bid=c.close-0.05,ask=c.close+0.05,spread=0.1)
    def historical(self,sym,tf,n):
        if tf=='M1': return self.m1[-n:]
        if tf=='M5': return self.m5[-n:]
        if tf=='M15': return self.m5[-n:]
        return []
class FakeSettings:
    symbol='XAUUSD'
    class risk:
        max_simultaneous_positions=3
        max_daily_loss_pct=20.0
        max_initial_risk_pct=5.0
class FakeGateway:
    def execute(self,req):
        class R: success=False; ticket=None; error='test'
        return R()
class FakeExposure:
    def summary(self,equity,free): 
        class S: open_risk_usd=0.0
        return S()
class FakeOrch:
    class catalogue:
        @staticmethod
        def ids(): return ['trend_pullback_scalp']


def make_m1_series(n, start):
    out=[]
    price=2000.0
    for i in range(n):
        # flat/no bias mostly to generate NO_BIAS/NO_TRIGGER
        c=price + (0.01 if i%2==0 else -0.01)
        out.append(Candle(symbol='XAUUSD',timeframe='M1',time=start+timedelta(minutes=i),open=c-0.05,high=c+0.1,low=c-0.1,close=c,volume=1))
    return out

def make_m5_series(n, start):
    out=[]
    price=2000.0
    for i in range(n):
        c=price
        out.append(Candle(symbol='XAUUSD',timeframe='M5',time=start+timedelta(minutes=5*i),open=c-0.1,high=c+0.2,low=c-0.2,close=c,volume=1))
    return out


def test_100_bars_produce_100_ledger_rows(tmp_path):
    db = tmp_path / 'tps.db'
    store = SQLiteStore(str(db))
    import vindex.autonomous.selector as sel_mod
    from vindex.autonomous.selector import AdaptiveSelectionEngine
    real_dt = datetime
    base = real_dt(2026,11,20,12,0,tzinfo=timezone.utc)
    m5 = make_m5_series(120, base - timedelta(hours=10))

    sel = object.__new__(AdaptiveSelectionEngine)
    sel._settings = FakeSettings()
    sel._store = store
    sel._broker = FakeBroker()
    sel._data_manager = None
    sel._risk_engine = FakeRisk()
    sel._exposure_monitor = FakeExposure()
    sel._gateway = FakeGateway()
    sel._orchestrator = FakeOrch()
    sel._last_scan_log = 0.0
    sel._degraded = {}
    sel._daily_realized_loss_pct = lambda acct: 0.0
    sel._recent_loss_streak = lambda: 0

    class FakeDT:
        @staticmethod
        def now(tz=None):
            return FakeDT.current
        @staticmethod
        def fromisoformat(s):
            return real_dt.fromisoformat(s)
    FakeDT.current = base

    orig_dt = sel_mod.datetime
    sel_mod.datetime = FakeDT
    try:
        for i in range(100):
            bar_start = base + timedelta(minutes=i)
            FakeDT.current = bar_start + timedelta(seconds=30)  # within 180s of bar
            m1 = make_m1_series(120, base - timedelta(minutes=120))
            m1[-1] = Candle(symbol='XAUUSD',timeframe='M1',time=bar_start,open=1999.95,high=2000.1,low=1999.9,close=2000.0,volume=1)
            for j in range(len(m1)-1):
                bt = bar_start - timedelta(minutes=(len(m1)-1-j))
                m1[j] = Candle(symbol='XAUUSD',timeframe='M1',time=bt,open=m1[j].open,high=m1[j].high,low=m1[j].low,close=m1[j].close,volume=1)
            sel._data_manager = FakeDM(m1, m5)
            sel._data_manager.latest_tick = lambda sym, _bar_start=bar_start: Tick(symbol=sym,time=_bar_start+timedelta(seconds=10),bid=1999.95,ask=2000.05,spread=0.1)
            try:
                sel._execute_trend_pullback_scalp()
            except Exception:
                pass
        rows = store.decision_ledger_recent(limit=500, symbol='XAUUSD')
        assert len(rows) == 100, f'expected 100 rows, got {len(rows)}'
        bar_times = [r['bar_time'] for r in rows]
        assert len(set(bar_times)) == 100
    finally:
        sel_mod.datetime = orig_dt
