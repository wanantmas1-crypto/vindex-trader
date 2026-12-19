"""FastAPI server for visual backtesting (M15.21.1).

Provides REST API endpoints for the frontend to load data,
control playback, and receive real-time updates.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Optional

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from vindex.brokers.demo_broker import DemoBrokerAdapter
from vindex.config.settings import Settings
from vindex.models import Candle
from vindex.visual_backtest.engine import VisualBacktestEngine
from vindex.visual_backtest.config import VisualBacktestConfig, Timeframe, PlaybackSpeed


# Global engine instance
_engine: Optional[VisualBacktestEngine] = None
_websocket_connections: list[WebSocket] = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _engine
    # Startup
    settings = Settings()
    broker = DemoBrokerAdapter(symbol="XAUUSD")
    config = VisualBacktestConfig(
        symbol="XAUUSD",
        timeframe=Timeframe.M15,
        max_candles=180000,
        initial_balance=275.60,
        start_date=datetime.now() - timedelta(days=5 * 365),
        auto_start=True,
        playback_speed=PlaybackSpeed.X10,
    )
    _engine = VisualBacktestEngine(
        config=config,
        broker=broker,
        settings=settings,
        on_state_change=_broadcast_state,
        on_chart_update=_broadcast_chart,
        on_performance_update=_broadcast_performance,
        on_event_logged=_broadcast_event,
        on_playback_state_change=_broadcast_playback_state,
        on_complete=_on_complete,
    )
    yield
    # Shutdown
    if _engine:
        _engine.cleanup()


app = FastAPI(title="VINDEX Visual Backtest API", lifespan=lifespan)


# WebSocket connection manager
async def _broadcast(message: dict):
    """Broadcast message to all connected websockets."""
    disconnected = []
    for ws in _websocket_connections:
        try:
            await ws.send_json(message)
        except Exception:
            disconnected.append(ws)
    for ws in disconnected:
        _websocket_connections.remove(ws)


def _broadcast_state(state):
    import asyncio
    asyncio.create_task(_broadcast({"type": "state", "data": state.__dict__}))


def _broadcast_chart(snapshot):
    import asyncio
    # Convert snapshot to JSON-serializable
    data = {
        "candles": [{"time": c.time, "open": c.open, "high": c.high, "low": c.low, "close": c.close, "volume": c.volume} for c in snapshot.candles],
        "indicators": [{"name": i.name, "color": i.color, "data": i.data, "visible": i.visible, "line_width": i.line_width} for i in snapshot.indicators],
        "trade_markers": [{"time": m.time, "position": m.position, "color": m.color, "shape": m.shape, "text": m.text, "size": m.size} for m in snapshot.trade_markers],
        "price_lines": [{"price": l.price, "color": l.color, "line_width": l.line_width, "line_style": l.line_style, "text": l.text, "axis_label_visible": l.axis_label_visible} for l in snapshot.price_lines],
        "regime_background": snapshot.regime_background,
        "sr_levels": [{"price": l.price, "color": l.color, "line_width": l.line_width, "line_style": l.line_style, "text": l.text, "axis_label_visible": l.axis_label_visible} for l in snapshot.sr_levels],
        "breakout_zones": snapshot.breakout_zones,
        "pullback_zones": snapshot.pullback_zones,
    }
    asyncio.create_task(_broadcast({"type": "chart", "data": data}))


def _broadcast_performance(snapshot):
    import asyncio
    asyncio.create_task(_broadcast({"type": "performance", "data": snapshot.to_dict()}))


def _broadcast_event(event):
    import asyncio
    asyncio.create_task(_broadcast({"type": "event", "data": event.to_dict()}))


def _broadcast_playback_state(state):
    import asyncio
    asyncio.create_task(_broadcast({"type": "playback_state", "data": {"state": state.value}}))


def _on_complete():
    import asyncio
    asyncio.create_task(_broadcast({"type": "complete", "data": {}}))


# API Models
class LoadDataRequest(BaseModel):
    symbol: str = "XAUUSD"
    timeframe: str = "M15"
    count: int = 5000
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class PlaybackControlRequest(BaseModel):
    action: str  # play, pause, stop, step_forward, step_backward
    speed: Optional[float] = None
    index: Optional[int] = None


class ConfigUpdateRequest(BaseModel):
    timeframe: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    show_indicators: Optional[bool] = None
    show_regime: Optional[bool] = None
    show_sr_levels: Optional[bool] = None
    show_breakout_zones: Optional[bool] = None
    show_pullback_zones: Optional[bool] = None
    playback_speed: Optional[str] = None


# REST Endpoints
@app.get("/")
async def root():
    return FileResponse("vindex/visual_backtest/visual_backtest.html")


@app.get("/api/visual-backtest/candles")
async def get_candles(
    symbol: str = Query("XAUUSD"),
    timeframe: str = Query("M15"),
    count: int = Query(5000),
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None),
):
    """Get historical candles for the chart."""
    global _engine

    if _engine is None:
        return {"error": "Engine not initialized", "candles": []}

    # Update config if needed
    if _engine.config.timeframe.value != timeframe:
        _engine.set_timeframe(Timeframe(timeframe))

    if start:
        _engine.config.start_date = datetime.fromisoformat(start)
    if end:
        _engine.config.end_date = datetime.fromisoformat(end)

    # Load data
    success = _engine.load_data()
    if not success:
        return {"error": "Failed to load data", "candles": []}

    # Return candles as JSON
    candles_data = []
    for c in _engine._candles:
        candles_data.append({
            "time": int(c.time.timestamp() * 1000),  # milliseconds for JS
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
        })

    return {
        "candles": candles_data,
        "total": len(candles_data),
        "symbol": symbol,
        "timeframe": timeframe,
    }


@app.post("/api/visual-backtest/control")
async def control_playback(request: PlaybackControlRequest):
    """Control playback (play, pause, stop, step)."""
    global _engine

    if _engine is None:
        return {"error": "Engine not initialized"}

    action = request.action.lower()

    if action == "play":
        _engine.start()
        return {"status": "playing"}
    elif action == "pause":
        _engine.pause()
        return {"status": "paused"}
    elif action == "stop":
        _engine.stop()
        return {"status": "stopped"}
    elif action == "step_forward":
        success = _engine.step_forward()
        return {"status": "stepped", "success": success, "index": _engine._state.current_index}
    elif action == "step_backward":
        success = _engine.step_backward()
        return {"status": "stepped", "success": success, "index": _engine._state.current_index}
    elif action == "set_speed" and request.speed is not None:
        _engine.set_speed(PlaybackSpeed(f"{request.speed}x"))
        return {"status": "speed_changed", "speed": request.speed}
    elif action == "jump_to" and request.index is not None:
        success = _engine.jump_to(request.index)
        return {"status": "jumped", "success": success, "index": _engine._state.current_index}

    return {"error": f"Unknown action: {action}"}


@app.post("/api/visual-backtest/config")
async def update_config(request: ConfigUpdateRequest):
    """Update visual backtest configuration."""
    global _engine

    if _engine is None:
        return {"error": "Engine not initialized"}

    changed = False

    if request.timeframe is not None:
        changed = _engine.set_timeframe(Timeframe(request.timeframe)) or changed

    if request.start_date is not None or request.end_date is not None:
        start = datetime.fromisoformat(request.start_date) if request.start_date else None
        end = datetime.fromisoformat(request.end_date) if request.end_date else None
        changed = _engine.set_date_range(start, end) or changed

    if request.show_indicators is not None:
        _engine.toggle_indicators(request.show_indicators)
        changed = True

    if request.show_regime is not None:
        _engine.toggle_regime(request.show_regime)
        changed = True

    if request.show_sr_levels is not None:
        _engine.toggle_sr(request.show_sr_levels)
        changed = True

    if request.show_breakout_zones is not None or request.show_pullback_zones is not None:
        _engine.toggle_zones(request.show_breakout_zones, request.show_pullback_zones)
        changed = True

    if request.playback_speed is not None:
        _engine.set_speed(PlaybackSpeed(request.playback_speed))
        changed = True

    return {"status": "updated", "reloaded": changed}


@app.get("/api/visual-backtest/state")
async def get_state():
    """Get current backtest state."""
    global _engine

    if _engine is None:
        return {"error": "Engine not initialized"}

    state = _engine.get_state()
    return {
        "is_running": state.is_running,
        "is_paused": state.is_paused,
        "current_index": state.current_index,
        "total_candles": state.total_candles,
        "current_candle_time": state.current_candle_time.isoformat() if state.current_candle_time else None,
        "current_price": state.current_price,
        "equity": state.equity,
        "unrealized_pnl": state.unrealized_pnl,
        "realized_pnl": state.realized_pnl,
        "open_position": state.open_position,
        "progress_pct": state.progress_pct(),
    }


@app.get("/api/visual-backtest/performance")
async def get_performance():
    """Get current performance metrics."""
    global _engine

    if _engine is None:
        return {"error": "Engine not initialized"}

    perf = _engine.get_performance()
    return perf.to_dict()


@app.get("/api/visual-backtest/events")
async def get_events(limit: int = Query(100)):
    """Get recent trade events."""
    global _engine

    if _engine is None:
        return {"error": "Engine not initialized"}

    return {"events": _engine.get_recent_events(limit)}


@app.get("/api/visual-backtest/metrics")
async def get_final_metrics():
    """Get final backtest metrics."""
    global _engine

    if _engine is None:
        return {"error": "Engine not initialized"}

    metrics = _engine.get_final_metrics()
    return {
        "n_trades": metrics.n_trades,
        "win_rate": metrics.win_rate,
        "net_profit": metrics.net_profit,
        "expectancy": metrics.expectancy,
        "profit_factor": metrics.profit_factor,
        "avg_win": metrics.avg_win,
        "avg_loss": metrics.avg_loss,
        "max_drawdown_pct": metrics.max_drawdown_pct,
        "max_losing_streak": metrics.max_losing_streak,
        "recovery_factor": metrics.recovery_factor,
        "avg_reward_to_risk": metrics.avg_reward_to_risk,
        "trading_costs": metrics.trading_costs,
        "exposure_time_pct": metrics.exposure_time_pct,
        "monthly_returns": metrics.monthly_returns,
        "yearly_returns": metrics.yearly_returns,
        "session_returns": metrics.session_returns,
        "regime_returns": metrics.regime_returns,
    }


# WebSocket endpoint for real-time updates
@app.websocket("/ws/visual-backtest")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    _websocket_connections.append(websocket)

    try:
        # Send initial state
        if _engine:
            state = _engine.get_state()
            await websocket.send_json({"type": "state", "data": state.__dict__})
            perf = _engine.get_performance()
            await websocket.send_json({"type": "performance", "data": perf.to_dict()})

        while True:
            # Keep connection alive, handle incoming messages
            data = await websocket.receive_text()
            # Could handle client messages here if needed

    except WebSocketDisconnect:
        _websocket_connections.remove(websocket)
    except Exception:
        if websocket in _websocket_connections:
            _websocket_connections.remove(websocket)


# Health check
@app.get("/health")
async def health():
    return {"status": "ok", "service": "vindex-visual-backtest"}


def run_server(host: str = "0.0.0.0", port: int = 8080):
    """Run the visual backtest server."""
    import uvicorn
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run_server()