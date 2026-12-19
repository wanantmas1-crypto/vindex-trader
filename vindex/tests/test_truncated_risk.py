"""Tests for the truncated risk model (Milestone 12)."""

from __future__ import annotations

import statistics
from datetime import datetime, timezone

from vindex.models import Direction, TradeRecord
from vindex.risk import ExposureSummary
from vindex.risk.truncated_risk import TruncatedRiskModel


def _summary(daily_pnl=0.0, weekly_pnl=0.0, open_risk=0.0):
    return ExposureSummary(
        open_risk_usd=open_risk,
        open_positions=0,
        daily_pnl_usd=daily_pnl,
        weekly_pnl_usd=weekly_pnl,
        free_margin_usd=100000.0,
        daily_loss_exceeded=daily_pnl < -1500.0,
        weekly_loss_exceeded=weekly_pnl < -4000.0,
    )


def _trade(risk_usd: float, ticket: int = 1) -> TradeRecord:
    return TradeRecord(
        record_id=f"t{ticket}",
        timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
        symbol="XAUUSD",
        direction=Direction.BUY,
        volume=1.0,
        entry_price=100.0,
        ticket=ticket,
        risk_usd=risk_usd,
    )


from vindex.config.settings import RiskCeilings, Settings


def _legacy_settings():
    s = Settings()
    s.risk = RiskCeilings(
        max_initial_risk_pct=0.5,
        max_simultaneous_positions=2,
        max_combined_open_risk_pct=1.0,
        max_daily_loss_pct=1.5,
        max_weekly_loss_pct=4.0,
        max_margin_allocation_pct=25.0,
    )
    return s


class TestTruncatedRiskModel:
    def test_within_budget_keeps_risk(self):
        model = TruncatedRiskModel(_legacy_settings())
        estimate = model.truncate_risk_usd("XAUUSD", 1000.0, _summary(), equity=100000.0)
        assert estimate.verdict == "WITHIN_BUDGET"
        assert not estimate.truncated
        assert estimate.effective_risk_usd == 1000.0
        assert estimate.volume_for_risk(2.0) == 500.0

    def test_truncates_to_loss_headroom(self):
        model = TruncatedRiskModel(_legacy_settings())
        # Daily ceiling: 1.5% of 100000 = 1500. Daily loss: 1000. Headroom: 500.
        summary = _summary(daily_pnl=-1000.0)
        estimate = model.truncate_risk_usd("XAUUSD", 1000.0, summary, equity=100000.0)
        assert estimate.verdict == "TRUNCATED"
        assert estimate.truncated
        assert estimate.effective_risk_usd == 500.0
        assert estimate.loss_headroom_usd == 500.0

    def test_zero_headroom_truncates_to_zero(self):
        model = TruncatedRiskModel(_legacy_settings())
        summary = _summary(daily_pnl=-1500.0)
        estimate = model.truncate_risk_usd("XAUUSD", 500.0, summary, equity=100000.0)
        assert estimate.verdict == "TRUNCATED"
        assert estimate.effective_risk_usd == 0.0
        assert estimate.volume_for_risk(2.0) == 0.0

    def test_weekly_ceiling_truncates(self):
        model = TruncatedRiskModel(_legacy_settings())
        # Weekly ceiling: 4% of 100000 = 4000; weekly loss 3000 -> headroom 1000.
        summary = _summary(weekly_pnl=-3000.0)
        estimate = model.truncate_risk_usd("XAUUSD", 5000.0, summary, equity=100000.0)
        assert estimate.verdict == "TRUNCATED"
        assert estimate.effective_risk_usd == 1000.0

    def test_truncated_never_exceeds_ceilings(self):
        model = TruncatedRiskModel(_legacy_settings())
        summary = _summary(daily_pnl=-1000.0, weekly_pnl=-2000.0)
        estimate = model.truncate_risk_usd("XAUUSD", 999999.0, summary, equity=100000.0)
        # min(daily headroom 500, weekly headroom 1000) = 500
        assert estimate.effective_risk_usd <= 500.0 + 1e-9

    def test_expected_risk_truncates_tail(self):
        model = TruncatedRiskModel()
        risks = [1.0] * 10 + [20.0, 20.0, 20.0, 20.0, 200.0]
        trades = [_trade(risk_usd=r, ticket=i + 1) for i, r in enumerate(risks)]
        expected = model.expected_risk_usd(trades, tail_quantile=0.95)
        assert expected < statistics.fmean(risks)  # the 200.0 tail is truncated away
        assert expected == statistics.fmean([1.0] * 10 + [20.0] * 5)

    def test_expected_risk_empty_is_zero(self):
        model = TruncatedRiskModel()
        assert model.expected_risk_usd([]) == 0.0
