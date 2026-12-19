import importlib.util, os
from pathlib import Path

def _load_proxy():
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('vindex_remote_secure_proxy', root / 'vindex' / 'remote' / 'secure_proxy.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def test_remote_proxy_auth(monkeypatch):
    monkeypatch.setenv('VINDEX_REMOTE_TOKEN', 'test-token-123')
    monkeypatch.setenv('VINDEX_ALLOWED_ORIGINS', 'https://vindex-trader.vercel.app')
    m = _load_proxy()
    assert m._check_token('test-token-123') is True
    assert m._check_token('wrong') is False
    assert m._check_token('') is False

def test_remote_proxy_origin_allowlist(monkeypatch):
    monkeypatch.setenv('VINDEX_REMOTE_TOKEN', 'test-token-123')
    monkeypatch.setenv('VINDEX_ALLOWED_ORIGINS', 'https://vindex-trader.vercel.app')
    m = _load_proxy()
    assert m._origin_allowed('https://vindex-trader.vercel.app') is True
    assert m._origin_allowed('https://evil.example') is False
    assert m._origin_allowed('') is False

def test_remote_proxy_read_only_allowlist(monkeypatch):
    monkeypatch.setenv('VINDEX_REMOTE_TOKEN', 'test-token-123')
    monkeypatch.setenv('VINDEX_ALLOWED_ORIGINS', 'https://vindex-trader.vercel.app')
    m = _load_proxy()
    # allowed read endpoints
    for p in ['/api/health','/api/runtime/snapshot','/api/account','/api/positions','/api/market/xauusd/candles','/api/system/health','/api/trading/statistics','/api/trading/history','/api/journal/decisions','/api/opportunities','/api/narrator/feed','/api/decision-ledger','/api/vei/status','/api/backtest/result']:
        assert m._path_allowed('GET', p) is True, p
    # blocked execution/admin/mutation endpoints
    for method, p in [('POST','/api/analysis/validate'),('POST','/api/trading/live-enable'),('POST','/api/trading/live-disable'),('POST','/api/bot/run'),('POST','/api/bot/stop-process'),('POST','/api/settings/risk'),('POST','/api/system/recover'),('POST','/api/chat'),('GET','/api/bot/status'),('GET','/api/settings/risk'),('DELETE','/api/positions/1'),('PUT','/api/orders/1'),('POST','/api/execute')]:
        assert m._path_allowed(method, p) is False, (method,p)
