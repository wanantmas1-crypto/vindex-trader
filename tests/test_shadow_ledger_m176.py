from vindex.vei.store import VEIStore
from vindex.vei.shadow_ledger import record_shadow_evaluation


def test_distinct_evaluations_not_overwritten(tmp_path):
    store = VEIStore(str(tmp_path / 'vei.db'))
    r1 = record_shadow_evaluation(store=store, candidate_id='cand1', symbol='XAUUSD', unified_decision={'decision':'WAIT'})
    r2 = record_shadow_evaluation(store=store, candidate_id='cand1', symbol='XAUUSD', unified_decision={'decision':'WAIT'})
    assert r1['ok'] and r2['ok']
    assert r1['evaluation_id'] != r2['evaluation_id']
    assert r1['ledger_id'] != r2['ledger_id']
    rows = store.list_shadow_ledger(limit=10)
    assert len(rows) == 2


def test_shadow_disabled_does_not_write(tmp_path):
    store = VEIStore(str(tmp_path / 'vei.db'))
    r = record_shadow_evaluation(store=store, enabled=False, candidate_id='cand1', symbol='XAUUSD', unified_decision={'decision':'BUY'})
    assert r['ok'] is True
    assert r.get('skipped') is True
    rows = store.list_shadow_ledger(limit=10)
    assert len(rows) == 0


def test_pagination_and_filter(tmp_path):
    store = VEIStore(str(tmp_path / 'vei.db'))
    for i in range(3):
        record_shadow_evaluation(store=store, candidate_id=f'c{i}', symbol='XAUUSD', unified_decision={'n':i})
    all_rows = store.list_shadow_ledger(limit=10)
    assert len(all_rows) == 3
    page1 = store.list_shadow_ledger(limit=2, offset=0)
    page2 = store.list_shadow_ledger(limit=2, offset=2)
    assert len(page1) == 2
    assert len(page2) == 1
    one = store.list_shadow_ledger(limit=10, candidate_id='c1')
    assert len(one) == 1
    assert one[0]['candidate_id'] == 'c1'
