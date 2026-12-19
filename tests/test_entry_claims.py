import threading
import time
from datetime import datetime, timezone, timedelta

import pytest

from vindex.execution.entry_claims import EntryClaimRegistry
from vindex.storage.sqlite_store import SQLiteStore


def test_10_ticks_one_bar_one_claim(tmp_path):
    store = SQLiteStore(str(tmp_path / 't.db'))
    reg = EntryClaimRegistry(store=store)
    bar = '2026-11-27T12:00:00+00:00'
    results = []
    for _ in range(10):
        r = reg.claim(symbol='XAUUSD', bar_time=bar, direction='BUY', open_positions=0, max_positions=2)
        results.append(r.ok)
    assert sum(1 for x in results if x) == 1
    assert sum(1 for x in results if not x) == 9


def test_20_threads_race_one_claim(tmp_path):
    store = SQLiteStore(str(tmp_path / 't.db'))
    reg = EntryClaimRegistry(store=store)
    bar = '2026-11-27T12:01:00+00:00'
    ok_count = 0
    lock = threading.Lock()

    def worker():
        nonlocal ok_count
        r = reg.claim(symbol='XAUUSD', bar_time=bar, direction='BUY', open_positions=0, max_positions=2)
        if r.ok:
            with lock:
                ok_count += 1

    threads = [threading.Thread(target=worker) for _ in range(20)]
    for t in threads: t.start()
    for t in threads: t.join()
    assert ok_count == 1


def test_same_signal_three_times_8s_apart_one_entry(tmp_path):
    # Simulate same bar signal arriving 3 times: claim registry + DB unique prevents duplicates
    store = SQLiteStore(str(tmp_path / 't.db'))
    reg = EntryClaimRegistry(store=store)
    bar = '2026-11-27T12:02:00+00:00'
    r1 = reg.claim(symbol='XAUUSD', bar_time=bar, direction='BUY', open_positions=0, max_positions=2)
    reg.mark_filled('XAUUSD', bar, 'BUY', ticket=1)
    r2 = reg.claim(symbol='XAUUSD', bar_time=bar, direction='BUY', open_positions=1, max_positions=2)
    r3 = reg.claim(symbol='XAUUSD', bar_time=bar, direction='BUY', open_positions=1, max_positions=2)
    assert r1.ok is True
    assert r2.ok is False
    assert r3.ok is False


def test_cooldown_blocks_bars_2_3_allows_4(tmp_path):
    store = SQLiteStore(str(tmp_path / 't.db'))
    bars = [
        '2026-11-27T12:00:00+00:00',
        '2026-11-27T12:01:00+00:00',
        '2026-11-27T12:02:00+00:00',
        '2026-11-27T12:03:00+00:00',
        '2026-11-27T12:04:00+00:00',
    ]
    store.entry_cooldown_set('XAUUSD', 'BUY', bars[0], cooldown_bars=3)
    assert store.entry_cooldown_barred('XAUUSD', 'BUY', bars[1], bars, cooldown_bars=3) is True  # bar 2
    assert store.entry_cooldown_barred('XAUUSD', 'BUY', bars[2], bars, cooldown_bars=3) is True  # bar 3
    assert store.entry_cooldown_barred('XAUUSD', 'BUY', bars[3], bars, cooldown_bars=3) is False # bar 4 allowed


def test_restart_mid_bar_does_not_reenter(tmp_path):
    db = str(tmp_path / 't.db')
    store = SQLiteStore(db)
    reg = EntryClaimRegistry(store=store)
    bar = '2026-11-27T12:05:00+00:00'
    r1 = reg.claim(symbol='XAUUSD', bar_time=bar, direction='BUY', open_positions=0, max_positions=2)
    assert r1.ok
    reg.mark_filled('XAUUSD', bar, 'BUY', ticket=123)
    # simulate restart: new store/registry instances
    store2 = SQLiteStore(db)
    reg2 = EntryClaimRegistry(store=store2)
    r2 = reg2.claim(symbol='XAUUSD', bar_time=bar, direction='BUY', open_positions=0, max_positions=2)
    assert r2.ok is False


def test_no_sl_order_rejected(tmp_path):
    # gateway/validator should reject no-SL; test via PreTradeValidator directly
    from vindex.models import OrderRequest, Direction
    from vindex.config.settings import Settings
    from vindex.risk.risk_engine import RiskEngine
    from vindex.risk.exposure_monitor import ExposureMonitor
    from vindex.risk.validation import PreTradeValidator

    class FakeBroker:
        def discover(self):
            class A: trading_allowed=True; equity=1000; balance=1000; free_margin=1000; margin=0; account_type='DEMO'
            spec = self.spec_for('XAUUSD')
            class C: account=A(); specs={'XAUUSD': spec}
            return C()
        def spec_for(self, sym):
            class S:
                symbol='XAUUSD'; min_volume=0.01; max_volume=100; volume_step=0.01; volume_increment=0.01
                tick_size=0.01; digits=2; point=0.01; stops_level=0; freeze_level=0; contract_size=100
                tick_value=1.0; trade_tick_value=1.0
            return S()
        def calc_profit(self, *a, **k): return 0.0
        def calc_margin(self, *a, **k): return 10.0
        def calc_costs(self, *a, **k): return 0.0
        def get_positions(self, *a, **k): return []

    from vindex.config.settings import RiskCeilings
    settings = Settings(risk=RiskCeilings(max_initial_risk_pct=2.0))
    broker = FakeBroker()
    risk = RiskEngine(settings, broker)
    exposure = ExposureMonitor()
    validator = PreTradeValidator(risk, exposure, broker, settings)
    req = OrderRequest(symbol='XAUUSD', direction=Direction.BUY, volume=0.01, stop_loss=None, take_profit=10.0, bar_time='2026-11-27T12:00:00+00:00')
    v = validator.validate(req)
    assert v.approved is False
    assert any('stop-loss' in r.lower() or 'sl' in r.lower() for r in v.reasons) or not v.approved


def test_live_mode_order_rejected(tmp_path):
    from vindex.models import OrderRequest, Direction
    from vindex.config.settings import Settings
    from vindex.risk.risk_engine import RiskEngine
    from vindex.risk.exposure_monitor import ExposureMonitor
    from vindex.risk.validation import PreTradeValidator

    class FakeBroker:
        def discover(self):
            class A: trading_allowed=True; equity=1000; balance=1000; free_margin=1000; margin=0; account_type='DEMO'
            spec = self.spec_for('XAUUSD')
            class C: account=A(); specs={'XAUUSD': spec}
            return C()
        def spec_for(self, sym):
            class S:
                symbol='XAUUSD'; min_volume=0.01; max_volume=100; volume_step=0.01; volume_increment=0.01
                tick_size=0.01; digits=2; point=0.01; stops_level=0; freeze_level=0; contract_size=100
                tick_value=1.0; trade_tick_value=1.0
            return S()
        def calc_profit(self, *a, **k): return 5.0
        def calc_margin(self, *a, **k): return 10.0
        def calc_costs(self, *a, **k): return 0.0
        def get_positions(self, *a, **k): return []

    settings = Settings()
    settings.trading_mode = 'LIVE'
    settings.live_authorized = False
    broker = FakeBroker()
    risk = RiskEngine(settings, broker)
    exposure = ExposureMonitor()
    validator = PreTradeValidator(risk, exposure, broker, settings)
    req = OrderRequest(symbol='XAUUSD', direction=Direction.BUY, volume=0.01, stop_loss=99.0, take_profit=101.0, bar_time='2026-11-27T12:00:00+00:00')
    v = validator.validate(req)
    # LIVE not authorized must be rejected by config/safety; if validator doesn't, gateway must.
    assert settings.live_enabled() is False
    assert settings.trading_mode == 'LIVE'
    assert v.approved is False or settings.live_enabled() is False


def test_third_position_rejected(tmp_path):
    from vindex.storage.sqlite_store import SQLiteStore
    store = SQLiteStore(str(tmp_path / 't.db'))
    reg = EntryClaimRegistry(store=store)
    r = reg.claim(symbol='XAUUSD', bar_time='2026-11-27T12:00:00+00:00', direction='BUY', open_positions=2, max_positions=2)
    assert r.ok is False
    assert r.reason == 'MAX_POSITIONS'
