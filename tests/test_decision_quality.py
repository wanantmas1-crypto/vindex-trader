from vindex.vei.decision_quality import assess_signal_quality, assess_financial_executability, validate_structural_stop
from vindex.vei.mtf_context import build_mtf_context
from datetime import datetime, timedelta, timezone


class C:
    def __init__(self, t, o, h, l, c):
        self.time=t; self.open=o; self.high=h; self.low=l; self.close=c; self.volume=0


def make(n=30, start=2000.0, step=0.3):
    out=[]; t=datetime(2026,1,1,tzinfo=timezone.utc); p=start
    for i in range(n):
        o=p; c=p+step; h=max(o,c)+0.2; l=min(o,c)-0.2
        out.append(C(t,o,h,l,c)); t+=timedelta(minutes=15); p=c
    return out


def test_signal_quality_heuristic_and_labeled():
    r = assess_signal_quality(structure={'trend':'uptrend'}, liquidity={'sweep_detected':True}, momentum={'displacement':True}, volatility={'atr_ok':True}, mtf={'aligned':True}, confirmation={'confirmed':True})
    assert r['signal_quality_score'] > 60
    assert r['basis'] == 'heuristic_evidence_score_not_probability'


def test_financial_executability_missing_specs_unknown():
    r = assess_financial_executability(equity=1000, entry=2000, stop_loss=1990, min_lot=None, lot_step=0.01, tick_size=0.01, tick_value=1)
    assert r['status'] == 'UNKNOWN'
    assert r['executable'] is None


def test_financial_executability_blocks_min_lot_risk():
    r = assess_financial_executability(equity=100, entry=2000, stop_loss=1990, min_lot=0.1, lot_step=0.01, tick_size=0.01, tick_value=1, max_risk_pct=3.0)
    assert r['executable'] is False
    assert 'min_lot_risk_exceeds_max_risk_pct' in r['blockers']


def test_validate_structural_stop_buy_invalid():
    r = validate_structural_stop(direction='BUY', entry=2000, stop_loss=2001)
    assert r['valid'] is False


def test_mtf_context_reports_missing_and_conflict():
    candles = make()
    ctx = build_mtf_context({'M15': candles, 'H1': candles})
    assert 'M15' in ctx['available_timeframes']
    assert 'D1' in ctx['missing_timeframes']
    assert 'macro_direction' in ctx
