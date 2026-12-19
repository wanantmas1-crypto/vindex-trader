"""Tests for the LearningEngine (Milestone 12, Sections 6, 8, 9, 11).

Continuous learning + experiment-integrated learning, wired into the
autonomous loop: documents, context records, deterioration detection,
experiment proposals and reconciliation.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from vindex.learning import LearningEngine, LearningStore
from vindex.models import Direction, TradeRecord


def _trade(ticket: int, net_profit: float, strategy: str = "trend_continuation",
           regime: str = "STRONG_BULLISH_TREND") -> TradeRecord:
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
        risk_usd=2.0 if net_profit > 0 else 1.0,
    )

def _add_auth(store, trade: TradeRecord) -> TradeRecord:
    if trade.exit_price is None:
        trade.exit_price = 100.0 + (float(trade.net_profit)/100.0)
        trade.exit_time = datetime(2026, 1, 1, 1, tzinfo=timezone.utc)
    store.journal_add(trade)
    store.upsert_trade_reconciliation({
        'journal_ticket': int(trade.ticket),
        'mt5_position_id': int(trade.ticket),
        'symbol': trade.symbol,
        'status': 'matched',
        'broker_net': float(trade.net_profit),
        'broker_gross': float(trade.net_profit),
        'broker_commission': 0.0,
        'broker_swap': 0.0,
        'broker_fee': 0.0,
        'journal_net': float(trade.net_profit),
        'difference_net': 0.0,
        'deal_count': 1,
        'deal_ids': [int(trade.ticket)],
        'reconciled_at_utc': '2026-01-01T00:00:00+00:00',
        'note': 'test_authoritative',
    })
    return trade



class TestLearningEngineCycle:
    def _engine(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        engine = LearningEngine(store, project_root=tmp_path)
        return engine, store

    def test_run_cycle_refreshes_documents(self, tmp_path):
        engine, store = self._engine(tmp_path)
        cycle = engine.run_cycle()
        assert isinstance(cycle, dict)
        assert set(cycle) >= {
            "documents", "context_records", "experiments_proposed", "deterioration",
            "experiments_rolled_back",
        }
        assert (tmp_path / "VINDEX_STRATEGY_PERFORMANCE.md").exists()

    def test_run_cycle_with_data_updates_performance_doc(self, tmp_path):
        engine, store = self._engine(tmp_path)
        for i in range(12):
            _add_auth(store, _trade(100 + i, 2.0))
        engine.run_cycle()
        text = (tmp_path / "VINDEX_STRATEGY_PERFORMANCE.md").read_text(encoding="utf-8")
        assert "trend_continuation" in text


class TestLearningEngineContext:
    def _engine(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        engine = LearningEngine(store, project_root=tmp_path)
        return engine, store

    def test_record_context_records_and_dedupes(self, tmp_path):
        engine, store = self._engine(tmp_path)
        _add_auth(store, _trade(500, 1.0))
        _add_auth(store, _trade(501, -1.0))
        assert engine.record_context() == 2
        assert engine.record_context() == 0  # duplicates prevented
        assert store.count(source="market") == 2

    def test_record_context_carries_market_context(self, tmp_path):
        engine, store = self._engine(tmp_path)
        _add_auth(store, _trade(502, 1.0, strategy="mean_reversion", regime="VOLATILITY_EXPANSION"))
        engine.record_context()
        records = store.records(source="market", limit=10)
        assert records
        assert records[0].market_regime == "VOLATILITY_EXPANSION"
        assert records[0].strategy == "mean_reversion"
        assert records[0].instrument == "XAUUSD"


class TestLearningEngineDeterioration:
    def _engine(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        engine = LearningEngine(store, project_root=tmp_path)
        return engine, store

    def test_detect_deterioration(self, tmp_path):
        engine, store = self._engine(tmp_path)
        # Historical win rate 11/20 = 0.55 (SUFFICIENT_SAMPLE); recent 5 = all losses.
        for i in range(11):
            _add_auth(store, _trade(1 + i, 2.0))
        for i in range(9):
            _add_auth(store, _trade(12 + i, -1.0))
        notes = engine.detect_deterioration()
        assert len(notes) == 1
        assert notes[0]["strategy_id"] == "trend_continuation"
        assert notes[0]["historical_win_rate"] > 0.5
        assert notes[0]["recent_win_rate"] == 0.0

    def test_no_deterioration_when_recent_ok(self, tmp_path):
        engine, store = self._engine(tmp_path)
        for i in range(11):
            _add_auth(store, _trade(1 + i, 2.0))
        for i in range(9):
            _add_auth(store, _trade(12 + i, 2.0))
        assert engine.detect_deterioration() == []


class TestLearningEngineExperiments:
    def _engine(self, tmp_path):
        store = LearningStore(tmp_path / "vindex.sqlite")
        engine = LearningEngine(store, project_root=tmp_path)
        return engine, store

    def test_proposes_experiments_for_underperforming_strategy(self, tmp_path):
        engine, store = self._engine(tmp_path)
        for i in range(10):
            _add_auth(store, _trade(100 + i, -1.0))  # 10 losing trades
        proposals = engine.propose_experiments()
        assert len(proposals) >= 1
        assert store.experiments()[0]["status"] == "proposed"

    def test_no_proposals_for_winning_strategies(self, tmp_path):
        engine, store = self._engine(tmp_path)
        for i in range(12):
            _add_auth(store, _trade(200 + i, 2.0))  # winning sample
        assert engine.propose_experiments() == []
        assert store.experiments() == []

    def test_no_proposals_when_inconclusive(self, tmp_path):
        engine, store = self._engine(tmp_path)
        # Fewer than the Section 11 minimum sample: must not act on thin data.
        for i in range(3):
            _add_auth(store, _trade(300 + i, -1.0))
        assert engine.propose_experiments() == []
        assert store.experiments() == []

    def test_reconcile_rolls_back_deteriorated_experiments(self, tmp_path):
        engine, store = self._engine(tmp_path)
        for i in range(5):
            _add_auth(store, _trade(400 + i, -1.0))
        experiment = engine._experiments.propose(
            "trend_continuation review", "strategies.trend_continuation", "win_rate=0.60"
        )
        engine._experiments.approve(experiment["experiment_id"])
        assert store.experiments()[0]["status"] == "approved"
        rolled_back = engine.reconcile_experiments()
        assert rolled_back == 1
        assert store.experiments()[0]["status"] == "rolled_back"

    def test_reconcile_keeps_validated_experiments(self, tmp_path):
        engine, store = self._engine(tmp_path)
        for i in range(12):
            _add_auth(store, _trade(500 + i, 2.0))  # strong win rate
        experiment = engine._experiments.propose(
            "trend_continuation review", "strategies.trend_continuation", "win_rate=0.60"
        )
        engine._experiments.approve(experiment["experiment_id"])
        assert engine.reconcile_experiments() == 0
        assert store.experiments()[0]["status"] == "approved"

    def test_never_auto_deploys(self, tmp_path):
        engine, store = self._engine(tmp_path)
        assert engine.never_auto_deploys() is True
