import json
from vindex.config.live_trading import get_live_trading_status, enable_live_trading, disable_live_trading


class S:
    trading_mode = 'DEMO'
    live_authorized = False


def test_demo_account_cannot_enable(tmp_path, monkeypatch):
    import vindex.config.live_trading as lt
    monkeypatch.setattr(lt, 'STATE_FILE', tmp_path / 'live.json')
    status = enable_live_trading(settings=S(), account={'account_mode':'DEMO','broker':'FBS','server':'FBS-Demo'}, mt5_connected=True, actor='test', confirm='ENABLE LIVE')
    assert status['ok'] is False
    assert status['live_authorized'] is False
    assert 'DEMO_OR_CONTEST_ACCOUNT' in status['activation_blockers']


def test_disable_sets_authorized_false(tmp_path, monkeypatch):
    import vindex.config.live_trading as lt
    monkeypatch.setattr(lt, 'STATE_FILE', tmp_path / 'live.json')
    # seed as enabled (even though unrealistic) then disable
    lt.save_live_state({'live_authorized': True, 'reason':'test'})
    out = disable_live_trading(settings=S(), account={'account_mode':'DEMO'}, mt5_connected=True, actor='test')
    assert out['ok'] is True
    assert out['live_authorized'] is False


def test_enable_requires_confirmation(tmp_path, monkeypatch):
    import vindex.config.live_trading as lt
    monkeypatch.setattr(lt, 'STATE_FILE', tmp_path / 'live.json')
    out = enable_live_trading(settings=S(), account={'account_mode':'LIVE','broker':'FBS','server':'FBS-Live'}, mt5_connected=True, actor='test', confirm='NO')
    assert out['ok'] is False
    assert out['error'] == 'CONFIRMATION_REQUIRED'
