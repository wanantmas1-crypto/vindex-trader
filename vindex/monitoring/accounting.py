"""P0c: MT5-deal-authoritative accounting and reconciliation overlay.

Read-only with respect to broker/orders. Writes only additive reconciliation/audit
rows to local SQLite. Historical trade_journal rows are never overwritten.
"""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any, Optional
import json

from vindex.monitoring.journal_reconcile import group_deals_by_position, load_mt5_deals, load_journal_rows


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except Exception:
        return default


def _deal_get(d: Any, name: str, default: Any = None) -> Any:
    if isinstance(d, dict):
        return d.get(name, default)
    return getattr(d, name, default)


def _normalize_deal(d: Any) -> dict:
    # accepts dict (from broker adapter) or MT5 deal object
    deal_time = _deal_get(d, 'deal_time_utc')
    if not deal_time:
        t = _deal_get(d, 'time')
        try:
            if t:
                deal_time = datetime.fromtimestamp(int(t), tz=timezone.utc).isoformat()
        except Exception:
            deal_time = None
    fee_raw = _deal_get(d, 'fee', None)
    return {
        'provider': str(_deal_get(d, 'provider', 'mt5') or 'mt5'),
        'deal_id': int(_deal_get(d, 'deal_id', _deal_get(d, 'ticket', 0)) or 0),
        'position_id': int(_deal_get(d, 'position_id', 0) or 0),
        'order_id': int(_deal_get(d, 'order_id', _deal_get(d, 'order', 0)) or 0),
        'symbol': str(_deal_get(d, 'symbol', '') or ''),
        'deal_type': str(_deal_get(d, 'deal_type', _deal_get(d, 'type', '')) or ''),
        'entry_type': str(_deal_get(d, 'entry_type', _deal_get(d, 'entry', '')) or ''),
        'volume': _safe_float(_deal_get(d, 'volume', 0.0)),
        'price': _safe_float(_deal_get(d, 'price', 0.0)),
        'profit': _safe_float(_deal_get(d, 'profit', 0.0)),
        'commission': _safe_float(_deal_get(d, 'commission', 0.0)),
        'swap': _safe_float(_deal_get(d, 'swap', 0.0)),
        'fee': _safe_float(fee_raw, 0.0) if fee_raw is not None else None,
        'fee_available': fee_raw is not None,
        'magic': int(_deal_get(d, 'magic', 0) or 0),
        'comment': str(_deal_get(d, 'comment', '') or ''),
        'deal_time_utc': deal_time,
        'raw': d if isinstance(d, dict) else None,
    }


def aggregate_position_deals(position_id: int, deals: list[Any]) -> dict:
    pid = int(position_id)
    norm = [_normalize_deal(d) for d in (deals or [])]
    norm = [d for d in norm if int(d.get('position_id') or 0) == pid and int(d.get('deal_id') or 0) > 0]
    # idempotent de-dup by deal_id
    by_id = {int(d['deal_id']): d for d in norm}
    deduped = [by_id[k] for k in sorted(by_id.keys())]
    gross = sum(_safe_float(d.get('profit')) for d in deduped)
    commission = sum(_safe_float(d.get('commission')) for d in deduped)
    swap = sum(_safe_float(d.get('swap')) for d in deduped)
    fees = [d.get('fee') for d in deduped if d.get('fee') is not None]
    fee = sum(_safe_float(x) for x in fees) if fees else 0.0
    fee_available = len(fees) > 0
    net = gross + commission + swap + fee
    volume = sum(_safe_float(d.get('volume')) for d in deduped)
    times = [d.get('deal_time_utc') for d in deduped if d.get('deal_time_utc')]
    return {
        'mt5_position_id': pid,
        'deal_count': len(deduped),
        'deal_ids': [int(d['deal_id']) for d in deduped],
        'broker_gross': round(gross, 2),
        'broker_commission': round(commission, 2),
        'broker_swap': round(swap, 2),
        'broker_fee': round(fee, 2),
        'broker_fee_available': fee_available,
        'broker_net': round(net, 2),
        'volume': round(volume, 4),
        'open_time_utc': min(times) if times else None,
        'close_time_utc': max(times) if times else None,
        'deals': deduped,
    }


def fetch_position_deals(broker: Any, position_id: int, *, symbol: str = 'XAUUSD', days_back: int = 30) -> list[dict]:
    pid = int(position_id)
    # Prefer broker adapter method when present
    fn = getattr(broker, 'get_position_deals', None)
    if callable(fn):
        try:
            deals = fn(pid, symbol=symbol, days_back=days_back) or []
            return [_normalize_deal(d) for d in deals]
        except Exception:
            pass
    # Fallback to MT5 history via reconcile helper (read-only)
    now = datetime.now(timezone.utc)
    deals = load_mt5_deals(now - timedelta(days=max(1, int(days_back))), now, symbol=symbol)
    out = []
    for d in deals or []:
        try:
            if int(_deal_get(d, 'position_id', 0) or 0) == pid:
                out.append(_normalize_deal(d))
        except Exception:
            continue
    return out


def resolve_closed_position_accounting(
    *,
    broker: Any,
    store: Any = None,
    journal_ticket: int,
    symbol: str = 'XAUUSD',
    journal_net: Optional[float] = None,
    days_back: int = 30,
) -> dict:
    """Resolve authoritative realised P&L for a closed position by MT5 position_id/ticket.

    Returns a dict with status matched/missing_deals/unresolved and broker net fields.
    Never fabricates missing broker values.
    """
    pid = int(journal_ticket)
    result = {
        'journal_ticket': pid,
        'mt5_position_id': pid,
        'symbol': symbol,
        'status': 'unresolved',
        'broker_net': None,
        'broker_gross': None,
        'broker_commission': None,
        'broker_swap': None,
        'broker_fee': None,
        'journal_net': None if journal_net is None else round(_safe_float(journal_net), 2),
        'difference_net': None,
        'deal_count': 0,
        'deal_ids': [],
        'open_time_utc': None,
        'close_time_utc': None,
        'last_seen_at_utc': _now_iso(),
        'reconciled_at_utc': None,
        'note': '',
        'deals': [],
    }
    try:
        deals = fetch_position_deals(broker, pid, symbol=symbol, days_back=days_back)
    except Exception as e:
        result['note'] = f'deal_fetch_error:{e}'
        _persist(store, result)
        return result

    # Persist raw deals idempotently (additive audit)
    if store is not None:
        for d in deals:
            try:
                store.upsert_broker_deal(d)
            except Exception:
                pass

    agg = aggregate_position_deals(pid, deals)
    result.update({k: agg.get(k) for k in ('deal_count','deal_ids','broker_gross','broker_commission','broker_swap','broker_fee','broker_net','open_time_utc','close_time_utc','deals')})
    if agg['deal_count'] <= 0:
        result['status'] = 'missing_deals'
        result['broker_net'] = None
        result['broker_gross'] = None
        result['broker_commission'] = None
        result['broker_swap'] = None
        result['broker_fee'] = None
        result['note'] = 'No MT5 deals found for position yet; not marking realised P&L authoritative.'
        _persist(store, result)
        return result

    # Status: matched when we have broker deals. Difference is diagnostic only.
    result['status'] = 'matched'
    result['reconciled_at_utc'] = _now_iso()
    if journal_net is not None:
        result['difference_net'] = round(_safe_float(journal_net) - _safe_float(result['broker_net']), 2)
        if abs(result['difference_net']) > 0.01:
            result['status'] = 'mismatch'  # broker still authoritative; flagged for audit
            result['note'] = 'Broker deals found but journal net differs; broker net is authoritative.'
        else:
            result['note'] = 'Broker deals matched journal net within tolerance.'
    else:
        result['note'] = 'Broker deals found; authoritative net computed.'
    _persist(store, result)
    return result


def _persist(store: Any, result: dict) -> None:
    if store is None:
        return
    try:
        store.upsert_trade_reconciliation(result)
    except Exception:
        pass


def reconcile_journal_rows(
    *,
    store: Any,
    broker: Any = None,
    db_path: str = None,
    symbol: str = 'XAUUSD',
    days: int = 90,
    journal_rows: Optional[list[dict]] = None,
    deals: Optional[list[Any]] = None,
) -> dict:
    """Reconcile journal rows against MT5 deals and persist additive overlay rows."""
    now = datetime.now(timezone.utc)
    rows = list(journal_rows) if journal_rows is not None else load_journal_rows(db_path) if db_path else []
    if deals is None and broker is not None:
        try:
            deals = load_mt5_deals(now - timedelta(days=max(1, int(days))), now, symbol=symbol)
        except Exception:
            deals = []
    if deals is None:
        deals = load_mt5_deals(now - timedelta(days=max(1, int(days))), now, symbol=symbol) if db_path is not None else []
    raw_deals = list(deals or [])
    grouped = group_deals_by_position(raw_deals)
    broker_deals_persisted = 0
    # Persist normalized raw deals (additive, idempotent) for auditability.
    for d in raw_deals:
        try:
            nd = _normalize_deal(d)
            if not nd.get('deal_id') and not nd.get('position_id'):
                continue
            if store is not None and hasattr(store, 'upsert_broker_deal'):
                store.upsert_broker_deal(nd)
                broker_deals_persisted += 1
        except Exception:
            continue
    out_rows = []
    matched = mismatch = unresolved = missing = 0
    broker_net_total = 0.0
    journal_net_total = 0.0
    for j in rows:
        ticket = int(_safe_float(j.get('ticket')))
        if ticket <= 0:
            continue
        journal_net = _safe_float(j.get('net_profit'))
        if journal_net == 0.0 and j.get('gross_profit') is not None:
            journal_net = _safe_float(j.get('gross_profit')) - _safe_float(j.get('cost'))
        journal_net_total += journal_net
        g = grouped.get(ticket)
        rec = {
            'journal_ticket': ticket,
            'mt5_position_id': ticket,
            'symbol': j.get('symbol') or symbol,
            'status': 'missing_deals',
            'broker_net': None,
            'broker_gross': None,
            'broker_commission': None,
            'broker_swap': None,
            'broker_fee': None,
            'journal_net': round(journal_net, 2),
            'difference_net': None,
            'deal_count': 0,
            'deal_ids': [],
            'open_time_utc': None,
            'close_time_utc': j.get('exit_time') or j.get('created_at'),
            'last_seen_at_utc': _now_iso(),
            'reconciled_at_utc': None,
            'note': 'No MT5 deals found for this journal ticket/position.',
            'raw': {'journal': j},
        }
        if g is not None:
            broker_net = _safe_float(g.get('net_profit'))
            broker_gross = _safe_float(g.get('profit'))
            commission = _safe_float(g.get('commission'))
            swap = _safe_float(g.get('swap'))
            fee = 0.0
            diff = round(journal_net - broker_net, 2)
            status = 'matched' if abs(diff) <= 0.01 else 'mismatch'
            rec.update({
                'status': status,
                'broker_net': round(broker_net, 2),
                'broker_gross': round(broker_gross, 2),
                'broker_commission': round(commission, 2),
                'broker_swap': round(swap, 2),
                'broker_fee': round(fee, 2),
                'difference_net': diff,
                'deal_count': int(g.get('deals') or 0),
                'deal_ids': [],
                'reconciled_at_utc': _now_iso(),
                'note': 'Broker deals authoritative.' if status == 'matched' else 'Broker deals authoritative; journal differs.',
                'raw': {'journal': j, 'broker': {k:v for k,v in g.items() if k != 'deals_list'}},
            })
            broker_net_total += broker_net
            if status == 'matched':
                matched += 1
            else:
                mismatch += 1
        else:
            # Distinct pending state for recent/unresolved closes; old missing stays missing_deals.
            is_pending = False
            try:
                et = j.get('exit_time') or j.get('created_at')
                if et:
                    from dateutil.parser import isoparse
                    edt = isoparse(str(et))
                    if edt.tzinfo is None: edt = edt.replace(tzinfo=timezone.utc)
                    age_h = (now - edt.astimezone(timezone.utc)).total_seconds() / 3600.0
                    is_pending = age_h <= 24.0
            except Exception:
                is_pending = False
            if is_pending:
                rec['status'] = 'pending_reconciliation'
                rec['note'] = 'No MT5 deals found yet for recent close; pending reconciliation (not realized).'
                unresolved += 1
            else:
                missing += 1
        _persist(store, rec)
        out_rows.append(rec)
    summary = {
        'success': True,
        'source': 'mt5_deals_authoritative_overlay',
        'broker_history_read_only': True,
        'local_overlay_persisted': bool(store is not None),
        'broker_deals_persisted': int(broker_deals_persisted),
        'read_only': True,  # legacy alias: broker history read-only; local overlay persistence is additive
        'generated_at': _now_iso(),
        'window_days': int(days),
        'symbol': symbol,
        'journal_rows': len(out_rows),
        'matched': matched,
        'mismatch': mismatch,
        'missing_deals': missing,
        'pending_reconciliation': unresolved,
        'unresolved': unresolved,
        'broker_net_total': round(broker_net_total, 2),
        'journal_net_total': round(journal_net_total, 2),
        'difference_net_total': round(journal_net_total - broker_net_total, 2),
        'reconciled': (len(out_rows) > 0 and mismatch == 0 and missing == 0 and unresolved == 0),
        'rows': out_rows,
        'note': 'Broker MT5 deals are authoritative for realised P&L. Journal rows preserved. Pending/missing/unresolved rows excluded from learning/EV. Broker history was read-only; local reconciliation overlay/deal rows were persisted additively.',
    }
    return summary
