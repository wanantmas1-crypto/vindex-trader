from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

# FBS documented candidate policy (must be validated per server/history):
# Winter GMT+2, Summer GMT+3.
# DST starts last Sunday of March at 01:00 GMT (broker local jumps 03:00 -> 04:00, GMT+2->GMT+3)
# DST ends last Sunday of October at 01:00 GMT (broker local 04:00 GMT+3 -> 03:00 GMT+2; 03:00 local ambiguous)

class TimestampNormalizationError(ValueError):
    pass


def _last_sunday(year: int, month: int) -> datetime:
    # return naive date at 00:00 UTC for last Sunday of month
    # find last day of month
    if month == 12:
        nxt = datetime(year + 1, 1, 1)
    else:
        nxt = datetime(year, month + 1, 1)
    last = nxt - timedelta(days=1)
    # back to Sunday (Mon=0..Sun=6)
    delta = (last.weekday() - 6) % 7
    return (last - timedelta(days=delta)).replace(hour=0, minute=0, second=0, microsecond=0)


def fbs_offset_for_broker_local(naive_broker_local: datetime) -> dict[str, Any]:
    """Return offset info for a broker-local naive datetime using documented FBS candidate policy.
    Does NOT guess through ambiguous/nonexistent times.
    """
    if naive_broker_local.tzinfo is not None:
        naive_broker_local = naive_broker_local.replace(tzinfo=None)
    year = naive_broker_local.year
    # DST start: last Sunday March at 01:00 GMT == 03:00 local GMT+2, jumps to 04:00 GMT+3.
    dst_start_day = _last_sunday(year, 3)
    # local nonexistent window: 03:00:00 <= t < 04:00:00 on dst_start_day
    nonexistent_start = dst_start_day.replace(hour=3)
    nonexistent_end = dst_start_day.replace(hour=4)
    # DST end: last Sunday October at 01:00 GMT == 04:00 local GMT+3, falls back to 03:00 GMT+2.
    dst_end_day = _last_sunday(year, 10)
    # ambiguous local window: 03:00:00 <= t < 04:00:00 occurs twice
    ambiguous_start = dst_end_day.replace(hour=3)
    ambiguous_end = dst_end_day.replace(hour=4)

    if nonexistent_start <= naive_broker_local < nonexistent_end:
        return {'status': 'TIME_NONEXISTENT', 'offset_hours': None, 'policy': 'FBS_CANDIDATE_GMT2_GMT3'}
    if ambiguous_start <= naive_broker_local < ambiguous_end:
        return {'status': 'TIME_AMBIGUOUS', 'offset_hours': None, 'policy': 'FBS_CANDIDATE_GMT2_GMT3'}

    # Determine if in summer (GMT+3). Summer starts at 04:00 local on dst_start_day and ends at 03:00 local (second) on dst_end_day.
    # After nonexistent window on start day -> GMT+3. Before ambiguous window on end day -> GMT+3.
    if naive_broker_local >= nonexistent_end and naive_broker_local < ambiguous_start:
        return {'status': 'OK', 'offset_hours': 3, 'policy': 'FBS_CANDIDATE_GMT2_GMT3', 'dst': True}
    # before start or at/after ambiguous end
    if naive_broker_local < nonexistent_start or naive_broker_local >= ambiguous_end:
        # but need to handle months: Jan-Feb before March start => GMT+2; Nov-Dec after Oct end => GMT+2
        # the boundary conditions above already cover within-year
        return {'status': 'OK', 'offset_hours': 2, 'policy': 'FBS_CANDIDATE_GMT2_GMT3', 'dst': False}
    # fallback should not happen
    return {'status': 'TIME_UNKNOWN', 'offset_hours': None, 'policy': 'FBS_CANDIDATE_GMT2_GMT3'}


def normalize_mt5_broker_epoch(epoch_seconds: int, *, field_name: str, policy_validated: bool = False) -> dict[str, Any]:
    """Normalize an MT5 broker-local epoch-like integer using documented FBS candidate policy.
    IMPORTANT: does not claim truth unless policy_validated is True and time is unambiguous.
    Never applies blanket offset for ambiguous/nonexistent times.
    """
    naive = datetime.utcfromtimestamp(int(epoch_seconds))  # broker-local wall clock encoded as epoch
    info = fbs_offset_for_broker_local(naive)
    base = {
        'raw_timestamp': int(epoch_seconds),
        'raw_time_basis': 'MT5_BROKER_LOCAL_EPOCH_LIKE',
        'broker_local_time': naive.isoformat(),
        'conversion_method': 'FBS_CANDIDATE_GMT2_GMT3_RULE',
        'conversion_evidence': 'FBS published schedule candidate + live +2h winter observation; full historical validation incomplete',
        'policy_validated': bool(policy_validated),
        'field_name': field_name,
    }
    if info['status'] != 'OK':
        return {**base, 'normalized_utc': None, 'broker_offset_hours': None, 'dst_status': info['status'], 'conversion_validity': 'BLOCKED'}
    offset = int(info['offset_hours'])
    utc = (naive - timedelta(hours=offset)).replace(tzinfo=timezone.utc)
    validity = 'CANDIDATE_ONLY' if not policy_validated else 'VALIDATED_POLICY_APPLIED'
    return {**base, 'normalized_utc': utc.isoformat(), 'broker_offset_hours': offset, 'dst_status': 'DST' if info['dst'] else 'STANDARD', 'conversion_validity': validity}
