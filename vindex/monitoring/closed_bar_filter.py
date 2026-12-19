from __future__ import annotations
from datetime import datetime, timezone
from typing import Any


def is_closed_candle(*, candle_open_time: datetime, timeframe_seconds: int, now_utc: datetime) -> bool:
    """Conservative closed-bar check. Requires timezone-aware UTC datetimes.
    A candle is closed only when now_utc >= open_time + timeframe_seconds.
    """
    if candle_open_time.tzinfo is None or now_utc.tzinfo is None:
        raise ValueError('timezone-aware datetimes required')
    ot = candle_open_time.astimezone(timezone.utc)
    nt = now_utc.astimezone(timezone.utc)
    return nt >= (ot + __import__('datetime').timedelta(seconds=int(timeframe_seconds)))


def filter_closed_candles(candles: list[Any], *, timeframe_seconds: int, now_utc: datetime, time_attr: str = 'time') -> list[Any]:
    out = []
    for c in candles:
        t = getattr(c, time_attr, None)
        if not isinstance(t, datetime):
            continue
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        if is_closed_candle(candle_open_time=t, timeframe_seconds=timeframe_seconds, now_utc=now_utc):
            out.append(c)
    return out
