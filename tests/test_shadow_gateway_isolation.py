from pathlib import Path
from vindex.vei.store import VEIStore
from vindex.vei.shadow_ledger import record_shadow_evaluation


class GatewaySpy:
    def __init__(self):
        self.calls = []
    def place_order(self, *a, **k):
        self.calls.append(('place_order', a, k))
        raise AssertionError('must not be called')
    def close_position(self, *a, **k):
        self.calls.append(('close_position', a, k))
        raise AssertionError('must not be called')
    def modify_order(self, *a, **k):
        self.calls.append(('modify_order', a, k))
        raise AssertionError('must not be called')


def test_shadow_record_does_not_call_gateway(tmp_path):
    store = VEIStore(str(tmp_path / 'vei.db'))
    spy = GatewaySpy()
    res = record_shadow_evaluation(
        store=store,
        symbol='XAUUSD',
        vidollar_decision={'decision':'BUY'},
        selector_decision={'candidate_built': True},
        unified_decision={'decision':'WAIT'},
        # even if someone passes unrelated object, ledger must not call it
        missing_data={'gateway': spy},
        component_versions={'test':'1'},
    )
    assert res['ok'] is True
    assert spy.calls == []


def test_selector_shadow_methods_have_no_direct_order_calls():
    src = Path('vindex/autonomous/selector.py').read_text(encoding='utf-8').lower()
    # only check our inserted shadow methods
    start = src.find('def _shadow_ledger_event')
    end = src.find('def scan(')
    assert start != -1 and end != -1
    block = src[start:end]
    assert 'place_order(' not in block
    assert 'close_position(' not in block
    assert 'modify_order(' not in block
