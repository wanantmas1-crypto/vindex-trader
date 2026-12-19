"""Tests for market data validation, tick store, candle builder, data manager (Milestone 4)."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import pytest

from vindex.brokers import DemoBrokerAdapter
from vindex.market import (
    CandleBuilder,
    DataManager,
    DatasetQuality,
    DataIssue,
    IssueKind,
    TickStore,
    TickValidator,
    classify_dataset_quality,
    timeframe_step_seconds,
    validate_candles,
)
from vindex.models import Candle, Tick


def _tick(time: datetime, bid: float = 100.0, ask: float = 100.1, spread: float = 0.1) -> Tick:
    return Tick("XAUUSD", time, bid, ask, spread)


class TestTimeframeSteps:
    @pytest.mark.parametrize(
        "timeframe,expected",
        [("M1", 60), ("M5", 300), ("M15", 900), ("M30", 1800), ("H1", 3600), ("H4", 14400), ("D1", 86400)],
    )
    def test_steps(self, timeframe, expected):
        assert timeframe_step_seconds(timeframe) == expected

    def test_unknown_timeframe_raises(self):
        with pytest.raises(KeyError):
            timeframe_step_seconds("Y9")


class TestClassifyDatasetQuality:
    def test_pristine(self):
        assert classify_dataset_quality([]) is DatasetQuality.PRISTINE

    def test_poisoned_on_future_dated(self):
        issue = DataIssue(IssueKind.FUTURE_DATED, "XAUUSD", "future", severity="error")
        assert classify_dataset_quality([issue]) is DatasetQuality.POISONED

    def test_poisoned_on_impossible_price(self):
        issue = DataIssue(IssueKind.IMPOSSIBLE_PRICE, "XAUUSD", "impossible", severity="error")
        assert classify_dataset_quality([issue]) is DatasetQuality.POISONED

    def test_poor_on_warning(self):
        issue = DataIssue(IssueKind.MISSING_CANDLE, "XAUUSD", "gap", severity="warning")
        assert classify_dataset_quality([issue]) is DatasetQuality.POOR

    def test_degraded_on_duplicate(self):
        issue = DataIssue(IssueKind.DUPLICATE, "XAUUSD", "dup", severity="info")
        assert classify_dataset_quality([issue]) is DatasetQuality.DEGRADED

    def test_poisoned_wins_over_warning(self):
        issues = [
            DataIssue(IssueKind.MISSING_CANDLE, "XAUUSD", "gap", severity="warning"),
            DataIssue(IssueKind.FUTURE_DATED, "XAUUSD", "future", severity="error"),
        ]
        assert classify_dataset_quality(issues) is DatasetQuality.POISONED


class TestTickValidator:
    def test_clean_ticks_no_issues(self):
        validator = TickValidator("XAUUSD")
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        for i in range(5):
            t = base + timedelta(seconds=i * 30)
            issues = validator.add(_tick(t), now=t)
            assert issues == []

    def test_impossible_price(self):
        validator = TickValidator("XAUUSD")
        issues = validator.add(Tick("XAUUSD", datetime(2026, 1, 1, tzinfo=timezone.utc), -5.0, 100.1))
        assert any(issue.kind is IssueKind.IMPOSSIBLE_PRICE for issue in issues)
        issues = validator.add(Tick("XAUUSD", datetime(2026, 1, 2, tzinfo=timezone.utc), 100.0, 99.0))
        assert any(issue.kind is IssueKind.IMPOSSIBLE_PRICE for issue in issues)

    def test_abnormal_spread(self):
        validator = TickValidator("XAUUSD")
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for i in range(3):
            validator.add(_tick(now + timedelta(seconds=i), spread=0.1), now=now)
        issues = validator.add(_tick(now + timedelta(seconds=3), spread=100.0), now=now)
        assert any(issue.kind is IssueKind.ABNORMAL_SPREAD for issue in issues)

    def test_duplicate_tick(self):
        validator = TickValidator("XAUUSD")
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        validator.add(_tick(now), now=now)
        issues = validator.add(_tick(now), now=now)
        assert any(issue.kind is IssueKind.DUPLICATE for issue in issues)

    def test_out_of_order_tick(self):
        validator = TickValidator("XAUUSD")
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        validator.add(_tick(now + timedelta(seconds=10)), now=now)
        issues = validator.add(_tick(now), now=now)
        assert any(issue.kind is IssueKind.OUT_OF_ORDER for issue in issues)

    def test_future_dated_tick(self):
        validator = TickValidator("XAUUSD", max_future_skew_seconds=60.0)
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        issues = validator.add(_tick(now + timedelta(seconds=120)), now=now)
        assert any(issue.kind is IssueKind.FUTURE_DATED for issue in issues)

    def test_stale_tick(self):
        validator = TickValidator("XAUUSD", max_stale_seconds=300.0)
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        issues = validator.add(_tick(now - timedelta(seconds=600)), now=now)
        assert any(issue.kind is IssueKind.STALE for issue in issues)

    def test_issues_accumulate(self):
        validator = TickValidator("XAUUSD")
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        validator.add(Tick("XAUUSD", now, -1.0, 2.0), now=now)
        assert len(validator.issues()) >= 1


class TestValidateCandles:
    def test_valid_candles_no_issues(self):
        candles = [
            Candle("XAUUSD", "M1", datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc), 100, 101, 99, 100),
            Candle("XAUUSD", "M1", datetime(2026, 1, 1, 10, 1, tzinfo=timezone.utc), 100, 102, 99.5, 101),
        ]
        assert validate_candles(candles) == []

    def test_invalid_ohlc(self):
        candle = Candle("XAUUSD", "M1", datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc), 101, 100, 99, 100)
        issues = validate_candles([candle])
        assert any(issue.kind is IssueKind.INVALID_OHLC for issue in issues)

    def test_missing_candle(self):
        candles = [
            Candle("XAUUSD", "M1", datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc), 100, 101, 99, 100),
            Candle("XAUUSD", "M1", datetime(2026, 1, 1, 10, 5, tzinfo=timezone.utc), 100, 101, 99, 100),
        ]
        issues = validate_candles(candles)
        assert any(issue.kind is IssueKind.MISSING_CANDLE for issue in issues)


class TestTickStore:
    def test_add_latest_window_since_len(self):
        store = TickStore("XAUUSD", capacity=5)
        base = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for i in range(3):
            store.add(_tick(base + timedelta(seconds=i)))
        assert len(store) == 3
        assert store.latest().time == base + timedelta(seconds=2)
        assert len(store.window(2)) == 2
        assert len(store.since(base + timedelta(seconds=1))) == 2

    def test_capacity_drops_oldest(self):
        store = TickStore("XAUUSD", capacity=2)
        base = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for i in range(4):
            store.add(_tick(base + timedelta(seconds=i)))
        assert len(store) == 2
        assert store.latest().time == base + timedelta(seconds=3)


class TestCandleBuilder:
    def test_builds_candles_on_bucket_close(self):
        builder = CandleBuilder("XAUUSD", "M1")
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        builder.add_tick(_tick(base, bid=100.0, ask=100.1))
        builder.add_tick(_tick(base + timedelta(seconds=30), bid=100.2, ask=100.3))
        closed = builder.add_tick(_tick(base + timedelta(seconds=60), bid=99.8, ask=100.0))
        assert closed is not None
        assert closed.timeframe == "M1"
        assert closed.open == 100.0
        assert closed.high == 100.3
        assert closed.low == 100.0
        assert closed.close == 100.2
        assert builder.current() is not None
        assert builder.current().open == 99.8
        assert builder.current().time == base + timedelta(seconds=60)


class TestDataManager:
    def test_collects_ticks_and_quality_pristine(self):
        broker = DemoBrokerAdapter()
        manager = DataManager(broker)
        manager.start()
        try:
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline and manager.latest_tick("XAUUSD") is None:
                time.sleep(0.05)
            assert manager.latest_tick("XAUUSD") is not None
            bid, ask = manager.latest_quote("XAUUSD")
            assert bid > 0 and ask > bid
            assert manager.quality("XAUUSD") is DatasetQuality.PRISTINE
        finally:
            manager.stop()

    def test_historical_backfill(self):
        broker = DemoBrokerAdapter()
        manager = DataManager(broker)
        candles = manager.historical("XAUUSD", "M5", 10)
        assert len(candles) == 10
        assert all(candle.symbol == "XAUUSD" for candle in candles)
        assert all(candle.timeframe == "M5" for candle in candles)
        stored = manager.candles("XAUUSD", "M5", 10)
        assert len(stored) == 10

    def test_on_tick_records_stale_issue(self):
        broker = DemoBrokerAdapter()
        manager = DataManager(broker)
        manager._setup_symbol("XAUUSD")
        stale = Tick("XAUUSD", datetime.now(timezone.utc) - timedelta(seconds=600), 100.0, 100.1)
        manager.on_tick(stale)
        assert manager.quality("XAUUSD") is DatasetQuality.POISONED
        assert any(issue.kind is IssueKind.STALE for issue in manager.quality_issues("XAUUSD"))
