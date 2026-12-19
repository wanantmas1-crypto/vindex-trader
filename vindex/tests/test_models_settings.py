"""Tests for vindex.config.settings and vindex.models (Milestone 1)."""

from __future__ import annotations

import json

import pytest

from vindex.config.settings import (
    MAX_DAILY_LOSS_PCT,
    MAX_INITIAL_RISK_PCT,
    MAX_SIMULTANEOUS_POSITIONS,
    Settings,
    RiskCeilings,
)
from vindex.models import Candle, Direction, TradeRecord, Tick


class TestSettingsDefaults:
    def test_trading_mode_defaults_to_demo(self):
        assert Settings().trading_mode == "DEMO"

    def test_live_not_enabled_by_default(self):
        settings = Settings()
        assert settings.live_enabled() is False
        assert settings.demo_enabled() is True

    def test_live_requires_separate_authorisation(self):
        settings = Settings(trading_mode="LIVE", live_authorized=True)
        assert settings.live_enabled() is True
        settings = Settings(trading_mode="LIVE", live_authorized=False)
        assert settings.live_enabled() is False

    def test_invalid_trading_mode_rejected(self):
        with pytest.raises(ValueError):
            Settings(trading_mode="TEST")


class TestRiskCeilings:
    def test_defaults_are_section_values(self):
        ceilings = RiskCeilings()
        assert ceilings.max_initial_risk_pct == MAX_INITIAL_RISK_PCT == 3.0
        assert ceilings.max_simultaneous_positions == MAX_SIMULTANEOUS_POSITIONS == 2
        assert ceilings.max_daily_loss_pct == MAX_DAILY_LOSS_PCT == 5.0

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"max_initial_risk_pct": 3.1},
            {"max_combined_open_risk_pct": 4.1},
            {"max_daily_loss_pct": 5.1},
            {"max_weekly_loss_pct": 10.1},
            {"max_margin_allocation_pct": 25.1},
            {"max_simultaneous_positions": 3},
        ],
    )
    def test_raising_above_hard_limits_rejected(self, kwargs):
        with pytest.raises(ValueError):
            RiskCeilings(**kwargs)

    def test_settings_roundtrip_via_json(self, tmp_path):
        settings = Settings()
        data = settings.to_dict()
        assert isinstance(data["risk"], dict)
        assert data["risk"]["max_initial_risk_pct"] == 3.0
        path = tmp_path / "vindex_settings.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        loaded = Settings(**{k: v for k, v in data.items() if k != "risk"})
        assert loaded.trading_mode == settings.trading_mode


class TestModels:
    def test_direction_values(self):
        assert Direction.BUY.value == "BUY"
        assert Direction.SELL.value == "SELL"

    def test_tick_fields(self):
        from datetime import datetime, timezone

        tick = Tick("XAUUSD", datetime(2026, 1, 1, tzinfo=timezone.utc), 1850.1, 1850.2)
        assert tick.spread == 0.0

    def test_candle_fields(self):
        from datetime import datetime, timezone

        candle = Candle("XAUUSD", "H1", datetime(2026, 1, 1, tzinfo=timezone.utc), 1, 2, 0.5, 1.5)
        assert candle.open == 1 and candle.high == 2 and candle.low == 0.5 and candle.close == 1.5

    def test_trade_record_close_record_buy(self):
        from datetime import datetime, timezone

        rec = TradeRecord(
            record_id="t1",
            timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
            symbol="XAUUSD",
            direction=Direction.BUY,
            volume=2.0,
            entry_price=100.0,
            stop_loss=99.0,
            risk_usd=2.0,
        )
        rec.close_record(101.5, datetime(2026, 1, 2, tzinfo=timezone.utc), cost=0.5)
        assert rec.exit_price == 101.5
        assert rec.gross_profit == 3.0  # (101.5 - 100) * 2
        assert rec.net_profit == 2.5
        assert rec.exit_time is not None

    def test_trade_record_close_record_sell(self):
        from datetime import datetime, timezone

        rec = TradeRecord(
            record_id="t2",
            timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
            symbol="XAUUSD",
            direction=Direction.SELL,
            volume=1.0,
            entry_price=100.0,
        )
        rec.close_record(98.0, datetime(2026, 1, 2, tzinfo=timezone.utc))
        assert rec.gross_profit == 2.0  # (100 - 98) * 1

    def test_trade_record_double_close_rejected(self):
        from datetime import datetime, timezone

        rec = TradeRecord(
            record_id="t3",
            timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
            symbol="XAUUSD",
            direction=Direction.BUY,
            volume=1.0,
            entry_price=100.0,
        )
        rec.close_record(101.0, datetime(2026, 1, 2, tzinfo=timezone.utc))
        with pytest.raises(ValueError):
            rec.close_record(102.0, datetime(2026, 1, 3, tzinfo=timezone.utc))
