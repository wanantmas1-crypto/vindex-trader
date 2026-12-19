from datetime import datetime, timezone
from vindex.monitoring.session_gap_classifier import classify_gap


def test_weekend_gap_classified_conservatively():
    prev = datetime(2026, 12, 18, 20, 0, tzinfo=timezone.utc) # Friday
    nxt = datetime(2026, 12, 21, 0, 0, tzinfo=timezone.utc) # Monday
    r = classify_gap(prev_time=prev, next_time=nxt, expected_seconds=3600)
    assert r['classification'] == 'NORMAL_WEEKEND_CLOSURE'


def test_unknown_gap_not_guessed():
    prev = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc) # Wednesday
    nxt = datetime(2026, 12, 16, 15, 0, tzinfo=timezone.utc)
    r = classify_gap(prev_time=prev, next_time=nxt, expected_seconds=3600)
    assert r['classification'] == 'UNKNOWN_GAP'
