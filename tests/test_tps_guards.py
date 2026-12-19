from datetime import datetime, timezone, timedelta
import json, os, tempfile
from pathlib import Path as P

from vindex.storage.sqlite_store import SQLiteStore


def test_pending_entry_persists(tmp_path):
    store = SQLiteStore(str(tmp_path/'t.db'))
    store.tps_pending_upsert({'symbol':'XAUUSD','direction':'BUY','trigger_bar_time':'2026-11-27T12:00:00+00:00','bars_waited':0,'details_json':{'x':1}})
    got = store.tps_pending_get('XAUUSD')
    assert got and got['direction']=='BUY' and int(got['bars_waited'])==0
    # simulate restart by reopening
    store2 = SQLiteStore(str(tmp_path/'t.db'))
    got2 = store2.tps_pending_get('XAUUSD')
    assert got2 and got2['trigger_bar_time']=='2026-11-27T12:00:00+00:00'
    store2.tps_pending_delete('XAUUSD')
    assert store2.tps_pending_get('XAUUSD') is None


def test_news_window_config_blocks(tmp_path, monkeypatch):
    # write config in cwd
    cfg = tmp_path/'tps_news_windows.json'
    now = datetime.now(timezone.utc)
    cfg.write_text(json.dumps({'windows':[{'name':'T','start':(now-timedelta(minutes=5)).isoformat(),'end':(now+timedelta(minutes=5)).isoformat()}]}), encoding='utf-8')
    monkeypatch.chdir(tmp_path)
    from vindex.autonomous.selector import AdaptiveSelectionEngine
    sel = object.__new__(AdaptiveSelectionEngine)
    sel._settings = type('S',(),{'project_dir':str(tmp_path)})()
    # call helper
    from vindex.autonomous.selector import _Path as _P
    assert AdaptiveSelectionEngine._tps_news_blocked(sel, now) is True
