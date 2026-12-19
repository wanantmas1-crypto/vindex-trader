from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

# Conservative classifier: does not guess holidays/sessions.
# Without verified broker session calendar evidence, gaps are UNKNOWN_GAP except obvious weekend boundaries.

def classify_gap(*, prev_time: datetime, next_time: datetime, expected_seconds: int) -> dict[str, Any]:
    if prev_time.tzinfo is None:
        prev_time = prev_time.replace(tzinfo=timezone.utc)
    if next_time.tzinfo is None:
        next_time = next_time.replace(tzinfo=timezone.utc)
    delta = (next_time - prev_time).total_seconds()
    if delta <= expected_seconds * 1.5:
        return {'classification': 'NO_GAP', 'gap_seconds': delta}
    # weekend heuristic (conservative): Friday->Sunday/Monday gap in UTC-ish broker times
    prev_wd = prev_time.weekday()  # Mon=0
    next_wd = next_time.weekday()
    if prev_wd in (4,5) and next_wd in (0,6) and delta <= 3 * 24 * 3600:
        return {'classification': 'NORMAL_WEEKEND_CLOSURE', 'gap_seconds': delta, 'evidence': 'weekday_pattern_only_not_broker_calendar_verified'}
    return {'classification': 'UNKNOWN_GAP', 'gap_seconds': delta, 'evidence': 'no_verified_broker_session_calendar_or_holiday_evidence'}
