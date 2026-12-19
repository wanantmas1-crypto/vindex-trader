from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

# Controlled/manual options snapshot service. No auto-start. No credentials in logs.

def fetch_and_store_snapshot(*, provider, store, symbol: str = 'GLD', classification: str = 'GLD_OPTIONS_PROXY', limit: int = 1000, max_pages: int = 10) -> dict[str, Any]:
    """Fetch a provider snapshot and persist it. Provider must implement fetch_contracts(symbol, limit, max_pages) or get_options_snapshot(symbol).
    """
    if provider is None:
        return {'ok': False, 'error': 'provider_unavailable'}
    snap = None
    if hasattr(provider, 'get_options_snapshot'):
        snap = provider.get_options_snapshot(symbol)
    elif hasattr(provider, 'fetch_contracts'):
        contracts = provider.fetch_contracts(symbol=symbol, limit=limit, max_pages=max_pages)
        snap = {
            'provider': getattr(provider, 'name', 'unknown'),
            'underlying': symbol,
            'feed': 'indicative',
            'proxy_label': classification,
            'data_classification': classification,
            'fetched_at': datetime.now(timezone.utc).isoformat(),
            'total_contracts': len(contracts),
            'with_greeks': sum(1 for c in contracts if getattr(c, 'delta', None) is not None),
            'contracts': [c.__dict__ if hasattr(c,'__dict__') else c for c in contracts],
        }
    else:
        return {'ok': False, 'error': 'unsupported_provider'}
    if not isinstance(snap, dict):
        return {'ok': False, 'error': 'invalid_snapshot'}
    snap.setdefault('data_classification', classification)
    snap.setdefault('proxy_label', classification)
    snap.setdefault('underlying', symbol)
    snap_id = store.save_options_snapshot(snap) if store is not None else None
    return {'ok': True, 'snapshot_id': snap_id, 'fetched_at': snap.get('fetched_at'), 'total_contracts': snap.get('total_contracts'), 'with_greeks': snap.get('with_greeks'), 'data_classification': snap.get('data_classification')}
