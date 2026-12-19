"""M15.27.3 - Unified runtime snapshot/data-access service.

Single authoritative read interface for dashboard/API/WebSocket-facing runtime data.
Wraps MT5DataEngine for account/tick/positions and uses MT5 for candle/symbol reads
through the same initialized terminal connection. Read-only.
"""
from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

try:
    import MetaTrader5 as mt5
except Exception:
    mt5 = None

from .mt5_data_engine import get_data_engine
from vindex.market.terminal_time import TerminalClock


# Broker-server offset is a property of the account/terminal, not of each
# poll. Measuring it from every (possibly stale) tick would make a stale tick
# look freshly timestamped, so measure at most once per TTL.
_BROKER_CLOCK_LOCK = threading.Lock()
_BROKER_CLOCK_CACHE: dict[str, tuple[float, TerminalClock]] = {}
_BROKER_CLOCK_TTL_SECONDS = 6 * 3600


def _cached_broker_clock(symbol: str) -> TerminalClock:
    if mt5 is None:
        return TerminalClock(0.0)
    now = time.time()
    with _BROKER_CLOCK_LOCK:
        cached = _BROKER_CLOCK_CACHE.get(symbol)
        if cached is not None and (now - cached[0]) < _BROKER_CLOCK_TTL_SECONDS:
            return cached[1]
    try:
        info = mt5.symbol_info_tick(symbol)
        if info is None or not getattr(info, "time_msc", 0):
            return cached[1] if cached is not None else TerminalClock(0.0)
        measured = TerminalClock.measure(float(info.time_msc) / 1000.0)
        # Broker offsets are whole minutes. Rounding removes poll latency so
        # the age of the tick is preserved rather than reset to zero.
        offset = round(float(measured.offset_seconds) / 60.0) * 60.0
        if abs(offset) > 14 * 3600:
            return cached[1] if cached is not None else TerminalClock(0.0)
        clock = TerminalClock(offset)
        with _BROKER_CLOCK_LOCK:
            _BROKER_CLOCK_CACHE[symbol] = (now, clock)
        return clock
    except Exception:
        return cached[1] if cached is not None else TerminalClock(0.0)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _age_s(ts: Optional[datetime], now: Optional[datetime] = None) -> Optional[float]:
    """Signed age in seconds.

    Future-dated timestamps return a negative value instead of being clamped to
    zero: a clock-skewed/stale feed must never look perfectly fresh.
    """
    if ts is None:
        return None
    now = now or _utcnow()
    try:
        return (now - ts).total_seconds()
    except Exception:
        return None


class RuntimeSnapshotService:
    """Authoritative runtime data service for XAUUSD dashboard/API."""

    SYMBOL = "XAUUSD"

    def __init__(self):
        self._lock = threading.Lock()
        self._last_snapshot: Optional[dict] = None
        self._last_errors: list[str] = []

    def _ensure_mt5(self) -> tuple[bool, str | None]:
        if mt5 is None:
            return False, "MetaTrader5 package unavailable"
        try:
            ti = mt5.terminal_info()
            if ti is None:
                ok = mt5.initialize()
                if not ok:
                    return False, f"mt5.initialize failed: {mt5.last_error()}"
                ti = mt5.terminal_info()
            if ti is None:
                return False, "MT5 terminal unavailable"
            if not getattr(ti, "connected", False):
                return False, "MT5 terminal not connected"
            return True, None
        except Exception as e:
            return False, str(e)

    def _broker_clock(self) -> TerminalClock:
        """Measured broker-server-vs-UTC offset, cached for the terminal lifetime.

        MT5 stamps ticks/candles in broker server time (FBS here is UTC+2), but
        the dashboard previously rendered them as UTC and clamped future ages
        to zero. The offset is measured from a live tick and cached; deriving
        it from every poll would make stale ticks appear fresh.
        """
        return _cached_broker_clock(self.SYMBOL)

    def _market_status(self, age_s: Optional[float], now: datetime) -> str:
        if age_s is None:
            return "UNAVAILABLE"
        if age_s < -30:
            return "CLOCK_SKEW"
        if age_s > 60:
            if age_s > 300 and now.weekday() >= 5:
                return "MARKET_CLOSED"
            return "STALE"
        return "CONNECTED"

    def get_snapshot(self) -> dict:
        now = _utcnow()
        engine = get_data_engine()
        errors: list[str] = []
        components: dict[str, Any] = {}

        mt5_ok, mt5_err = self._ensure_mt5()
        term = None
        try:
            term = mt5.terminal_info() if mt5 is not None else None
        except Exception:
            term = None
        components["mt5"] = {
            "status": "CONNECTED" if mt5_ok else ("DISCONNECTED" if mt5_err else "UNKNOWN"),
            "error": mt5_err,
            "terminal": getattr(term, "name", None) if term else None,
            "company": getattr(term, "company", None) if term else None,
            "path": getattr(term, "path", None) if term else None,
            "build": getattr(term, "build", None) if term else None,
            "connected": bool(getattr(term, "connected", False)) if term else False,
            "timestamp": now.isoformat(),
        }
        if mt5_err:
            errors.append(f"mt5:{mt5_err}")

        # Account
        try:
            acc = engine.get_account()
            last_upd = getattr(engine, "_last_account_update", None)
            age = _age_s(last_upd, now)
            if acc:
                d = acc.to_dict()
                d["is_connected"] = True
                components["account"] = {
                    "status": "CONNECTED" if (age is None or age <= 30) else "STALE",
                    "source": "MT5",
                    "timestamp": last_upd.isoformat() if last_upd else now.isoformat(),
                    "last_update": last_upd.isoformat() if last_upd else None,
                    "data_age_seconds": round(age, 2) if age is not None else None,
                    "data": d,
                }
            else:
                components["account"] = {"status": "UNAVAILABLE", "source": "MT5", "timestamp": now.isoformat(), "error": "Account unavailable"}
        except Exception as e:
            components["account"] = {"status": "ERROR", "source": "MT5", "timestamp": now.isoformat(), "error": str(e)}
            errors.append(f"account:{e}")

        # Tick. MT5 timestamps are broker-server time; normalize to UTC before
        # computing age and never clamp a future timestamp to zero.
        clock = self._broker_clock()
        try:
            tick = engine.get_tick()
            if tick:
                tick_ts = datetime.fromtimestamp(clock.normalize(int(tick.time)), tz=timezone.utc)
                age = _age_s(tick_ts, now)
                status = self._market_status(age, now)
                components["tick"] = {
                    "status": status,
                    "source": "MT5",
                    "symbol": self.SYMBOL,
                    "timestamp": tick_ts.isoformat(),
                    "last_update": now.isoformat(),
                    "data_age_seconds": round(age, 2) if age is not None else None,
                    "clock_offset_seconds": round(float(clock.offset_seconds), 1),
                    "data": {
                        "bid": float(tick.bid), "ask": float(tick.ask),
                        "spread": round(float(tick.ask) - float(tick.bid), 5),
                        "volume": int(getattr(tick, "volume", 0) or 0),
                        "time": int(tick.time),
                        "timestamp": tick_ts.isoformat(),
                    },
                }
            else:
                components["tick"] = {"status": "UNAVAILABLE", "source": "MT5", "symbol": self.SYMBOL, "timestamp": now.isoformat(), "error": "Tick unavailable"}
        except Exception as e:
            components["tick"] = {"status": "ERROR", "source": "MT5", "symbol": self.SYMBOL, "timestamp": now.isoformat(), "error": str(e)}
            errors.append(f"tick:{e}")

        # Positions
        try:
            positions = engine.get_positions()
            pos_data = [p.to_dict() for p in positions]
            components["positions"] = {
                "status": "CONNECTED" if mt5_ok else "UNAVAILABLE",
                "source": "MT5",
                "symbol": self.SYMBOL,
                "timestamp": now.isoformat(),
                "last_update": now.isoformat(),
                "data_age_seconds": 0.0,
                "count": len(pos_data),
                "data": pos_data,
            }
        except Exception as e:
            components["positions"] = {"status": "ERROR", "source": "MT5", "timestamp": now.isoformat(), "error": str(e), "data": []}
            errors.append(f"positions:{e}")

        # Health/workers
        try:
            h = engine.get_health()
            components["workers"] = {
                "status": "CONNECTED" if getattr(engine, "_running", False) else "DISCONNECTED",
                "timestamp": now.isoformat(),
                "last_account_sync": h.last_account_sync.isoformat() if h.last_account_sync else None,
                "last_market_tick": str(h.last_market_tick) if h.last_market_tick else None,
                "last_candle_sync": h.last_candle_data,
                "threads": len(getattr(engine, "_threads", [])),
            }
        except Exception as e:
            components["workers"] = {"status": "ERROR", "timestamp": now.isoformat(), "error": str(e)}

        snapshot = {
            "snapshot_id": str(uuid.uuid4()),
            "source": "RuntimeSnapshotService/MT5",
            "symbol": self.SYMBOL,
            "timestamp": now.isoformat(),
            "last_successful_update": now.isoformat(),
            "connection_state": "CONNECTED" if mt5_ok else "DISCONNECTED",
            "errors": errors,
            "components": components,
        }
        with self._lock:
            self._last_snapshot = snapshot
            self._last_errors = errors
        return snapshot

    def get_account(self) -> dict:
        return self.get_snapshot()["components"]["account"]

    def get_tick(self) -> dict:
        return self.get_snapshot()["components"]["tick"]

    def get_positions(self) -> dict:
        return self.get_snapshot()["components"]["positions"]

    def get_health(self) -> dict:
        snap = self.get_snapshot()
        c = snap["components"]
        mt5c = c.get("mt5", {})
        acc = c.get("account", {})
        tick = c.get("tick", {})
        positions = c.get("positions", {})
        workers = c.get("workers", {})
        # websocket port check left to caller/server for now, but include component
        overall = "CONNECTED"
        for k in ("mt5","account","tick","workers"):
            st = c.get(k, {}).get("status")
            if st in ("DISCONNECTED","ERROR","UNAVAILABLE"):
                overall = "DEGRADED"
        for k in ("tick",):
            st = c.get(k, {}).get("status")
            if overall == "CONNECTED" and st in ("STALE","MARKET_CLOSED","DELAYED"):
                overall = "STALE"
        return {
            "status": "ok" if overall in ("CONNECTED","STALE","DEGRADED") else "error",
            "overall_status": overall,
            "timestamp": snap["timestamp"],
            "snapshot_id": snap["snapshot_id"],
            "mt5": mt5c,
            "account": {k:v for k,v in acc.items() if k != "data"} | {
                "login": acc.get("data",{}).get("login"),
                "currency": acc.get("data",{}).get("currency"),
                "account_type": acc.get("data",{}).get("account_type"),
                "balance": acc.get("data",{}).get("balance"),
                "equity": acc.get("data",{}).get("equity"),
                "free_margin": acc.get("data",{}).get("free_margin"),
                "margin_used": acc.get("data",{}).get("margin_used"),
                "leverage": acc.get("data",{}).get("leverage"),
            },
            "market_data": {k:v for k,v in tick.items() if k != "data"} | (tick.get("data") or {}),
            "positions": {k:v for k,v in positions.items() if k != "data"} | {
                "count": positions.get("count", len(positions.get("data") or [])),
                "items": positions.get("data") or [],
            },
            "background_workers": workers,
            "errors": snap.get("errors", []),
        }

    def get_candles(self, symbol: str = "XAUUSD", timeframe: str = "M15", count: int = 500) -> dict:
        now = _utcnow()
        symbol = "XAUUSD" if (symbol or "XAUUSD").upper() != "XAUUSD" else "XAUUSD"
        tf = (timeframe or "M15").upper()
        count = max(10, min(5000, int(count or 500)))
        ok, err = self._ensure_mt5()
        if not ok or mt5 is None:
            return {"success": False, "status": "DISCONNECTED", "source": "MT5", "symbol": symbol, "timeframe": tf, "timestamp": now.isoformat(), "error": err, "candles": [], "count": 0}
        tf_map = {
            'M1': mt5.TIMEFRAME_M1, 'M2': mt5.TIMEFRAME_M2, 'M3': mt5.TIMEFRAME_M3, 'M4': mt5.TIMEFRAME_M4,
            'M5': mt5.TIMEFRAME_M5, 'M6': mt5.TIMEFRAME_M6, 'M10': mt5.TIMEFRAME_M10, 'M12': mt5.TIMEFRAME_M12,
            'M15': mt5.TIMEFRAME_M15, 'M20': mt5.TIMEFRAME_M20, 'M30': mt5.TIMEFRAME_M30,
            'H1': mt5.TIMEFRAME_H1, 'H2': mt5.TIMEFRAME_H2, 'H3': mt5.TIMEFRAME_H3, 'H4': mt5.TIMEFRAME_H4,
            'H6': mt5.TIMEFRAME_H6, 'H8': mt5.TIMEFRAME_H8, 'H12': mt5.TIMEFRAME_H12,
            'D1': mt5.TIMEFRAME_D1, 'W1': mt5.TIMEFRAME_W1, 'MN1': mt5.TIMEFRAME_MN1,
        }
        mt5_tf = tf_map.get(tf, mt5.TIMEFRAME_M15)
        if tf not in tf_map:
            tf = 'M15'
        try:
            rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, count)
        except Exception as e:
            return {"success": False, "status": "ERROR", "source": "MT5", "symbol": symbol, "timeframe": tf, "timestamp": now.isoformat(), "error": str(e), "candles": [], "count": 0}
        candles = []
        clock = self._broker_clock()
        if rates is not None and len(rates) > 0:
            for r in rates:
                raw_ts = int(r[0]) if isinstance(r[0], (int,float)) else int(datetime.fromtimestamp(r[0], tz=timezone.utc).timestamp())
                ts = int(clock.normalize_candle(raw_ts))
                candles.append({"time": ts, "open": float(r[1]), "high": float(r[2]), "low": float(r[3]), "close": float(r[4]), "volume": int(r[5]) if len(r) > 5 else 0})
        candles.sort(key=lambda x: x['time'])
        last_ts = datetime.fromtimestamp(candles[-1]['time'], tz=timezone.utc) if candles else None
        age = _age_s(last_ts, now)
        status = 'CONNECTED'
        max_age = {'M1':120,'M5':600,'M15':1800,'M30':3600,'H1':7200,'H4':28800}.get(tf, 3600)
        if not candles:
            status = 'UNAVAILABLE'
        elif age is not None and age < -5:
            status = 'CLOCK_SKEW'
        elif age is not None and age > max_age:
            status = 'MARKET_CLOSED' if now.weekday() >= 5 else 'STALE'
        return {
            "success": True, "source": "MT5", "symbol": symbol, "timeframe": tf,
            "status": status, "timestamp": now.isoformat(),
            "last_candle_time": last_ts.isoformat() if last_ts else None,
            "data_age_seconds": round(age, 2) if age is not None else None,
            "count": len(candles), "candles": candles,
        }

    def get_symbols(self) -> dict:
        now = _utcnow()
        ok, err = self._ensure_mt5()
        if not ok or mt5 is None:
            return {"success": False, "status": "DISCONNECTED", "source": "MT5", "error": err, "symbols": [], "count": 0}
        try:
            symbols = mt5.symbols_get() or []
            items = [{"name": s.name, "path": getattr(s, "path", ""), "description": getattr(s, "description", "")} for s in symbols]
            return {"success": True, "status": "CONNECTED", "source": "MT5", "timestamp": now.isoformat(), "active_symbol": self.SYMBOL, "count": len(items), "symbols": items}
        except Exception as e:
            return {"success": False, "status": "ERROR", "source": "MT5", "timestamp": now.isoformat(), "error": str(e), "symbols": [], "count": 0}


_service: RuntimeSnapshotService | None = None
_service_lock = threading.Lock()


def get_runtime_snapshot_service() -> RuntimeSnapshotService:
    global _service
    with _service_lock:
        if _service is None:
            _service = RuntimeSnapshotService()
        return _service
