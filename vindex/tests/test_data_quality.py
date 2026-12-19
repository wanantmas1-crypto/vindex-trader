"""Tests for per-timeframe market-data quality requirements (M14.3, Section 5).

Covers: minimum history per timeframe, maximum permitted age (staleness),
missing-period detection, historical continuity, valid OHLC relationships,
timestamp consistency, and the quality gate blocking unreliable data.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone

from vindex.config.settings import Settings
from vindex.market.data_quality import evaluate_quality, requirements_for
from vindex.models import Candle


def _candle(offset_minutes: int, high: float = 110.0, low: float = 99.0,
            open_: float = 100.0, close: float = 105.0) -> Candle:
    t = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc) + timedelta(minutes=15 * offset_minutes)
    return Candle(
        symbol="XAUUSD", timeframe="M15", time=t,
        open=open_, high=high, low=low, close=close, volume=10.0,
    )


def test_requirements_differ_per_timeframe():
    """Different indicators get different history lengths (Section 5)."""
    r_m15 = requirements_for("M15", Settings())
    r_h1 = requirements_for("H1", Settings())
    r_h4 = requirements_for("H4", Settings())
    assert r_m15.min_candles == 500
    assert r_h1.min_candles == 300
    assert r_h4.min_candles == 150
    assert r_m15.max_candle_age_seconds == 24 * 3600
    assert r_h1.max_candle_age_seconds == 7 * 86400
    assert r_h4.max_candle_age_seconds == 30 * 86400
    assert r_m15.expected_step_seconds == 900.0
    assert r_h1.expected_step_seconds == 3600.0
    assert r_h4.expected_step_seconds == 14400.0


def test_good_data_ok():
    candles = [_candle(i) for i in range(510)]
    now = candles[-1].time
    report = evaluate_quality(candles, requirements_for("M15", Settings()), now=now)
    assert report.ok, report.reasons
    assert report.available == 510


def test_stale_newest_candle_rejected():
    """Stale NEWEST candle must be rejected (freshness check)."""
    now = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    # Candles with fresh history but NEWEST is 10 days old
    candles = [_candle(i) for i in range(10)]
    # All candles are old; newest is 10 days ago
    for c in candles:
        c.time = c.time - timedelta(days=10)
    report = evaluate_quality(candles, requirements_for("M15", Settings()), now=now)
    assert not report.ok
    assert any("stale" in r for r in report.reasons)
    # Should complain about NEWEST being stale, not oldest
    assert any("newest candle age" in r for r in report.reasons)


def test_future_dated_candle_rejected():
    now = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    candles = [_candle(i) for i in range(5)]
    candles[-1].time = now + timedelta(seconds=10)
    report = evaluate_quality(candles, requirements_for("M15", Settings()), now=now)
    assert not report.ok
    assert any("future-dated" in r for r in report.reasons)


def test_insufficient_history_rejected():
    now = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    candles = [_candle(i) for i in range(10)]
    report = evaluate_quality(candles, requirements_for("M15", Settings()), now=now)
    assert not report.ok
    assert any("insufficient history" in r for r in report.reasons)


def test_duplicate_and_out_of_order_candles_detected():
    now = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    c1, c2, c2_dup, c3 = _candle(0), _candle(1), _candle(1), _candle(2)
    report = evaluate_quality([c1, c2, c2_dup, c3], requirements_for("M15", Settings()), now=now)
    assert report.duplicate_times == 1
    report = evaluate_quality([c3, c2, c1], requirements_for("M15", Settings()), now=now)
    assert report.out_of_order == 2


def test_missing_periods_detected():
    c1 = _candle(0)
    c2 = _candle(10)  # 10-bucket gap (2.5h > 2h tolerance)
    now = c2.time
    report = evaluate_quality([c1, c2], requirements_for("M15", Settings()), now=now)
    assert report.missing_periods >= 1
    assert not report.ok


def test_invalid_ohlc_detected():
    now = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    bad = _candle(0, high=50.0, low=60.0)  # high < low
    report = evaluate_quality([bad], requirements_for("M15", Settings()), now=now)
    assert report.ohlc_violations >= 1


def test_historical_data_with_fresh_newest_accepted():
    """A dataset with old history but fresh newest candle passes quality."""
    now = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    # 600 candles spanning ~6 days (M15 = 15 min intervals), shifted so the
    # newest candle is `now` and the oldest is ~6 days old.
    candles = [_candle(i) for i in range(600)]
    delta = now - candles[-1].time
    candles = [replace(c, time=c.time + delta) for c in candles]
    report = evaluate_quality(candles, requirements_for("M15", Settings()), now=now)
    assert report.ok, f"Expected OK, got: {report.reasons}"
    assert report.available == 600
    assert report.oldest_age_seconds is not None
    assert report.oldest_age_seconds > 86400  # oldest is > 1 day old
    # oldest age is informational, not a failure reason
    assert not any("oldest" in r for r in report.reasons)


def test_gap_detection_fails_quality():
    """Missing periods (gaps) cause quality failure."""
    # Enough candles for min_candles but with a gap
    candles = [_candle(i) for i in range(510)]
    # Remove some candles to create a gap
    candles = candles[:100] + candles[110:]  # gap of 10 buckets (2.5h)
    now = candles[-1].time
    report = evaluate_quality(candles, requirements_for("M15", Settings()), now=now)
    assert not report.ok
    assert any("missing periods" in r for r in report.reasons)


def test_daily_break_is_not_a_missing_period():
    """Genuine daily session breaks (<= 2h) are not missing data."""
    c1 = _candle(0)
    c2 = _candle(4)  # 1h break
    now = c2.time
    report = evaluate_quality([c1, c2], requirements_for("M15", Settings()), now=now)
    assert report.missing_periods == 0


def test_weekend_closure_is_not_a_missing_period():
    """Weekend/holiday closures (>= 12h) are not reported as missing data."""
    c1 = _candle(0)
    c2 = _candle(60)  # 15h closure
    now = c2.time
    report = evaluate_quality([c1, c2], requirements_for("M15", Settings()), now=now)
    assert report.missing_periods == 0


# -- mandatory data-quality gate (DataManager.analysis_ready) --------------------


class _HistoryBroker:
    """Minimal adapter returning a fixed candle list for gate tests."""

    def __init__(self, candles):
        self._candles = candles

    def get_historical(self, symbol, timeframe, count):
        return list(self._candles[-count:])


def _fresh_candles(count: int, end: datetime) -> list[Candle]:
    candles = []
    for i in range(count):
        t = end - timedelta(minutes=15 * (count - 1 - i))
        price = 3700.0 + (i % 10) * 0.1
        candles.append(
            Candle(
                symbol="XAUUSD", timeframe="M15", time=t,
                open=price, high=price + 0.5, low=price - 0.5, close=price + 0.2,
                volume=100.0,
            )
        )
    return candles


def _m15_bucket(now: datetime) -> datetime:
    return now - timedelta(minutes=now.minute % 15, seconds=now.second, microseconds=now.microsecond)


def test_gate_open_with_fresh_sufficient_data():
    from vindex.market.data_manager import DataManager

    end = _m15_bucket(datetime.now(timezone.utc))
    manager = DataManager(_HistoryBroker(_fresh_candles(510, end)), Settings())
    candles = manager.historical("XAUUSD", "M15", 510)
    assert len(candles) == 510
    ready, reasons = manager.analysis_ready("XAUUSD", ["M15"])
    assert ready, reasons


def test_gate_closed_for_stale_data():
    from vindex.market.data_manager import DataManager

    end = _m15_bucket(datetime.now(timezone.utc) - timedelta(days=30))
    manager = DataManager(_HistoryBroker(_fresh_candles(510, end)), Settings())
    manager.historical("XAUUSD", "M15", 510)
    ready, reasons = manager.analysis_ready("XAUUSD", ["M15"])
    assert not ready
    assert any("stale" in reason for reason in reasons)


def test_gate_closed_for_insufficient_history():
    from vindex.market.data_manager import DataManager

    end = _m15_bucket(datetime.now(timezone.utc))
    manager = DataManager(_HistoryBroker(_fresh_candles(10, end)), Settings())
    manager.historical("XAUUSD", "M15", 10)
    ready, reasons = manager.analysis_ready("XAUUSD", ["M15"])
    assert not ready
    assert any("insufficient history" in reason for reason in reasons)


def test_gate_closed_when_history_never_fetched():
    from vindex.market.data_manager import DataManager

    manager = DataManager(_HistoryBroker([]), Settings())
    ready, reasons = manager.analysis_ready("XAUUSD", ["M15", "H1"])
    assert not ready
    assert any("no quality report" in reason for reason in reasons)


def test_tick_fallback_disabled_by_default():
    assert Settings().tick_fallback_enabled is False
