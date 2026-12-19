from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from vindex.models import Direction, TradeRecord
from vindex.monitoring.accounting import aggregate_position_deals, resolve_closed_position_accounting, reconcile_journal_rows
from vindex.storage.sqlite_store import SQLiteStore


class FakeBroker:
    def __init__(self, deals):
        self._deals = list(deals)
        self.calls = 0

    def get_position_deals(self, position_id: int, *, symbol=None, days_back: int = 30):
        self.calls += 1
        pid = int(position_id)
        return [d for d in self._deals if int(d.get('position_id') or 0) == pid]


def _deal(deal_id, position_id, profit=0.0, commission=0.0, swap=0.0, fee=0.0, volume=0.01, entry_type='1'):
    return {
        'provider': 'mt5',
        'deal_id': deal_id,
        'position_id': position_id,
        'order_id': deal_id,
        'symbol': 'XAUUSD',
        'deal_type': '0',
        'entry_type': entry_type,
        'volume': volume,
        'price': 2000.0,
        'profit': profit,
        'commission': commission,
        'swap': swap,
        'fee': fee,
        'magic': 20261201,
        'comment': 'VINDEX',
        'deal_time_utc': '2026-12-10T12:00:00+00:00',
    }


def test_aggregate_position_deals_sums_costs_and_dedupes():
    deals = [
        _deal(1, 100, profit=10.0, commission=-0.2, swap=-0.1, fee=-0.05, volume=0.02, entry_type='0'),
        _deal(2, 100, profit=5.0, commission=-0.2, swap=-0.1, fee=-0.05, volume=0.01, entry_type='1'),
        _deal(2, 100, profit=5.0, commission=-0.2, swap=-0.1, fee=-0.05, volume=0.01, entry_type='1'),  # duplicate
        _deal(3, 999, profit=99.0),
    ]
    agg = aggregate_position_deals(100, deals)
    assert agg['deal_count'] == 2
    assert agg['deal_ids'] == [1, 2]
    assert agg['broker_gross'] == 15.0
    assert agg['broker_commission'] == -0.4
    assert agg['broker_swap'] == -0.2
    assert agg['broker_fee'] == -0.1
    assert agg['broker_net'] == 14.3
    assert agg['volume'] == 0.03


def test_resolve_closed_position_missing_deals_is_not_fabricated(tmp_path: Path):
    store = SQLiteStore(tmp_path / 't.sqlite')
    broker = FakeBroker([])
    res = resolve_closed_position_accounting(broker=broker, store=store, journal_ticket=123, symbol='XAUUSD', journal_net=1.23)
    assert res['status'] == 'missing_deals'
    assert res['broker_net'] is None
    rows = store.reconciliation_rows()
    assert len(rows) == 1
    assert rows[0]['status'] == 'missing_deals'
    store.close()


def test_resolve_closed_position_matched_and_mismatch(tmp_path: Path):
    store = SQLiteStore(tmp_path / 't.sqlite')
    broker = FakeBroker([
        _deal(10, 555, profit=2.0, commission=-0.1, swap=0.0, fee=0.0),
        _deal(11, 555, profit=1.0, commission=-0.1, swap=-0.2, fee=0.0),
    ])
    res = resolve_closed_position_accounting(broker=broker, store=store, journal_ticket=555, symbol='XAUUSD', journal_net=2.6)
    assert res['status'] == 'matched'
    assert res['broker_net'] == 2.6
    assert res['deal_count'] == 2

    # mismatch: journal says 9.99 but broker is authoritative
    res2 = resolve_closed_position_accounting(broker=broker, store=store, journal_ticket=555, symbol='XAUUSD', journal_net=9.99)
    assert res2['status'] == 'mismatch'
    assert res2['broker_net'] == 2.6
    assert res2['difference_net'] == 7.39
    rows = store.reconciliation_rows()
    assert len(rows) == 1  # idempotent upsert same ticket/position
    assert rows[0]['status'] == 'mismatch'
    store.close()


def test_reconcile_journal_rows_preserves_journal_and_persists_overlay(tmp_path: Path):
    store = SQLiteStore(tmp_path / 't.sqlite')
    # create real journal row
    t = TradeRecord(record_id='r1', timestamp=datetime(2026,12,10,12,0,tzinfo=timezone.utc), symbol='XAUUSD', direction=Direction.BUY, volume=0.01, entry_price=2000.0, ticket=777, contract_size=100.0)
    t.close_record(2001.0, datetime(2026,12,10,12,5,tzinfo=timezone.utc), cost=0.0)
    t.net_profit = 9.99  # legacy wrong value
    store.journal_add(t)
    before = store.journal_all()
    assert len(before) == 1
    assert before[0].net_profit == 9.99

    deals = [
        {'position_id': 777, 'ticket': 1, 'symbol': 'XAUUSD', 'type': 0, 'volume': 0.01, 'profit': 1.0, 'commission': -0.1, 'swap': -0.02, 'time': 1765368000},
        {'position_id': 777, 'ticket': 2, 'symbol': 'XAUUSD', 'type': 1, 'volume': 0.01, 'profit': 0.0, 'commission': 0.0, 'swap': 0.0, 'time': 1765368300},
    ]
    report = reconcile_journal_rows(store=store, broker=None, db_path=str(tmp_path / 't.sqlite'), symbol='XAUUSD', days=365, journal_rows=[{
        'ticket': 777, 'symbol': 'XAUUSD', 'direction': 'BUY', 'volume': 0.01, 'net_profit': 9.99, 'gross_profit': 9.99, 'cost': 0.0
    }], deals=deals)
    assert report['matched'] == 0
    assert report['mismatch'] == 1
    assert report['broker_net_total'] == 0.88
    assert report['difference_net_total'] == 9.11
    # journal preserved
    after = store.journal_all()
    assert len(after) == 1
    assert after[0].net_profit == 9.99
    rows = store.reconciliation_rows()
    assert len(rows) == 1
    assert rows[0]['status'] == 'mismatch'
    assert rows[0]['broker_net'] == 0.88
    store.close()


def test_fee_unavailable_distinguished_from_zero():
    deals = [
        {'deal_id': 1, 'position_id': 100, 'symbol': 'XAUUSD', 'type': 0, 'volume': 0.01, 'profit': 1.0, 'commission': -0.1, 'swap': 0.0, 'time': 1765368000},
    ]
    agg = aggregate_position_deals(100, deals)
    assert agg['broker_fee'] == 0.0
    assert agg['broker_fee_available'] is False


def test_repeated_reconciliation_is_idempotent(tmp_path: Path):
    store = SQLiteStore(tmp_path / 't.sqlite')
    broker = FakeBroker([_deal(10, 555, profit=2.0, commission=-0.1, swap=0.0, fee=0.0)])
    for _ in range(3):
        res = resolve_closed_position_accounting(broker=broker, store=store, journal_ticket=555, symbol='XAUUSD', journal_net=1.9)
    assert res['status'] == 'matched'
    rows = store.reconciliation_rows()
    assert len(rows) == 1
    assert rows[0]['broker_net'] == 1.9
    store.close()

def test_repeated_initialization_safe(tmp_path: Path):
    db = tmp_path / 't.sqlite'
    s1 = SQLiteStore(db)
    s1.close()
    s2 = SQLiteStore(db)  # repeated init/migration should not fail
    s2.close()


def test_duplicate_deal_ingestion_idempotent(tmp_path: Path):
    store = SQLiteStore(tmp_path / 't.sqlite')
    deal = _deal(10, 555, profit=2.0, commission=-0.1, swap=0.0, fee=0.0)
    for _ in range(5):
        store.upsert_broker_deal(deal)
    # resolve should see only 1 deal
    broker = FakeBroker([deal, deal, deal])
    res = resolve_closed_position_accounting(broker=broker, store=store, journal_ticket=555, symbol='XAUUSD', journal_net=1.9)
    assert res['deal_count'] == 1
    assert res['broker_net'] == 1.9
    store.close()
