"""STEP 6 selector-level TPS path tests (safety/lowering only)."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from vindex.autonomous.selector import AdaptiveSelectionEngine
from vindex.brokers.demo_broker import DemoBrokerAdapter
from vindex.config import Settings
from vindex.config.settings import RiskCeilings
from vindex.execution import ExecutionGateway
from vindex.learning.store import LearningStore
from vindex.market.data_manager import DataManager
from vindex.models import Candle, Direction, Tick
from vindex.risk import ExposureMonitor, RiskEngine
from vindex.strategies.orchestrator import StrategyOrchestrator


class _Bias:
    def __init__(self, direction=Direction.BUY):
        self.direction = direction
        self.ema20 = 2001.0
        self.ema50 = 2000.0
        self.atr_m5 = 2.0
        self.atr_m1 = 1.0


class _FakeTPS:
    def __init__(self, direction=Direction.BUY, trigger=True):
        self._direction = direction
        self._trigger = trigger

    def detect_bias(self, closes, highs, lows):
        return _Bias(self._direction)

    def find_trigger(self, m1_candles, bias, ema20_m1, atr_m1):
        if not self._trigger:
            return False, '', None
        trig_bar = m1_candles[-1] if m1_candles else None
        return True, 'breakout', trig_bar


def _make_candles(symbol, tf, n, end_time, step_minutes, base=2000.0):
    out = []
    for i in range(n):
        t = end_time - timedelta(minutes=step_minutes * (n - 1 - i))
        o = base
        c = base + 0.02
        rng = 0.5 if i >= n - 3 else 0.4  # keep recent ATR healthy
        h = c + rng
        l = o - rng
        out.append(Candle(symbol=symbol, timeframe=tf, time=t, open=o, high=h, low=l, close=c, volume=100))
    return out


def _build(tmp_path, monkeypatch, direction=Direction.BUY, trigger=True):
    broker = DemoBrokerAdapter()
    settings = Settings()
    settings.db_path = tmp_path / "vindex.sqlite"
    settings.project_root = tmp_path
    settings.emergency_stop_file = tmp_path / "stop.json"
    settings.risk = RiskCeilings(
        max_initial_risk_pct=3.0, max_simultaneous_positions=2, max_combined_open_risk_pct=4.0,
        max_daily_loss_pct=5.0, max_weekly_loss_pct=10.0, max_margin_allocation_pct=25.0,
    )
    dm = DataManager(broker, settings)
    # Do not start the simulated tick thread: these tests seed history/ticks
    # explicitly, and lingering demo tick threads from earlier tests make the
    # suite timing-sensitive.
    dm._setup_symbol('XAUUSD')
    base_now = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)  # Wed, safe session
    import vindex.autonomous.selector as sel_mod
    import datetime as _dt
    class _FakeDatetime(_dt.datetime):
        _fixed = base_now
        @classmethod
        def now(cls, tz=None):
            return cls._fixed
    monkeypatch.setattr(sel_mod, 'datetime', _FakeDatetime)
    dm.on_tick(Tick(symbol='XAUUSD', time=datetime.now(timezone.utc), bid=2000.0, ask=2000.01))
    m1 = _make_candles('XAUUSD', 'M1', 120, base_now - timedelta(minutes=1), 1)
    m5 = _make_candles('XAUUSD', 'M5', 120, base_now - timedelta(minutes=5), 5)
    cap = getattr(dm, '_history_capacity', 2000)
    dm._histories[('XAUUSD', 'M1')] = deque(m1, maxlen=cap)
    dm._histories[('XAUUSD', 'M5')] = deque(m5, maxlen=cap)
    risk = RiskEngine(settings, broker)
    exposure = ExposureMonitor(settings)
    gateway = ExecutionGateway(broker, risk, exposure, data_manager=dm, settings=settings)
    store = LearningStore(settings.db_path)
    store.init_schema()
    orch = StrategyOrchestrator()  # TPS default

    monkeypatch.setattr(sel_mod, 'TrendPullbackScalpStrategy', lambda: _FakeTPS(direction=direction, trigger=trigger))

    engine = AdaptiveSelectionEngine(broker, settings, dm, risk, exposure, gateway, store=store, orchestrator=orch)
    monkeypatch.setattr(engine, '_tps_spread_median', lambda: 0.1)
    monkeypatch.setattr(engine, '_tps_news_blocked', lambda _now: False)
    monkeypatch.setattr(engine, '_tps_slippage_high_active', lambda: False)
    monkeypatch.setattr(broker, 'calc_costs', lambda *a, **k: 0.0)
    monkeypatch.setattr(broker, 'cost_metrics', lambda *a, **k: {
        'spread': 0.0, 'commission': 0.0, 'swap_long': 0.0, 'swap_short': 0.0, 'slippage_estimate': 0.0,
    })
    # prevent historical() from polluting seeded candles; return seeded history
    monkeypatch.setattr(broker, 'get_historical', lambda symbol, timeframe, count: [])
    monkeypatch.setattr(dm, 'historical', lambda sym, tf, count: list(dm._histories.get((sym,tf), deque()))[-count:])
    return SimpleNamespace(engine=engine, broker=broker, dm=dm, store=store, settings=settings, gateway=gateway, now=base_now, m1=m1, m5=m5, monkeypatch=monkeypatch, sel_mod=sel_mod)


def _set_last_bar(ns, bar_time):
    fixed_now = bar_time + timedelta(seconds=30)
    ns.sel_mod.datetime._fixed = fixed_now
    ns.m1[-1] = Candle(symbol='XAUUSD', timeframe='M1', time=bar_time, open=2000.0, high=2000.52, low=1999.6, close=2000.02, volume=100)
    cap = getattr(ns.dm, '_history_capacity', 2000)
    ns.dm._histories[('XAUUSD', 'M1')] = deque(ns.m1, maxlen=cap)
    ns.dm.on_tick(Tick(symbol='XAUUSD', time=datetime.now(timezone.utc), bid=2000.0, ask=2000.01))


def test_10_ticks_one_bar_one_order(tmp_path, monkeypatch):
    ns = _build(tmp_path, monkeypatch)
    base = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)
    bar = base
    _set_last_bar(ns, bar)
    results = []
    for _ in range(10):
        ns.dm.on_tick(Tick(symbol='XAUUSD', time=datetime.now(timezone.utc), bid=2000.0, ask=2000.01))
        r = ns.engine.execute_qualified(max_trades=1)
        results.extend(r)
    assert len(results) == 1
    rows = ns.store.decision_ledger_recent(limit=50, symbol='XAUUSD')
    executed = [r for r in rows if r.get('reason_code') == 'EXECUTED' and r.get('bar_time') == bar.isoformat()]
    assert len(executed) == 1


def test_same_direction_cooldown_bars_2_3_blocked_bar4_allowed(tmp_path, monkeypatch):
    ns = _build(tmp_path, monkeypatch)
    base = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)
    bars = [base + timedelta(minutes=i) for i in range(0, 5)]
    base_m1 = ns.m1[:-5]
    for b in bars:
        base_m1.append(Candle(symbol='XAUUSD', timeframe='M1', time=b, open=2000.0, high=2000.52, low=1999.6, close=2000.02, volume=100))
    ns.m1[:] = base_m1
    ns.dm._histories[('XAUUSD','M1')] = deque(ns.m1, maxlen=getattr(ns.dm,'_history_capacity',2000))

    _set_last_bar(ns, bars[0])
    r1 = ns.engine.execute_qualified(max_trades=1)
    assert len(r1) == 1

    _set_last_bar(ns, bars[1])
    r2 = ns.engine.execute_qualified(max_trades=1)
    assert len(r2) == 0

    _set_last_bar(ns, bars[2])
    r3 = ns.engine.execute_qualified(max_trades=1)
    assert len(r3) == 0

    _set_last_bar(ns, bars[3])
    r4 = ns.engine.execute_qualified(max_trades=1)
    assert len(r4) == 1


def test_cooldown_and_claims_survive_restart(tmp_path, monkeypatch):
    ns = _build(tmp_path, monkeypatch)
    base = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)
    bar = base
    _set_last_bar(ns, bar)
    r1 = ns.engine.execute_qualified(max_trades=1)
    assert len(r1) == 1

    store2 = LearningStore(ns.settings.db_path)
    store2.init_schema()
    risk2 = RiskEngine(ns.settings, ns.broker)
    exposure2 = ExposureMonitor(ns.settings)
    gateway2 = ExecutionGateway(ns.broker, risk2, exposure2, data_manager=ns.dm, settings=ns.settings)
    import vindex.autonomous.selector as sel_mod
    monkeypatch.setattr(sel_mod, 'TrendPullbackScalpStrategy', lambda: _FakeTPS(direction=Direction.BUY, trigger=True))
    engine2 = AdaptiveSelectionEngine(ns.broker, ns.settings, ns.dm, risk2, exposure2, gateway2, store=store2, orchestrator=StrategyOrchestrator())
    monkeypatch.setattr(engine2, '_tps_spread_median', lambda: 0.1)
    monkeypatch.setattr(engine2, '_tps_news_blocked', lambda _now: False)
    monkeypatch.setattr(engine2, '_tps_slippage_high_active', lambda: False)

    _set_last_bar(ns, bar)
    r2 = engine2.execute_qualified(max_trades=1)
    assert len(r2) == 0

    bar2 = bar + timedelta(minutes=1)
    ns.m1.append(Candle(symbol='XAUUSD', timeframe='M1', time=bar2, open=2000.0, high=2000.52, low=1999.6, close=2000.02, volume=100))
    ns.dm._histories[('XAUUSD','M1')] = deque(ns.m1, maxlen=getattr(ns.dm,'_history_capacity',2000))
    _set_last_bar(ns, bar2)
    r3 = engine2.execute_qualified(max_trades=1)
    assert len(r3) == 0


def test_restart_mid_bar_does_not_reenter(tmp_path, monkeypatch):
    ns = _build(tmp_path, monkeypatch)
    base = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)
    bar = base
    _set_last_bar(ns, bar)
    r1 = ns.engine.execute_qualified(max_trades=1)
    assert len(r1) == 1

    store2 = LearningStore(ns.settings.db_path)
    store2.init_schema()
    risk2 = RiskEngine(ns.settings, ns.broker)
    exposure2 = ExposureMonitor(ns.settings)
    gateway2 = ExecutionGateway(ns.broker, risk2, exposure2, data_manager=ns.dm, settings=ns.settings)
    import vindex.autonomous.selector as sel_mod
    monkeypatch.setattr(sel_mod, 'TrendPullbackScalpStrategy', lambda: _FakeTPS(direction=Direction.BUY, trigger=True))
    engine2 = AdaptiveSelectionEngine(ns.broker, ns.settings, ns.dm, risk2, exposure2, gateway2, store=store2, orchestrator=StrategyOrchestrator())
    monkeypatch.setattr(engine2, '_tps_spread_median', lambda: 0.1)
    monkeypatch.setattr(engine2, '_tps_news_blocked', lambda _now: False)
    monkeypatch.setattr(engine2, '_tps_slippage_high_active', lambda: False)
    _set_last_bar(ns, bar)
    r2 = engine2.execute_qualified(max_trades=1)
    assert len(r2) == 0


def test_buy_and_sell_same_bar_cannot_both_open(tmp_path, monkeypatch):
    ns = _build(tmp_path, monkeypatch, direction=Direction.BUY, trigger=True)
    base = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)
    bar = base
    _set_last_bar(ns, bar)
    r1 = ns.engine.execute_qualified(max_trades=1)
    assert len(r1) == 1

    import vindex.autonomous.selector as sel_mod
    monkeypatch.setattr(sel_mod, 'TrendPullbackScalpStrategy', lambda: _FakeTPS(direction=Direction.SELL, trigger=True))
    r2 = ns.engine.execute_qualified(max_trades=1)
    assert len(r2) == 0
    rows = ns.store.decision_ledger_recent(limit=20, symbol='XAUUSD')
    reasons = [r.get('reason_code') for r in rows if r.get('bar_time') == bar.isoformat()]
    assert 'NO_HEDGE' in reasons or 'BAR_ALREADY_EXECUTED' in reasons
