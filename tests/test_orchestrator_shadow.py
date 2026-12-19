from types import SimpleNamespace
from vindex.strategies.orchestrator import StrategyOrchestrator, TradeDecision
from vindex.intelligence.regime import Regime


class DummyStrategy:
    id = 'dummy'
    def applicable(self, context):
        return True
    def generate_hypotheses(self, context):
        return []


def make_context():
    # regime=None triggers deterministic WAIT path without touching strategies
    return SimpleNamespace(symbol='XAUUSD', timestamp='2026-01-01T00:00:00Z', regime=None, candles=[], indicators={})


def test_orchestrator_decision_unchanged_when_shadow_store_fails(monkeypatch, tmp_path):
    orch = StrategyOrchestrator()
    # force shadow record to fail by making get_vei_store raise
    import vindex.vei.service as svc_mod
    def boom():
        raise RuntimeError('db unavailable')
    monkeypatch.setattr(svc_mod, 'get_vei_store', boom)
    d = orch.decide(make_context())
    assert isinstance(d, TradeDecision)
    assert d.decision in ('WAIT', 'NO_TRADE')


def test_orchestrator_shadow_record_failure_does_not_raise(monkeypatch):
    orch = StrategyOrchestrator()
    import vindex.vei.shadow_ledger as sl
    def bad(*a, **k):
        raise RuntimeError('boom')
    monkeypatch.setattr(sl, 'record_shadow_evaluation', bad)
    d = orch.decide(make_context())
    assert isinstance(d, TradeDecision)
