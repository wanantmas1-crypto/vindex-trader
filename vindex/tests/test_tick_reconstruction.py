"""Tests for tick-to-candle reconstruction accuracy (M14.3, Section 4).

Covers: reconstruction from genuine ticks, UTC-aligned boundaries, incomplete
periods rejected, tick sequence errors (out-of-order/duplicates), volume
summation, and the "identified separately from broker-provided candles"
requirement.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from vindex.market.tick_reconstruction import reconstruct_candles
from vindex.models import Tick


def _tick(time: datetime, bid: float, volume: float = 0.0) -> Tick:
    return Tick(symbol="XAUUSD", time=time, bid=bid, ask=bid + 0.02, spread=0.02, volume=volume)


def test_reconstruct_complete_buckets():
    base = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)  # 13:00 is M15-aligned
    t0 = _tick(base, 100.0, 1.0)
    t1 = _tick(base + timedelta(seconds=5), 101.0, 2.0)
    t2 = _tick(base + timedelta(seconds=10), 99.5, 3.0)
    t3 = _tick(base + timedelta(seconds=900), 102.0, 4.0)   # 13:15 bucket
    t4 = _tick(base + timedelta(seconds=1800), 103.0, 5.0)  # 13:30 bucket
    now = base + timedelta(seconds=3600)                    # 14:00 -> 13:30 bucket complete
    result = reconstruct_candles([t0, t1, t2, t3, t4], "M15", now=now)
    assert result.ok, result.issues
    assert len(result.candles) == 3
    assert all(rc.source == "ticks" for rc in result.candles)
    c0, c1, c2 = (rc.candle for rc in result.candles)
    # 13:00 bucket: open=100, high=101, low=99.5, close=99.5 (last by time), volume=6
    assert c0.time == base
    assert c0.time.timestamp() % 900 == 0
    assert (c0.open, c0.high, c0.low, c0.close, c0.volume) == (100.0, 101.0, 99.5, 99.5, 6.0)
    # 13:15 bucket
    assert c1.time == base + timedelta(seconds=900)
    assert c1.time.timestamp() % 900 == 0
    assert (c1.open, c1.high, c1.low, c1.close, c1.volume) == (102.0, 102.0, 102.0, 102.0, 4.0)
    # 13:30 bucket
    assert c2.time == base + timedelta(seconds=1800)
    assert c2.time.timestamp() % 900 == 0
    assert (c2.open, c2.close, c2.volume) == (103.0, 103.0, 5.0)


def test_incomplete_trailing_bucket_rejected():
    base = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    t0 = _tick(base, 100.0, 1.0)
    t1 = _tick(base + timedelta(seconds=300), 101.0, 2.0)  # 13:15 bucket
    now = base + timedelta(seconds=1000)  # 13:16:40 -> 13:00 complete, 13:15 incomplete
    result = reconstruct_candles([t0, t1], "M15", now=now)
    assert result.ok
    assert len(result.candles) == 1  # 13:00 bucket only
    assert result.candles[0].candle.time == base


def test_out_of_order_tick_flagged():
    base = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    t_late = _tick(base + timedelta(seconds=10), 100.0)
    t_early = _tick(base, 101.0)
    now = base + timedelta(seconds=2600)
    result = reconstruct_candles([t_late, t_early], "M15", now=now)
    assert any("out-of-order tick" in issue for issue in result.issues)


def test_duplicate_tick_flagged():
    base = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    t0 = _tick(base, 100.0, 1.0)
    t0b = _tick(base, 100.0, 1.0)
    now = base + timedelta(seconds=2600)
    result = reconstruct_candles([t0, t0b], "M15", now=now)
    assert any("duplicate tick" in issue for issue in result.issues)


def test_empty_ticks_issue():
    result = reconstruct_candles([], "M15")
    assert any("no ticks available" in issue for issue in result.issues)
    assert result.candles == []


def test_no_bids_flagged():
    base = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    tick = Tick(symbol="XAUUSD", time=base, bid=0.0, ask=0.02, spread=0.02)
    now = base + timedelta(seconds=2600)
    result = reconstruct_candles([tick], "M15", now=now)
    assert any("no bid prices" in issue for issue in result.issues)


def test_historical_buckets_retained():
    """Historical (completed) buckets are retained even if they are the only ones."""
    base = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    # Only old ticks from a completed historical bucket (13:00-13:15)
    t0 = _tick(base, 100.0, 1.0)
    t1 = _tick(base + timedelta(seconds=300), 101.0, 2.0)
    t2 = _tick(base + timedelta(seconds=600), 99.5, 3.0)
    # now is far in the future: the 13:00 bucket is complete
    now = base + timedelta(days=1)
    result = reconstruct_candles([t0, t1, t2], "M15", now=now)
    assert result.ok, result.issues
    assert len(result.candles) == 1
    assert result.candles[0].candle.time == base


def test_only_current_incomplete_bucket_skipped():
    """Only the genuinely incomplete current bucket is skipped; historical buckets kept."""
    base = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    # Historical completed bucket (13:00-13:15)
    t0 = _tick(base, 100.0, 1.0)
    t1 = _tick(base + timedelta(seconds=300), 101.0, 2.0)
    # Current incomplete bucket (13:15-13:30) - now is at 13:20
    t2 = _tick(base + timedelta(seconds=900), 102.0, 3.0)
    t3 = _tick(base + timedelta(seconds=1000), 103.0, 4.0)
    now = base + timedelta(seconds=1200)  # 13:20 -> 13:15 bucket incomplete (ends 13:30)
    result = reconstruct_candles([t0, t1, t2, t3], "M15", now=now)
    assert result.ok, result.issues
    # Should get historical 13:00 bucket, skip incomplete 13:15 bucket
    assert len(result.candles) == 1
    assert result.candles[0].candle.time == base


def test_multiple_historical_buckets_before_current():
    """Multiple completed historical buckets are all retained."""
    base = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    # 13:00 bucket
    t0 = _tick(base, 100.0, 1.0)
    t1 = _tick(base + timedelta(seconds=300), 101.0, 2.0)
    # 13:15 bucket
    t2 = _tick(base + timedelta(seconds=900), 102.0, 3.0)
    t3 = _tick(base + timedelta(seconds=1200), 103.0, 4.0)
    # 13:30 bucket (completed since now is 13:46)
    t4 = _tick(base + timedelta(seconds=1800), 104.0, 5.0)
    t5 = _tick(base + timedelta(seconds=2100), 105.0, 6.0)
    # Current incomplete bucket (13:45-14:00)
    t6 = _tick(base + timedelta(seconds=2700), 106.0, 7.0)
    now = base + timedelta(seconds=2900)  # 13:48:20 -> 13:45 bucket incomplete
    result = reconstruct_candles([t0, t1, t2, t3, t4, t5, t6], "M15", now=now)
    assert result.ok, result.issues
    # 13:00, 13:15, 13:30 = 3 completed historical buckets
    assert len(result.candles) == 3
    assert result.candles[0].candle.time == base
    assert result.candles[1].candle.time == base + timedelta(seconds=900)
    assert result.candles[2].candle.time == base + timedelta(seconds=1800)


def test_empty_bucket_handled():
    """Empty bucket (no ticks) is skipped without error."""
    base = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    # 13:00 bucket
    t0 = _tick(base, 100.0, 1.0)
    # 13:15 bucket: NO TICKS (gap)
    # 13:30 bucket
    t1 = _tick(base + timedelta(seconds=1800), 102.0, 2.0)
    now = base + timedelta(seconds=3600)  # 14:00 -> both buckets complete
    result = reconstruct_candles([t0, t1], "M15", now=now)
    assert result.ok, result.issues  # empty bucket just logs issue, doesn't fail
    assert len(result.candles) == 2
    assert result.candles[0].candle.time == base
    assert result.candles[1].candle.time == base + timedelta(seconds=1800)


def test_tick_ordering_preserved_in_bucket():
    """Ticks within a bucket use time order for OHLC (not input order)."""
    base = datetime(2026, 11, 19, 13, 0, tzinfo=timezone.utc)
    # Input order is shuffled, but times determine OHLC
    t_late = _tick(base + timedelta(seconds=10), 99.0, 1.0)   # low
    t_early = _tick(base, 100.0, 1.0)                           # open
    t_mid = _tick(base + timedelta(seconds=5), 101.0, 1.0)      # high
    t_end = _tick(base + timedelta(seconds=12), 98.0, 1.0)      # close (lowest)
    now = base + timedelta(seconds=2600)
    result = reconstruct_candles([t_late, t_early, t_mid, t_end], "M15", now=now)
    # The shuffled input sequence is reported (validation), but the
    # reconstructed candle is still built from time-ordered ticks.
    assert any("out-of-order tick" in issue for issue in result.issues)
    assert len(result.candles) == 1
    c = result.candles[0].candle
    assert c.open == 100.0  # first by time
    assert c.high == 101.0
    assert c.low == 98.0
    assert c.close == 98.0  # last by time
