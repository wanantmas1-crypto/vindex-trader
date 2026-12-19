from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta

from vindex.news.service import EconomicNewsService, classify_event_risk


def test_news_service_unconfigured_returns_unavailable(tmp_path, monkeypatch):
    monkeypatch.setenv('VINDEX_NEWS_PROVIDER', 'none')
    monkeypatch.delenv('VINDEX_NEWS_CALENDAR_PATH', raising=False)
    monkeypatch.delenv('VINDEX_NEWS_HEADLINES_PATH', raising=False)
    svc = EconomicNewsService(str(tmp_path / 'news.db'))
    cal = svc.get_calendar()
    news = svc.get_news()
    risk = svc.get_event_risk()
    assert cal['data_status'] == 'DATA_PROVIDER_NOT_CONFIGURED'
    assert cal['events'] == []
    assert news['data_status'] == 'DATA_PROVIDER_NOT_CONFIGURED'
    assert risk['state'] == 'DATA_PROVIDER_NOT_CONFIGURED'
    assert risk['advisory'] is True


def test_news_service_local_json_normalizes_and_dedupes(tmp_path, monkeypatch):
    cal_path = tmp_path / 'calendar.json'
    news_path = tmp_path / 'news.json'
    cal_path.write_text(json.dumps({
        'events': [
            {'event': 'US CPI', 'country': 'US', 'currency': 'USD', 'importance': 'high', 'date': '2026-12-10T13:30:00Z', 'forecast': '3.1%', 'previous': '3.0%'},
            {'event': 'US CPI', 'country': 'US', 'currency': 'USD', 'importance': 'high', 'date': '2026-12-10T13:30:00Z', 'forecast': '3.1%', 'previous': '3.0%'},
            {'event': 'FOMC Statement', 'country': 'US', 'currency': 'USD', 'importance': 'critical', 'date': '2026-12-10T19:00:00Z'}
        ]
    }), encoding='utf-8')
    news_path.write_text(json.dumps([
        {'title': 'Fed speaks on inflation', 'source': 'Reuters', 'url': 'https://example.com/a', 'datetime': '2026-12-10T12:00:00Z'},
        {'title': 'Fed speaks on inflation', 'source': 'Reuters', 'url': 'https://example.com/a', 'datetime': '2026-12-10T12:00:00Z'},
    ]), encoding='utf-8')
    monkeypatch.setenv('VINDEX_NEWS_PROVIDER', 'local_json')
    monkeypatch.setenv('VINDEX_NEWS_CALENDAR_PATH', str(cal_path))
    monkeypatch.setenv('VINDEX_NEWS_HEADLINES_PATH', str(news_path))
    svc = EconomicNewsService(str(tmp_path / 'news.db'))
    cal = svc.get_calendar()
    news = svc.get_news()
    assert cal['data_status'] == 'OK'
    assert cal['count'] == 2  # deduped
    assert cal['events'][0]['scheduled_time_utc'].endswith('+00:00')
    names = {e['name'] for e in cal['events']}
    assert 'US CPI' in names and 'FOMC Statement' in names
    assert news['data_status'] == 'OK'
    assert news['count'] == 1
    assert news['headlines'][0]['source_url'] == 'https://example.com/a'


def test_classify_event_risk_levels_and_state():
    now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    soon = (now + timedelta(minutes=10)).isoformat()
    risk = classify_event_risk('US CPI m/m', 'high', soon, now=now)
    assert risk['level'] == 'CRITICAL'
    assert risk['state'] == 'PRE_EVENT'
    assert risk['advisory_only'] is True


def test_macro_surprise_is_heuristic_and_not_fabricated():
    from vindex.news.service import macro_surprise
    m = macro_surprise({'name': 'US CPI y/y', 'actual': '3.4%', 'forecast': '3.2%', 'previous': '3.1%'})
    assert m['direction_vs_forecast'] == 'ABOVE_FORECAST'
    assert m['surprise'] is not None
    assert m['gold_bias'] == 'MIXED'
    assert m['advisory_only'] is True
    assert any('Heuristic' in r for r in m['reasoning'])


def test_forex_factory_reference_mode_is_link_only_no_import(tmp_path, monkeypatch):
    monkeypatch.setenv('VINDEX_NEWS_PROVIDER', 'forex_factory_reference')
    svc = EconomicNewsService(str(tmp_path / 'news.db'))
    cal = svc.get_calendar()
    assert cal['data_status'] == 'NEWS_DATA_UNAVAILABLE'
    assert cal['provider']['forex_factory_reference_only'] is True
    assert cal['provider']['forex_factory_url'] == 'https://www.forexfactory.com/calendar'
    assert cal['events'] == []
    assert 'reference only' in (cal['provider']['note'] or '').lower()


def test_point_in_time_first_available_preserved(tmp_path, monkeypatch):
    cal_path = tmp_path / 'calendar.json'
    cal_path.write_text(json.dumps([{'event':'US CPI','country':'US','currency':'USD','importance':'high','date':'2026-12-10T13:30:00Z','forecast':'3.1%','previous':'3.0%'}]), encoding='utf-8')
    monkeypatch.setenv('VINDEX_NEWS_PROVIDER', 'local_json')
    monkeypatch.setenv('VINDEX_NEWS_CALENDAR_PATH', str(cal_path))
    monkeypatch.delenv('VINDEX_NEWS_HEADLINES_PATH', raising=False)
    svc = EconomicNewsService(str(tmp_path / 'news.db'))
    cal1 = svc.get_calendar()
    # mutate actual
    cal_path.write_text(json.dumps([{'event':'US CPI','country':'US','currency':'USD','importance':'high','date':'2026-12-10T13:30:00Z','forecast':'3.1%','previous':'3.0%','actual':'3.2%','status':'released'}]), encoding='utf-8')
    cal2 = svc.get_calendar()
    import sqlite3
    con = sqlite3.connect(str(tmp_path / 'news.db'))
    con.row_factory = sqlite3.Row
    row = con.execute('SELECT first_available_utc, retrieved_at_utc, actual FROM news_events').fetchone()
    con.close()
    assert row['actual'] == '3.2%'
    assert row['first_available_utc'] is not None
    assert row['retrieved_at_utc'] is not None
