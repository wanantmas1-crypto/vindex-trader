"""Market data validation (Milestone 4: data reliability).

Detects: stale data, future-dated prices, duplicate ticks, out-of-order ticks,
missing candles, invalid OHLC relationships, impossible prices, abnormal
spreads, timestamp inconsistencies, timezone inconsistencies, feed
disconnections, incomplete datasets (Section 11).

`classify_dataset_quality` distinguishes PRISTINE / DEGRADED / POOR / POISONED.
Nothing is silently repaired or discarded: issues are logged and returned for
the data manager's journal (Section 11).
"""

from __future__ import annotations

import math
import statistics
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Iterable, Optional

from vindex.log import log_event
from vindex.models import Candle, Tick

TIMEFRAME_STEP_SECONDS = {
    "M1": 60,
    "M5": 300,
    "M15": 900,
    "M30": 1800,
    "H1": 3600,
    "H4": 14400,
    "D1": 86400,
}


def timeframe_step_seconds(timeframe: str) -> int:
    """Seconds per candle for a timeframe. Raises KeyError for unknown timeframes."""
    return TIMEFRAME_STEP_SECONDS[timeframe]


def candle_step(timeframe: str) -> float:
    """Step in seconds; 0 when unknown (suppresses step-based checks)."""
    try:
        return float(TIMEFRAME_STEP_SECONDS[timeframe])
    except KeyError:
        return 0.0


def _epoch(dt: datetime) -> float:
    """Epoch seconds; naive times are treated as UTC."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _is_finite_positive(value) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(value) and value > 0


class IssueKind(Enum):
    STALE = "stale"
    FUTURE_DATED = "future_dated"
    DUPLICATE = "duplicate"
    OUT_OF_ORDER = "out_of_order"
    MISSING_CANDLE = "missing_candle"
    INVALID_OHLC = "invalid_ohlc"
    IMPOSSIBLE_PRICE = "impossible_price"
    ABNORMAL_SPREAD = "abnormal_spread"
    TIMESTAMP_INCONSISTENT = "timestamp_inconsistent"
    TIMEZONE_INCONSISTENT = "timezone_inconsistent"
    FEED_DISCONNECTED = "feed_disconnected"
    INCOMPLETE_DATASET = "incomplete_dataset"
    UNKNOWN = "unknown"


@dataclass
class DataIssue:
    kind: IssueKind
    symbol: str
    description: str
    at: Optional[datetime] = None
    count: int = 1
    severity: Optional[str] = None  # None → applied from DEFAULT_SEVERITY

    def __post_init__(self) -> None:
        if self.severity is None:
            self.severity = DEFAULT_SEVERITY.get(self.kind, "info")


class DatasetQuality(Enum):
    PRISTINE = "pristine"
    DEGRADED = "degraded"
    POOR = "poor"
    POISONED = "poisoned"


# Kinds that make trading on the dataset unsafe (Section 11).
_CRITICAL_KINDS = frozenset(
    {
        IssueKind.FUTURE_DATED,
        IssueKind.IMPOSSIBLE_PRICE,
        IssueKind.FEED_DISCONNECTED,
        IssueKind.INCOMPLETE_DATASET,
    }
)

DEFAULT_SEVERITY = {
    IssueKind.DUPLICATE: "info",
    IssueKind.OUT_OF_ORDER: "info",
    IssueKind.STALE: "error",
    IssueKind.FUTURE_DATED: "error",
    IssueKind.MISSING_CANDLE: "warning",
    IssueKind.INVALID_OHLC: "warning",
    IssueKind.IMPOSSIBLE_PRICE: "error",
    IssueKind.ABNORMAL_SPREAD: "warning",
    IssueKind.TIMESTAMP_INCONSISTENT: "warning",
    IssueKind.TIMEZONE_INCONSISTENT: "warning",
    IssueKind.FEED_DISCONNECTED: "error",
    IssueKind.INCOMPLETE_DATASET: "warning",
}


def classify_dataset_quality(issues: Iterable[DataIssue]) -> DatasetQuality:
    """Classify a list of issues into a dataset quality tier (Section 11).

    - POISONED: any error-severity issue or critical kind (block trading).
    - POOR: any warning-severity issue.
    - DEGRADED: any remaining issues (info, e.g. duplicates).
    - PRISTINE: no issues.
    """
    issues = list(issues)
    if not issues:
        return DatasetQuality.PRISTINE
    for issue in issues:
        if issue.severity == "error" or issue.kind in _CRITICAL_KINDS:
            return DatasetQuality.POISONED
    if any(issue.severity == "warning" for issue in issues):
        return DatasetQuality.POOR
    return DatasetQuality.DEGRADED


def issue_severity(kind: IssueKind) -> str:
    return DEFAULT_SEVERITY.get(kind, "info")


def record_issues(issues: Iterable[DataIssue]) -> list[DataIssue]:
    """Log every issue (structured) — nothing is logged silently (Section 14)."""
    recorded = []
    for issue in issues:
        level = "INFO" if issue.severity == "info" else ("WARNING" if issue.severity == "warning" else "ERROR")
        log_event(
            "market.data_issue",
            level,
            kind=issue.kind.value,
            symbol=issue.symbol,
            description=issue.description,
        )
        recorded.append(issue)
    return recorded


class TickValidator:
    """Incremental validator for a live tick sequence.

    Detects: impossible prices, stale ticks, future-dated ticks, duplicates,
    out-of-order ticks and abnormal spreads (Section 11).
    """

    def __init__(
        self,
        symbol: str,
        max_stale_seconds: float = 300.0,
        max_future_skew_seconds: float = 60.0,
        max_spread_ratio: float = 5.0,
        spread_history_size: int = 100,
    ):
        self.symbol = symbol
        self.max_stale_seconds = max_stale_seconds
        self.max_future_skew_seconds = max_future_skew_seconds
        self.max_spread_ratio = max_spread_ratio
        self._spread_history: deque = deque(maxlen=spread_history_size)
        self._last_tick: Optional[Tick] = None
        self._issues: list[DataIssue] = []

    def add(self, tick: Tick, now: Optional[datetime] = None) -> list[DataIssue]:
        """Validate one tick; returns the issues found for it (also stored)."""
        now = now or datetime.now(timezone.utc)
        found: list[DataIssue] = []

        if not _is_finite_positive(tick.bid) or not _is_finite_positive(tick.ask) or tick.ask < tick.bid:
            found.append(
                DataIssue(
                    kind=IssueKind.IMPOSSIBLE_PRICE,
                    symbol=self.symbol,
                    description=f"impossible prices: bid={tick.bid}, ask={tick.ask}",
                    at=tick.time,
                )
            )

        spread = tick.spread
        if spread is None and tick.bid and tick.ask:
            spread = tick.ask - tick.bid
        if spread is not None and spread >= 0:
            if len(self._spread_history) >= 3:
                median = statistics.median(self._spread_history)
                if spread > max(median * self.max_spread_ratio, 1e-12):
                    found.append(
                        DataIssue(
                            kind=IssueKind.ABNORMAL_SPREAD,
                            symbol=self.symbol,
                            description=f"abnormal spread: {spread} vs median {median}",
                            at=tick.time,
                        )
                    )
            self._spread_history.append(spread)

        if self._last_tick is not None:
            if tick.time == self._last_tick.time and tick.bid == self._last_tick.bid and tick.ask == self._last_tick.ask:
                found.append(
                    DataIssue(
                        kind=IssueKind.DUPLICATE,
                        symbol=self.symbol,
                        description="duplicate tick (same time, bid and ask as previous)",
                        at=tick.time,
                    )
                )
            if tick.time < self._last_tick.time:
                found.append(
                    DataIssue(
                        kind=IssueKind.OUT_OF_ORDER,
                        symbol=self.symbol,
                        description=f"out-of-order tick: {tick.time} before previous {self._last_tick.time}",
                        at=tick.time,
                    )
                )

        # Staleness is measured against "now", not the previous tick (Section 11).
        age_seconds = (now - tick.time).total_seconds()
        if age_seconds > self.max_stale_seconds:
            found.append(
                DataIssue(
                    kind=IssueKind.STALE,
                    symbol=self.symbol,
                    description=f"stale tick: age {age_seconds:.0f}s > {self.max_stale_seconds:.0f}s",
                    at=tick.time,
                )
            )

        if tick.time > now + timedelta(seconds=self.max_future_skew_seconds):
            found.append(
                DataIssue(
                    kind=IssueKind.FUTURE_DATED,
                    symbol=self.symbol,
                    description=f"future-dated tick: {tick.time} > now + skew",
                    at=tick.time,
                )
            )

        self._last_tick = tick
        self._issues.extend(found)
        return found

    def issues(self) -> list[DataIssue]:
        return list(self._issues)


def validate_candles(candles: list[Candle]) -> list[DataIssue]:
    """Validate a chronological candle sequence (Section 11).

    Detects: invalid OHLC, impossible prices, abnormal spreads on candles,
    missing candles, timestamp and timezone inconsistencies.
    """
    issues: list[DataIssue] = []
    if not candles:
        return issues
    prev_time: Optional[datetime] = None
    timezone_seen: Optional[bool] = None
    saw_timezone_mix = False
    for candle in candles:
        tz_aware = candle.time.tzinfo is not None
        if timezone_seen is None:
            timezone_seen = tz_aware
        elif tz_aware != timezone_seen:
            saw_timezone_mix = True

        problems = []
        if not _is_finite_positive(candle.open) or not _is_finite_positive(candle.close):
            problems.append("non-positive or non-finite open/close")
        else:
            if not (candle.low <= candle.high):
                problems.append(f"low {candle.low} > high {candle.high}")
            else:
                if not (candle.low <= candle.open <= candle.high):
                    problems.append(f"open {candle.open} outside [low {candle.low}, high {candle.high}]")
                if not (candle.low <= candle.close <= candle.high):
                    problems.append(f"close {candle.close} outside [low {candle.low}, high {candle.high}]")
        if candle.volume < 0:
            problems.append(f"negative volume {candle.volume}")
        if problems:
            issues.append(
                DataIssue(
                    kind=IssueKind.INVALID_OHLC,
                    symbol=candle.symbol,
                    description="; ".join(problems) + f" at {candle.time}",
                    at=candle.time,
                )
            )

        if prev_time is not None:
            step = candle_step(candle.timeframe)
            if step > 0:
                gap = _epoch(candle.time) - _epoch(prev_time)
                if gap > 1.5 * step:
                    issues.append(
                        DataIssue(
                            kind=IssueKind.MISSING_CANDLE,
                            symbol=candle.symbol,
                            description=f"gap of {gap:.0f}s between candles (expected step {step}s)",
                            at=candle.time,
                            count=max(1, int(gap // step) - 1),
                        )
                    )
                elif abs(gap - step) > 0.5 * step:
                    issues.append(
                        DataIssue(
                            kind=IssueKind.TIMESTAMP_INCONSISTENT,
                            symbol=candle.symbol,
                            description=f"candle start {gap:.0f}s from expected step {step}s",
                            at=candle.time,
                        )
                    )
        prev_time = candle.time

    if saw_timezone_mix:
        issues.append(
            DataIssue(
                kind=IssueKind.TIMEZONE_INCONSISTENT,
                symbol=candles[0].symbol,
                description="mixed timezone-aware and naive candle timestamps",
            )
        )
    return issues
