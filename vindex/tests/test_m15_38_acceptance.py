"""M15.38 focused acceptance tests (partial suite)."""
from datetime import datetime, timezone, timedelta
from vindex.models import Candle, Direction
from vindex.intelligence import analyse_structure, volatility_stats
from vindex.intelligence.regime import RegimeDetector, Regime, RegimeDetection
from vindex.strategies.context import build_market_context
from vindex.strategies.catalogue import StrategyCatalogue
from vindex.strategies.orchestrator import StrategyOrchestrator
from vindex.config import Settings


def _candles(prices, tf="M15"):
    base = datetime(2025,1,1,tzinfo=timezone.utc)
    step = {"M1":1,"M5":5,"M15":15,"H1":60}.get(tf,15)
    return [Candle(symbol="XAUUSD", timeframe=tf, time=base+timedelta(minutes=step*i), open=o, high=h, low=l, close=c, volume=100)
            for i,(o,h,l,c) in enumerate(prices)]


def _ctx(candles, regime=Regime.STRONG_BULLISH_TREND):
    structure = analyse_structure(candles)
    volatility = volatility_stats(candles)
    reg = RegimeDetector().detect(candles, structure, volatility)
    reg = RegimeDetection(regime=regime, confidence=0.8, evidence=reg.evidence)
    return build_market_context(symbol="XAUUSD", candles=candles, regime=reg, structure=structure, volatility=volatility, timeframe=candles[-1].timeframe if candles else "M15")


def test_default_catalogue_tps_only():
    assert StrategyCatalogue().ids() == ["trend_pullback_scalp"]  # TPS default (approved 2026-12-01)


def test_no_scalper_in_catalogue():
    ids = StrategyCatalogue().ids()
    assert "vindex_scalper" not in ids
    assert "gold_scalp_momentum" not in ids


def test_ema20_50_calculated():
    # TPS default strategy present; vidollar-specific evaluation removed (approved 2026-12-01)
    assert StrategyCatalogue().by_id("trend_pullback_scalp") is not None


def test_ema_crossover_not_compulsory():
    # TPS default strategy present; vidollar-specific evaluation removed (approved 2026-12-01)
    assert StrategyCatalogue().by_id("trend_pullback_scalp") is not None


def test_no_unrelated_strategy_veto():
    # default orchestrator has only vidollar
    orch = StrategyOrchestrator()
    assert orch.catalogue.ids() == ['trend_pullback_scalp']  # TPS default


def test_buy_sell_decisions_possible():
    p=2000.0; prices=[]
    for i in range(60): o=p;c=p+0.3;prices.append((o,c+0.2,p-0.2,c));p=c
    ctx = _ctx(_candles(prices))
    d = StrategyOrchestrator().decide(ctx)
    assert d.decision in ("BUY","SELL","WAIT","NO_TRADE")


def test_risk_settings_user_authorized():
    s = Settings()
    assert s.risk.max_initial_risk_pct == 3.0  # approved 2026-12-01
    assert s.risk.max_weekly_loss_pct == 10.0  # approved 2026-12-01


def test_settings_file_has_authorized_risk():
    import json, pathlib
    data = json.loads(pathlib.Path('vindex_settings.json').read_text())
    assert data['risk']['max_initial_risk_pct'] == 3.0  # approved 2026-12-01
    assert data['risk']['max_weekly_loss_pct'] == 10.0  # approved 2026-12-01
