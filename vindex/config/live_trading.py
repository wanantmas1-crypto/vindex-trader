from __future__ import annotations
import json, os, tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STATE_FILE = Path.home() / '.vindex' / 'live_trading_state.json'


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_state() -> dict[str, Any]:
    return {
        'live_authorized': False,
        'last_changed_at': None,
        'last_changed_by': None,
        'reason': 'default_disabled',
        'account_mode_at_change': None,
        'broker': None,
        'server': None,
    }


def load_live_state() -> dict[str, Any]:
    try:
        if STATE_FILE.exists():
            data = json.loads(STATE_FILE.read_text(encoding='utf-8'))
            base = _default_state()
            base.update({k: v for k, v in (data or {}).items() if k in base})
            base['live_authorized'] = bool(base.get('live_authorized', False))
            return base
    except Exception:
        pass
    return _default_state()


def save_live_state(state: dict[str, Any]) -> dict[str, Any]:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    base = _default_state()
    base.update(state or {})
    base['live_authorized'] = bool(base.get('live_authorized', False))
    fd, tmp = tempfile.mkstemp(prefix='live_trading_', suffix='.json', dir=str(STATE_FILE.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(base, f, ensure_ascii=False, indent=2)
        os.replace(tmp, STATE_FILE)
    finally:
        try:
            if os.path.exists(tmp): os.remove(tmp)
        except Exception:
            pass
    return base


def _account_mode_name(trade_mode: Any) -> str:
    try:
        m = int(trade_mode)
    except Exception:
        return 'UNKNOWN'
    return {0: 'DEMO', 1: 'CONTEST', 2: 'LIVE'}.get(m, 'UNKNOWN')


def get_live_trading_status(*, settings: Any = None, account: dict | None = None, mt5_connected: bool | None = None, bot_running: bool = False) -> dict[str, Any]:
    state = load_live_state()
    acct_mode = (account or {}).get('account_mode') or (account or {}).get('mode') or _account_mode_name((account or {}).get('trade_mode'))
    broker = (account or {}).get('broker') or (account or {}).get('company') or state.get('broker')
    server = (account or {}).get('server') or state.get('server')
    trading_mode = str(getattr(settings, 'trading_mode', 'DEMO') or 'DEMO').upper() if settings else 'DEMO'
    blockers = []
    if mt5_connected is not True:
        blockers.append('MT5_NOT_CONNECTED')
    if str(acct_mode).upper() != 'LIVE':
        blockers.append('ACCOUNT_NOT_LIVE')
    if str(acct_mode).upper() in ('DEMO', 'CONTEST'):
        blockers.append('DEMO_OR_CONTEST_ACCOUNT')
    if trading_mode != 'LIVE':
        blockers.append('TRADING_MODE_NOT_LIVE')
    effective = bool(state.get('live_authorized')) and len(blockers) == 0
    return {
        'live_authorized': effective,
        'stored_live_authorized': bool(state.get('live_authorized')),
        'trading_mode': trading_mode,
        'account_mode': str(acct_mode).upper() if acct_mode else 'UNKNOWN',
        'account_connected': bool(mt5_connected),
        'broker': broker,
        'server': server,
        'execution_allowed': effective and str(acct_mode).upper() == 'LIVE' and trading_mode == 'LIVE',
        'bot_running': bool(bot_running),
        'activation_blockers': blockers,
        'last_changed_at': state.get('last_changed_at'),
        'last_changed_by': state.get('last_changed_by'),
        'reason': state.get('reason'),
    }


def enable_live_trading(*, settings: Any = None, account: dict | None = None, mt5_connected: bool | None = None, actor: str = 'dashboard', confirm: str = '') -> dict[str, Any]:
    status = get_live_trading_status(settings=settings, account=account, mt5_connected=mt5_connected)
    if confirm != 'ENABLE LIVE':
        status['ok'] = False
        status['error'] = 'CONFIRMATION_REQUIRED'
        status['activation_blockers'] = ['CONFIRMATION_REQUIRED'] + [b for b in status.get('activation_blockers', []) if b != 'CONFIRMATION_REQUIRED']
        return status
    if status['activation_blockers']:
        status['ok'] = False
        status['error'] = 'ACTIVATION_BLOCKED'
        return status
    state = load_live_state()
    state.update({
        'live_authorized': True,
        'last_changed_at': _utcnow(),
        'last_changed_by': actor,
        'reason': 'enabled_after_checks',
        'account_mode_at_change': status.get('account_mode'),
        'broker': status.get('broker'),
        'server': status.get('server'),
    })
    save_live_state(state)
    out = get_live_trading_status(settings=settings, account=account, mt5_connected=mt5_connected)
    out['ok'] = True
    out['message'] = 'LIVE trading authorized (backend authoritative).'
    return out


def disable_live_trading(*, settings: Any = None, account: dict | None = None, mt5_connected: bool | None = None, actor: str = 'dashboard', reason: str = 'manual_disable') -> dict[str, Any]:
    state = load_live_state()
    state.update({
        'live_authorized': False,
        'last_changed_at': _utcnow(),
        'last_changed_by': actor,
        'reason': reason,
        'account_mode_at_change': (account or {}).get('account_mode') or (account or {}).get('mode'),
        'broker': (account or {}).get('broker') or (account or {}).get('company'),
        'server': (account or {}).get('server'),
    })
    save_live_state(state)
    out = get_live_trading_status(settings=settings, account=account, mt5_connected=mt5_connected)
    out['ok'] = True
    out['message'] = 'LIVE trading disabled. New LIVE entries blocked.'
    return out


def authoritative_live_authorized() -> bool:
    try:
        return bool(load_live_state().get('live_authorized', False))
    except Exception:
        return False
