"""Tests for learning: records, SQLite store, learner, experiment manager (Milestone 6)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from vindex.learning import ExperimentManager, Learner, LearningRecord, LearningStore, StrategySummary
from vindex.learning.learner import _trade_stats
from vindex.models import Direction, TradeRecord


def _trade(ticket, net_profit, strategy="trend_continuation", regime="STRONG_BULLISH_TREND"):
    return TradeRecord(
        record_id=f"t{ticket}",
        timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
        symbol="XAUUSD",
        direction=Direction.BUY,
        volume=1.0,
        entry_price=100.0,
        ticket=ticket,
        gross_profit=net_profit,
        cost=0.0,
        net_profit=net_profit,
        strategy_id=strategy,
        regime=regime,
        risk_usd=2.0 if net_profit else 1.0,
    )

def _add_auth(store, trade):
    if trade.exit_price is None:
        trade.exit_price = 100.0 + (float(trade.net_profit)/100.0)
        trade.exit_time = datetime(2026, 1, 1, 1, tzinfo=timezone.utc)
    store.journal_add(trade)
    store.upsert_trade_reconciliation({
        'journal_ticket': int(trade.ticket), 'mt5_position_id': int(trade.ticket), 'symbol': trade.symbol,
        'status': 'matched', 'broker_net': float(trade.net_profit), 'broker_gross': float(trade.net_profit),
        'broker_commission': 0.0, 'broker_swap': 0.0, 'broker_fee': 0.0,
        'journal_net': float(trade.net_profit), 'difference_net': 0.0, 'deal_count': 1,
        'deal_ids': [int(trade.ticket)], 'reconciled_at_utc': '2026-01-01T00:00:00+00:00', 'note': 'test_authoritative'
    })
    return trade


class TestLearningRecords:
    def test_validate_ok(self):
        record = LearningRecord(source="trade", instrument="XAUUSD", observation="entry was late")
        assert record.validate() == []

    def test_validate_rejects_bad_source(self):
        record = LearningRecord(source="nonsense", instrument="XAUUSD", observation="x")
        assert any("source" in error for error in record.validate())

    def test_validate_rejects_missing_fields(self):
        record = LearningRecord(source="trade", instrument="", observation="")
        errors = record.validate()
        assert any("instrument" in error for error in errors)
        assert any("observation" in error for error in errors)

    def test_validate_rejects_bad_confidence(self):
        record = LearningRecord(source="trade", instrument="XAUUSD", observation="x", confidence=1.5)
        assert any("confidence" in error for error in record.validate())

    def test_roundtrip(self):
        record = LearningRecord(
            source="strategy",
            instrument="XAUUSD",
            broker="fbs_mt5",
            market_regime="STRONG_BULLISH_TREND",
            strategy="liquidity_sweep_reversal",
            observation="sweep executed after 6 bars",
            outcome="win",
            confidence=0.75,
            data_quality="PRISTINE",
            evidence="structure.sweeps[0]",
            details={"at": 123},
        )
        restored = LearningRecord.from_dict(record.to_dict())
        assert restored.record_id == record.record_id
        assert restored.source == "strategy"
        assert restored.observation == "sweep executed after 6 bars"
        assert restored.confidence == pytest.approx(0.75)
        assert restored.details == {"at": 123}


class TestSQLiteStore:
    def test_learning_records_crud(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        store.add_learning_record(LearningRecord(source="trade", instrument="XAUUSD", observation="o1"))
        store.add_learning_record(LearningRecord(source="mistake", instrument="XAUUSD", observation="m1"))
        assert store.count() == 2
        assert store.count(source="trade") == 1
        assert store.count(source="mistake") == 1
        assert store.count(source="broker") == 0
        trades = store.records(source="trade")
        assert len(trades) == 1 and trades[0].observation == "o1"

    def test_store_rejects_invalid_record(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        with pytest.raises(ValueError):
            store.add_learning_record(LearningRecord(source="nonsense", instrument="XAUUSD", observation="x"))

    def test_journal_crud(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        trade = _trade(1, 2.0)
        store.journal_add(trade)
        assert len(store.journal_all()) == 1
        assert store.journal_all()[0].net_profit == pytest.approx(2.0)
        assert store.journal_open()[0].exit_price is None

    def test_journal_records_are_persisted(self, tmp_path):
        db = tmp_path / "vindex.sqlite"
        store = LearningStore(db)
        _add_auth(store, _trade(42, 2.0, strategy="s1"))
        store.close()
        store2 = LearningStore(db)
        assert len(store2.journal_all()) == 1
        assert store2.journal_all()[0].strategy_id == "s1"
        store2.close()

    def test_decision_history(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        store.decision_add("BUY", regime="STRONG_BULLISH_TREND", instrument="XAUUSD", strategy="trend_continuation", confidence=0.9)
        decisions = store.decisions()
        assert len(decisions) == 1
        assert decisions[0]["decision"] == "BUY"

    def test_system_health(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        store.health_add("broker", "OK")
        store.health_add("data_manager", "DEGRADED", "issues: 1")
        health = store.health_all()
        assert len(health) == 2
        assert {row["status"] for row in health} == {"OK", "DEGRADED"}

    def test_experiments_crud(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        experiment = store.experiment_create("e1", "risk tweak", "risk_engine.initial_risk_pct", "0.5 -> 0.3")
        assert experiment["status"] == "proposed"
        store.experiment_update("e1", status="approved")
        assert store.experiments()[0]["status"] == "approved"
        store.experiment_update("e1", status="rolled_back", notes="deterioration")
        assert store.experiments()[0]["status"] == "rolled_back"


class TestTradeStats:
    def test_stats_on_win_loss_series(self):
        trades = [_trade(1, 2.0), _trade(2, -1.0), _trade(3, 2.0), _trade(4, -1.0)]
        stats = _trade_stats(trades)
        assert stats["n"] == 4
        assert stats["win_rate"] == pytest.approx(0.5)
        assert stats["avg_win"] == pytest.approx(2.0)
        assert stats["avg_loss"] == pytest.approx(1.0)
        assert stats["gross_profit"] == pytest.approx(4.0)
        assert stats["gross_loss"] == pytest.approx(2.0)
        assert stats["profit_factor"] == pytest.approx(2.0)
        assert stats["expectancy"] == pytest.approx(0.5)
        assert stats["max_losing_streak"] == 1

    def test_stats_empty(self):
        stats = _trade_stats([])
        assert stats["n"] == 0
        assert stats["win_rate"] is None
        assert stats["max_drawdown"] is None


class TestLearner:
    def test_summarise_strategy_performance_verdicts(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        learner = Learner(store, tmp_path)
        for i in range(8):
            _add_auth(store, _trade(100 + i, 2.0 if i % 2 == 0 else -1.0))
        summaries = learner.summarise_strategy_performance()
        assert len(summaries) == 1
        assert summaries[0].strategy_id == "trend_continuation"
        assert summaries[0].trades == 8
        assert summaries[0].win_rate == pytest.approx(0.5)
        assert summaries[0].verdict == "INCONCLUSIVE"

        for i in range(10):
            _add_auth(store, _trade(200 + i, 2.0 if i % 3 else -1.0, strategy="mean_reversion"))
        summaries = learner.summarise_strategy_performance()
        mean_reversion = next(s for s in summaries if s.strategy_id == "mean_reversion")
        assert mean_reversion.trades == 10
        assert mean_reversion.verdict == "SUFFICIENT_SAMPLE"

    def test_update_strategy_performance_doc(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        learner = Learner(store, tmp_path)
        summaries = [
            StrategySummary(
                strategy_id="trend_continuation",
                trades=12,
                win_rate=0.6,
                net_profit=10.0,
                expectancy=1.5,
                profit_factor=1.8,
                max_drawdown=3.0,
                avg_reward_to_risk=2.0,
                max_losing_streak=3,
                sample_size=12,
                verdict="SUFFICIENT_SAMPLE",
                per_regime_win_rate={"STRONG_BULLISH_TREND": 0.7},
            )
        ]
        learner.update_strategy_performance_doc(summaries)
        text = (tmp_path / "VINDEX_STRATEGY_PERFORMANCE.md").read_text(encoding="utf-8")
        assert "trend_continuation" in text
        assert "SUFFICIENT_SAMPLE" in text

    def test_detect_recurring_mistakes(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        learner = Learner(store, tmp_path)
        for _ in range(3):
            store.add_learning_record(
                LearningRecord(source="mistake", instrument="XAUUSD", observation="premature entry before confirmation")
            )
        patterns = learner.detect_recurring_mistakes(min_occurrences=2)
        assert len(patterns) == 1
        assert patterns[0]["occurrences"] == 3

    def test_update_mistake_register_doc(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        learner = Learner(store, tmp_path)
        store.add_learning_record(
            LearningRecord(source="mistake", instrument="XAUUSD", observation="premature entry")
        )
        store.add_learning_record(
            LearningRecord(source="mistake", instrument="XAUUSD", observation="premature entry")
        )
        learner.update_mistake_register_doc()
        text = (tmp_path / "VINDEX_MISTAKE_REGISTER.md").read_text(encoding="utf-8")
        assert "premature entry" in text


class TestExperimentManager:
    def test_propose_validate_approve_rollback(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        manager = ExperimentManager(store)
        experiment = manager.propose("risk tweak", "risk_engine.initial_risk_pct", "0.5 -> 0.3")
        assert experiment["status"] == "proposed"
        result = manager.validate(experiment["experiment_id"], {"max_drawdown": 0.12})
        assert result.ok is True
        manager.approve(experiment["experiment_id"], backtest_metrics={"max_drawdown": 0.12})
        assert store.experiments()[0]["status"] == "approved"
        manager.rollback(experiment["experiment_id"], "deterioration")
        assert store.experiments()[0]["status"] == "rolled_back"

    def test_validate_rejects_below_threshold(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        manager = ExperimentManager(store)
        experiment = manager.propose("risk tweak", "risk_engine.initial_risk_pct", "0.5=0.3,max_drawdown=0.15")
        result = manager.validate(experiment["experiment_id"], {"max_drawdown": 0.12})
        assert result.ok is False
        assert result.failures

    def test_validate_missing_experiment(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        manager = ExperimentManager(store)
        result = manager.validate("nonexistent", {"a": 1})
        assert result.ok is False
