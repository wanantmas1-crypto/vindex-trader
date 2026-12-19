"""Tick-to-candle reconstruction (M14.3, Section 4).

Reconstructs OHLCV candles from genuine MT5 ticks using UTC-aligned
timeframe boundaries. This is a FALLBACK used when broker-provided
historical candles are unavailable or insufficient (primary path: the rates
API via ``Mt5BrokerAdapter._fetch_rates``).

Safety properties:
- Only genuine retrieved ticks are used — nothing is fabricated.
- Ticks are bucketed to UTC timeframe boundaries:
  ``bucket_start = floor(tick_time / step) * step``.
- OHLC are built from the tick bid series: open = first, high = max,
  low = min, close = last by time; volume = sum of tick volumes.
- Incomplete periods are rejected: only buckets whose end is fully elapsed
  are emitted (``now >= bucket_start + step``).
- Tick sequence errors are reported: out-of-order or duplicate tick times.
- Reconstructed candles are identified: ``ReconstructedCandle.source ==
  "ticks"``; they are not interchangeable with broker-provided candles.

Independent accuracy tests: ``vindex/tests/test_tick_reconstruction.py``.
The fallback is activated by ``DataManager`` only after those tests pass.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from vindex.market.data_validation import timeframe_step_seconds
from vindex.models import Candle, Tick


@dataclass
class ReconstructedCandle:
    """A candle reconstructed from ticks; identified as such."""

    candle: Candle
    source: str = "ticks"


@dataclass
class ReconstructionResult:
    """Result of a tick-to-candle reconstruction."""

    candles: list[ReconstructedCandle] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when no reconstruction issues were found."""
        return not self.issues


def _epoch(dt: datetime) -> float:
    """Epoch seconds; naive times are treated as UTC."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def reconstruct_candles(
    ticks: list[Tick], timeframe: str, now: Optional[datetime] = None
) -> ReconstructionResult:
    """Reconstruct candles from genuine ticks on UTC-aligned boundaries.

    Args:
        ticks: genuine MT5 ticks (any order accepted; sorted internally).
        timeframe: timeframe name ("M15", "H1", "H4", ...).
        now: reference time for completeness; defaults to system now.

    Returns:
        ReconstructionResult with reconstructed candles and any issues.
    """
    step = timeframe_step_seconds(timeframe)
    result = ReconstructionResult()
    issues = result.issues

    # Validate the tick sequence on the INPUT order: flag out-of-order and
    # duplicate tick times (never silent acceptance of bad sequences).
    prev_time: Optional[datetime] = None
    for t in ticks:
        if prev_time is not None:
            if t.time < prev_time:
                issues.append(f"out-of-order tick at {t.time}")
            elif t.time == prev_time:
                issues.append(f"duplicate tick at {t.time}")
        prev_time = t.time
    if not ticks:
        issues.append("no ticks available")
        return result

    # Bucket ticks by UTC timeframe boundary: bucket_start = floor(epoch / step) * step.
    ordered = sorted(ticks, key=lambda t: t.time)
    buckets: dict[float, list[Tick]] = {}
    for t in ordered:
        start = math.floor(_epoch(t.time) / step) * step
        buckets.setdefault(start, []).append(t)

    # Build candles; emit only complete (fully elapsed) buckets.
    if now is None:
        now = datetime.now(timezone.utc)
    now_epoch = _epoch(now)
    for start in sorted(buckets):
        bucket_ticks = buckets[start]
        bids = [t.bid for t in bucket_ticks if t.bid]
        if not bids:
            issues.append(f"bucket {start}: no bid prices available")
            continue
        volumes = [float(t.volume or 0.0) for t in bucket_ticks]
        open_price = bids[0]
        high = max(bids)
        low = min(bids)
        close = bids[-1]
        # Incomplete period: if now is before the bucket's end, the bucket
        # is still open — skip it (never fabricate a partial candle).
        if now_epoch < start + step - 1e-6:
            continue
        candle = Candle(
            symbol=bucket_ticks[0].symbol,
            timeframe=timeframe,
            time=datetime.fromtimestamp(start, tz=timezone.utc),
            open=open_price,
            high=high,
            low=low,
            close=close,
            volume=sum(volumes),
        )
        result.candles.append(ReconstructedCandle(candle=candle))
    return result
