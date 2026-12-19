from pathlib import Path
from vindex.vei.store import VEIStore
from vindex.vei.shadow_ledger import record_shadow_evaluation, _stable_id


def test_shadow_ledger_persists_and_lists(tmp_path):
    store = VEIStore(str(tmp_path / 'vei.db'))
    res = record_shadow_evaluation(
        store=store,
        candidate_id='cand1',
        symbol='XAUUSD',
        market_data_source='test',
        market_data_ts='2026-12-18T00:00:00Z',
        data_age_seconds=1.0,
        vidollar_decision={'decision':'BUY'},
        selector_decision={'candidate_built':True},
        orchestrator_decision={'decision':'WAIT'},
        unified_decision={'decision':'WAIT','reason':'conflict'},
        entry_hypotheses=[{'model':'bos_pullback','direction':'BUY'}],
        mtf_context={'aligned':False},
        signal_quality={'signal_quality_score':50},
        financial_executability={'status':'UNKNOWN'},
        stop_validation={'valid':True},
        tp_candidates=[{'price':2001.0}],
        costs={'spread':0.2},
        net_rr=[0.4],
        conflicts=['selector_vs_unified'],
        rejection_wait={'reason':'test'},
        missing_data=None,
        component_versions={'test':'1'},
    )
    assert res['ok'] is True
    rows = store.list_shadow_ledger(limit=10)
    assert len(rows) == 1
    r = rows[0]
    assert r['candidate_id'] == 'cand1'
    assert r['symbol'] == 'XAUUSD'
    assert r['vidollar_decision']['decision'] == 'BUY'
    assert r['unified_decision']['decision'] == 'WAIT'
    assert r['differences']['selector_vs_unified'] is True


def test_shadow_ledger_idempotent_stable_id():
    a = _stable_id({'x':1,'y':2})
    b = _stable_id({'y':2,'x':1})
    assert a == b


def test_shadow_ledger_failure_safe(tmp_path):
    # broken store object with no save method
    class BadStore:
        def save_shadow_ledger_entry(self, entry):
            raise RuntimeError('db down')
    res = record_shadow_evaluation(store=BadStore(), symbol='XAUUSD', unified_decision={'decision':'WAIT'})
    assert res['ok'] is False
    assert 'db down' in res['error']


def test_shadow_module_has_no_execution_gateway_import():
    src = Path('vindex/vei/shadow_ledger.py').read_text(encoding='utf-8')
    lower = src.lower()
    assert 'from vindex.execution' not in lower
    assert 'import execution_gateway' not in lower
    assert 'executiongateway(' not in lower
    assert '.place_order(' not in lower
    assert '.close_position(' not in lower
    assert '.modify_order(' not in lower
