from __future__ import annotations

import json
import os
import sqlite3
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.request import Request, urlopen

from vindex.news.models import EconomicEvent, NewsHeadline, to_iso, utcnow_iso, importance_norm, status_norm

DEFAULT_DB_PATH = os.path.expanduser('~/.vindex/vindex.sqlite')
FOREX_FACTORY_CALENDAR_URL = 'https://www.forexfactory.com/calendar'
FOREX_FACTORY_TERMS_NOTE = (
    'Forex Factory calendar is an external reference only. Do not scrape, bypass protections, '
    'or copy/redistribute Forex Factory content without prior written permission.'
)

HIGH_IMPACT_KEYWORDS = {
    'nfp': 'CRITICAL', 'non-farm': 'CRITICAL', 'nonfarm': 'CRITICAL', 'cpi': 'CRITICAL', 'consumer price index': 'CRITICAL',
    'pce': 'CRITICAL', 'fomc': 'CRITICAL', 'fed interest': 'CRITICAL', 'interest rate decision': 'CRITICAL', 'powell': 'CRITICAL',
    'gdp': 'HIGH', 'unemployment': 'HIGH', 'retail sales': 'HIGH', 'ism': 'HIGH', 'pmi': 'HIGH', 'jobless claims': 'HIGH',
    'jolts': 'HIGH', 'ppi': 'HIGH', 'adp': 'HIGH', 'treasury': 'MEDIUM', 'housing': 'MEDIUM', 'confidence': 'MEDIUM',
}
GOLD_RELEVANT_KEYWORDS = ['gold', 'xau', 'usd', 'dollar', 'fed', 'powell', 'inflation', 'cpi', 'pce', 'nfp', 'yield', 'treasury', 'geopolit', 'war', 'sanction', 'tariff', 'central bank', 'rate cut', 'rate hike', 'real yield']


def _db(path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def init_news_schema(db_path: str = DEFAULT_DB_PATH) -> None:
    con = _db(db_path)
    try:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS news_events (
            event_id TEXT PRIMARY KEY,
            name TEXT,
            country TEXT,
            currency TEXT,
            importance TEXT,
            scheduled_time_utc TEXT,
            actual_time_utc TEXT,
            previous TEXT,
            previous_revised TEXT,
            forecast TEXT,
            actual TEXT,
            unit TEXT,
            status TEXT,
            source TEXT,
            source_url TEXT,
            category TEXT,
            notes TEXT,
            last_updated_utc TEXT,
            raw_json TEXT,
            provider_id TEXT,
            first_available_utc TEXT,
            retrieved_at_utc TEXT,
            published_at_utc TEXT,
            revision_of TEXT
        );
        CREATE TABLE IF NOT EXISTS news_headlines (
            news_id TEXT PRIMARY KEY,
            headline TEXT,
            summary TEXT,
            source TEXT,
            source_url TEXT,
            published_time_utc TEXT,
            retrieved_time_utc TEXT,
            symbols_json TEXT,
            category TEXT,
            verified INTEGER,
            verification_note TEXT,
            impact_assessment TEXT,
            confidence TEXT,
            raw_json TEXT,
            provider_id TEXT,
            first_available_utc TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_news_events_time ON news_events(scheduled_time_utc);
        CREATE INDEX IF NOT EXISTS idx_news_headlines_time ON news_headlines(published_time_utc);
        ''')
        # Safe additive migrations for existing DBs.
        for col, ddl in [
            ('provider_id', "ALTER TABLE news_events ADD COLUMN provider_id TEXT"),
            ('first_available_utc', "ALTER TABLE news_events ADD COLUMN first_available_utc TEXT"),
            ('retrieved_at_utc', "ALTER TABLE news_events ADD COLUMN retrieved_at_utc TEXT"),
            ('published_at_utc', "ALTER TABLE news_events ADD COLUMN published_at_utc TEXT"),
            ('revision_of', "ALTER TABLE news_events ADD COLUMN revision_of TEXT"),
        ]:
            try:
                con.execute(ddl)
            except Exception:
                pass
        for col, ddl in [
            ('provider_id', "ALTER TABLE news_headlines ADD COLUMN provider_id TEXT"),
            ('first_available_utc', "ALTER TABLE news_headlines ADD COLUMN first_available_utc TEXT"),
        ]:
            try:
                con.execute(ddl)
            except Exception:
                pass
        con.commit()
    finally:
        con.close()


def _stable_id(prefix: str, *parts: Any) -> str:
    raw = '|'.join(str(p or '').strip().lower() for p in parts)
    return f"{prefix}_{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:16]}"


def _parse_number(value: Any) -> Optional[float]:
    if value is None or value == '':
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(',', '')
    if not s:
        return None
    mult = 1.0
    if s.endswith('%'):
        s = s[:-1].strip()
    if s.lower().endswith('k'):
        mult = 1_000.0
        s = s[:-1]
    elif s.lower().endswith('m'):
        mult = 1_000_000.0
        s = s[:-1]
    elif s.lower().endswith('b'):
        mult = 1_000_000_000.0
        s = s[:-1]
    try:
        return float(s) * mult
    except Exception:
        return None


def macro_surprise(event: dict[str, Any]) -> dict[str, Any]:
    """Heuristic macro interpretation (advisory). Never a trade signal by itself."""
    actual = _parse_number(event.get('actual'))
    forecast = _parse_number(event.get('forecast'))
    previous = _parse_number(event.get('previous'))
    name = str(event.get('name') or '').lower()
    surprise = None
    surprise_pct = None
    if actual is not None and forecast is not None:
        surprise = actual - forecast
        denom = abs(forecast) if abs(forecast) > 1e-9 else None
        surprise_pct = (surprise / denom * 100.0) if denom else None
    direction_vs_forecast = 'UNKNOWN'
    if surprise is not None:
        if surprise > 0:
            direction_vs_forecast = 'ABOVE_FORECAST'
        elif surprise < 0:
            direction_vs_forecast = 'BELOW_FORECAST'
        else:
            direction_vs_forecast = 'IN_LINE'
    gold_bias = 'UNCERTAIN'
    reasoning = ['Heuristic only; requires full context and actual market reaction confirmation.']
    hawkish = None
    if any(k in name for k in ['cpi', 'pce', 'ppi', 'inflation']):
        if direction_vs_forecast == 'ABOVE_FORECAST':
            hawkish = True
            gold_bias = 'MIXED'
            reasoning.append('Inflation above forecast can support USD/yields (bearish gold) but may also support safe-haven demand depending on context.')
        elif direction_vs_forecast == 'BELOW_FORECAST':
            hawkish = False
            gold_bias = 'MIXED'
            reasoning.append('Inflation below forecast can ease USD/yields (bullish gold) but context and revisions matter.')
    elif any(k in name for k in ['nfp', 'non-farm', 'payroll', 'employment', 'jobless', 'adp', 'jolts', 'unemployment']):
        if direction_vs_forecast == 'ABOVE_FORECAST':
            hawkish = True
            gold_bias = 'MIXED'
            reasoning.append('Stronger labor data can be hawkish for USD/yields; gold reaction depends on wages, revisions and Fed expectations.')
        elif direction_vs_forecast == 'BELOW_FORECAST':
            hawkish = False
            gold_bias = 'MIXED'
            reasoning.append('Weaker labor data can be dovish; gold reaction depends on recession/risk context and revisions.')
    elif any(k in name for k in ['fomc', 'fed', 'powell', 'rate decision']):
        reasoning.append('Central-bank events require statement/tone/guidance analysis; numeric surprise alone is insufficient.')
    return {
        'actual': actual,
        'forecast': forecast,
        'previous': previous,
        'surprise': surprise,
        'surprise_pct': round(surprise_pct, 4) if surprise_pct is not None else None,
        'direction_vs_forecast': direction_vs_forecast,
        'hawkish_dovish_hint': 'HAWKISH' if hawkish is True else 'DOVISH' if hawkish is False else 'UNKNOWN',
        'gold_bias': gold_bias,
        'confidence': 'LOW',
        'advisory_only': True,
        'reasoning': reasoning,
    }


def classify_event_risk(name: str, importance: str = '', scheduled_time_utc: Optional[str] = None, now: Optional[datetime] = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    text = (name or '').lower()
    level = importance_norm(importance)
    matched = None
    for k, v in HIGH_IMPACT_KEYWORDS.items():
        if k in text:
            matched = k
            if v == 'CRITICAL':
                level = 'CRITICAL'
            elif v == 'HIGH' and level not in {'CRITICAL'}:
                level = 'HIGH'
            elif v == 'MEDIUM' and level in {'UNKNOWN', 'LOW'}:
                level = 'MEDIUM'
            break
    if level == 'UNKNOWN':
        level = 'LOW'
    state = 'NORMAL'
    minutes_to_event = None
    if scheduled_time_utc:
        try:
            dt = datetime.fromisoformat(scheduled_time_utc.replace('Z', '+00:00'))
            minutes_to_event = (dt - now).total_seconds() / 60.0
            if -15 <= minutes_to_event <= 0:
                state = 'EVENT_RELEASED'
            elif 0 < minutes_to_event <= 30:
                state = 'PRE_EVENT'
            elif -60 <= minutes_to_event < -15:
                state = 'POST_EVENT'
        except Exception:
            pass
    pre_window_min = 30 if level in {'CRITICAL', 'HIGH'} else 15
    post_window_min = 45 if level in {'CRITICAL', 'HIGH'} else 20
    return {
        'level': level,
        'state': state,
        'matched_keyword': matched,
        'minutes_to_event': round(minutes_to_event, 2) if minutes_to_event is not None else None,
        'pre_event_window_min': pre_window_min,
        'post_event_window_min': post_window_min,
        'advisory_only': True,
    }


def _load_json_file(path: str) -> Any:
    p = Path(path)
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding='utf-8'))


def _fetch_json_url(url: str) -> Any:
    headers = {'User-Agent': 'VINDEX-ProAnalyst/1.0'}
    key = os.environ.get('VINDEX_NEWS_API_KEY')
    header_name = os.environ.get('VINDEX_NEWS_API_KEY_HEADER')
    if key and header_name:
        headers[header_name] = key
    req = Request(url, headers=headers)
    with urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode('utf-8', errors='replace'))


def _normalize_event(raw: dict[str, Any], source: str) -> EconomicEvent:
    name = str(raw.get('name') or raw.get('event') or raw.get('title') or '').strip()
    scheduled = to_iso(raw.get('scheduled_time_utc') or raw.get('date') or raw.get('datetime') or raw.get('time'))
    actual_time = to_iso(raw.get('actual_time_utc') or raw.get('released_at'))
    eid = str(raw.get('event_id') or raw.get('id') or _stable_id('evt', source, name, scheduled, raw.get('country') or raw.get('currency')))
    imp = importance_norm(raw.get('importance') or raw.get('impact'))
    if imp == 'UNKNOWN':
        imp = classify_event_risk(name, imp, scheduled)['level']
    status = status_norm(raw.get('status'))
    if raw.get('actual') not in (None, '') and status == 'UPCOMING':
        status = 'RELEASED'
    return EconomicEvent(
        event_id=eid,
        name=name,
        country=str(raw.get('country') or ''),
        currency=str(raw.get('currency') or ''),
        importance=imp,
        scheduled_time_utc=scheduled,
        actual_time_utc=actual_time,
        previous=None if raw.get('previous') is None else str(raw.get('previous')),
        previous_revised=None if raw.get('previous_revised') is None else str(raw.get('previous_revised')),
        forecast=None if raw.get('forecast') in (None, '') else str(raw.get('forecast')),
        actual=None if raw.get('actual') in (None, '') else str(raw.get('actual')),
        unit=None if raw.get('unit') is None else str(raw.get('unit')),
        status=status,
        source=str(raw.get('source') or source),
        source_url=raw.get('source_url') or raw.get('url'),
        category=str(raw.get('category') or ''),
        notes=raw.get('notes'),
        last_updated_utc=to_iso(raw.get('last_updated_utc')) or utcnow_iso(),
    )


def _normalize_headline(raw: dict[str, Any], source: str) -> NewsHeadline:
    headline = str(raw.get('headline') or raw.get('title') or raw.get('name') or '').strip()
    published = to_iso(raw.get('published_time_utc') or raw.get('published') or raw.get('datetime') or raw.get('date'))
    nid = str(raw.get('news_id') or raw.get('id') or _stable_id('news', source, headline, published, raw.get('source_url') or raw.get('url')))
    symbols = raw.get('symbols') or raw.get('tickers') or []
    if isinstance(symbols, str):
        symbols = [s.strip() for s in symbols.split(',') if s.strip()]
    text = f"{headline} {raw.get('summary') or ''}".lower()
    relevant = any(k in text for k in GOLD_RELEVANT_KEYWORDS)
    impact = str(raw.get('impact_assessment') or ('UNCERTAIN' if relevant else 'LOW_RELEVANCE')).upper()
    confidence = str(raw.get('confidence') or ('LOW')).upper()
    verified = bool(raw.get('verified', False))
    return NewsHeadline(
        news_id=nid,
        headline=headline,
        summary=str(raw.get('summary') or raw.get('description') or ''),
        source=str(raw.get('source') or source),
        source_url=raw.get('source_url') or raw.get('url') or raw.get('link'),
        published_time_utc=published,
        symbols=list(symbols),
        category=str(raw.get('category') or ''),
        verified=verified,
        verification_note=str(raw.get('verification_note') or ('Source provided; content not independently verified.' if not verified else 'Verified against configured source.')),
        impact_assessment=impact,
        confidence=confidence,
        raw={k: v for k, v in raw.items() if k in ('source', 'source_url', 'url', 'id')},
    )


class EconomicNewsService:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        init_news_schema(db_path)
        self.provider = os.environ.get('VINDEX_NEWS_PROVIDER', 'none').strip().lower() or 'none'
        self.calendar_path = os.environ.get('VINDEX_NEWS_CALENDAR_PATH', '')
        self.headlines_path = os.environ.get('VINDEX_NEWS_HEADLINES_PATH', '')
        self.calendar_url = os.environ.get('VINDEX_NEWS_CALENDAR_URL', '')
        self.headlines_url = os.environ.get('VINDEX_NEWS_HEADLINES_URL', '')

    def _provider_status(self) -> dict[str, Any]:
        configured = self.provider not in {'', 'none'}
        is_ff_ref = self.provider in {'forex_factory', 'forex_factory_reference'}
        return {
            'provider': self.provider,
            'configured': configured,
            'calendar_source': self.calendar_url or self.calendar_path or None,
            'headlines_source': self.headlines_url or self.headlines_path or None,
            'api_key_configured': bool(os.environ.get('VINDEX_NEWS_API_KEY')),
            'forex_factory_url': FOREX_FACTORY_CALENDAR_URL,
            'forex_factory_reference_only': is_ff_ref,
            'terms_note': FOREX_FACTORY_TERMS_NOTE if is_ff_ref or not configured else None,
            'note': (
                'Forex Factory is configured as an external reference only (no automated import/scraping). '
                'Use the official calendar link; provide separately authorized/licensed data for automated ingestion.'
                if is_ff_ref else
                ('No external news provider configured. Set VINDEX_NEWS_PROVIDER and source env vars.' if not configured else 'Provider configured; only configured sources are queried.')
            ),
        }

    def _load_calendar_raw(self) -> tuple[list[dict[str, Any]], Optional[str]]:
        try:
            if self.provider in {'', 'none'}:
                return [], None
            if self.provider in {'forex_factory', 'forex_factory_reference'}:
                # Reference-only integration: no scraping/fetching/copying without explicit written permission.
                return [], 'Forex Factory reference only; automated import disabled. Use official link or separately licensed authorized data.'
            if self.provider == 'local_json':
                data = _load_json_file(self.calendar_path) if self.calendar_path else []
            elif self.provider == 'json_url':
                data = _fetch_json_url(self.calendar_url) if self.calendar_url else []
            else:
                return [], f'Unsupported provider: {self.provider}'
            if data is None:
                return [], 'Calendar source not found.'
            if isinstance(data, dict):
                data = data.get('events') or data.get('calendar') or data.get('data') or []
            if not isinstance(data, list):
                return [], 'Calendar source must be a JSON list or an object containing events/calendar/data.'
            return [x for x in data if isinstance(x, dict)], None
        except Exception as e:
            return [], f'Calendar load failed: {e}'

    def _load_headlines_raw(self) -> tuple[list[dict[str, Any]], Optional[str]]:
        try:
            if self.provider in {'', 'none'}:
                return [], None
            if self.provider in {'forex_factory', 'forex_factory_reference'}:
                return [], 'Forex Factory reference only; automated headline import disabled without written permission.'
            if self.provider == 'local_json':
                data = _load_json_file(self.headlines_path) if self.headlines_path else []
            elif self.provider == 'json_url':
                data = _fetch_json_url(self.headlines_url) if self.headlines_url else []
            else:
                return [], f'Unsupported provider: {self.provider}'
            if data is None:
                return [], 'Headlines source not found.'
            if isinstance(data, dict):
                data = data.get('news') or data.get('headlines') or data.get('data') or []
            if not isinstance(data, list):
                return [], 'Headlines source must be a JSON list or an object containing news/headlines/data.'
            return [x for x in data if isinstance(x, dict)], None
        except Exception as e:
            return [], f'Headlines load failed: {e}'

    def refresh(self) -> dict[str, Any]:
        init_news_schema(self.db_path)
        events_raw, cal_err = self._load_calendar_raw()
        heads_raw, news_err = self._load_headlines_raw()
        events = [_normalize_event(x, self.provider).to_dict() for x in events_raw]
        headlines = [_normalize_headline(x, self.provider).to_dict() for x in heads_raw]
        ev_map = {e['event_id']: e for e in events if e.get('name')}
        hd_map = {h['news_id']: h for h in headlines if h.get('headline')}
        now_iso = utcnow_iso()
        con = _db(self.db_path)
        try:
            for e in ev_map.values():
                con.execute('''INSERT INTO news_events(event_id,name,country,currency,importance,scheduled_time_utc,actual_time_utc,previous,previous_revised,forecast,actual,unit,status,source,source_url,category,notes,last_updated_utc,raw_json,provider_id,first_available_utc,retrieved_at_utc,published_at_utc,revision_of)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(event_id) DO UPDATE SET
                        name=excluded.name,country=excluded.country,currency=excluded.currency,importance=excluded.importance,
                        scheduled_time_utc=excluded.scheduled_time_utc,actual_time_utc=excluded.actual_time_utc,
                        previous=excluded.previous,previous_revised=excluded.previous_revised,forecast=excluded.forecast,actual=excluded.actual,
                        unit=excluded.unit,status=excluded.status,source=excluded.source,source_url=excluded.source_url,category=excluded.category,
                        notes=excluded.notes,last_updated_utc=excluded.last_updated_utc,raw_json=excluded.raw_json,provider_id=excluded.provider_id,
                        retrieved_at_utc=excluded.retrieved_at_utc,published_at_utc=excluded.published_at_utc,
                        revision_of=COALESCE(excluded.revision_of, news_events.revision_of),
                        first_available_utc=COALESCE(news_events.first_available_utc, excluded.first_available_utc)''',
                    (e['event_id'],e['name'],e['country'],e['currency'],e['importance'],e['scheduled_time_utc'],e['actual_time_utc'],e['previous'],e['previous_revised'],e['forecast'],e['actual'],e['unit'],e['status'],e['source'],e['source_url'],e['category'],e['notes'],e['last_updated_utc'],json.dumps(e,ensure_ascii=False),self.provider,now_iso,now_iso,e.get('actual_time_utc') or e.get('scheduled_time_utc'),e.get('revision_of')))
            for h in hd_map.values():
                con.execute('''INSERT INTO news_headlines(news_id,headline,summary,source,source_url,published_time_utc,retrieved_time_utc,symbols_json,category,verified,verification_note,impact_assessment,confidence,raw_json,provider_id,first_available_utc)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(news_id) DO UPDATE SET
                        headline=excluded.headline,summary=excluded.summary,source=excluded.source,source_url=excluded.source_url,
                        published_time_utc=excluded.published_time_utc,retrieved_time_utc=excluded.retrieved_time_utc,symbols_json=excluded.symbols_json,
                        category=excluded.category,verified=excluded.verified,verification_note=excluded.verification_note,
                        impact_assessment=excluded.impact_assessment,confidence=excluded.confidence,raw_json=excluded.raw_json,provider_id=excluded.provider_id,
                        first_available_utc=COALESCE(news_headlines.first_available_utc, excluded.first_available_utc)''',
                    (h['news_id'],h['headline'],h['summary'],h['source'],h['source_url'],h['published_time_utc'],h['retrieved_time_utc'],json.dumps(h.get('symbols') or []),h['category'],1 if h.get('verified') else 0,h['verification_note'],h['impact_assessment'],h['confidence'],json.dumps(h,ensure_ascii=False),self.provider,now_iso))
            con.commit()
        finally:
            con.close()
        return {'events_loaded': len(ev_map), 'headlines_loaded': len(hd_map), 'calendar_error': cal_err, 'headlines_error': news_err}

    def get_calendar(self, limit: int = 100) -> dict[str, Any]:
        init_news_schema(self.db_path)
        status = self._provider_status()
        refresh_info = {'events_loaded': 0, 'headlines_loaded': 0, 'calendar_error': None, 'headlines_error': None}
        if status['configured']:
            refresh_info = self.refresh()
        con = _db(self.db_path)
        try:
            rows = con.execute('SELECT * FROM news_events ORDER BY COALESCE(scheduled_time_utc, last_updated_utc) DESC LIMIT ?', (int(limit),)).fetchall()
            events = []
            now = datetime.now(timezone.utc)
            for r in rows:
                e = dict(r)
                e.pop('raw_json', None)
                e['risk'] = classify_event_risk(e.get('name') or '', e.get('importance') or '', e.get('scheduled_time_utc'), now)
                e['macro'] = macro_surprise(e)
                events.append(e)
        finally:
            con.close()
        if events:
            data_status = 'OK'
        elif not status['configured']:
            data_status = 'DATA_PROVIDER_NOT_CONFIGURED'
        elif refresh_info.get('calendar_error'):
            data_status = 'NEWS_DATA_UNAVAILABLE'
        else:
            data_status = 'NO_EVENTS'
        return {
            'success': True,
            'advisory': True,
            'data_status': data_status,
            'generated_at': utcnow_iso(),
            'provider': status,
            'refresh': refresh_info,
            'count': len(events),
            'events': events,
            'note': 'Economic calendar is advisory. Missing/unknown values are shown as unavailable; no data is fabricated.',
        }

    def get_news(self, limit: int = 100) -> dict[str, Any]:
        init_news_schema(self.db_path)
        status = self._provider_status()
        refresh_info = {'events_loaded': 0, 'headlines_loaded': 0, 'calendar_error': None, 'headlines_error': None}
        if status['configured']:
            refresh_info = self.refresh()
        con = _db(self.db_path)
        try:
            rows = con.execute('SELECT * FROM news_headlines ORDER BY COALESCE(published_time_utc, retrieved_time_utc) DESC LIMIT ?', (int(limit),)).fetchall()
            headlines = []
            for r in rows:
                h = dict(r)
                h['symbols'] = json.loads(h.get('symbols_json') or '[]')
                h.pop('symbols_json', None)
                h.pop('raw_json', None)
                h['verified'] = bool(h.get('verified'))
                headlines.append(h)
        finally:
            con.close()
        if headlines:
            data_status = 'OK'
        elif not status['configured']:
            data_status = 'DATA_PROVIDER_NOT_CONFIGURED'
        elif refresh_info.get('headlines_error'):
            data_status = 'NEWS_DATA_UNAVAILABLE'
        else:
            data_status = 'NO_NEWS'
        return {
            'success': True,
            'advisory': True,
            'data_status': data_status,
            'generated_at': utcnow_iso(),
            'provider': status,
            'refresh': refresh_info,
            'count': len(headlines),
            'headlines': headlines,
            'note': 'Headlines are advisory and must be verified against original sources before trading decisions.',
        }

    def get_event_risk(self, window_minutes: int = 120) -> dict[str, Any]:
        cal = self.get_calendar(limit=200)
        now = datetime.now(timezone.utc)
        upcoming = []
        active = []
        for e in cal.get('events', []):
            st = e.get('scheduled_time_utc')
            risk = e.get('risk') or {}
            if not st:
                continue
            try:
                dt = datetime.fromisoformat(st.replace('Z', '+00:00'))
            except Exception:
                continue
            mins = (dt - now).total_seconds() / 60.0
            item = dict(e)
            item['minutes_to_event'] = round(mins, 2)
            if -int(risk.get('post_event_window_min', 30)) <= mins <= int(risk.get('pre_event_window_min', 30)):
                active.append(item)
            if 0 <= mins <= int(window_minutes):
                upcoming.append(item)
        state = 'NORMAL'
        levels = {x.get('risk', {}).get('level') for x in active}
        if 'CRITICAL' in levels or 'HIGH' in levels:
            state = 'HIGH_VOLATILITY'
        elif active:
            state = 'PRE_EVENT'
        if cal.get('data_status') in ('NEWS_DATA_UNAVAILABLE', 'DATA_PROVIDER_NOT_CONFIGURED'):
            state = cal.get('data_status')
        return {
            'success': True,
            'advisory': True,
            'data_status': cal.get('data_status'),
            'generated_at': utcnow_iso(),
            'provider': cal.get('provider'),
            'state': state,
            'window_minutes': int(window_minutes),
            'active_events': active,
            'upcoming_events': upcoming,
            'count_active': len(active),
            'count_upcoming': len(upcoming),
            'note': 'Event risk is advisory-only. It does not modify execution or bypass safety checks.',
        }
