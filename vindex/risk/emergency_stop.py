"""Emergency stop (Section 10, 14): circuit breaker.

Engages when a limit is reached; blocks new entries while engaged. Persisted
as JSON so it survives restarts (Section 14: state reconciliation).
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


class EmergencyStop:
    """Circuit breaker: blocks new entries when engaged (Section 10)."""

    def __init__(self, path: Optional[Path] = None):
        self._path = Path(path) if path is not None else None
        self._engaged = False
        self._reasons: list[str] = []
        self._engaged_at: Optional[str] = None
        # Reentrant: engage()/release() call _save() -> state(), both of which take the lock.
        self._lock = threading.RLock()
        if self._path is not None:
            self._load()

    def engage(self, reason: str) -> None:
        with self._lock:
            self._engaged = True
            self._reasons.append(str(reason))
            self._engaged_at = datetime.now(timezone.utc).isoformat()
            self._save()

    def release(self, reason: str = "manual release") -> None:
        with self._lock:
            self._engaged = False
            self._reasons = []
            self._engaged_at = None
            self._save()

    def is_engaged(self) -> bool:
        with self._lock:
            return self._engaged

    def check(self) -> list[str]:
        """Blocking reasons (empty when not engaged)."""
        with self._lock:
            return list(self._reasons) if self._engaged else []

    def state(self) -> dict:
        with self._lock:
            return {
                "engaged": self._engaged,
                "reasons": list(self._reasons),
                "engaged_at": self._engaged_at,
            }

    # -- persistence ---------------------------------------------------------------------
    def _save(self) -> None:
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self.state(), indent=2), encoding="utf-8")

    def _load(self) -> None:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        with self._lock:
            self._engaged = bool(data.get("engaged", False))
            self._reasons = [str(reason) for reason in data.get("reasons", [])]
            self._engaged_at = data.get("engaged_at")
