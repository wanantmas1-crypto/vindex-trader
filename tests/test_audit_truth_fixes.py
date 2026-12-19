"""Regression tests for the 2026-12-10 truth/monitoring fixes.

Covers: journal-vs-MT5 reconciliation, contract-size P&L, log repeat
suppression, signed data ages, and position snapshot copies. These tests do not
touch execution, risk ceilings or the live account.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

import pytest

from vindex import log
from vindex.models import Direction, TradeRecord
from vindex.monitoring.journal_reconcile import (
    group_deals_by_position,
    reconcile,
)
from vindex.monitoring.mt5_data_engine import LivePosition


def _deal(position_id, profit, commission=0.0, swap=0.0, deal_type=0, volume=0.01):
    return {
        "position_id": position_id,
        "symbol": "XAUUSD",
        "type": deal_type,
        "volume": volume,
        "profit": profit,
        "commission": commission,
        "swap": swap,
        "magic": 20261201,
        "time": 1_767_000_000,
    }


def test_contract_size_converts_price_move_to_account_currency():
    trade = TradeRecord(
        record_id="contract-1",
        timestamp=datetime.now(timezone.utc),
        symbol="XAUUSD",
        direction=Direction.BUY,
        volume=0.01,
        entry_price=2000.0,
        contract_size=100.0,
    )
    trade.close_record(2001.0, datetime.now(timezone.utc), cost=0.10)
    assert trade.gross_profit == pytest.approx(1.00)
    assert trade.net_profit == pytest.approx(0.90)


def test_contract_size_default_keeps_existing_per_lot_contract():
    trade = TradeRecord(
        record_id="contract-2",
        timestamp=datetime.now(timezone.utc),
        symbol="TEST",
        direction=Direction.SELL,
        volume=2.0,
        entry_price=10.0,
    )
    trade.close_record(9.0, datetime.now(timezone.utc))
    assert trade.gross_profit == pytest.approx(2.0)


def test_group_deals_aggregates_partial_closes_and_costs():
    deals = [
        _deal(101, 0.0, commission=-0.10, volume=0.02),
        _deal(101, 3.0, commission=-0.10, deal_type=1, volume=0.01),
        _deal(101, 2.0, commission=-0.10, deal_type=1, volume=0.01),
    ]
    grouped = group_deals_by_position(deals)
    assert grouped[101]["deals"] == 3
    assert grouped[101]["volume"] == pytest.approx(0.04)
    assert grouped[101]["net_profit"] == pytest.approx(4.70)


def test_reconcile_matches_by_position_and_flags_mismatch():
    journal = [
        {"ticket": 101, "symbol": "XAUUSD", "direction": "BUY", "volume": 0.02,
         "net_profit": 4.70, "risk_usd": 2.35},
        {"ticket": 102, "symbol": "XAUUSD", "direction": "SELL", "volume": 0.01,
         "net_profit": 1.00, "risk_usd": 1.00},
        {"ticket": 103, "symbol": "XAUUSD", "direction": "BUY", "volume": 0.01,
         "net_profit": 0.50, "risk_usd": 1.00},
    ]
    deals = [
        _deal(101, 0.0, commission=-0.10, volume=0.02),
        _deal(101, 5.0, commission=-0.20, deal_type=1, volume=0.02),
        _deal(102, 0.0, commission=-0.10),
        _deal(102, 0.5, commission=-0.10, swap=-0.05, deal_type=1),
        _deal(104, 9.0, commission=-0.10, swap=0.0, deal_type=1),
    ]
    result = reconcile(journal, deals)
    assert result["read_only"] is True
    assert result["journal_rows"] == 3
    assert result["matched_rows"] == 2
    assert result["mismatch_count"] == 1
    assert result["unmatched_journal_rows"] == 1
    assert result["unmatched_mt5_positions"] == 1
    assert result["reconciled"] is False
    first = next(r for r in result["rows"] if r["ticket"] == 101)
    assert first["within_tolerance"] is True
    assert first["r_multiple"] == pytest.approx(2.0)
    second = next(r for r in result["rows"] if r["ticket"] == 102)
    assert second["within_tolerance"] is False
    assert result["mt5_net_matched"] == pytest.approx(4.95)


def test_reconcile_all_matching_is_reconciled():
    journal = [{"ticket": 7, "symbol": "XAUUSD", "direction": "BUY",
                "volume": 0.01, "net_profit": -1.0, "risk_usd": 1.0}]
    deals = [_deal(7, 0.0, commission=-0.1), _deal(7, -0.8, commission=-0.1, deal_type=1)]
    result = reconcile(journal, deals)
    assert result["reconciled"] is True
    assert result["mismatch_count"] == 0
    assert result["difference_net"] == pytest.approx(0.0)


def test_reconcile_without_deals_is_not_reconciled():
    journal = [{"ticket": 9, "symbol": "XAUUSD", "direction": "BUY",
                "volume": 0.01, "net_profit": 2.0, "risk_usd": 1.0}]
    result = reconcile(journal, [])
    assert result["data_status"] == "NO_MT5_DEALS"
    assert result["reconciled"] is False
    assert result["matched_rows"] == 0
    assert result["journal_net_matched"] == 0.0


def test_ev_stats_withholds_ev_when_journal_is_unreconciled(monkeypatch):
    import vindex.visual_backtest.server as srv
    import vindex.monitoring.journal_reconcile as jr

    class _Wfile:
        def __init__(self):
            self.data = b""

        def write(self, payload):
            self.data += payload

    h = srv.VisualBacktestHandler.__new__(srv.VisualBacktestHandler)
    h.wfile = _Wfile()
    h.send_response = lambda code: None
    h.send_header = lambda key, value: None
    h.end_headers = lambda: None

    monkeypatch.setattr(srv, 'get_runtime_snapshot_service', lambda: object())
    monkeypatch.setattr(srv.os.path, 'exists', lambda path: False)
    monkeypatch.setattr(jr, 'reconcile_journal_with_mt5', lambda: {
        'journal_rows': 2,
        'matched_rows': 2,
        'mismatch_count': 2,
        'difference_net': 10.0,
        'reconciled': False,
        'rows': [
            {'matched': True, 'r_multiple': 1.0},
            {'matched': True, 'r_multiple': -1.0},
        ],
    })
    h._handle_api_analysis_ev_stats({})
    payload = json.loads(h.wfile.data.decode('utf-8'))
    assert payload['n'] == 0
    assert payload['source'] == 'withheld_unreconciled_journal'
    assert payload['rows_available'] == 2
    assert payload['reconciled'] is False


def test_log_event_suppresses_exact_repeats_and_reports_count():
    logger = log.logger()
    logger.setLevel(logging.INFO)
    old_handlers = list(logger.handlers)
    records = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record)

    handler = Capture()
    logger.handlers = [handler]
    log._THROTTLE_STATE.clear()
    try:
        log.log_event("test.rate_limit_audit", value=1)
        log.log_event("test.rate_limit_audit", value=1)
        log.log_event("test.rate_limit_audit", value=2)
        assert len(records) == 2
        assert records[0].vindex_fields == {"value": 1}
        assert records[1].vindex_fields == {"value": 2}
        log.log_event("test.rate_limit_audit", value=1)
        assert len(records) == 2
    finally:
        logger.handlers = old_handlers
        log._THROTTLE_STATE.clear()


def test_signed_age_does_not_clamp_future_timestamp_to_fresh():
    from vindex.monitoring.runtime_snapshot import _age_s
    now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    future = datetime(2026, 12, 10, 14, 0, tzinfo=timezone.utc)
    assert _age_s(future, now) == pytest.approx(-7200.0)


def test_live_position_snapshot_copy_preserves_magic_and_comment():
    pos = LivePosition(
        ticket=1, symbol="XAUUSD", direction="SELL", volume=0.01,
        open_price=3776.44, stop_loss=None, take_profit=None,
        current_price=3770.0, floating_pnl=6.0,
        time_open=datetime.now(timezone.utc), magic=0, comment="manual",
    )
    clone = __import__("dataclasses").replace(pos)
    assert clone == pos
    assert clone is not pos
    assert clone.magic == 0 and clone.comment == "manual"
