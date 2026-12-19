from datetime import datetime, timedelta, timezone
from vindex.monitoring.closed_bar_filter import is_closed_candle


def test_closed_bar_detection():
    now = datetime(2026,1,1,0,5,0,tzinfo=timezone.utc)
    open_t = datetime(2026,1,1,0,0,0,tzinfo=timezone.utc)
    assert is_closed_candle(candle_open_time=open_t, timeframe_seconds=300, now_utc=now) is True


def test_forming_bar_detection():
    now = datetime(2026,1,1,0,4,59,tzinfo=timezone.utc)
    open_t = datetime(2026,1,1,0,0,0,tzinfo=timezone.utc)
    assert is_closed_candle(candle_open_time=open_t, timeframe_seconds=300, now_utc=now) is False
