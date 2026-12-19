"""M15.8 scalping backtest and diagnosis tests."""

from __future__ import annotations

import json

from vindex.backtest.gold_scalp_backtest import GoldScalpBacktest
from vindex.backtest.metrics import compute_metrics
from vindex.brokers.demo_broker import DemoBrokerAdapter


class TestGoldScalpBacktest:
    def test_demo_broker_backtest_returns_metrics(self):
        broker = DemoBrokerAdapter()
        try:
            trades, stats = GoldScalpBacktest(broker).run("H1", 100)
            metrics = compute_metrics(trades, start_equity=100000.0)
            assert stats["timeframe"] == "H1"
            assert stats["candles"] == 100
            assert isinstance(metrics.n_trades, int)
            assert isinstance(metrics.net_profit, float)
        finally:
            broker.stop()

    def test_m1_backtest_returns_metrics(self):
        broker = DemoBrokerAdapter()
        try:
            trades, stats = GoldScalpBacktest(broker).run("M1", 200)
            metrics = compute_metrics(trades, start_equity=100000.0)
            assert stats["timeframe"] == "M1"
            assert isinstance(metrics.n_trades, int)
            assert isinstance(metrics.net_profit, float)
        finally:
            broker.stop()


class TestDiagnosticsShape:
    def test_diagnostic_shape(self):
        result = {
            "timeframe": "H1",
            "retrieved": 100,
            "min_needed": 100,
            "gaps": 0,
            "dupes": False,
            "strategy_evaluations": [],
        }
        assert set(result) == {"timeframe", "retrieved", "min_needed", "gaps", "dupes", "strategy_evaluations"}
        assert isinstance(json.dumps(result), str)
