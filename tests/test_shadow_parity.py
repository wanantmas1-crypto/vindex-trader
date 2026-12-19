from types import SimpleNamespace
from vindex.strategies.orchestrator import StrategyOrchestrator, TradeDecision


def make_context():
    return SimpleNamespace(symbol='XAUUSD', timestamp='2026-01-01T00:00:00Z', regime=None, candles=[], indicators={})


def test_orchestrator_parity_shadow_record_success_vs_failure(monkeypatch):
    # same input, shadow persistence success vs failure => same decision
    orch = StrategyOrchestrator()
    ctx = make_context()

    # failure mode
    import vindex.vei.service as svc_mod
    def boom():
        raise RuntimeError('db unavailable')
    monkeypatch.setattr(svc_mod, 'get_vei_store', boom)
    d_fail = orch.decide(ctx)

    # success mode with temp store
    from vindex.vei.store import VEIStore
    import tempfile, os
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    store = VEIStore(path)
    monkeypatch.setattr(svc_mod, 'get_vei_store', lambda: store)
    d_ok = orch.decide(ctx)

    assert d_ok.decision == d_fail.decision
    assert d_ok.reason == d_fail.reason
    assert type(d_ok) is TradeDecision
    assert type(d_fail) is TradeDecision
