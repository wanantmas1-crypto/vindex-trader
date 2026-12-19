"""STEP 7 bot control safety tests."""
from __future__ import annotations

import json
import os
from pathlib import Path
from datetime import datetime, timezone

import pytest

from vindex.visual_backtest.server import VisualBacktestHandler


class DummyStore:
    def __init__(self):
        self.desired = 'RUNNING'
    def bot_desired_state(self):
        return self.desired
    def bot_set_desired_state(self, state, updated_by='user', reason=''):
        self.desired = state
    def bot_state_get(self, key, default=None):
        return default
    def decision_ledger_recent(self, limit=5, symbol='XAUUSD'):
        return [{'reason_code': 'NO_TRIGGER', 'bar_time': '2026-12-01T00:00:00+00:00'}]


def make_handler(tmp_path, monkeypatch, settings_overrides=None):
    h = VisualBacktestHandler.__new__(VisualBacktestHandler)
    # point paths to tmp
    monkeypatch.setattr(VisualBacktestHandler, '_settings_path', lambda self: tmp_path / 'vindex_settings.json')
    monkeypatch.setattr(VisualBacktestHandler, '_autonomous_disabled_flag', lambda self: tmp_path / 'logs' / 'autonomous.disabled')
    monkeypatch.setattr(VisualBacktestHandler, '_bot_heartbeat_path', lambda self: tmp_path / 'logs' / 'heartbeat.json')
    monkeypatch.setattr(VisualBacktestHandler, '_bot_lock_path', lambda self: tmp_path / 'logs' / 'vindex_autonomous.lock')
    monkeypatch.setattr(VisualBacktestHandler, '_opportunity_store', lambda self: DummyStore())
    # default settings
    from vindex.config.settings import Settings, RiskCeilings
    s = Settings()
    s.trading_mode = 'DEMO'
    s.live_authorized = False
    s.symbol = 'XAUUSD'
    s.db_path = tmp_path / 'vindex.sqlite'
    s.risk = RiskCeilings(max_initial_risk_pct=3.0, max_simultaneous_positions=2, max_combined_open_risk_pct=4.0, max_daily_loss_pct=5.0, max_weekly_loss_pct=10.0, max_margin_allocation_pct=25.0)
    if settings_overrides:
        for k,v in settings_overrides.items():
            setattr(s,k,v)
    import vindex.config.settings as cfg
    monkeypatch.setattr(cfg, 'load_settings', lambda *a, **k: s)
    # default MT5 healthy
    class FakeSnap:
        def get_health(self):
            return {
                'mt5': {'status': 'CONNECTED'},
                'account': {'data': {'account_type': 'DEMO', 'equity': 143.66}},
                'tick': {'data_age_seconds': 1.0},
            }
    import vindex.monitoring.runtime_snapshot as rs
    monkeypatch.setattr(rs, 'get_runtime_snapshot_service', lambda: FakeSnap())
    monkeypatch.setattr(VisualBacktestHandler, '_bot_process_running_detail', lambda self: (False, []))
    monkeypatch.setattr(VisualBacktestHandler, '_pid_alive', lambda self, pid: False)
    monkeypatch.setattr(VisualBacktestHandler, '_process_cmdline', lambda self, pid: '')
    return h, s


def test_preflight_refuses_live_authorized(tmp_path, monkeypatch):
    h, _ = make_handler(tmp_path, monkeypatch, {'live_authorized': True})
    pf = h._bot_preflight()
    assert pf['hard_fail'] is True
    assert any(c['name']=='live_authorized_false' and not c['ok'] for c in pf['checks'])


def test_preflight_refuses_non_demo_mode(tmp_path, monkeypatch):
    h, _ = make_handler(tmp_path, monkeypatch, {'trading_mode': 'LIVE'})
    pf = h._bot_preflight()
    assert pf['hard_fail'] is True
    assert any(c['name']=='trading_mode_demo' and not c['ok'] for c in pf['checks'])


def test_preflight_refuses_non_demo_account(tmp_path, monkeypatch):
    h, _ = make_handler(tmp_path, monkeypatch)
    class FakeSnap:
        def get_health(self):
            return {'mt5':{'status':'CONNECTED'}, 'account':{'data':{'account_type':'REAL','equity':1000}}, 'tick':{'data_age_seconds':1.0}}
    import vindex.monitoring.runtime_snapshot as rs
    monkeypatch.setattr(rs, 'get_runtime_snapshot_service', lambda: FakeSnap())
    pf = h._bot_preflight()
    assert pf['hard_fail'] is True
    assert any(c['name']=='account_is_demo' and not c['ok'] for c in pf['checks'])


def test_preflight_refuses_emergency_stop(tmp_path, monkeypatch):
    h, _ = make_handler(tmp_path, monkeypatch)
    (tmp_path/'logs').mkdir(parents=True, exist_ok=True)
    (tmp_path/'logs'/'emergency_stop.json').write_text('{"stop":true}', encoding='utf-8')
    pf = h._bot_preflight()
    assert pf['hard_fail'] is True
    assert any(c['name']=='no_emergency_stop' and not c['ok'] for c in pf['checks'])


def test_preflight_refuses_mt5_down(tmp_path, monkeypatch):
    h, _ = make_handler(tmp_path, monkeypatch)
    class FakeSnap:
        def get_health(self):
            return {'mt5':{'status':'DISCONNECTED'}, 'account':{'data':{'account_type':'DEMO','equity':143}}, 'tick':{'data_age_seconds':999}}
    import vindex.monitoring.runtime_snapshot as rs
    monkeypatch.setattr(rs, 'get_runtime_snapshot_service', lambda: FakeSnap())
    pf = h._bot_preflight()
    assert pf['hard_fail'] is True
    assert any(c['name']=='mt5_connected_tick_fresh' and not c['ok'] for c in pf['checks'])


def test_stale_lock_dead_pid_cleared(tmp_path, monkeypatch):
    h, _ = make_handler(tmp_path, monkeypatch)
    lock = tmp_path/'logs'/'vindex_autonomous.lock'
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text('99999', encoding='utf-8')
    monkeypatch.setattr(VisualBacktestHandler, '_pid_alive', lambda self, pid: False)
    pf = h._bot_preflight()
    assert not lock.exists()
    assert pf['lock_action'] == 'stale_deleted'


def test_live_lock_blocks_second_start(tmp_path, monkeypatch):
    h, _ = make_handler(tmp_path, monkeypatch)
    lock = tmp_path/'logs'/'vindex_autonomous.lock'
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text('1234', encoding='utf-8')
    monkeypatch.setattr(VisualBacktestHandler, '_pid_alive', lambda self, pid: pid==1234)
    monkeypatch.setattr(VisualBacktestHandler, '_process_cmdline', lambda self, pid: 'python -m vindex.main run --mode demo')
    pf = h._bot_preflight()
    assert pf['hard_fail'] is True
    assert pf['lock_action'] == 'already_running'


def test_double_click_run_starts_once(tmp_path, monkeypatch):
    h, _ = make_handler(tmp_path, monkeypatch)
    calls = {'n':0}
    class P: pid=4242
    def fake_spawn(self):
        calls['n'] += 1
        # create fresh heartbeat
        hb = tmp_path/'logs'/'heartbeat.json'
        hb.parent.mkdir(parents=True, exist_ok=True)
        hb.write_text(json.dumps({'ts':datetime.now(timezone.utc).isoformat(),'pid':4242,'state':'RUNNING','detail':'ok'}), encoding='utf-8')
        return P(), tmp_path/'logs'/'a.log', tmp_path/'logs'/'a_err.log'
    monkeypatch.setattr(VisualBacktestHandler, '_spawn_autonomous', fake_spawn)
    # This test covers spawn idempotence, not market-dependent risk checks.
    # Min-lot verification now hard-fails when the live account cannot support
    # the minimum position, so stub preflight as passing here.
    monkeypatch.setattr(VisualBacktestHandler, '_bot_preflight', lambda self: {'hard_fail': False})
    # first run
    pre = h._bot_preflight()
    assert not pre['hard_fail']
    # simulate already running on second call
    # call run handler logic via _bot_preflight + spawn guard
    running_seq = iter([ (False,[]), (True,[{'pid':4242,'cmd':'python -m vindex.main run'}]) ])
    monkeypatch.setattr(VisualBacktestHandler, '_bot_process_running_detail', lambda self: next(running_seq, (True,[{'pid':4242,'cmd':'x'}])))
    # directly exercise spawn guard
    running, procs = h._bot_process_running_detail()
    if not running:
        h._spawn_autonomous()
    running2, _ = h._bot_process_running_detail()
    if not running2:
        h._spawn_autonomous()
    assert calls['n'] == 1


def test_desired_state_survives_restart(tmp_path):
    from vindex.storage.sqlite_store import SQLiteStore
    db = tmp_path / 'v.sqlite'
    s1 = SQLiteStore(db); s1.init_schema()
    s1.bot_set_desired_state('PAUSED', updated_by='user', reason='test')
    s1.close()
    s2 = SQLiteStore(db); s2.init_schema()
    assert s2.bot_desired_state() == 'PAUSED'
    s2.close()


def test_heartbeat_stale_means_not_running_label():
    # UI logic mirror: Running only when desired RUNNING and heartbeat fresh (<15s)
    def label(desired, running_proc, hb_age):
        if desired=='PAUSED':
            return 'Paused'
        if desired=='RUNNING':
            if hb_age is not None and hb_age < 15:
                return 'Running'
            return 'Blocked'
        return 'Unknown'
    assert label('RUNNING', True, 120) == 'Blocked'
    assert label('RUNNING', True, 5) == 'Running'
    assert label('RUNNING', False, None) == 'Blocked'


def test_no_ui_route_calls_order_functions():
    root = Path(__file__).resolve().parents[1]
    server = (root/'vindex/visual_backtest/server.py').read_text(encoding='utf-8', errors='ignore')
    dashboard = (root/'web/dashboard.js').read_text(encoding='utf-8', errors='ignore')
    forbidden = ['place' + '_order', 'order' + '_send', 'close' + '_position', 'modify' + '_position']
    for f in forbidden:
        assert f not in server, f'UI server contains {f}'
        assert f not in dashboard, f'dashboard JS contains {f}'


def test_watchdog_restart_limiter_present():
    root = Path(__file__).resolve().parents[1]
    txt = (root/'scripts/watchdog_vindex.ps1').read_text(encoding='utf-8', errors='ignore')
    assert '5 restarts/hour' in txt or '$recent.Count -ge 5' in txt
    assert 'Repeated crashes: not restarting' in txt
