from datetime import datetime
from vindex.monitoring.timestamp_normalization import fbs_offset_for_broker_local, normalize_mt5_broker_epoch


def test_fbs_winter_offset():
    r = fbs_offset_for_broker_local(datetime(2026, 12, 18, 12, 0, 0))
    assert r['status'] == 'OK'
    assert r['offset_hours'] == 2
    assert r['dst'] is False


def test_fbs_summer_offset():
    r = fbs_offset_for_broker_local(datetime(2026, 7, 1, 12, 0, 0))
    assert r['status'] == 'OK'
    assert r['offset_hours'] == 3
    assert r['dst'] is True


def test_fbs_spring_nonexistent_hour_blocked():
    # last Sunday March 2026 is 2026-03-29; nonexistent 03:00-03:59 local
    r = fbs_offset_for_broker_local(datetime(2026, 3, 29, 3, 30, 0))
    assert r['status'] == 'TIME_NONEXISTENT'


def test_fbs_autumn_ambiguous_hour_blocked():
    # last Sunday Oct 2026 is 2026-10-25; ambiguous 03:00-03:59 local
    r = fbs_offset_for_broker_local(datetime(2026, 10, 25, 3, 30, 0))
    assert r['status'] == 'TIME_AMBIGUOUS'


def test_normalize_marks_candidate_not_validated():
    r = normalize_mt5_broker_epoch(1797631200, field_name='copy_rates_range.time', policy_validated=False)
    assert r['conversion_validity'] == 'CANDIDATE_ONLY'
    assert r['broker_offset_hours'] == 2
    assert r['normalized_utc'].endswith('+00:00')


def test_normalize_blocks_ambiguous():
    # 2026-10-25 03:30 local epoch-like
    from datetime import timezone
    epoch = int(datetime(2026, 10, 25, 3, 30, 0, tzinfo=timezone.utc).timestamp())
    r = normalize_mt5_broker_epoch(epoch, field_name='copy_rates_range.time', policy_validated=False)
    assert r['conversion_validity'] == 'BLOCKED'
    assert r['normalized_utc'] is None
