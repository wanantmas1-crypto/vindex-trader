from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from enum import Enum
from typing import Optional
from zoneinfo import ZoneInfo

UTC = timezone.utc
LONDON_TZ = ZoneInfo("Europe/London")
NY_TZ = ZoneInfo("America/New_York")


class SessionName(str, Enum):
    ASIAN = "asian"
    LONDON = "london"
    NEW_YORK = "new_york"
    LONDON_NY_OVERLAP = "london_ny_overlap"
    OFF_HOURS = "off_hours"
    CLOSED = "closed"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class SessionInfo:
    timestamp_utc: datetime
    session: SessionName
    london_local: Optional[datetime]
    ny_local: Optional[datetime]
    is_weekend: bool
    is_london_open: bool
    is_ny_open: bool
    is_overlap: bool
    next_transition_utc: Optional[datetime]
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "timestamp_utc": self.timestamp_utc.isoformat(),
            "session": self.session.value,
            "london_local": self.london_local.isoformat() if self.london_local else None,
            "ny_local": self.ny_local.isoformat() if self.ny_local else None,
            "is_weekend": self.is_weekend,
            "is_london_open": self.is_london_open,
            "is_ny_open": self.is_ny_open,
            "is_overlap": self.is_overlap,
            "next_transition_utc": self.next_transition_utc.isoformat() if self.next_transition_utc else None,
            "notes": list(self.notes),
        }


class SessionEngine:
    """DST-aware session classifier.

    Default session definitions are expressed in local exchange/city times, then
    converted to UTC per timestamp. This avoids fixed UTC hardcoding.
    """

    def __init__(
        self,
        asian_start_utc: time = time(0, 0),
        asian_end_utc: time = time(8, 0),
        london_open_local: time = time(8, 0),
        london_close_local: time = time(16, 30),
        ny_open_local: time = time(8, 0),
        ny_close_local: time = time(17, 0),
    ):
        self.asian_start_utc = asian_start_utc
        self.asian_end_utc = asian_end_utc
        self.london_open_local = london_open_local
        self.london_close_local = london_close_local
        self.ny_open_local = ny_open_local
        self.ny_close_local = ny_close_local

    @staticmethod
    def _ensure_utc(ts: datetime) -> datetime:
        if ts.tzinfo is None:
            return ts.replace(tzinfo=UTC)
        return ts.astimezone(UTC)

    @staticmethod
    def _is_weekend(ts_utc: datetime) -> bool:
        # FX/CFD weekend: Saturday and most of Sunday UTC. We mark weekend conservatively.
        return ts_utc.weekday() >= 5

    @staticmethod
    def _local_dt(ts_utc: datetime, tz: ZoneInfo) -> datetime:
        return ts_utc.astimezone(tz)

    @staticmethod
    def _in_local_window(local_dt: datetime, start_t: time, end_t: time) -> bool:
        lt = local_dt.timetz().replace(tzinfo=None)
        if start_t <= end_t:
            return start_t <= lt < end_t
        return lt >= start_t or lt < end_t

    def classify(self, ts: datetime) -> SessionInfo:
        ts_utc = self._ensure_utc(ts)
        notes: list[str] = []
        is_weekend = self._is_weekend(ts_utc)
        if is_weekend:
            return SessionInfo(
                timestamp_utc=ts_utc,
                session=SessionName.CLOSED,
                london_local=self._local_dt(ts_utc, LONDON_TZ),
                ny_local=self._local_dt(ts_utc, NY_TZ),
                is_weekend=True,
                is_london_open=False,
                is_ny_open=False,
                is_overlap=False,
                next_transition_utc=None,
                notes=("weekend/market closed - conservative classification",),
            )

        london_local = self._local_dt(ts_utc, LONDON_TZ)
        ny_local = self._local_dt(ts_utc, NY_TZ)
        is_london = self._in_local_window(london_local, self.london_open_local, self.london_close_local)
        is_ny = self._in_local_window(ny_local, self.ny_open_local, self.ny_close_local)
        is_overlap = is_london and is_ny

        # Asian session is defined as UTC window here as a baseline; can be
        # replaced by broker/calendar-aware definition. We keep it explicit.
        t = ts_utc.timetz().replace(tzinfo=None)
        is_asian = self.asian_start_utc <= t < self.asian_end_utc

        if is_overlap:
            session = SessionName.LONDON_NY_OVERLAP
        elif is_london:
            session = SessionName.LONDON
        elif is_ny:
            session = SessionName.NEW_YORK
        elif is_asian:
            session = SessionName.ASIAN
        else:
            session = SessionName.OFF_HOURS

        next_transition = self._next_transition(ts_utc)
        if next_transition is None:
            notes.append("next transition unavailable")

        return SessionInfo(
            timestamp_utc=ts_utc,
            session=session,
            london_local=london_local,
            ny_local=ny_local,
            is_weekend=is_weekend,
            is_london_open=is_london,
            is_ny_open=is_ny,
            is_overlap=is_overlap,
            next_transition_utc=next_transition,
            notes=tuple(notes),
        )

    def _next_transition(self, ts_utc: datetime) -> Optional[datetime]:
        # Simple forward scan by minute for next 48h; adequate for foundation.
        # Can be replaced by exact boundary computation.
        current = self.classify_simple(ts_utc)
        for i in range(1, 48 * 60 + 1):
            t = ts_utc + timedelta(minutes=i)
            s = self.classify_simple(t)
            if s != current:
                return t
        return None

    def classify_simple(self, ts_utc: datetime) -> SessionName:
        ts_utc = self._ensure_utc(ts_utc)
        if self._is_weekend(ts_utc):
            return SessionName.CLOSED
        london_local = self._local_dt(ts_utc, LONDON_TZ)
        ny_local = self._local_dt(ts_utc, NY_TZ)
        is_london = self._in_local_window(london_local, self.london_open_local, self.london_close_local)
        is_ny = self._in_local_window(ny_local, self.ny_open_local, self.ny_close_local)
        if is_london and is_ny:
            return SessionName.LONDON_NY_OVERLAP
        if is_london:
            return SessionName.LONDON
        if is_ny:
            return SessionName.NEW_YORK
        t = ts_utc.timetz().replace(tzinfo=None)
        if self.asian_start_utc <= t < self.asian_end_utc:
            return SessionName.ASIAN
        return SessionName.OFF_HOURS
