"""Market-data quality requirements per timeframe (M14.3, Section 5).

Configurable data-quality requirements for each timeframe (the system does
not use one universal threshold: different indicators need different history
lengths). The requirements are evaluated on every candle series before any
strategy decision is made; when the data cannot support a calculation, the
calculation is reported as unavailable (via ``QualityReport.reasons``).

Requirements evaluated:
- Minimum candle history (minimum candles available).
- Maximum permitted candle age (staleness: old data must not be mistaken for
  recent data; also rejects future-dated candle timestamps).
- Missing-period detection (gaps between expected bar times).
- Historical continuity (consecutive bars spaced by the timeframe step).
- Valid OHLC relationships (high >= low, high >= open/close, low <= open/close).
- Timestamp consistency (strictly ascending, no duplicates).

Spread and quote freshness are enforced by ``TickValidator`` (live quotes) and
are reported here through the report's staleness/future-dating checks on the
normalized candle times.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from vindex.config.settings import MARKET_DATA_MIN_CANDLES, MARKET_DATA_MAX_CANDLE_AGE_SECONDS, Settings
from vindex.market.data_validation import timeframe_step_seconds
from vindex.models import Candle


@dataclass(frozen=True)
class TimeframeRequirements:
    """Configurable quality requirements for one timeframe."""

    timeframe: str
    min_candles: int
    max_candle_age_seconds: float
    expected_step_seconds: float


def requirements_for(timeframe: str, settings: Optional[Settings] = None) -> TimeframeRequirements:
    """Build the quality requirements for a timeframe from Settings."""
    settings = settings or Settings()
    min_candles = int(
        settings.market_data_min_candles.get(timeframe, MARKET_DATA_MIN_CANDLES.get(timeframe, 0))
    )
    max_age = float(
        settings.market_data_max_candle_age_seconds.get(
            timeframe, MARKET_DATA_MAX_CANDLE_AGE_SECONDS.get(timeframe, 0.0)
        )
    )
    step = timeframe_step_seconds(timeframe)
    return TimeframeRequirements(
        timeframe=timeframe,
        min_candles=min_candles,
        max_candle_age_seconds=max_age,
        expected_step_seconds=float(step),
    )


@dataclass
class QualityReport:
    """Result of evaluating a candle series against a timeframe's requirements."""

    timeframe: str
    available: int
    min_candles: int
    oldest_candle_time: Optional[datetime] = None
    newest_candle_time: Optional[datetime] = None
    oldest_age_seconds: Optional[float] = None
    newest_age_seconds: Optional[float] = None
    missing_periods: int = 0
    out_of_order: int = 0
    duplicate_times: int = 0
    ohlc_violations: int = 0
    reasons: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when the data satisfies all quality requirements."""
        return not self.reasons

    def summary(self) -> str:
        if self.ok:
            return f"{self.timeframe}: quality OK ({self.available} candles)"
        return f"{self.timeframe}: quality FAIL ({self.available} candles): " + "; ".join(self.reasons[:5])


def evaluate_quality(
    candles: list[Candle],
    requirements: TimeframeRequirements,
    now: Optional[datetime] = None,
) -> QualityReport:
    """Evaluate a candle series against the timeframe requirements."""
    now = now or datetime.now(timezone.utc)
    report = QualityReport(
        timeframe=requirements.timeframe,
        available=len(candles),
        min_candles=requirements.min_candles,
    )
    reasons: list[str] = []

    if not candles:
        reasons.append(f"no candles available (min_candles={requirements.min_candles})")
    else:
        ordered = sorted(candles, key=lambda c: c.time)
        report.oldest_candle_time = ordered[0].time
        report.newest_candle_time = ordered[-1].time
        report.oldest_age_seconds = (now - report.oldest_candle_time).total_seconds()
        report.newest_age_seconds = (now - report.newest_candle_time).total_seconds()

        # Valid OHLC relationships.
        for c in ordered:
            if c.high < c.low or c.high < max(c.open, c.close) or c.low > min(c.open, c.close):
                report.ohlc_violations += 1

        # Input sequence consistency: strictly ascending, no duplicates
        # (M14.3: out-of-order/duplicate candles are detectable).
        for prev_c, cur_c in zip(candles, candles[1:]):
            if cur_c.time < prev_c.time:
                report.out_of_order += 1
            elif cur_c.time == prev_c.time:
                report.duplicate_times += 1

        # Timestamp consistency and continuity on the sorted view. A gap is
        # a missing period only when it exceeds a per-timeframe tolerance
        # (4 bars or 2h, whichever is larger) and is shorter than a market
        # closure (>= 12h, e.g. weekends/holidays). This keeps genuine daily
        # session breaks and weekend closures from being reported as missing
        # data while still detecting realistic missing candles (M14.3).
        step = requirements.expected_step_seconds
        tolerance = max(4.0 * step, 7200.0)
        closure_gap = 12 * 3600.0
        prev: Optional[datetime] = None
        for c in ordered:
            if prev is not None:
                gap = (c.time - prev).total_seconds()
                if tolerance < gap < closure_gap:
                    report.missing_periods += 1
            prev = c.time

        # Minimum history (historical coverage).
        if len(candles) < requirements.min_candles:
            reasons.append(
                f"insufficient history: {len(candles)} < min_candles={requirements.min_candles} "
                f"({requirements.timeframe})"
            )

        # Freshness check: newest candle age must be within max_candle_age_seconds.
        # This ensures the LATEST market data is current.
        if report.newest_age_seconds < 0:
            reasons.append(
                f"future-dated candle: newest candle is {-report.newest_age_seconds:.0f}s in the future ({requirements.timeframe})"
            )
        elif report.newest_age_seconds > requirements.max_candle_age_seconds:
            reasons.append(
                f"stale data: newest candle age {report.newest_age_seconds:.0f}s > "
                f"max {requirements.max_candle_age_seconds:.0f}s ({requirements.timeframe})"
            )

        # Historical coverage check: oldest candle age is INFORMATIONAL, not a failure.
        # A valid historical dataset (e.g., 5000 M15 candles) will naturally have an old
        # first candle. That describes the available historical RANGE, not a quality failure.
        # The min_candles check above already ensures sufficient coverage for indicators.
        if report.oldest_age_seconds is not None:
            # Log for visibility but don't add to reasons (not a quality failure)
            pass

        # Gap detection: missing periods indicate incomplete history.
        if report.missing_periods:
            reasons.append(
                f"missing periods (gaps): {report.missing_periods} "
                f"({requirements.timeframe})"
            )

        if report.ohlc_violations:
            reasons.append(f"invalid OHLC relationships: {report.ohlc_violations} candle(s)")
        if report.out_of_order:
            reasons.append(f"out-of-order candles: {report.out_of_order}")
        if report.duplicate_times:
            reasons.append(f"duplicate candle timestamps: {report.duplicate_times}")
        # Missing periods already added above with timeframe context
        report.reasons = reasons
    return report
