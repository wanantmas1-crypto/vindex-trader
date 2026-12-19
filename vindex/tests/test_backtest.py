"""Tests for the backtester: metrics and event-driven engine (Milestone 9)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from vindex.backtest import BacktestEngine, BacktestResult, compute_metrics
from vindex.brokers import DemoBrokerAdapter
from vindex.models import Direction, TradeRecord


def _trade(net_profit, direction=Direction.BUY, timestamp=None, risk_usd=2.0):
    return TradeRecord(
        record_id=f"bt-{uuid.uuid4().hex[:8]}",
        timestamp=timestamp or datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc),
        symbol="XAUUSD",
        direction=direction,
        volume=1.0,
        entry_price=100.0,
        exit_price=101.0,
        gross_profit=net_profit,
        cost=0.0,
        net_profit=net_profit,
        strategy_id="test",
        regime="STRONG_BULLISH_TREND",
        risk_usd=risk_usd,
    )


class TestComputeMetrics:
    def test_basic_metrics(self):
        trades = [_trade(2.0), _trade(-1.0), _trade(3.0), _trade(-1.0), _trade(2.0)]
        m = compute_metrics(trades, start_equity=100.0)
        assert m.n_trades == 5
        assert m.win_rate == pytest.approx(3 / 5)
        assert m.net_profit == pytest.approx(5.0)
        assert m.avg_win == pytest.approx(7 / 3)
        assert m.avg_loss == pytest.approx(1.0)
        assert m.expectancy == pytest.approx(1.0)
        assert m.profit_factor == pytest.approx(3.5)
        assert m.max_losing_streak == 1
        assert m.trading_costs == 0.0
        assert m.recovery_factor is not None
        assert m.avg_reward_to_risk is not None

    def test_zero_trades(self):
        m = compute_metrics([], start_equity=100.0)
        assert m.n_trades == 0
        assert m.win_rate is None
        assert m.net_profit == 0.0
        assert m.profit_factor is None
        assert m.max_losing_streak == 0

    def test_drawdown_and_recovery_factor(self):
        trades = [_trade(5.0), _trade(-10.0)]
        m = compute_metrics(trades, start_equity=100.0)
        assert m.max_drawdown_pct == pytest.approx(10.0)
        assert m.net_profit == pytest.approx(-5.0)

    def test_monthly_and_regime_groupings(self):
        trades = [_trade(1.0)]
        m = compute_metrics(trades, start_equity=100.0)
        assert m.monthly_returns.get("2026-01") == pytest.approx(1.0)
        assert m.yearly_returns.get("2026") == pytest.approx(1.0)
        assert m.session_returns.get("10") == pytest.approx(1.0)
        assert m.regime_returns.get("STRONG_BULLISH_TREND") == pytest.approx(1.0)


class TestBacktestEngine:
    def test_run_on_demo_broker(self):
        broker = DemoBrokerAdapter()
        result = BacktestEngine(broker).run(symbol="XAUUSD", timeframe="H1", count=50)
        assert isinstance(result, BacktestResult)
        assert result.symbol == "XAUUSD"
        assert result.metrics.n_trades == len(result.trades)
        assert result.initial_equity > 0
        assert result.final_equity > 0
        for trade in result.trades:
            assert trade.exit_price is not None
            assert trade.exit_time is not None
            assert trade.net_profit == pytest.approx(trade.gross_profit - trade.cost)

    def test_run_without_history(self):
        class NoHistoryBroker(DemoBrokerAdapter):
            def get_historical(self, symbol, timeframe, count):
                return []

        result = BacktestEngine(NoHistoryBroker()).run(symbol="XAUUSD", timeframe="H1", count=5)
        assert result.trades == []
        assert result.metrics.n_trades == 0

    def test_backtest_is_deterministic_with_seeded_broker(self):
        broker1 = DemoBrokerAdapter(seed=42)
        broker2 = DemoBrokerAdapter(seed=42)
        result1 = BacktestEngine(broker1).run(symbol="XAUUSD", timeframe="H1", count=30)
        result2 = BacktestEngine(broker2).run(symbol="XAUUSD", timeframe="H1", count=30)
        assert len(result1.trades) == len(result2.trades)
