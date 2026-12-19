from datetime import datetime, timedelta, timezone
from vindex.vei.entry_intelligence import build_entry_hypotheses


class C:
    def __init__(self, t, o, h, l, c):
        self.time = t
        self.open = o
        self.high = h
        self.low = l
        self.close = c
        self.volume = 0


def make_candles(n=80, start=2000.0, step=0.2):
    out = []
    t = datetime(2026, 1, 1, tzinfo=timezone.utc)
    p = start
    for i in range(n):
        o = p
        c = p + step
        h = max(o, c) + 0.3
        l = min(o, c) - 0.3
        out.append(C(t, o, h, l, c))
        t += timedelta(minutes=15)
        p = c
    return out


def test_no_trade_on_insufficient_data():
    res = build_entry_hypotheses(symbol='XAUUSD', candles_by_tf={'M15': []}, tick={'mid': 2000.0})
    assert res
    assert res[0]['direction'] == 'NO_TRADE'


def test_hypotheses_have_evidence_and_confidence_basis():
    candles = make_candles()
    res = build_entry_hypotheses(symbol='XAUUSD', direction_hint='BUY', candles_by_tf={'M15': candles}, tick={'mid': candles[-1].close, 'spread': 0.2}, atr=1.0)
    assert isinstance(res, list)
    assert len(res) >= 1
    for h in res:
        assert 'model' in h
        assert 'direction' in h
        assert 'evidence' in h
        assert h.get('confidence_basis')
        # no fabricated certainty
        if h.get('confidence') is not None:
            assert 0.0 <= float(h['confidence']) <= 1.0


def test_conflicting_direction_hint_marked_not_forced():
    candles = make_candles()
    res = build_entry_hypotheses(symbol='XAUUSD', direction_hint='SELL', candles_by_tf={'M15': candles}, tick={'mid': candles[-1].close, 'spread': 0.2}, atr=1.0)
    # should still return hypotheses (evidence), but may mark conflicts
    assert isinstance(res, list)
