#!/usr/bin/env python3
"""Standalone WebSocket server - M15.27.4 authoritative snapshot broadcaster.

Polls RuntimeSnapshotService via local REST (/api/runtime/snapshot) and broadcasts
snapshot updates to browser clients. No direct MT5 access, no event-file bridge.
"""
from __future__ import annotations

import asyncio
import json
import os
import threading
import time
import urllib.request
from datetime import datetime, timezone
from typing import Any, Set

import websockets

SNAPSHOT_URL = os.environ.get("VINDEX_SNAPSHOT_URL", "http://127.0.0.1:8097/api/runtime/snapshot")
WS_HOST = os.environ.get("VINDEX_WS_HOST", "0.0.0.0")
WS_PORT = int(os.environ.get("VINDEX_WS_PORT", "8098"))
POLL_INTERVAL = float(os.environ.get("VINDEX_WS_POLL_INTERVAL", "1.0"))
HEARTBEAT_INTERVAL = float(os.environ.get("VINDEX_WS_HEARTBEAT_INTERVAL", "5.0"))

ws_clients: Set[Any] = set()
ws_lock = threading.Lock()
last_snapshot: dict | None = None
last_snapshot_id: str | None = None
last_component_fingerprints: dict[str, str] = {}
_last_tick_send_ts = 0.0
_TICK_MIN_INTERVAL = 0.2  # 5/s max


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def fetch_snapshot() -> dict | None:
    try:
        with urllib.request.urlopen(SNAPSHOT_URL, timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return {
            "snapshot_id": None,
            "source": "RuntimeSnapshotService/REST-poll",
            "timestamp": _now_iso(),
            "connection_state": "DISCONNECTED",
            "errors": [f"snapshot_fetch:{e}"],
            "components": {},
        }


def _fingerprint(obj: Any) -> str:
    try:
        return json.dumps(obj, sort_keys=True, default=str)
    except Exception:
        return str(obj)


async def send_json(ws, payload: dict) -> None:
    await ws.send(json.dumps(payload, default=str))


async def send_initial_snapshot(ws) -> None:
    snap = last_snapshot or fetch_snapshot()
    comps = (snap or {}).get("components", {})
    account = comps.get("account", {}).get("data")
    tick = comps.get("tick", {}).get("data")
    # normalize tick for dashboard
    if tick and comps.get("tick"):
        tick = dict(tick)
        tick.setdefault("time", None)
        tick["timestamp"] = comps["tick"].get("timestamp")
        tick["status"] = comps["tick"].get("status")
        tick["data_age_seconds"] = comps["tick"].get("data_age_seconds")
    positions = comps.get("positions", {}).get("data", [])
    health = {
        "mt5_connected": comps.get("mt5", {}).get("connected"),
        "mt5_terminal": comps.get("mt5", {}).get("terminal"),
        "mt5_path": comps.get("mt5", {}).get("path"),
        "account_info_available": comps.get("account", {}).get("status") in ("CONNECTED","STALE"),
        "positions_available": comps.get("positions", {}).get("status") in ("CONNECTED","STALE"),
        "candles_available": True,
        "last_account_sync": comps.get("account", {}).get("last_update"),
        "last_market_tick": (comps.get("tick", {}).get("data") or {}).get("time"),
        "last_candle_data": comps.get("workers", {}).get("last_candle_sync"),
        "snapshot_id": (snap or {}).get("snapshot_id"),
        "timestamp": (snap or {}).get("timestamp"),
    }
    payload = {
        "event": "initial_snapshot",
        "timestamp": _now_iso(),
        "snapshot_id": (snap or {}).get("snapshot_id"),
        "source": (snap or {}).get("source"),
        "data": {
            "account": account,
            "tick": tick,
            "positions": positions,
            "health": health,
            "snapshot": snap,
        },
    }
    await send_json(ws, payload)


async def handler(websocket):
    with ws_lock:
        ws_clients.add(websocket)
    print(f"WS client connected: {id(websocket)}")
    try:
        await send_initial_snapshot(websocket)
        async for message in websocket:
            if message == "ping":
                await websocket.send("pong")
            elif message == "refresh":
                await send_initial_snapshot(websocket)
            elif message == "subscribe":
                await send_json(websocket, {"event": "subscribed", "timestamp": _now_iso(), "data": {}})
    except Exception as e:
        print(f"WS client error: {e}")
    finally:
        with ws_lock:
            ws_clients.discard(websocket)
        print(f"WS client disconnected: {id(websocket)}")


async def broadcast(payload: dict) -> None:
    msg = json.dumps(payload, default=str)
    with ws_lock:
        clients = list(ws_clients)
    for c in clients:
        try:
            await c.send(msg)
        except Exception:
            pass


async def poll_and_broadcast():
    global last_snapshot, last_snapshot_id, last_component_fingerprints, _last_tick_send_ts
    while True:
        try:
            snap = fetch_snapshot()
            if not isinstance(snap, dict):
                await asyncio.sleep(POLL_INTERVAL)
                continue
            prev = last_snapshot or {}
            prev_comps = prev.get("components", {})
            comps = snap.get("components", {})
            snap_id = snap.get("snapshot_id")
            changed = False

            # account
            fp = _fingerprint(comps.get("account"))
            if fp != last_component_fingerprints.get("account"):
                last_component_fingerprints["account"] = fp
                acc = comps.get("account", {})
                data = dict(acc.get("data") or {})
                data.update({"status": acc.get("status"), "timestamp": acc.get("timestamp"), "data_age_seconds": acc.get("data_age_seconds"), "snapshot_id": snap_id, "source": acc.get("source")})
                await broadcast({"event": "account_update", "timestamp": _now_iso(), "snapshot_id": snap_id, "data": data})
                changed = True

            # tick (throttled to 5/s)
            fp = _fingerprint(comps.get("tick"))
            if fp != last_component_fingerprints.get("tick"):
                last_component_fingerprints["tick"] = fp
                now_ts = time.time()
                global _last_tick_send_ts
                if now_ts - _last_tick_send_ts >= _TICK_MIN_INTERVAL:
                    _last_tick_send_ts = now_ts
                    tick = comps.get("tick", {})
                    data = dict(tick.get("data") or {})
                    data.update({"status": tick.get("status"), "timestamp": tick.get("timestamp"), "data_age_seconds": tick.get("data_age_seconds"), "snapshot_id": snap_id, "source": tick.get("source")})
                    await broadcast({"event": "market_tick", "timestamp": _now_iso(), "snapshot_id": snap_id, "data": data})
                    changed = True

            # positions
            fp = _fingerprint(comps.get("positions"))
            if fp != last_component_fingerprints.get("positions"):
                last_component_fingerprints["positions"] = fp
                pos = comps.get("positions", {})
                await broadcast({"event": "positions_update", "timestamp": _now_iso(), "snapshot_id": snap_id, "data": pos.get("data", []), "meta": {"status": pos.get("status"), "timestamp": pos.get("timestamp"), "data_age_seconds": pos.get("data_age_seconds")}})
                changed = True

            # health/workers/mt5
            health_obj = {"mt5": comps.get("mt5"), "workers": comps.get("workers"), "account": {"status": comps.get("account", {}).get("status")}, "tick": {"status": comps.get("tick", {}).get("status")}}
            fp = _fingerprint(health_obj)
            if fp != last_component_fingerprints.get("health"):
                last_component_fingerprints["health"] = fp
                await broadcast({"event": "health_update", "timestamp": _now_iso(), "snapshot_id": snap_id, "data": {"mt5_connected": comps.get("mt5",{}).get("connected"), "mt5_terminal": comps.get("mt5",{}).get("terminal"), "mt5_path": comps.get("mt5",{}).get("path"), "account_info_available": comps.get("account",{}).get("status") in ("CONNECTED","STALE"), "positions_available": comps.get("positions",{}).get("status") in ("CONNECTED","STALE"), "last_account_sync": comps.get("account",{}).get("last_update"), "last_market_tick": (comps.get("tick",{}).get("data") or {}).get("time"), "snapshot_id": snap_id, "component_status": {k:v.get("status") for k,v in comps.items() if isinstance(v,dict)}}})
                changed = True

            last_snapshot = snap
            last_snapshot_id = snap_id
        except Exception as e:
            print(f"poll error: {e}")
        await asyncio.sleep(POLL_INTERVAL)


async def heartbeat_loop():
    while True:
        await broadcast({"event": "heartbeat", "timestamp": _now_iso(), "snapshot_id": last_snapshot_id, "data": {"source": "ws_standalone"}})
        await asyncio.sleep(HEARTBEAT_INTERVAL)


async def main():
    print(f"Standalone WS starting on ws://{WS_HOST}:{WS_PORT}/")
    print(f"Snapshot source: {SNAPSHOT_URL}")
    async with websockets.serve(handler, WS_HOST, WS_PORT, ping_interval=20, ping_timeout=20):
        await asyncio.gather(poll_and_broadcast(), heartbeat_loop())


if __name__ == "__main__":
    asyncio.run(main())
