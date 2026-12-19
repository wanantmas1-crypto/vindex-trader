from vindex.execution.normalizer import normalize_order_geometry
from vindex.models import Direction, OrderRequest
from vindex.risk.risk_engine import RiskEngine
from vindex.config.settings import Settings


def make_req(direction, sl, tp):
    return OrderRequest(symbol='XAUUSD', direction=direction, volume=0.01, action='market', stop_loss=sl, take_profit=tp, limit_price=2000.0)


def test_buy_geometry_stop_levels():
    for stops in [0,20,50]:
        r = normalize_order_geometry(make_req(Direction.BUY, 1999.0, 2001.0), bid=1999.9, ask=2000.0, tick_size=0.01, digits=2, stops_level_points=stops, freeze_level_points=0, point=0.01, spread=0.02)
        assert r.ok
        assert r.request.stop_loss < 2000.0 < r.request.take_profit


def test_sell_geometry_stop_levels():
    for stops in [0,20,50]:
        r = normalize_order_geometry(make_req(Direction.SELL, 2001.0, 1999.0), bid=2000.0, ask=2000.1, tick_size=0.01, digits=2, stops_level_points=stops, freeze_level_points=0, point=0.01, spread=0.02)
        assert r.ok
        assert r.request.take_profit < 2000.1 < r.request.stop_loss


def test_no_sl_rejected():
    req = OrderRequest(symbol='XAUUSD', direction=Direction.BUY, volume=0.01, action='market', stop_loss=None, take_profit=2001.0)
    r = normalize_order_geometry(req, bid=1999.9, ask=2000.0, tick_size=0.01, digits=2, point=0.01)
    assert not r.ok


def test_risk_ceiling_not_exceeded_on_widen():
    req = make_req(Direction.BUY, 1999.99, 2001.0)  # too close
    r = normalize_order_geometry(req, bid=1999.9, ask=2000.0, tick_size=0.01, digits=2, stops_level_points=50, point=0.01, spread=0.02, max_risk_usd=1.0, risk_usd_per_price=100.0)
    assert not r.ok
    assert r.reason == 'STOP_LEVEL_RISK'
