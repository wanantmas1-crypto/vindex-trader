from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from vindex.storage.sqlite_store import SQLiteStore
from .engine import SessionEngine


class SessionIntelligenceService:
    """Minimal runtime session intelligence service (M15.31 foundation wiring).

    Provides real-time session classification and persistence hooks. This is
    an integration step, not a complete M15.30/31 implementation.
    """

    def __init__(self, db_path: str | Path, engine: Optional[SessionEngine] = None):
        self.db_path = str(db_path)
        self.engine = engine or SessionEngine()
        self._store = SQLiteStore(self.db_path)

    def current(self, ts: Optional[datetime] = None) -> dict:
        ts = ts or datetime.now(timezone.utc)
        info = self.engine.classify(ts)
        return {
            "ok": True,
            "data_source": "runtime_clock",
            "session": info.to_dict(),
        }

    def record_memory(self, record: dict) -> dict:
        self._store.upsert_session_memory(record)
        return {"ok": True}

    def list_memory(self, symbol: str = "XAUUSD", limit: int = 200) -> dict:
        rows = self._store.get_session_memory(symbol=symbol, limit=limit)
        return {"ok": True, "symbol": symbol, "count": len(rows), "rows": rows}

    def record_trade_performance(self, record: dict) -> dict:
        self._store.add_session_trade_performance(record)
        return {"ok": True}

    def list_trade_performance(self, symbol: str = "XAUUSD", session: Optional[str] = None, limit: int = 500) -> dict:
        rows = self._store.get_session_trade_performance(symbol=symbol, session=session, limit=limit)
        return {"ok": True, "symbol": symbol, "session": session, "count": len(rows), "rows": rows}
