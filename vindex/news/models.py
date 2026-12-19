from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Optional


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def to_iso(value: Any) -> Optional[str]:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, (int, float)):
        dt = datetime.fromtimestamp(float(value), tz=timezone.utc)
    elif isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        try:
            dt = datetime.fromisoformat(s.replace('Z', '+00:00'))
        except Exception:
            for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
                try:
                    dt = datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
                    break
                except Exception:
                    continue
            else:
                return s
    else:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def importance_norm(value: Any) -> str:
    s = str(value or '').strip().lower()
    if s in {'critical', 'very high', 'very_high'}:
        return 'CRITICAL'
    if s in {'high', '3', 'red'}:
        return 'HIGH'
    if s in {'medium', 'med', '2', 'orange', 'yellow'}:
        return 'MEDIUM'
    if s in {'low', '1', 'green'}:
        return 'LOW'
    return 'UNKNOWN'


def status_norm(value: Any) -> str:
    s = str(value or '').strip().lower()
    if s in {'released', 'actual', 'published'}:
        return 'RELEASED'
    if s in {'revised'}:
        return 'REVISED'
    if s in {'delayed'}:
        return 'DELAYED'
    if s in {'cancelled', 'canceled'}:
        return 'CANCELLED'
    if s in {'unconfirmed', 'rumor', 'rumour'}:
        return 'UNCONFIRMED'
    if s in {'upcoming', 'scheduled', 'pending', ''}:
        return 'UPCOMING'
    return s.upper()


@dataclass
class EconomicEvent:
    event_id: str
    name: str
    country: str = ''
    currency: str = ''
    importance: str = 'UNKNOWN'
    scheduled_time_utc: Optional[str] = None
    actual_time_utc: Optional[str] = None
    previous: Optional[str] = None
    previous_revised: Optional[str] = None
    forecast: Optional[str] = None
    actual: Optional[str] = None
    unit: Optional[str] = None
    status: str = 'UPCOMING'
    source: str = ''
    source_url: Optional[str] = None
    category: str = ''
    notes: Optional[str] = None
    last_updated_utc: str = field(default_factory=utcnow_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class NewsHeadline:
    news_id: str
    headline: str
    summary: str = ''
    source: str = ''
    source_url: Optional[str] = None
    published_time_utc: Optional[str] = None
    retrieved_time_utc: str = field(default_factory=utcnow_iso)
    symbols: list[str] = field(default_factory=list)
    category: str = ''
    verified: bool = False
    verification_note: str = ''
    impact_assessment: str = 'UNCERTAIN'
    confidence: str = 'LOW'
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
