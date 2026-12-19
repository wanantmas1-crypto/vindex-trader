"""Structured logging for VINDEX (Milestones 1, 12).

Every significant event is emitted as a structured record: an event name plus
named fields. `log_event` is the single entry point used by the system;
nothing logs silently.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Any, Optional

_LOGGER = logging.getLogger("vindex")

# Repeat suppression: an identical event/field payload seen again inside the
# window is dropped; the next emission reports how many were suppressed. This
# keeps a failing loop (candle gaps, reconnect errors) from filling disk while
# preserving the first occurrence and a periodic count.
_THROTTLE_LOCK = threading.Lock()
_THROTTLE_STATE: dict[tuple[str, int], tuple[float, int]] = {}
_THROTTLE_WINDOW_SECONDS = 60.0
_THROTTLE_MAX_KEYS = 4096


class StructuredFormatter(logging.Formatter):
    """Formats records as `LEVEL name event field=value ...`."""

    def format(self, record: logging.LogRecord) -> str:
        message = record.getMessage()
        fields = getattr(record, "vindex_fields", None)
        if fields:
            rendered = " ".join(f"{k}={v!r}" for k, v in fields.items())
            message = f"{message} {rendered}"
        return f"{record.levelname:5s} {record.name} {message}"


def _throttle_key(event: str, numeric: int, fields: dict) -> tuple[str, int]:
    try:
        rendered = json.dumps(fields, sort_keys=True, default=str)
    except Exception:
        rendered = repr(sorted(fields.items()))
    return (f"{event}|{rendered}", numeric)


def _throttle(event: str, numeric: int, fields: dict) -> tuple[bool, int]:
    """Return (should_emit, suppressed_count_for_this_emission)."""
    key = _throttle_key(event, numeric, fields)
    now = time.monotonic()
    with _THROTTLE_LOCK:
        if len(_THROTTLE_STATE) > _THROTTLE_MAX_KEYS:
            cutoff = now - _THROTTLE_WINDOW_SECONDS
            for stale_key, (last_seen, _) in list(_THROTTLE_STATE.items()):
                if last_seen < cutoff:
                    del _THROTTLE_STATE[stale_key]
        last_seen, suppressed = _THROTTLE_STATE.get(key, (0.0, 0))
        if last_seen and (now - last_seen) < _THROTTLE_WINDOW_SECONDS:
            _THROTTLE_STATE[key] = (last_seen, suppressed + 1)
            return False, 0
        _THROTTLE_STATE[key] = (now, 0)
        return True, suppressed


def configure_logging(level: str = "INFO", log_file: Optional[Path] = None) -> None:
    """Configure the vindex logger: console (always) and optional file."""
    # Configure once: repeated calls previously stacked handlers, duplicating
    # every record into the same file on each (re)start.
    for existing in list(_LOGGER.handlers):
        _LOGGER.removeHandler(existing)
        try:
            existing.close()
        except Exception:
            pass
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    _LOGGER.addHandler(handler)
    _LOGGER.setLevel(getattr(logging, level.upper(), logging.INFO))
    _LOGGER.propagate = False
    if log_file is not None:
        log_file = Path(log_file)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(StructuredFormatter())
        _LOGGER.addHandler(fh)
    log_event("log.configured", level=level, log_file=str(log_file) if log_file else None)


def log_event(event: str, level: str = "INFO", **fields: Any) -> None:
    """Emit a structured log event (event name plus named fields)."""
    numeric = level if isinstance(level, int) else getattr(logging, level.upper(), logging.INFO)
    emit, suppressed = _throttle(event, numeric, fields)
    if not emit:
        return
    if suppressed:
        fields = {**fields, "suppressed_repeats": suppressed}
    _LOGGER.log(numeric, event, extra={"vindex_fields": fields or {}})


def log_error(event: str, **fields: Any) -> None:
    log_event(event, "ERROR", **fields)


def log_warning(event: str, **fields: Any) -> None:
    log_event(event, "WARNING", **fields)


def logger() -> logging.Logger:
    return _LOGGER


# Machine-readable JSONL journal writer (Milestone 12).
def append_jsonl(path: Path, record: dict) -> None:
    """Append one JSON line to a journal file (machine-readable records)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, default=str) + "\n")
