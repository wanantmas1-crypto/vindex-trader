"""HTTP server for M15.23 Visual Backtester.

Serves the web interface and handles API requests for candle data,
strategy decisions, playback control, and performance metrics.
Connects to the actual Vindex Trader strategy engine.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import os
import mimetypes
import threading
import time
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
try:
    from http.server import ThreadingHTTPServer
except Exception:
    from socketserver import ThreadingMixIn
    class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
        daemon_threads = True
from typing import Optional

from vindex.config import Settings, load_settings
from vindex.brokers.mock_micro_gold import MockMicroGoldAdapter, MOCK_MICRO_GOLD_SPEC
from vindex.market.data_manager import DataManager
from vindex.visual_backtest.config import VisualBacktestConfig, VisualBacktestState, PlaybackSpeed
from vindex.visual_backtest.visual_backtester_integration import (
    VisualBacktesterIntegration,
    create_integration,
)
from vindex.visual_backtest.chart import ChartDataManager
from vindex.visual_backtest.performance import PerformanceTracker
from vindex.brokers.base import BrokerUnavailable

# M15.25.5/M15.27.2: MT5 Data Engine + authoritative standalone WS bridge.
# WebSocket ownership: standalone ws_server_standalone.py on port 8098 is authoritative.
# The in-process ws_server.py is NOT started here to avoid port/process conflicts.
from vindex.monitoring.mt5_data_engine import start_data_engine
from vindex.monitoring.runtime_snapshot import get_runtime_snapshot_service

_data_engine = None
_ws_server = None  # kept for compatibility; in-process WS disabled

def _initialize_data_engine():
    """Initialize MT5 Data Engine. WS is handled by standalone process on 8098."""
    global _data_engine
    if _data_engine is None:
        _data_engine = start_data_engine()
        print("MT5 Data Engine started")
    # M15.27.2: Do not start in-process WS server. Standalone ws://localhost:8098/ws is authoritative.
    print("WebSocket: using standalone authoritative server on ws://localhost:8098/ws")


# ── Global state ──────────────────────────────────────────────────────────

config: VisualBacktestConfig = VisualBacktestConfig()
integration: Optional[VisualBacktesterIntegration] = None
performance: Optional[PerformanceTracker] = None
server_running = False

# M15.24: System health monitor (lazy initialized)
_system_health_monitor = None


def initialise_integration() -> VisualBacktesterIntegration:
    """Create and initialise the full visual backtester integration."""
    global integration, performance

    # Create mock broker and data manager for historical data
    broker = MockMicroGoldAdapter(spec=MOCK_MICRO_GOLD_SPEC)
    settings = load_settings()
    settings.symbol = "XAUUSD-M"
    settings.default_timeframe = config.timeframe

    data_manager = DataManager(broker, settings)

    # Create sample candles directly (visual backtester focuses on interface,
    # not data fetching). Use realistic XAUUSD price levels.
    from vindex.models import Candle
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    # 50 candles so strategies can evaluate (minimum 20 required)
    candles = []
    base_price = 3500.0
    for i in range(50):
        # Simple price walk: sometimes up, sometimes down
        price_change = (i * 0.5) % 10 - 5  # -5 to +5 range
        open_p = base_price + (i * 0.1)
        high_p = open_p + 5.0 + (i % 3)
        low_p = open_p - 5.0 - (i % 3)
        close_p = open_p + (price_change * 0.5)
        candles.append(
            Candle(symbol='XAUUSD-M', timeframe='M15', time=now,
                   open=round(open_p, 2), high=round(high_p, 2),
                   low=round(low_p, 2), close=round(close_p, 2), volume=1.0)
        )

    # Pass config to ChartDataManager
    chart_data_manager = ChartDataManager(config)
    chart_data_manager.load_candles(candles)

    integration = create_integration(config, chart_data_manager, broker, settings)
    integration.load_candles(candles)

    performance = PerformanceTracker(initial_balance=config.initial_balance)

    return integration


# ── API Handler ───────────────────────────────────────────────────────────

class VisualBacktestHandler(BaseHTTPRequestHandler):
    """Request handler for the visual backtester web interface."""

    def log_message(self, format, *args) -> None:  # suppress default logging
        pass  # quiet by default; enable with print if debugging

    # ── GET endpoints ──────────────────────────────────────────────────

    def _serve_static_file(self, filename: str) -> None:
        """Serve a static file from the web/ directory."""
        import os, sys
        base = os.environ.get('VINDEX_BUNDLE_DIR')
        if not base:
            if getattr(sys, 'frozen', False):
                base = getattr(sys, '_MEIPASS', str(Path(sys.executable).resolve().parent))
            else:
                base = str(Path(__file__).resolve().parents[2])
        filepath = str(Path(base) / 'web' / filename)
        if os.path.exists(filepath):
            content_type, _ = mimetypes.guess_type(filepath)
            if content_type is None:
                content_type = 'application/octet-stream'
            
            with open(filepath, 'rb') as f:
                content = f.read()
            
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        else:
            self.send_response(404)
            self.end_headers()

    def do_GET(self) -> None:
        parsed = self.path.split('?')[0] if '?' in self.path else self.path
        # Query parameters must be bound for every route. Several analysis
        # handlers receive `params`; previously it was only assigned inside the
        # /api/decision branch, which raised UnboundLocalError (empty HTTP reply)
        # for the analysis endpoints.
        from urllib.parse import parse_qs, urlparse
        params = parse_qs(urlparse(self.path).query)

        if parsed in ('/', '/index.html'):
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            # Read and serve the HTML file
            import os, sys
            base = os.environ.get('VINDEX_BUNDLE_DIR')
            if not base:
                if getattr(sys, 'frozen', False):
                    base = getattr(sys, '_MEIPASS', str(Path(sys.executable).resolve().parent))
                else:
                    base = str(Path(__file__).resolve().parents[2])
            with open(str(Path(base) / 'web' / 'index.html'), 'rb') as f:
                self.wfile.write(f.read())

        elif parsed == '/style.css':
            self._serve_static_file('style.css')

        elif parsed == '/chart.js':
            self._serve_static_file('chart.js')

        elif parsed == '/lightweight-charts.js':
            self._serve_static_file('lightweight-charts.js')

        elif parsed == '/dashboard.js':
            self._serve_static_file('dashboard.js')

        elif parsed == '/backtest_playback.html':
            self._serve_static_file('backtest_playback.html')

        elif parsed == '/backtest_5y.json':
            self._serve_static_file('backtest_5y.json')

        elif parsed in ('/api/health',):
            self._handle_api_health()

        elif parsed == '/api/narrator/feed':
            self._handle_api_narrator_feed()

        elif parsed == '/api/narrator/summary':
            self._handle_api_narrator_summary()

        elif parsed == '/api/decision-ledger':
            self._handle_api_decision_ledger()

        elif parsed == '/api/decision-ledger/summary':
            self._handle_api_decision_ledger_summary()

        elif parsed == '/api/opportunities/stats':
            self._handle_api_opportunities_stats()

        elif parsed == '/api/opportunities':
            self._handle_api_opportunities()

        elif parsed == '/api/state':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            if integration:
                # Build a simple state dict (avoid dataclass serialization issues)
                state_dict = {
                    'integration_state': integration.state_str,
                    'current_index': integration.current_index,
                    'total_candles': len(integration.candles) if integration.candles else 0,
                    'equity': integration.equity,
                    'accepted_signals': integration.accepted_signals,
                    'rejected_signals': integration.rejected_signals,
                    'completed_trades': integration.completed_trades,
                    'win_rate': integration.win_rate,
                    'profit_factor': integration.profit_factor,
                    'max_drawdown': integration.max_drawdown,
                }
                self.wfile.write(json.dumps(state_dict).encode())
            else:
                self.wfile.write(json.dumps({'state': 'not_initialised'}).encode())

        elif parsed == '/api/candles':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            if integration and integration.candles:
                # Format candles for Lightweight Charts
                candles_json = []
                for c in integration.candles[:500]:  # limit for web
                    candles_json.append({
                        'time': int(c.time.timestamp()),
                        'open': c.open,
                        'high': c.high,
                        'low': c.low,
                        'close': c.close,
                    })
                self.wfile.write(json.dumps({'candles': candles_json}).encode())
            else:
                self.wfile.write(json.dumps({'candles': []}).encode())

        elif parsed == '/api/decision':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            # Parse index query parameter
            query = self.path.split('?', 1)[1] if '?' in self.path else ''
            params = dict(q.split('=') for q in query.split('&') if '=' in q)
            requested_idx = int(params.get('index', 0)) if params else 0
            
            # Return the decision at the requested index
            if integration and integration.candles:
                idx = min(requested_idx, len(integration.candles) - 1)
                # Get the decision that would be made at this candle
                # by re-evaluating the strategy
                decision_tuple = integration._evaluate_strategies(idx)
                decision = decision_tuple[0]  # Extract StrategyDecision from (decision, rejection_reason) tuple
                # Handle case where no decision possible (insufficient candles)
                if not decision:
                    d = {
                        'index': idx,
                        'decision': 'WAIT',
                        'rationale': decision_tuple[1] if decision_tuple else 'no_data',
                        'confidence': 0.0,
                        'score': 0.0,
                        'direction': 'BUY',
                        'regime': 'unknown',
                        'monetary_risk': 0.0,
                        'cost_usd': 0.28,
                        'signal_name': 'none',
                        'hypothesis': None,
                    }
                    self.wfile.write(json.dumps(d).encode())
                    return
                # Convert to serialisable dict
                d = {
                    'index': idx,
                    'decision': decision.decision,
                    'rationale': decision.rationale,
                    'confidence': decision.confidence,
                    'score': decision.score,
                    'direction': decision.direction.name,
                    'regime': decision.regime,
                    'monetary_risk': decision.monetary_risk,
                    'cost_usd': decision.cost_usd,
                    'signal_name': decision.signal_name,
                    'hypothesis': {
                        'entry_price': decision.hypothesis.entry_price if decision.hypothesis else None,
                        'stop_loss': decision.hypothesis.stop_loss if decision.hypothesis else None,
                        'target_price': decision.hypothesis.target_price if decision.hypothesis else None,
                    } if decision.hypothesis else None,
                }
                self.wfile.write(json.dumps(d).encode())
            else:
                self.wfile.write(json.dumps({
                    'index': 0,
                    'decision': 'WAIT',
                    'rationale': 'not_initialised',
                    'confidence': 0.0,
                    'score': 0.0,
                    'direction': 'BUY',
                    'regime': 'unknown',
                    'monetary_risk': 0.28,
                    'cost_usd': 0.28,
                    'signal_name': 'none',
                    'hypothesis': None,
                }).encode())

        elif parsed == '/api/performance':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            if performance:
                snapshot = performance.get_snapshot()
                self.wfile.write(json.dumps({
                    'starting_balance': snapshot.starting_balance,
                    'current_equity': snapshot.current_equity,
                    'realized_pnl': snapshot.realized_pnl,
                    'unrealized_pnl': snapshot.unrealized_pnl,
                    'total_pnl': snapshot.total_pnl,
                    'total_signals': snapshot.total_signals,
                    'accepted_signals': snapshot.accepted_signals,
                    'rejected_signals': snapshot.rejected_signals,
                    'completed_trades': snapshot.completed_trades,
                    'open_trades': snapshot.open_trades,
                    'win_rate': snapshot.win_rate,
                    'profit_factor': snapshot.profit_factor,
                    'max_drawdown_pct': snapshot.max_drawdown_pct,
                    'avg_reward_to_risk': snapshot.avg_reward_to_risk,
                    'expectancy': snapshot.expectancy,
                    'total_costs': snapshot.total_costs,
                    'peak_equity': snapshot.peak_equity,
                    'current_drawdown_pct': snapshot.current_drawdown_pct,
                    'max_drawdown_usd': snapshot.max_drawdown_usd,
                }).encode())
            else:
                self.wfile.write(json.dumps({
                    'starting_balance': 250.60,
                    'current_equity': 250.60,
                    'realized_pnl': 0.0,
                    'unrealized_pnl': 0.0,
                    'total_pnl': 0.0,
                    'total_signals': 0,
                    'accepted_signals': 0,
                    'rejected_signals': 0,
                    'completed_trades': 0,
                    'open_trades': 0,
                    'win_rate': None,
                    'profit_factor': None,
                    'max_drawdown_pct': None,
                    'avg_reward_to_risk': None,
                    'expectancy': None,
                    'total_costs': 0.0,
                    'peak_equity': 250.60,
                    'current_drawdown_pct': 0.0,
                    'max_drawdown_usd': 0.0,
                }).encode())

        elif parsed == '/api/regime':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            if integration and integration.regime_history:
                regime_map = {
                    'strong_bullish': 'Strong Bullish',
                    'strong_bearish': 'Strong Bearish',
                    'weak_trend': 'Weak Trend',
                    'sideways': 'Sideways',
                    'breakout': 'Breakout',
                    'high_volatility': 'High Volatility',
                    'low_volatility': 'Low Volatility',
                    'unstable': 'Unstable',
                }
                counts = {}
                for r in integration.regime_history:
                    name = regime_map.get(r, r)
                    counts[name] = counts.get(name, 0) + 1
                self.wfile.write(json.dumps({
                    'current': regime_map.get(integration.regime_history[-1] if integration.regime_history else 'unknown', '-'),
                    'distribution': counts,
                    'total': len(integration.regime_history),
                }).encode())
            else:
                self.wfile.write(json.dumps({
                    'current': '-',
                    'distribution': {},
                    'total': 0,
                }).encode())

        elif parsed == '/api/position':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            # Return current open position state
            if integration:
                pos = {
                    'open': integration.open_position is not None,
                    'direction': integration.open_position.get('direction', '-') if integration.open_position else '-',
                    'entry_price': f"${integration.open_position.get('entry_price', 0):.2f}" if integration.open_position else '-',
                    'stop_loss': f"${integration.open_position.get('stop_loss', 0):.2f}" if integration.open_position else '-',
                    'take_profit': f"${integration.open_position.get('take_profit', 0):.2f}" if integration.open_position else '-',
                    'open_time': integration.open_position.get('entry_index', 0) if integration.open_position else 0,
                }
                self.wfile.write(json.dumps(pos).encode())
            else:
                self.wfile.write(json.dumps({
                    'open': False, 'direction': '-', 'entry_price': '-',
                    'stop_loss': '-', 'take_profit': '-', 'open_time': 0
                }).encode())

        # M15.24 - Live account monitoring, performance analytics, trade journal
        elif parsed == '/api/account':
            self._handle_api_account()
        elif parsed == '/api/account/health':
            self._handle_api_account_health()
        elif parsed == '/api/positions':
            self._handle_api_broker_positions()
        elif parsed == '/api/trading/statistics':
            self._handle_api_trading_stats()
        elif parsed == '/api/trading/history':
            self._handle_api_trading_history()
        elif parsed == '/api/market/xauusd/candles':
            self._handle_api_market_candles()
        elif parsed == '/api/market/xauusd/tick':
            self._handle_api_market_tick()
        elif parsed == '/api/market/symbols':
            self._handle_api_market_symbols()
        elif parsed == '/api/session/current':
            self._handle_api_session_current()
        elif parsed == '/api/session/memory':
            self._handle_api_session_memory()
        elif parsed == '/api/system/health':
            self._handle_api_system_health()
        elif parsed == '/api/runtime/snapshot':
            self._handle_api_runtime_snapshot()
        elif parsed == '/api/analysis/xauusd':
            self._handle_api_analysis_xauusd()
        elif parsed == '/api/analysis/validate':
            self._handle_api_analysis_validate(params)
        elif parsed == '/api/analysis/planned_overlay':
            self._handle_api_analysis_planned_overlay(params)
        elif parsed == '/api/analysis/news':
            self._handle_api_analysis_news(params)
        elif parsed == '/api/analysis/economic_calendar':
            self._handle_api_analysis_economic_calendar(params)
        elif parsed == '/api/analysis/event_risk':
            self._handle_api_analysis_event_risk(params)
        elif parsed == '/api/analysis/ev_stats':
            self._handle_api_analysis_ev_stats(params)
        elif parsed == '/api/analysis/reconcile':
            self._handle_api_analysis_reconcile(params)
        elif parsed == '/api/analysis/pro':
            self._handle_api_analysis_pro(params)
        elif parsed == '/api/vei/status':
            self._handle_api_vei_status(params)
        elif parsed == '/api/vei/decisions':
            self._handle_api_vei_decisions(params)
        elif parsed == '/api/vei/shadow_outcomes':
            self._handle_api_vei_shadow_outcomes(params)
        elif parsed == '/api/vei/summary':
            self._handle_api_vei_summary(params)
        elif parsed == '/api/vei/analyze_now':
            self._handle_api_vei_analyze_now(params)
        elif parsed == '/api/vei/options_status':
            self._handle_api_vei_options_status(params)
        elif parsed == '/api/vei/options_snapshot':
            self._handle_api_vei_options_snapshot(params)
        elif parsed == '/api/vei/options_analytics':
            self._handle_api_vei_options_analytics(params)
        elif parsed == '/api/vei/worker_status':
            self._handle_api_vei_worker_status(params)
        elif parsed == '/api/trading/live-status':
            self._handle_trading_live_status()
        elif parsed == '/api/analysis/affordability':
            self._handle_api_analysis_affordability(params)
        elif parsed == '/api/journal/decisions':
            self._handle_api_journal_decisions()
        elif parsed == '/api/journal/executions':
            self._handle_api_journal_executions()
        elif parsed == '/api/journal/system':
            self._handle_api_journal_system()
        elif parsed == '/api/journal/export':
            self._handle_api_journal_export()
        elif parsed == '/api/settings/risk':
            self._handle_api_get_risk_settings()
        elif parsed == '/api/bot/status':
            self._handle_api_bot_status()
        elif parsed == '/api/bot/preflight':
            self._handle_api_bot_preflight()

        else:
            self.send_response(404)
            self.end_headers()

    def _handle_api_health(self):
        """GET /api/health - comprehensive runtime health from authoritative snapshot service."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        now = datetime.now(timezone.utc)
        try:
            svc = get_runtime_snapshot_service()
            h = svc.get_health()
            # websocket check
            try:
                import socket
                s=socket.socket(); s.settimeout(0.5)
                ws_ok = s.connect_ex(('127.0.0.1',8098)) == 0
                s.close()
                h['websocket'] = {'status':'CONNECTED' if ws_ok else 'DISCONNECTED', 'endpoint':'ws://localhost:8098/ws', 'port':8098}
            except Exception as e:
                h['websocket'] = {'status':'ERROR', 'error': str(e)}
            # recompute overall including websocket
            statuses=[h.get('mt5',{}).get('status'), h.get('account',{}).get('status'), h.get('market_data',{}).get('status'), h.get('background_workers',{}).get('status'), h.get('websocket',{}).get('status')]
            overall='CONNECTED'
            if any(s in ('DISCONNECTED','ERROR','UNAVAILABLE') for s in statuses): overall='DEGRADED'
            if overall=='CONNECTED' and any(s in ('STALE','DELAYED') for s in statuses): overall='STALE'
            # Market closed is expected when market is closed; don't degrade overall.
            if h.get('market_data',{}).get('status') == 'MARKET_CLOSED' and overall == 'CONNECTED':
                h['market_note'] = 'Market closed'
            h['overall_status']=overall
            h['status']='ok' if overall in ('CONNECTED','STALE','DEGRADED') else 'error'
            h['http_server']={'status':'CONNECTED','port':8097}
            h['backend']={'status':'CONNECTED'}
            h['timestamp']=now.isoformat()
            self.wfile.write(json.dumps(h, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'status':'error','overall_status':'ERROR','timestamp':now.isoformat(),'errors':[str(e)]}).encode())

    def _handle_api_runtime_snapshot(self):
        """GET /api/runtime/snapshot - full authoritative runtime snapshot."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            svc = get_runtime_snapshot_service()
            snap = svc.get_snapshot()
            self.wfile.write(json.dumps(snap, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success':False,'status':'ERROR','error':str(e)}).encode())

    def _opportunity_store(self):
        from pathlib import Path
        from vindex.storage.sqlite_store import SQLiteStore
        from vindex.config import load_settings
        try:
            settings = load_settings(Path(__file__).resolve().parents[2] / 'vindex_settings.json')
            db = settings.db_path
        except Exception:
            db = Path(__file__).resolve().parents[2] / 'vindex.sqlite'
        return SQLiteStore(db)

    def _handle_api_opportunities_stats(self):
        """GET /api/opportunities/stats - M15.32 opportunity stats."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            store = self._opportunity_store()
            stats = store.opportunities_stats('XAUUSD') if hasattr(store, 'opportunities_stats') else {}
            # add runtime context
            try:
                svc = get_runtime_snapshot_service()
                snap = svc.get_snapshot()
                stats['permitted_risk_budget_usd'] = (snap.get('account',{}).get('equity') or 0) * 0.005
                stats['active_vidollar_score_threshold'] = 0.62
            except Exception:
                pass
            stats['timestamp'] = datetime.now(timezone.utc).isoformat()
            stats['data_provenance'] = 'sqlite opportunity_capture + runtime snapshot'
            self.wfile.write(json.dumps(stats, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _handle_api_opportunities(self):
        """GET /api/opportunities - M15.32 recent opportunity history."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            store = self._opportunity_store()
            rows = store.opportunities_recent(limit=200, symbol='XAUUSD') if hasattr(store, 'opportunities_recent') else []
            self.wfile.write(json.dumps({'success': True, 'count': len(rows), 'opportunities': rows, 'timestamp': datetime.now(timezone.utc).isoformat()}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e), 'opportunities': []}).encode())


    def _handle_api_decision_ledger(self):
        """GET /api/decision-ledger - Trend Pullback Scalp decision ledger."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            store = self._opportunity_store()
            rows = store.decision_ledger_recent(limit=500, symbol='XAUUSD') if hasattr(store, 'decision_ledger_recent') else []
            self.wfile.write(json.dumps({'success': True, 'count': len(rows), 'ledger': rows, 'timestamp': datetime.now(timezone.utc).isoformat()}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e), 'ledger': []}).encode())

    def _handle_api_decision_ledger_summary(self):
        """GET /api/decision-ledger/summary?hours=24 - reason code counts."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from urllib.parse import parse_qs, urlparse
            qs = parse_qs(urlparse(self.path).query)
            hours = int((qs.get('hours') or ['24'])[0])
            store = self._opportunity_store()
            summary = store.decision_ledger_summary(hours=hours, symbol='XAUUSD') if hasattr(store, 'decision_ledger_summary') else {'hours': hours, 'total': 0, 'counts': {}}
            self.wfile.write(json.dumps({'success': True, **summary, 'timestamp': datetime.now(timezone.utc).isoformat()}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())



    def _get_narrator(self):
        try:
            from vindex.narrator import init_narrator
            db = os.environ.get('VINDEX_NARRATOR_DB')
            if not db:
                try:
                    from vindex.app_paths import ensure_data_layout
                    db = str(ensure_data_layout()['db_dir'] / 'narrator.db')
                except Exception:
                    db = str(Path(r'C:\Users\user\VINDEX_AI_TRADER') / 'narrator.db')
            return init_narrator(db_path=db)
        except Exception:
            return None

    def _handle_api_narrator_feed(self):
        self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
        try:
            from urllib.parse import parse_qs, urlparse
            qs = parse_qs(urlparse(self.path).query)
            since = (qs.get('since') or [None])[0]
            level = (qs.get('level') or [None])[0]
            n = self._get_narrator()
            feed = n.feed(since=since, level=level, limit=200) if n else []
            self.wfile.write(json.dumps({'success':True,'feed':feed,'count':len(feed)}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success':False,'error':str(e),'feed':[]}).encode())

    def _handle_api_narrator_summary(self):
        self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
        try:
            from urllib.parse import parse_qs, urlparse
            qs = parse_qs(urlparse(self.path).query)
            period = (qs.get('period') or ['today'])[0]
            n = self._get_narrator()
            summary = n.summary(period=period) if n else {}
            self.wfile.write(json.dumps({'success':True,'summary':summary}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success':False,'error':str(e)}).encode())

    def _handle_api_glossary(self):
        self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
        try:
            n = self._get_narrator()
            g = (n.locale.get('glossary', {}) if n else {})
            self.wfile.write(json.dumps({'success':True,'glossary':g}).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success':False,'error':str(e),'glossary':{}}).encode())

    def _chat_context(self):
        ctx = {}
        try:
            store = self._opportunity_store()
            if store and hasattr(store,'decision_ledger_summary'):
                ctx['ledger_summary'] = store.decision_ledger_summary(hours=1, symbol='XAUUSD')
        except Exception:
            pass
        try:
            # positions - best effort from MT5 broker if available
            from vindex.brokers.mt5_broker import MT5Broker
            b = MT5Broker()
            if b.is_connected():
                pos = b.get_positions('XAUUSD') or []
                ctx['positions'] = [{'ticket':p.ticket,'symbol':p.symbol,'direction':p.direction.value,'open_price':p.open_price,'profit':getattr(p,'profit',0),'stop_loss':p.stop_loss,'take_profit':p.take_profit} for p in pos]
        except Exception:
            pass
        ctx['safety'] = {'mode':'DEMO','live_authorized':False,'health':'unknown'}
        return ctx

    def _handle_api_chat(self, params):
        self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
        try:
            msg = (params or {}).get('message','')
            n = self._get_narrator()
            if not n:
                self.wfile.write(json.dumps({'success':False,'error':'narrator unavailable'}).encode()); return
            ctx = self._chat_context()
            # safe action callback
            def action_cb(action, p):
                if action == 'pause':
                    import urllib.request, json as _j
                    req=urllib.request.Request('http://localhost:8097/api/bot/control', data=_j.dumps({'action':'stop'}).encode(), headers={'Content-Type':'application/json'})
                    return urllib.request.urlopen(req,timeout=20).read().decode()
                if action == 'resume':
                    import urllib.request, json as _j
                    req=urllib.request.Request('http://localhost:8097/api/bot/control', data=_j.dumps({'action':'start'}).encode(), headers={'Content-Type':'application/json'})
                    return urllib.request.urlopen(req,timeout=20).read().decode()
                if action == 'close_trade':
                    return f"Close trade {p.get('ticket')} requested - not wired to broker in this handler (safety: no direct broker close from chat in this build)."
                if action == 'close_all':
                    return "Close all requested - not wired to broker in this handler (safety: no direct broker close from chat in this build)."
                return 'unknown action'
            ctx['action_callback'] = action_cb
            res = n.chat(msg, ctx)
            self.wfile.write(json.dumps({'success':True, **res}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success':False,'error':str(e)}).encode())
    def _handle_api_report_daily(self):
        """GET /api/report/daily - TPS daily report."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            store = self._opportunity_store()
            report = store.tps_daily_report(symbol='XAUUSD') if hasattr(store, 'tps_daily_report') else {}
            self.wfile.write(json.dumps({'success': True, 'report': report, 'timestamp': datetime.now(timezone.utc).isoformat()}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _handle_api_account(self):
        """GET /api/account - authoritative runtime snapshot account data."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        now = datetime.now(timezone.utc)
        try:
            svc = get_runtime_snapshot_service()
            comp = svc.get_account()
            data = {
                'success': comp.get('status') in ('CONNECTED','STALE','MARKET_CLOSED'),
                'source': comp.get('source','MT5'),
                'status': comp.get('status','UNKNOWN'),
                'timestamp': comp.get('timestamp', now.isoformat()),
                'last_update': comp.get('last_update'),
                'data_age_seconds': comp.get('data_age_seconds'),
                'data': comp.get('data'),
                'error': comp.get('error'),
            }
            # include tick inside data for compatibility
            if isinstance(data.get('data'), dict):
                tick = svc.get_tick()
                td = tick.get('data') if isinstance(tick, dict) else None
                if td:
                    data['data']['tick'] = {
                        'bid': td.get('bid'), 'ask': td.get('ask'), 'spread': td.get('spread'),
                        'time': td.get('time'), 'timestamp': tick.get('timestamp'), 'data_age_seconds': tick.get('data_age_seconds'),
                    }
            self.wfile.write(json.dumps(data, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'status':'ERROR', 'timestamp': now.isoformat(), 'error': str(e)}).encode())


    def _handle_api_broker_positions(self):
        """GET /api/positions - authoritative runtime snapshot positions."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            svc = get_runtime_snapshot_service()
            comp = svc.get_positions()
            positions = comp.get('data', [])
            # normalize to existing dashboard shape
            norm = []
            try:
                from vindex.models import VINDEX_BOT_MAGIC
            except Exception:
                VINDEX_BOT_MAGIC = 20261201
            manual_open = False
            manual_no_stop = False
            for p in positions:
                magic = int(p.get('magic', 0) or 0)
                comment = str(p.get('comment', '') or '')
                is_bot = (magic == int(VINDEX_BOT_MAGIC)) or ('TPS' in comment)
                if not is_bot:
                    manual_open = True
                    if p.get('stop_loss') is None:
                        manual_no_stop = True
                norm.append({
                    'ticket': p.get('ticket'),
                    'symbol': p.get('symbol'),
                    'direction': p.get('direction'),
                    'volume': p.get('volume'),
                    'entry_price': p.get('open_price'),
                    'current_price': p.get('current_price'),
                    'stop_loss': p.get('stop_loss'),
                    'take_profit': p.get('take_profit'),
                    'floating_pl': p.get('floating_pnl'),
                    'time_open': p.get('time_open'),
                    'magic': p.get('magic', 0),
                    'comment': p.get('comment', ''),
                    'bot_owned': is_bot,
                })
            warnings = []
            if manual_open:
                warnings.append('A manual trade is open. I will not touch it, but it counts toward my limits.')
            if manual_no_stop:
                warnings.append('A manual trade has no stop. I am not opening new trades until it has one.')
            self.wfile.write(json.dumps({
                'success': comp.get('status') in ('CONNECTED','STALE','MARKET_CLOSED'),
                'status': comp.get('status'),
                'source': comp.get('source','MT5'),
                'timestamp': comp.get('timestamp'),
                'data_age_seconds': comp.get('data_age_seconds'),
                'positions': norm,
                'manual_trade_open': manual_open,
                'manual_trade_no_stop': manual_no_stop,
                'warnings': warnings,
                'error': comp.get('error'),
            }, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'status':'ERROR', 'error': str(e), 'positions': []}).encode())


    def _get_current_price(self, symbol):
        """Get current tick price for a symbol."""
        try:
            import MetaTrader5 as mt5
            tick = mt5.symbol_info_tick(symbol)
            if tick:
                return tick.ask if tick.ask > 0 else tick.bid
        except:
            pass
        return None

    def _handle_api_trading_stats(self):
        """GET /api/trading/statistics - Aggregated trade statistics from MT5 history."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from vindex.monitoring.trade_statistics import calculate_trade_stats, calculate_daily_stats, calculate_weekly_stats, calculate_monthly_stats, calculate_all_time_stats
            history = self._get_history_adapter()
            trades = history.get_completed_trades("XAUUSD", limit=500)

            broker = self._get_broker()
            positions = broker.get_positions("XAUUSD")
            open_count = len(positions)

            stats = {
                'all_time': calculate_all_time_stats(trades, open_count),
                'today': calculate_daily_stats(trades, open_count),
                'week': calculate_weekly_stats(trades, open_count),
                'month': calculate_monthly_stats(trades, open_count),
            }

            def serialize_stats(s):
                return {
                    'total_completed': s.total_completed,
                    'winning_trades': s.winning_trades,
                    'losing_trades': s.losing_trades,
                    'break_even_trades': s.break_even_trades,
                    'open_trades': s.open_trades,
                    'total_volume': s.total_volume,
                    'win_rate': s.win_rate,
                    'loss_rate': s.loss_rate,
                    'break_even_rate': s.break_even_rate,
                    'gross_profit': s.gross_profit,
                    'gross_loss': s.gross_loss,
                    'net_profit': s.net_profit,
                    'total_commission': s.total_commission,
                    'total_swap': s.total_swap,
                    'avg_winning_trade': s.avg_winning_trade,
                    'avg_losing_trade': s.avg_losing_trade,
                    'max_winning_trade': s.max_winning_trade,
                    'max_losing_trade': s.max_losing_trade,
                    'profit_factor': s.profit_factor,
                    'avg_trade_expectancy': s.avg_trade_expectancy,
                    'max_drawdown': s.max_drawdown,
                    'has_sufficient_data': s.has_sufficient_data,
                    'period_start': s.period_start.isoformat() if s.period_start else None,
                    'period_end': s.period_end.isoformat() if s.period_end else None,
                }

            data = {
                'success': True,
                'stats': {k: serialize_stats(v) for k, v in stats.items()},
            }
            self.wfile.write(json.dumps(data).encode())
        except Exception as e:
            data = {'success': False, 'error': str(e)}
            self.wfile.write(json.dumps(data).encode())

    def _handle_api_trading_history(self):
        """GET /api/trading/history - Completed MT5 trades."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            history = self._get_history_adapter()
            trades = history.get_completed_trades("XAUUSD", limit=500)
            data = {
                'success': True,
                'trades': [
                    {
                        'ticket': t.ticket,
                        'symbol': t.symbol,
                        'direction': t.direction.name,
                        'volume': t.volume,
                        'entry_price': t.entry_price,
                        'exit_price': t.exit_price,
                        'entry_time': t.entry_time.isoformat(),
                        'exit_time': t.exit_time.isoformat(),
                        'gross_profit': t.gross_profit,
                        'commission': t.commission,
                        'swap': t.swap,
                        'net_profit': t.net_profit,
                        'duration_seconds': t.time_in_seconds,
                    }
                    for t in trades
                ],
                'count': len(trades),
            }
            self.wfile.write(json.dumps(data).encode())
        except Exception as e:
            data = {'success': False, 'error': str(e), 'trades': [], 'count': 0}
            self.wfile.write(json.dumps(data).encode())

    def _handle_api_market_candles(self):
        """GET /api/market/xauusd/candles - authoritative runtime snapshot candles."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            symbol = (qs.get('symbol',['XAUUSD'])[0] or 'XAUUSD').upper()
            tf = (qs.get('timeframe',['M15'])[0] or 'M15').upper()
            try: count = int(qs.get('count',['500'])[0])
            except Exception: count = 500
            svc = get_runtime_snapshot_service()
            data = svc.get_candles(symbol=symbol, timeframe=tf, count=count)
            self.wfile.write(json.dumps(data, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'status':'ERROR', 'source':'MT5', 'error': str(e), 'candles': [], 'count': 0}).encode())


    def _handle_api_market_tick(self):
        """GET /api/market/xauusd/tick - authoritative runtime snapshot tick."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        now = datetime.now(timezone.utc)
        try:
            svc = get_runtime_snapshot_service()
            comp = svc.get_tick()
            td = comp.get('data') or {}
            data = {
                'success': comp.get('status') in ('CONNECTED','STALE','MARKET_CLOSED'),
                'source': comp.get('source','MT5'),
                'symbol': comp.get('symbol','XAUUSD'),
                'status': comp.get('status','UNKNOWN'),
                'timestamp': comp.get('timestamp'),
                'last_update': comp.get('last_update', now.isoformat()),
                'data_age_seconds': comp.get('data_age_seconds'),
                'bid': td.get('bid'),
                'ask': td.get('ask'),
                'spread': td.get('spread'),
                'volume': td.get('volume'),
                'error': comp.get('error'),
            }
            self.wfile.write(json.dumps(data, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'status':'ERROR', 'error': str(e)}).encode())


    def _get_session_service(self):
        from vindex.sessions.service import SessionIntelligenceService
        from vindex.config.settings import load_settings
        try:
            settings = load_settings()
            db = settings.db_path
        except Exception:
            db = os.environ.get('VINDEX_DB_PATH')
            if not db:
                try:
                    from vindex.app_paths import ensure_data_layout
                    db = str(ensure_data_layout()['db_dir'] / 'vindex.sqlite')
                except Exception:
                    db = r'C:\Users\user\VINDEX_AI_TRADER\vindex.sqlite'
        return SessionIntelligenceService(db)

    def _handle_api_analysis_xauusd(self):
        """GET /api/analysis/xauusd - read-only analysis: Trend+Momentum+Risk + Price Action + FVG/SR/Order Flow."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            symbol = (qs.get('symbol', ['XAUUSD'])[0] or 'XAUUSD').upper()
            tf = (qs.get('timeframe', ['M15'])[0] or 'M15').upper()
            try: count = int(qs.get('count', ['300'])[0])
            except Exception: count = 300
            count = max(60, min(count, 1000))
            svc = get_runtime_snapshot_service()

            def ema(vals, period):
                if len(vals) < period: return None
                k=2/(period+1); e=sum(vals[:period])/period
                for v in vals[period:]: e=v*k+e*(1-k)
                return e
            def sma(vals, period):
                return (sum(vals[-period:])/period) if len(vals)>=period else None
            def rsi(vals, period=14):
                if len(vals) < period+1: return None
                gains=losses=0.0
                for i in range(1,period+1):
                    d=vals[i]-vals[i-1]; gains+=max(d,0); losses+=max(-d,0)
                ag=gains/period; al=losses/period
                for i in range(period+1,len(vals)):
                    d=vals[i]-vals[i-1]; ag=(ag*(period-1)+max(d,0))/period; al=(al*(period-1)+max(-d,0))/period
                if al==0: return 100.0
                rs=ag/al; return 100-(100/(1+rs))
            def atr14(h,l,c):
                trs=[]
                for i in range(1,len(c)): trs.append(max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1])))
                return sum(trs[-14:])/min(14,len(trs)) if trs else 0.0

            def tf_analysis(timeframe):
                cdata = svc.get_candles(symbol=symbol, timeframe=timeframe, count=220)
                candles = cdata.get('candles') or []
                if len(candles) < 30: return {'timeframe': timeframe, 'ok': False, 'reason': 'not_enough_data'}
                highs=[float(c['high']) for c in candles]; lows=[float(c['low']) for c in candles]
                closes=[float(c['close']) for c in candles]
                last=closes[-1]; e20=ema(closes,20); e50=ema(closes,50); e200=ema(closes,200); s20=sma(closes,20); s50=sma(closes,50); s200=sma(closes,200); r=rsi(closes,14); a=atr14(highs,lows,closes)
                trend='BULL' if (e20 and e50 and e20>e50 and last>e20) else 'BEAR' if (e20 and e50 and e20<e50 and last<e20) else 'NEUTRAL'
                return {'timeframe':timeframe,'ok':True,'last_close':round(last,2),'ema20':round(e20,2) if e20 else None,'ema50':round(e50,2) if e50 else None,'ema200':round(e200,2) if e200 else None,'sma20':round(s20,2) if s20 else None,'sma50':round(s50,2) if s50 else None,'sma200':round(s200,2) if s200 else None,'rsi14':round(r,2) if r else None,'atr14':round(a,4),'trend':trend}

            top_down_tfs=['H4','H1','M15','M5']
            top_down=[tf_analysis(x) for x in top_down_tfs]

            cdata = svc.get_candles(symbol=symbol, timeframe=tf, count=count)
            candles = cdata.get('candles') or []
            if len(candles) < 20:
                cdata2 = svc.get_candles(symbol=symbol, timeframe=tf, count=200)
                candles = cdata2.get('candles') or candles
            if len(candles) < 20:
                self.wfile.write(json.dumps({'success': False, 'error': f'Not enough candle data for {tf}', 'candles': len(candles), 'timeframe': tf}).encode())
                return

            highs=[float(c['high']) for c in candles]; lows=[float(c['low']) for c in candles]
            closes=[float(c['close']) for c in candles]; opens=[float(c['open']) for c in candles]
            vols=[float(c.get('volume',c.get('tick_volume',0)) or 0) for c in candles]
            last_close=closes[-1]; atr=atr14(highs,lows,closes)
            e20=ema(closes,20); e50=ema(closes,50); e200=ema(closes,200)
            s20=sma(closes,20); s50=sma(closes,50); s200=sma(closes,200)
            rsi14=rsi(closes,14)

            # S/R from swings
            look=3; swing_highs=[]; swing_lows=[]
            for i in range(look,len(candles)-look):
                if highs[i]==max(highs[i-look:i+look+1]): swing_highs.append({'time':candles[i].get('time'),'price':highs[i],'i':i})
                if lows[i]==min(lows[i-look:i+look+1]): swing_lows.append({'time':candles[i].get('time'),'price':lows[i],'i':i})
            def cluster(levels,tol):
                if not levels: return []
                levels=sorted(levels); clusters=[[levels[0]]]
                for p in levels[1:]:
                    if abs(p-clusters[-1][-1])<=tol: clusters[-1].append(p)
                    else: clusters.append([p])
                return [sum(c)/len(c) for c in clusters]
            tol=max(atr*0.25,last_close*0.0005)
            resistances=[round(p,2) for p in cluster([s['price'] for s in swing_highs[-20:]],tol) if p>=last_close][-3:]
            supports=[round(p,2) for p in cluster([s['price'] for s in swing_lows[-20:]],tol) if p<=last_close][-3:]

            # FVG
            fvgs=[]
            for i in range(2,len(candles)):
                if lows[i]>highs[i-2]: fvgs.append({'type':'bull','top':round(lows[i],2),'bottom':round(highs[i-2],2),'time':candles[i].get('time')})
                if highs[i]<lows[i-2]: fvgs.append({'type':'bear','top':round(lows[i-2],2),'bottom':round(highs[i],2),'time':candles[i].get('time')})
            fvgs=fvgs[-6:]

            # Order flow proxy
            n=min(20,len(candles)); buy_p=sell_p=0.0
            for i in range(len(candles)-n,len(candles)):
                body=closes[i]-opens[i]; w=vols[i] if vols[i]>0 else 1.0
                if body>=0: buy_p+=body*w
                else: sell_p+=abs(body)*w
            total_p=buy_p+sell_p
            buy_pct=(buy_p/total_p*100) if total_p else 50.0
            order_flow={'buy_pct':round(buy_pct,1),'sell_pct':round(100-buy_pct,1),'window':n,'source':'candle_volume_proxy'}

            # Volume analysis
            vol_n=min(30,len(vols))
            recent_vols=vols[-vol_n:] if vol_n else []
            avg_vol=(sum(recent_vols)/len(recent_vols)) if recent_vols else 0.0
            last_vol=vols[-1] if vols else 0.0
            prev_avg_vol=(sum(vols[-vol_n-5:-5])/max(1,len(vols[-vol_n-5:-5]))) if len(vols)>vol_n+5 else avg_vol
            rel_vol=(last_vol/avg_vol) if avg_vol>0 else None
            vol_trend='rising' if avg_vol>prev_avg_vol*1.05 else 'falling' if avg_vol<prev_avg_vol*0.95 else 'flat'
            buy_vol=sell_vol=0.0
            for i in range(len(candles)-vol_n,len(candles)):
                v=vols[i] if vols[i]>0 else 0.0
                if closes[i]>=opens[i]: buy_vol+=v
                else: sell_vol+=v
            vol_total=buy_vol+sell_vol
            vol_buy_pct=(buy_vol/vol_total*100) if vol_total else 50.0
            # simple high-volume price area (POC proxy)
            poc=None
            if vol_total>0:
                buckets={}
                for i in range(len(candles)-vol_n,len(candles)):
                    p=round((highs[i]+lows[i]+closes[i])/3,1)
                    v=vols[i] if vols[i]>0 else 1.0
                    buckets[p]=buckets.get(p,0.0)+v
                if buckets:
                    poc=max(buckets.items(), key=lambda kv: kv[1])[0]
            volume_analysis={
                'last':round(last_vol,2),'avg':round(avg_vol,2),'relative':round(rel_vol,2) if rel_vol is not None else None,
                'trend':vol_trend,'buy_pct':round(vol_buy_pct,1),'sell_pct':round(100-vol_buy_pct,1),
                'poc':poc,'window':vol_n,'note':'tick_volume proxy when real volume unavailable'
            }

            # Market pressure
            clv_vals=[]
            for i in range(len(candles)-n,len(candles)):
                rng_i=max(highs[i]-lows[i],1e-9)
                clv=((closes[i]-lows[i])-(highs[i]-closes[i]))/rng_i  # -1..1
                w=vols[i] if vols[i]>0 else 1.0
                clv_vals.append(clv*w)
            clv_avg=(sum(clv_vals)/len(clv_vals)) if clv_vals else 0.0
            # normalize by avg weight
            avg_w=(sum((vols[i] if vols[i]>0 else 1.0) for i in range(len(candles)-n,len(candles)))/n) if n else 1.0
            pressure_score=max(-100,min(100,(clv_avg/avg_w)*100)) if avg_w else 0.0
            pressure_label='STRONG BUY' if pressure_score>=25 else 'BUY' if pressure_score>=8 else 'STRONG SELL' if pressure_score<=-25 else 'SELL' if pressure_score<=-8 else 'NEUTRAL'
            market_pressure={
                'score':round(pressure_score,1),'label':pressure_label,
                'buy_pct':round(buy_pct,1),'sell_pct':round(100-buy_pct,1),
                'clv':round((clv_avg/avg_w),3) if avg_w else 0.0,'window':n
            }

            # Price action (last candle)
            c1=candles[-1]; c2=candles[-2] if len(candles)>1 else c1
            body=abs(float(c1['close'])-float(c1['open'])); rng=max(float(c1['high'])-float(c1['low']),1e-9)
            bull_c=float(c1['close'])>float(c1['open']); bear_c=float(c1['close'])<float(c1['open'])
            bullish_engulf=bull_c and float(c1['close'])>=max(float(c2['open']),float(c2['close'])) and float(c1['open'])<=min(float(c2['open']),float(c2['close']))
            bearish_engulf=bear_c and float(c1['close'])<=min(float(c2['open']),float(c2['close'])) and float(c1['open'])>=max(float(c2['open']),float(c2['close']))
            bull_reject=(float(c1['close'])-float(c1['low']))/rng>=0.55 and bull_c
            bear_reject=(float(c1['high'])-float(c1['close']))/rng>=0.55 and bear_c
            price_action={'bullish_engulfing':bullish_engulf,'bearish_engulfing':bearish_engulf,'bullish_rejection':bull_reject,'bearish_rejection':bear_reject}

            # Fibonacci (recent swing high/low)
            fib_look=min(80,len(candles))
            fib_slice_start=len(candles)-fib_look
            sh_i=max(range(fib_slice_start,len(candles)), key=lambda i: highs[i])
            sl_i=min(range(fib_slice_start,len(candles)), key=lambda i: lows[i])
            sh=highs[sh_i]; sl=lows[sl_i]
            fib_dir='up' if sl_i < sh_i else 'down'
            fib_range=max(sh-sl,1e-9)
            fib_ratios=[('0.0',0.0),('0.236',0.236),('0.382',0.382),('0.5',0.5),('0.618',0.618),('0.786',0.786),('1.0',1.0)]
            fib_ext=[('1.272',1.272),('1.618',1.618)]
            fib_levels=[]
            for name,r in fib_ratios:
                price = round(sh - fib_range*r,2) if fib_dir=='up' else round(sl + fib_range*r,2)
                fib_levels.append({'level':name,'price':price,'type':'retracement'})
            for name,r in fib_ext:
                price = round(sh + fib_range*(r-1),2) if fib_dir=='up' else round(sl - fib_range*(r-1),2)
                fib_levels.append({'level':name,'price':price,'type':'extension'})
            fibonacci={
                'direction':fib_dir,'swing_high':round(sh,2),'swing_low':round(sl,2),
                'swing_high_time':candles[sh_i].get('time'),'swing_low_time':candles[sl_i].get('time'),
                'levels':fib_levels,'lookback':fib_look
            }

            nearest_res=resistances[0] if resistances else round(last_close+atr*1.5,2)
            nearest_sup=supports[-1] if supports else round(last_close-atr*1.5,2)

            # Scoring (de-correlated, directional). Groups avoid double-counting.
            score=0.0; confirmations=[]; evidence_breakdown=[]
            def _add(group, direction, weight, label, value=None, source='computed', timeframe='M15', proxy=False):
                nonlocal score
                score += direction * weight
                confirmations.append(label)
                evidence_breakdown.append({'group':group,'direction':'BULLISH' if direction>0 else ('BEARISH' if direction<0 else 'NEUTRAL'),'weight':weight,'label':label,'value':value,'source':source,'timeframe':timeframe,'proxy':proxy})

            # Trend family (EMA/SMA/MTF trend) - one grouped score
            bull=bear=0
            for t in top_down:
                if not t.get('ok'): continue
                if t['trend']=='BULL': bull+=1
                elif t['trend']=='BEAR': bear+=1
            trend_dir = 1 if bull>bear else (-1 if bear>bull else 0)
            trend_strength = abs(bull-bear)/max(1,(bull+bear))
            if trend_dir!=0:
                _add('trend', trend_dir, 2.0*trend_strength, f"MTF trend {('bull' if trend_dir>0 else 'bear')} {bull}B/{bear}S", {'bull':bull,'bear':bear}, 'MT5 candles', 'H4/H1/M15/M5')
            # EMA family (main timeframe) - single combined signal
            ema_dir = 0
            if e20 and e50 and e50 and e200:
                ema_dir = 1 if (e20>e50 and e50>=e200) else (-1 if (e20<e50 and e50<=e200) else (1 if e20>e50 else (-1 if e20<e50 else 0)))
            elif e20 and e50:
                ema_dir = 1 if e20>e50 else (-1 if e20<e50 else 0)
            if ema_dir!=0:
                _add('trend', ema_dir, 0.8, f"EMA stack {'bullish' if ema_dir>0 else 'bearish'}", {'ema20':e20,'ema50':e50,'ema200':e200}, 'MT5 candles+EMA', 'M15')

            # Momentum family (RSI main + MTF RSI agreement, de-correlated)
            rsi_signals=[]
            if rsi14 is not None:
                rsi_signals.append(1 if rsi14>55 else (-1 if rsi14<45 else 0))
            for t in top_down:
                rv=t.get('rsi14')
                if rv is not None: rsi_signals.append(1 if rv>55 else (-1 if rv<45 else 0))
            if rsi_signals:
                rb=sum(1 for x in rsi_signals if x>0); rs=sum(1 for x in rsi_signals if x<0)
                mom_dir = 1 if rb>rs else (-1 if rs>rb else 0)
                mom_strength = abs(rb-rs)/len(rsi_signals)
                if mom_dir!=0:
                    _add('momentum', mom_dir, 1.0*mom_strength, f"RSI momentum {'bullish' if mom_dir>0 else 'bearish'} ({rb}B/{rs}S)", {'rsi14':rsi14}, 'MT5 candles+RSI', 'MTF')

            # Price action (single group)
            pa_dir = 0
            if (bullish_engulf or bull_reject) and not (bearish_engulf or bear_reject): pa_dir=1
            elif (bearish_engulf or bear_reject) and not (bullish_engulf or bull_reject): pa_dir=-1
            if pa_dir!=0:
                _add('price_action', pa_dir, 0.4, f"Price action {'bullish' if pa_dir>0 else 'bearish'}", {'bullish_engulfing':bullish_engulf,'bearish_engulfing':bearish_engulf,'bullish_rejection':bull_reject,'bearish_rejection':bear_reject}, 'MT5 candles', 'M15')

            # Structure / FVG / Fibonacci
            struct_dir = 1 if fibonacci.get('direction')=='up' else (-1 if fibonacci.get('direction')=='down' else 0)
            if struct_dir!=0:
                _add('structure', struct_dir, 0.5, f"Fibonacci/structure {fibonacci.get('direction')}", {'fib_direction':fibonacci.get('direction')}, 'MT5 candles', 'lookback')
            if fvgs:
                last_fvg=fvgs[-1]
                fvg_dir = 1 if last_fvg['type']=='bull' else -1
                _add('structure', fvg_dir, 0.2, f"{last_fvg['type'].title()} FVG context", last_fvg, 'MT5 candles', 'M15')

            # Participation / flow proxy (explicitly proxy)
            flow_dir = 1 if buy_pct>55 else (-1 if buy_pct<45 else 0)
            sell_pct = 100 - buy_pct if buy_pct is not None else None
            if flow_dir!=0:
                _add('participation_proxy', flow_dir, 0.4, f"Order-flow proxy {'buy' if flow_dir>0 else 'sell'} {buy_pct}%", {'buy_pct':buy_pct,'sell_pct':sell_pct,'source':'candle_volume_proxy'}, 'candle/tick volume proxy', 'M15', proxy=True)
            mp_score = float(market_pressure.get('score') or 0)
            mp_dir = 1 if mp_score>=15 else (-1 if mp_score<=-15 else 0)
            if mp_dir!=0:
                _add('participation_proxy', mp_dir, 0.2, f"Market pressure {market_pressure.get('label')}", market_pressure, 'candle volume proxy', 'M15', proxy=True)
            _add('structure', 0, 0.0, 'S/R zones evaluated', {'supports':supports[:3],'resistances':resistances[:3]}, 'MT5 candles', 'M15')

            # Directional confluence (signed, -100..100) and separate bull/bear
            signed_directional_confluence = int(max(-100, min(100, round(score * 20))))
            bullish_confluence = int(max(0, min(100, signed_directional_confluence)))
            bearish_confluence = int(max(0, min(100, -signed_directional_confluence)))
            directional_strength = int(max(0, min(100, abs(signed_directional_confluence))))

            market_bias = 'BULLISH' if signed_directional_confluence >= 15 else ('BEARISH' if signed_directional_confluence <= -15 else 'NEUTRAL')
            bias = 'BUY' if market_bias=='BULLISH' else ('SELL' if market_bias=='BEARISH' else ('BUY' if last_close>=opens[-1] else 'SELL'))

            # Evidence quality (availability/freshness/proxy) - not directional
            evidence_points = 0; evidence_max = 0
            def _q(ok, proxy=False):
                nonlocal evidence_points, evidence_max
                evidence_max += 1
                if ok: evidence_points += 0.7 if proxy else 1.0
            _q(len(top_down)>=3)
            _q(e20 is not None and e50 is not None)
            _q(rsi14 is not None)
            _q(atr is not None)
            _q(bool(fibonacci))
            _q(bool(fvgs) or True)
            _q(True, proxy=True)  # order flow proxy present
            market_evidence_quality = int(round(100 * evidence_points / max(1,evidence_max)))

            # Setup quality (direction + structure + RR feasibility) - independent of entry timing
            setup_quality = 35
            if directional_strength >= 70: setup_quality += 25
            elif directional_strength >= 45: setup_quality += 15
            elif directional_strength >= 20: setup_quality += 5
            if struct_dir == (1 if bias=='BUY' else -1): setup_quality += 10
            if atr and atr>0: setup_quality += 10
            setup_quality = int(max(0,min(100,setup_quality)))

            # Entry timing quality (can be poor even when direction strong)
            entry_timing_quality = 60
            if rsi14 is not None:
                if bias=='BUY' and rsi14 > 70: entry_timing_quality -= 25
                if bias=='BUY' and rsi14 < 35: entry_timing_quality -= 10  # possible extension down / catching knife context
                if bias=='SELL' and rsi14 < 30: entry_timing_quality -= 25
                if bias=='SELL' and rsi14 > 65: entry_timing_quality -= 10
            # counter-evidence penalty
            if bias=='BUY' and (bearish_engulf or bear_reject): entry_timing_quality -= 15
            if bias=='SELL' and (bullish_engulf or bull_reject): entry_timing_quality -= 15
            # extension from EMA20
            if e20 and atr and atr>0:
                ext = abs(last_close-e20)/atr
                if ext>1.5: entry_timing_quality -= 15
                elif ext<0.4: entry_timing_quality += 5
            entry_timing_quality = int(max(0,min(100,entry_timing_quality)))

            best_tf='M15'
            for pref in ['M15','M5','H1','H4']:
                for t in top_down:
                    if t.get('ok') and t['timeframe']==pref and ((bias=='BUY' and t['trend']=='BULL') or (bias=='SELL' and t['trend']=='BEAR')): best_tf=pref; break
                else: continue
                break

            max_sl=atr*1.0; min_sl=atr*0.25
            def mk_plan(side):
                epx=round(last_close,2)
                if side=='BUY':
                    sld=max(min_sl,min(max_sl, epx-(nearest_sup-atr*0.15)))
                    slx=round(epx-sld,2)
                    t1=round(max(nearest_res,epx+atr*0.8),2)
                    if t1<=epx: t1=round(epx+atr*0.8,2)
                    t2=round(max(t1+atr*0.3,epx+atr*1.2),2); t3=round(max(t2+atr*0.3,epx+atr*1.8),2)
                else:
                    sld=max(min_sl,min(max_sl,(nearest_res+atr*0.15)-epx))
                    slx=round(epx+sld,2)
                    t1=round(min(nearest_sup,epx-atr*0.8),2)
                    if t1>=epx: t1=round(epx-atr*0.8,2)
                    t2=round(min(t1-atr*0.3,epx-atr*1.2),2); t3=round(min(t2-atr*0.3,epx-atr*1.8),2)
                rsk=abs(epx-slx); rr=lambda tp: round(abs(tp-epx)/rsk,2) if rsk else None
                return {'bias':side,'entry1':epx,'sl1':slx,'tp1':t1,'tp2':t2,'tp3':t3,'rr1':rr(t1),'rr2':rr(t2),'rr3':rr(t3)}
            buy_plan=mk_plan('BUY'); sell_plan=mk_plan('SELL')
            entry_plan = buy_plan if bias=='BUY' else sell_plan

            # Backward compat: confluence_score now means directional_strength (not misleading signed->low)
            confluence = directional_strength
            entry_plan['confluence_score']=confluence; entry_plan['best_timeframe']=best_tf; entry_plan['confirmations']=confirmations[:14]
            entry_plan['market_bias']=market_bias
            entry_plan['signed_directional_confluence']=signed_directional_confluence
            entry_plan['bullish_confluence']=bullish_confluence
            entry_plan['bearish_confluence']=bearish_confluence
            entry_plan['directional_strength']=directional_strength
            entry_plan['market_evidence_quality']=market_evidence_quality
            entry_plan['setup_quality']=setup_quality
            entry_plan['entry_timing_quality']=entry_timing_quality
            entry_plan['calibrated_probability']=None

            # Stage 3 advisory additions (read-only)
            acct=None; spec_info=None
            try:
                acct_comp = svc.get_account() if hasattr(svc,'get_account') else {}
                acct = acct_comp.get('data') if isinstance(acct_comp, dict) else None
            except Exception:
                acct = None
            try:
                import MetaTrader5 as mt5
                si = mt5.symbol_info(symbol)
                ti = mt5.symbol_info_tick(symbol)
                if si:
                    spec_info = {
                        'symbol': symbol,
                        'contract_size': float(getattr(si,'trade_contract_size',100) or 100),
                        'volume_min': float(getattr(si,'volume_min',0.01) or 0.01),
                        'volume_max': float(getattr(si,'volume_max',100) or 100),
                        'volume_step': float(getattr(si,'volume_step',0.01) or 0.01),
                        'digits': int(getattr(si,'digits',2) or 2),
                        'point': float(getattr(si,'point',0.01) or 0.01),
                        'currency_margin': getattr(si,'currency_margin',None),
                        'currency_profit': getattr(si,'currency_profit',None),
                        'tick_value': float(getattr(si,'trade_tick_value',0) or 0),
                        'tick_size': float(getattr(si,'trade_tick_size',0) or 0),
                        'spread_points': float(getattr(ti,'spread',0) or 0) if ti else None,
                        'ask': float(getattr(ti,'ask',0) or 0) if ti else None,
                        'bid': float(getattr(ti,'bid',0) or 0) if ti else None,
                    }
            except Exception:
                spec_info = spec_info or None

            base_rates_panel = {
                'source': 'Stage 2 measured (data/tps_real_replay_trades.json + M1/M5, 70/30 split)',
                'not_forecast': True,
                'rows': [
                    {'segment':'fit','label':'Overall','rate':0.3787,'n':42035},
                    {'segment':'fit','label':'ER < 0.2','rate':0.3877,'n':15530},
                    {'segment':'fit','label':'ER 0.2-0.5','rate':0.3856,'n':17475},
                    {'segment':'fit','label':'ER > 0.5','rate':0.3497,'n':9030},
                    {'segment':'val','label':'Overall','rate':0.3773,'n':18015},
                    {'segment':'val','label':'ER < 0.2','rate':0.3889,'n':6840},
                    {'segment':'val','label':'ER 0.2-0.5','rate':0.3760,'n':7255},
                    {'segment':'val','label':'ER > 0.5','rate':0.3594,'n':3920},
                ],
                'definition': 'P(retrace >= 0.8*ATR(M1) within 10 M1 bars, before new extreme beyond 0.5*ATR(M1), in M5 EMA20/50 trend direction).'
            }
            early_close_advice = {
                'status': 'NO_EVIDENCE',
                'text': 'No evidence-based reason to close early',
                'note': 'Tested on 2,713 replay trades: closing early did not beat the bot\'s exit plan.',
                'tested_rules': ['R1','R2','R4','R5','R7','R8'],
                'dropped_rules': ['R3','R6'],
            }

            payload={
                'success':True,'symbol':symbol,'timeframe':tf,'timestamp':candles[-1].get('time'),
                'last_close':round(last_close,2),'atr14':round(atr,4),'bias':bias,
                'best_timeframe':best_tf,'confluence_score':confluence,
                'market_bias':market_bias,
                'signed_directional_confluence':signed_directional_confluence,
                'bullish_confluence':bullish_confluence,
                'bearish_confluence':bearish_confluence,
                'directional_strength':directional_strength,
                'market_evidence_quality':market_evidence_quality,
                'setup_quality':setup_quality,
                'entry_timing_quality':entry_timing_quality,
                'execution_feasibility': {'status':'UNKNOWN','note':'Use /api/analysis/validate and preflight for account-specific feasibility','affordable': None},
                'calibrated_probability': None,
                'confidence_breakdown': {
                    'directional_strength': directional_strength,
                    'market_evidence_quality': market_evidence_quality,
                    'setup_quality': setup_quality,
                    'entry_timing_quality': entry_timing_quality,
                    'note': 'Directional strength is not calibrated win probability. Execution feasibility is separate.'
                },
                'data_quality': {
                    'symbol': symbol,
                    'generated_at': datetime.now(timezone.utc).isoformat(),
                    'candle_count': len(candles),
                    'timeframe': tf,
                    'proxy_fields': ['order_flow.buy_pct/sell_pct (candle_volume_proxy)','volume_analysis.tick_volume proxy when real volume unavailable'],
                    'options_data': {'availability':'UNAVAILABLE','reason':'No licensed options feed configured'},
                    'notes': ['Broker tick volume is a proxy, not exchange volume/order flow.', 'Directional strength is not calibrated win probability.']
                },
                'indicators':{'ema20':round(e20,2) if e20 else None,'ema50':round(e50,2) if e50 else None,'ema200':round(e200,2) if e200 else None,'sma20':round(s20,2) if s20 else None,'sma50':round(s50,2) if s50 else None,'sma200':round(s200,2) if s200 else None,'rsi14':round(rsi14,2) if rsi14 else None},
                'price_action':price_action,'order_flow':order_flow,
                'volume_analysis':volume_analysis,'market_pressure':market_pressure,'fibonacci':fibonacci,
                'top_down':top_down,'supports':supports,'resistances':resistances,'fvgs':fvgs,
                'confirmations':confirmations[:16],
                'entries':{'buy':buy_plan,'sell':sell_plan},
                'entry_plan':entry_plan,
                'early_close_advice': early_close_advice,
                'base_rates_panel': base_rates_panel,
                'risk_spec': spec_info,
                'account_snapshot': {'equity': (acct or {}).get('equity'), 'balance': (acct or {}).get('balance'), 'currency': (acct or {}).get('currency'), 'free_margin': (acct or {}).get('free_margin'), 'margin': (acct or {}).get('margin')},
                'generated_at': datetime.now(timezone.utc).isoformat(),
                'note':'Heuristic analysis only. Not trading signals. Advisory only. All trades must pass VINDEX safety gates.'
            }
            self.wfile.write(json.dumps(payload, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())




    def _handle_api_analysis_pro(self, params):
        """GET /api/analysis/pro - read-only professional MTF analyst report (advisory, no execution)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            symbol = (params.get('symbol', ['XAUUSD'])[0] or 'XAUUSD').upper()
            svc = get_runtime_snapshot_service()
            tfs = ['H4','H1','M15','M5','M1']
            candles_by_tf = {}
            for tf in tfs:
                r = svc.get_candles(symbol=symbol, timeframe=tf, count=300)
                candles_by_tf[tf] = r.get('candles') or []
            tick = svc.get_tick() or {}
            td = tick.get('data') if isinstance(tick, dict) else {}
            if not isinstance(td, dict):
                td = {}
            # Normalize tick age field for pro analyst (runtime snapshot uses data_age_seconds).
            if 'age_seconds' not in td and tick.get('data_age_seconds') is not None:
                td = dict(td)
                td['age_seconds'] = tick.get('data_age_seconds')
            account = svc.get_account() if hasattr(svc,'get_account') else {}
            from vindex.analysis.pro_analyst import build_pro_analyst_report
            report = build_pro_analyst_report(symbol=symbol, candles_by_tf=candles_by_tf, tick=td or {}, account=account or {}, as_of=datetime.now(timezone.utc))
            report['advisory'] = True
            report['success'] = True
            report['note'] = 'Read-only decision support. No orders placed.'
            self.wfile.write(json.dumps(report, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'data_status':'ERROR', 'error': str(e), 'signal':'NO TRADE', 'advisory': True, 'note': 'Read-only decision support. No orders placed.'}).encode())
    def _handle_api_analysis_ev_stats(self, params):
        """GET /api/analysis/ev_stats - read-only EV stats from closed trades (advisory)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            trades = []
            try:
                svc = get_runtime_snapshot_service()
                for meth in ('get_trade_history','get_closed_trades','get_trades'):
                    fn = getattr(svc, meth, None)
                    if callable(fn):
                        r = fn()
                        if isinstance(r, dict): r = r.get('trades') or r.get('data') or []
                        if isinstance(r, list) and r:
                            trades = r; break
            except Exception:
                pass
            journal_rows = 0
            reconciled_meta = {}
            if not trades:
                # Prefer an explicit outcomes table when present.
                try:
                    import sqlite3, os
                    dbp = os.path.expanduser('~/.vindex/vindex.sqlite')
                    if os.path.exists(dbp):
                        con = sqlite3.connect(f'file:{dbp}?mode=ro', uri=True, timeout=5)
                        con.row_factory = sqlite3.Row
                        has_outcomes = con.execute(
                            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='trade_outcomes'"
                        ).fetchone() is not None
                        if has_outcomes:
                            rows = con.execute("SELECT * FROM trade_outcomes ORDER BY id DESC LIMIT 500").fetchall()
                            trades = [dict(r) for r in rows]
                        con.close()
                except Exception:
                    pass
            if not trades:
                try:
                    from vindex.monitoring.journal_reconcile import reconcile_journal_with_mt5
                    rec = reconcile_journal_with_mt5()
                    journal_rows = int(rec.get('journal_rows') or 0)
                    reconciled_meta = {
                        'reconciled': bool(rec.get('reconciled')),
                        'matched_rows': int(rec.get('matched_rows') or 0),
                        'mismatch_count': int(rec.get('mismatch_count') or 0),
                        'difference_net': rec.get('difference_net'),
                    }
                    for row in rec.get('rows') or []:
                        if row.get('matched') and row.get('r_multiple') is not None:
                            trades.append({'r_multiple': row['r_multiple'], 'reconciled': True})
                    if trades:
                        reconciled_meta['source'] = 'mt5_reconciled'
                except Exception as exc:
                    reconciled_meta = {'reconciled': False, 'error': str(exc)}
            rs=[]
            for t in trades:
                r = t.get('pnl_r')
                if r is None: r = t.get('r_multiple')
                if r is None: r = t.get('result_r')
                try:
                    if r is not None: rs.append(float(r))
                except Exception:
                    pass
            n=len(rs)
            # Broker-matched rows can still disagree with the journal. Until the
            # journal itself reconciles, do not publish an EV figure as if the
            # book were trustworthy; expose only the reconciliation metadata.
            if reconciled_meta and reconciled_meta.get('reconciled') is False:
                payload = {
                    'n':0,'win_rate':0,'avg_win_r':0,'avg_loss_r':0,
                    'expectancy_r':0,'ci_lo':0,'ci_hi':0,
                    'source':'withheld_unreconciled_journal',
                    'journal_rows':journal_rows,
                    'rows_available':n,
                    'note':'EV is withheld: journal P&L does not reconcile to MT5 deals. '
                           'The per-trade broker R multiples exist but the journal net, costs and risk basis are not yet trustworthy.',
                }
                payload.update(reconciled_meta)
                payload['source'] = 'withheld_unreconciled_journal'
                self.wfile.write(json.dumps(payload).encode()); return
            if n==0:
                payload = {
                    'n':0,'win_rate':0,'avg_win_r':0,'avg_loss_r':0,
                    'expectancy_r':0,'ci_lo':0,'ci_hi':0,
                    'source':'no_reconciled_outcomes',
                    'reconciled':False,
                    'journal_rows':journal_rows,
                    'note':'EV is withheld until journal P&L is reconciled to MT5 deals. Unreconciled journal rows are not evidence.',
                }
                payload.update(reconciled_meta)
                self.wfile.write(json.dumps(payload).encode()); return
            wins=[x for x in rs if x>0]; losses=[x for x in rs if x<=0]
            avg_win=sum(wins)/len(wins) if wins else 0.0
            avg_loss=sum(losses)/len(losses) if losses else 0.0
            exp=sum(rs)/n
            import random
            rng=random.Random(42); block=min(30,n); means=[]
            for _ in range(1000):
                sample=[]
                while len(sample)<n:
                    i=rng.randrange(0,n-block+1); sample.extend(rs[i:i+block])
                sample=sample[:n]; means.append(sum(sample)/len(sample))
            means.sort(); ci_lo=means[int(0.025*len(means))]; ci_hi=means[int(0.975*len(means))]
            payload = {'n':n,'win_rate':len(wins)/n*100,'avg_win_r':avg_win,'avg_loss_r':avg_loss,'expectancy_r':exp,'ci_lo':ci_lo,'ci_hi':ci_hi,'source':'trades'}
            payload.update(reconciled_meta)
            self.wfile.write(json.dumps(payload).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'n':0,'win_rate':0,'avg_win_r':0,'avg_loss_r':0,'expectancy_r':0,'ci_lo':0,'ci_hi':0,'source':'error','error':str(e)}).encode())
    def _handle_api_analysis_reconcile(self, params):
        """GET /api/analysis/reconcile - read-only journal-vs-MT5 deal reconciliation."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            def _q(name, default):
                values = (params or {}).get(name)
                if isinstance(values, (list, tuple)):
                    return values[0] if values else default
                return values if values is not None else default
            days = int(_q('days', 90) or 90)
            symbol = str(_q('symbol', 'XAUUSD') or 'XAUUSD').upper()
            from vindex.monitoring.journal_reconcile import reconcile_journal_with_mt5
            report = reconcile_journal_with_mt5(days=max(1, min(days, 365)), symbol=symbol)
            # P0c additive overlay persistence (best-effort, read-only broker/history)
            try:
                from pathlib import Path
                from vindex.config.settings import Settings
                from vindex.storage.sqlite_store import SQLiteStore
                from vindex.monitoring.accounting import reconcile_journal_rows
                db_path = str(Settings().db_path)
                store = SQLiteStore(Path(db_path))
                overlay = reconcile_journal_rows(store=store, broker=None, db_path=db_path, symbol=symbol, days=max(1, min(days, 365)))
                report['overlay'] = {
                    'matched': overlay.get('matched'),
                    'mismatch': overlay.get('mismatch'),
                    'missing_deals': overlay.get('missing_deals'),
                    'pending_reconciliation': overlay.get('pending_reconciliation'),
                    'broker_deals_persisted': overlay.get('broker_deals_persisted'),
                    'broker_history_read_only': overlay.get('broker_history_read_only'),
                    'local_overlay_persisted': overlay.get('local_overlay_persisted'),
                    'broker_net_total': overlay.get('broker_net_total'),
                    'journal_net_total': overlay.get('journal_net_total'),
                    'difference_net_total': overlay.get('difference_net_total'),
                    'reconciled': overlay.get('reconciled'),
                    'last_reconciled_at_utc': overlay.get('generated_at'),
                    'source': overlay.get('source'),
                }
                try:
                    store.close()
                except Exception:
                    pass
            except Exception as _ov_err:
                report['overlay_error'] = str(_ov_err)
            report['success'] = True
            self.wfile.write(json.dumps(report, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({
                'success': False, 'read_only': True, 'reconciled': False,
                'error': str(e),
                'note': 'Reconciliation failed; no performance claims are available.',
            }).encode())


    def _handle_api_vei_status(self, params):
        self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
        try:
            from vindex.vei.service import get_vei_store
            store = get_vei_store()
            summary = store.summary()
            self.wfile.write(json.dumps({'success': True, 'shadow_mode': True, 'enabled': True, 'symbol': 'XAUUSD', 'summary': summary, 'note': 'VEI shadow mode: evaluates real setups but never places/modifies orders.'}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _handle_api_vei_decisions(self, params):
        self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
        try:
            from vindex.vei.service import get_vei_store
            store = get_vei_store()
            limit = int((params.get('limit', [20])[0] or 20))
            rows = store.list_decisions(limit=max(1, min(limit, 200)))
            self.wfile.write(json.dumps({'success': True, 'shadow_mode': True, 'count': len(rows), 'decisions': rows}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e), 'decisions': []}).encode())

    def _handle_api_vei_shadow_outcomes(self, params):
        self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
        try:
            from vindex.vei.service import get_vei_store
            store = get_vei_store()
            limit = int((params.get('limit', [50])[0] or 50))
            rows = store.list_outcomes(limit=max(1, min(limit, 500)))
            self.wfile.write(json.dumps({'success': True, 'shadow_mode': True, 'count': len(rows), 'outcomes': rows}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e), 'outcomes': []}).encode())

    def _handle_api_vei_summary(self, params):
        self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
        try:
            from vindex.vei.service import get_vei_store
            store = get_vei_store()
            summary = store.summary()
            decisions = store.list_decisions(limit=10)
            self.wfile.write(json.dumps({'success': True, 'shadow_mode': True, 'summary': summary, 'latest': decisions[:5]}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _handle_api_vei_worker_status(self, params):
        self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
        try:
            hb_path = Path.home()/'.vindex'/'vei_worker_heartbeat.json'
            pid_path = Path.home()/'.vindex'/'vei_worker.pid'
            hb = json.loads(hb_path.read_text(encoding='utf-8')) if hb_path.exists() else None
            pid = pid_path.read_text(encoding='utf-8').strip() if pid_path.exists() else None
            running = False
            if pid:
                try:
                    import subprocess; out=subprocess.check_output(['tasklist','/FI',f'PID eq {pid}'], text=True, errors='ignore')
                    running = str(pid) in out
                except Exception:
                    running = False
            self.wfile.write(json.dumps({'success':True,'running':running,'pid':int(pid) if pid and pid.isdigit() else pid,'heartbeat':hb}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success':False,'error':str(e)}).encode())

    def _handle_api_analysis_affordability(self, params):
        self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
        try:
            import MetaTrader5 as mt5
            from datetime import datetime, timezone
            import math
            if not mt5.terminal_info():
                mt5.initialize()
            ai = mt5.account_info(); si = mt5.symbol_info('XAUUSD'); tick = mt5.symbol_info_tick('XAUUSD')
            if not si or not ai or not tick:
                self.wfile.write(json.dumps({'success':False,'error':'mt5_unavailable'}).encode()); return
            RISK_PCT = 0.03
            balances = [float(ai.equity), 250.0, 300.0]
            stop_examples = [1.0,2.0,5.0,10.0]
            vol=si.volume_min; step=si.volume_step; ask=tick.ask; bid=tick.bid
            margin = mt5.order_calc_margin(mt5.ORDER_TYPE_BUY,'XAUUSD',vol,ask)
            profit_per_1usd = mt5.order_calc_profit(mt5.ORDER_TYPE_BUY,'XAUUSD',vol,ask,ask-1.0)
            def calc_for(balance, stop_dist):
                max_loss = balance*RISK_PCT
                loss_min = abs(profit_per_1usd)*stop_dist
                lots_by_risk = (max_loss/loss_min*vol) if loss_min>0 else 0
                lots_floor = math.floor(lots_by_risk/step)*step if step>0 else lots_by_risk
                return {'balance_equity':balance,'max_loss_usd':round(max_loss,2),'stop_distance_usd':stop_dist,'min_lot':vol,'min_lot_loss_at_stop':round(loss_min,2),'affordable':loss_min <= max_loss + 1e-9,'risk_lots_floored':lots_floor,'min_equity_required_for_min_lot':round(loss_min/RISK_PCT,2) if RISK_PCT else None}
            rows=[calc_for(b,sd) for b in balances for sd in stop_examples]
            out={'success':True,'timestamp_utc':datetime.now(timezone.utc).isoformat(),'account':{'login':ai.login,'server':ai.server,'balance':ai.balance,'equity':ai.equity,'margin_free':ai.margin_free,'currency':ai.currency,'trade_mode':ai.trade_mode},'symbol':{'symbol':si.name,'contract_size':si.trade_contract_size,'volume_min':si.volume_min,'volume_step':si.volume_step,'tick_size':si.trade_tick_size,'tick_value':si.trade_tick_value,'stops_level':getattr(si,'trade_stops_level',None),'freeze_level':getattr(si,'trade_freeze_level',None)},'tick':{'bid':tick.bid,'ask':tick.ask,'spread':(tick.ask-tick.bid),'time_utc':datetime.now(timezone.utc).isoformat()},'min_lot_margin_buy':margin,'profit_per_1usd_move_min_lot_buy':profit_per_1usd,'risk_pct':RISK_PCT,'scenarios':rows,'micro_lot_0_001':{'supported':si.volume_min<=0.001,'volume':0.001,'note':'Not supported by broker (min lot is 0.01)' if si.volume_min>0.001 else 'Supported'},'note':'Diagnostic only. No risk settings changed. No orders placed.'}
            self.wfile.write(json.dumps(out, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success':False,'error':str(e)}).encode())

    def _handle_api_vei_analyze_now(self, params):
        self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
        try:
            from vindex.vei.service import scan_shadow_opportunities
            from vindex.monitoring.runtime_snapshot import get_runtime_snapshot_service
            dm = None
            try:
                svc = get_runtime_snapshot_service()
                dm = getattr(svc, 'data_manager', None) or getattr(svc, '_data_manager', None)
            except Exception:
                dm = None
            # best-effort: try global market data engine
            if dm is None:
                try:
                    from vindex.monitoring.mt5_data_engine import get_mt5_data_engine
                    eng = get_mt5_data_engine()
                    dm = getattr(eng, 'data_manager', None)
                except Exception:
                    pass
            decisions = scan_shadow_opportunities(data_manager=dm, symbol='XAUUSD')
            self.wfile.write(json.dumps({'success': True, 'shadow_mode': True, 'no_orders': True, 'count': len(decisions), 'decisions': decisions}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e), 'decisions': []}).encode())

    def _handle_api_vei_options_status(self, params):
        self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
        try:
            from vindex.vei.adapters.alpaca_options import load_alpaca_credentials
            creds = load_alpaca_credentials()
            if not creds:
                from vindex.vei.adapters.options_intelligence import OptionsIntelligenceAdapter
                a = OptionsIntelligenceAdapter()
                self.wfile.write(json.dumps({'success': True, **a.get_live_snapshot('XAUUSD')}, default=str).encode())
                return
            self.wfile.write(json.dumps({'success':True,'availability':'CONFIGURED','provider':'alpaca','underlying':'GLD','proxy_label':'GLD_OPTIONS_PROXY','feed':'indicative','credentials_source':creds.source,'note':'GLD options are a proxy context for XAUUSD; not COMEX GC/direct XAUUSD positioning.','endpoint':'/v1beta1/options/snapshots/GLD'}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _handle_api_vei_options_snapshot(self, params):
        self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
        try:
            from vindex.vei.adapters.alpaca_options import load_alpaca_credentials, AlpacaOptionsClient, summarize_chain
            creds = load_alpaca_credentials()
            if not creds:
                self.wfile.write(json.dumps({'success':False,'availability':'UNAVAILABLE','reason':'No Alpaca credentials configured'}).encode()); return
            client = AlpacaOptionsClient(creds)
            res = client.fetch_chain('GLD', limit=1000, max_pages=2)
            summary = summarize_chain(res)
            # do not return credentials
            summary_out = {k:v for k,v in summary.items() if k != 'contracts'}
            summary_out['sample_contracts'] = summary['contracts'][:5]
            self.wfile.write(json.dumps({'success':True,'provider':'alpaca','proxy_label':'GLD_OPTIONS_PROXY','credentials_source':creds.source, **summary_out}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success':False,'error':str(e)[:300]}).encode())

    def _handle_api_vei_options_analytics(self, params):
        self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
        try:
            from vindex.vei.adapters.alpaca_options import load_alpaca_credentials, AlpacaOptionsClient, summarize_chain, compute_basic_analytics
            creds = load_alpaca_credentials()
            if not creds:
                self.wfile.write(json.dumps({'success':False,'availability':'UNAVAILABLE','reason':'No Alpaca credentials configured'}).encode()); return
            client = AlpacaOptionsClient(creds)
            res = client.fetch_chain('GLD', limit=1000, max_pages=2)
            summary = summarize_chain(res)
            analytics = compute_basic_analytics(summary)
            self.wfile.write(json.dumps({'success':True,'provider':'alpaca','proxy_label':'GLD_OPTIONS_PROXY','credentials_source':creds.source,'underlying':summary.get('underlying'),'fetched_at':summary.get('fetched_at'),'total_contracts':summary.get('total_contracts'),'with_greeks':summary.get('with_greeks'),'with_iv':summary.get('with_iv'),'analytics':analytics}, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success':False,'error':str(e)[:300]}).encode())

    def _handle_api_analysis_news(self, params):
        """GET /api/analysis/news - read-only market headlines/news intelligence (advisory)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from vindex.news.service import EconomicNewsService, DEFAULT_DB_PATH
            svc = EconomicNewsService(DEFAULT_DB_PATH)
            limit = int((params.get('limit', [50])[0] or 50))
            report = svc.get_news(limit=max(1, min(limit, 200)))
            self.wfile.write(json.dumps(report, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'advisory': True, 'data_status': 'ERROR', 'error': str(e), 'headlines': [], 'count': 0}).encode())

    def _handle_api_analysis_economic_calendar(self, params):
        """GET /api/analysis/economic_calendar - read-only economic calendar (advisory)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from vindex.news.service import EconomicNewsService, DEFAULT_DB_PATH
            svc = EconomicNewsService(DEFAULT_DB_PATH)
            limit = int((params.get('limit', [100])[0] or 100))
            report = svc.get_calendar(limit=max(1, min(limit, 300)))
            self.wfile.write(json.dumps(report, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'advisory': True, 'data_status': 'ERROR', 'error': str(e), 'events': [], 'count': 0}).encode())

    def _handle_api_analysis_event_risk(self, params):
        """GET /api/analysis/event_risk - read-only event-risk state (advisory, no execution changes)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from vindex.news.service import EconomicNewsService, DEFAULT_DB_PATH
            svc = EconomicNewsService(DEFAULT_DB_PATH)
            window = int((params.get('window_minutes', [120])[0] or 120))
            report = svc.get_event_risk(window_minutes=max(5, min(window, 24*60)))
            self.wfile.write(json.dumps(report, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'advisory': True, 'data_status': 'ERROR', 'state': 'NEWS_DATA_UNAVAILABLE', 'error': str(e), 'active_events': [], 'upcoming_events': []}).encode())
    def _handle_api_analysis_planned_overlay(self, params):
        """GET /api/analysis/planned_overlay - read-only planned TPS overlay (advisory, no execution)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            symbol = (params.get('symbol', ['XAUUSD'])[0] or 'XAUUSD').upper()
            svc = get_runtime_snapshot_service()
            m1 = svc.get_candles(symbol=symbol, timeframe='M1', count=260)
            m5 = svc.get_candles(symbol=symbol, timeframe='M5', count=120)
            tick = svc.get_tick() or {}
            td = tick.get('data') if isinstance(tick, dict) else {}
            tick_age = tick.get('data_age_seconds')
            if tick_age is None and isinstance(td, dict):
                tick_age = td.get('age_seconds')
            try:
                tick_age_f = float(tick_age) if tick_age is not None else None
            except Exception:
                tick_age_f = None
            if tick_age_f is None or tick_age_f < -30 or tick_age_f > 30:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'DATA_STALE', 'advisory': True, 'data_age_seconds': tick_age_f, 'note': 'Planning only. No orders placed.'}).encode()); return
            m1c = m1.get('candles') or []
            m5c = m5.get('candles') or []
            # drop likely forming last bars for closed-bar analysis
            if len(m1c) > 2: m1c = m1c[:-1]
            if len(m5c) > 2: m5c = m5c[:-1]
            if len(m1c) < 60 or len(m5c) < 55:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'INSUFFICIENT_DATA', 'advisory': True}).encode()); return
            from vindex.strategies.trend_pullback_scalp import TrendPullbackScalpStrategy
            from vindex.intelligence.indicators import atr, ema
            from vindex.models import Candle
            def _as_candles(rows, tf):
                out = []
                for c in rows:
                    try:
                        out.append(Candle(
                            symbol=symbol, timeframe=tf,
                            time=datetime.fromtimestamp(int(c['time']), tz=timezone.utc),
                            open=float(c['open']), high=float(c['high']),
                            low=float(c['low']), close=float(c['close']),
                            volume=float(c.get('volume', 0) or 0),
                        ))
                    except Exception:
                        continue
                return out
            m5_ctx = _as_candles(m5c, 'M5')
            if len(m5_ctx) < 55:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'INSUFFICIENT_DATA'}).encode()); return
            strat = TrendPullbackScalpStrategy()
            m5_closes=[c.close for c in m5_ctx]; m5_highs=[c.high for c in m5_ctx]; m5_lows=[c.low for c in m5_ctx]
            bias = strat.detect_bias(m5_closes, m5_highs, m5_lows)
            if not bias or bias.direction is None:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'NO_BIAS'}).encode()); return
            # find_trigger expects Candle objects ( .high/.low/.close ), not dicts.
            m1_ctx = _as_candles(m1c[-260:], 'M1')
            m1_closes=[c.close for c in m1_ctx]; m1_highs=[c.high for c in m1_ctx]; m1_lows=[c.low for c in m1_ctx]
            e20 = ema(m1_closes,20); atrv = atr(m1_highs,m1_lows,m1_closes,14)
            atr_m1 = float(atrv[-1]) if atrv and atrv[-1] is not None else 0.0
            if atr_m1 <= 0:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'DEAD_MARKET'}).encode()); return
            ok, trigger_type, _ = strat.find_trigger(m1_ctx, bias.direction, e20 or [], atr_m1)
            if not ok:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'NO_TRIGGER'}).encode()); return
            last = m1_ctx[-1]; ref = float(last.close)
            last5 = m1_ctx[-5:]
            spread = 0.30
            spread_source = 'fallback_default'
            try:
                if isinstance(td, dict) and td.get('spread') is not None:
                    spread = float(td.get('spread'))
                    spread_source = 'tick'
                elif isinstance(td, dict) and td.get('bid') is not None and td.get('ask') is not None:
                    spread = float(td.get('ask')) - float(td.get('bid'))
                    spread_source = 'bid_ask'
            except Exception:
                pass
            if bias.direction.value == 'BUY':
                swing=min(c.low for c in last5); sl=min(ref-1.2*atr_m1, swing)-spread
            else:
                swing=max(c.high for c in last5); sl=max(ref+1.2*atr_m1, swing)+spread
            rdist=abs(ref-sl)
            if rdist<=0:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'STOP_LEVEL_RISK'}).encode()); return
            # Real TPS: TP1 = max(1.0R, 3*total_cost), TP2 = 1.5R, runner trails (advisory display)
            slippage = 0.05
            total_cost = float(spread) + float(slippage)
            tp1_dist = max(1.0 * rdist, 3.0 * total_cost)
            tp1 = ref+tp1_dist if bias.direction.value=='BUY' else ref-tp1_dist
            tp2 = ref+1.5*rdist if bias.direction.value=='BUY' else ref-1.5*rdist
            try:
                from vindex.execution.normalizer import normalize_order_geometry
                from vindex.models import OrderRequest, Direction
                req = OrderRequest(symbol=symbol, direction=bias.direction, volume=0.01, action='market', stop_loss=sl, take_profit=tp1)
                norm = normalize_order_geometry(req, bid=ref-spread/2, ask=ref+spread/2, tick_size=0.01, digits=2, stops_level_points=0, freeze_level_points=0, point=0.01, spread=spread)
                if norm.ok and norm.request is not None:
                    sl=float(norm.request.stop_loss); tp1=float(norm.request.take_profit); rdist=abs(ref-sl)
                    tp2 = ref+1.5*rdist if bias.direction.value=='BUY' else ref-1.5*rdist
            except Exception:
                pass
            self.wfile.write(json.dumps({
                'valid': True, 'reason': 'OK', 'side': bias.direction.value,
                'entry': round(ref,2), 'sl': round(sl,2), 'tp1': round(tp1,2), 'tp2': round(tp2,2),
                'lot': 0.01, 'trigger': trigger_type, 'atr_m1': round(atr_m1,4),
                'tp1_rule':'max(1R,3*total_cost)','total_cost_price':round(total_cost,4),
                'spread': round(float(spread),4), 'spread_source': spread_source,
                'bias_reason': getattr(bias,'reason',''), 'm5_ema20': round(float(getattr(bias,'ema20',0)),4), 'm5_ema50': round(float(getattr(bias,'ema50',0)),4), 'm5_close': round(float(m5_closes[-1]),4),
                'data_age_seconds': tick_age_f,
                'advisory': True, 'note': 'Planning only. This tool never places orders.'
            }).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'valid': False, 'reason': 'ERROR', 'error': str(e)}).encode())
    def _handle_api_analysis_validate(self, params):
        """POST /api/analysis/validate - preflight validation of analysis entry plan (no execution)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from vindex.config.settings import load_settings, MAX_INITIAL_RISK_PCT
            settings = load_settings(self._settings_path() if self._settings_path().exists() else None)
            d = dict(params or {})
            symbol = str(d.get('symbol','XAUUSD')).upper()
            direction = str(d.get('bias', d.get('direction',''))).upper()
            entry = float(d.get('entry1', d.get('entry', 0)) or 0)
            sl = float(d.get('sl1', d.get('sl', 0)) or 0)
            tp1 = float(d.get('tp1', 0) or 0)
            volume = float(d.get('volume', 0.01) or 0.01)
            reasons = []; warnings = []

            if symbol != 'XAUUSD':
                reasons.append('Only XAUUSD is allowed.')
            if direction not in ('BUY','SELL'):
                reasons.append('Direction must be BUY or SELL.')
            if entry <= 0 or sl <= 0 or tp1 <= 0:
                reasons.append('Entry, SL, and TP1 are required.')
            if direction == 'BUY':
                if sl >= entry: reasons.append('BUY SL must be below entry.')
                if tp1 <= entry: reasons.append('BUY TP1 must be above entry.')
            if direction == 'SELL':
                if sl <= entry: reasons.append('SELL SL must be above entry.')
                if tp1 >= entry: reasons.append('SELL TP1 must be below entry.')

            risk_dist = abs(entry-sl)
            reward = abs(tp1-entry)
            rr = round(reward/risk_dist,2) if risk_dist>0 else None
            if risk_dist <= 0: reasons.append('SL distance is zero.')
            if rr is not None and rr < 0.5: warnings.append(f'Low RR {rr}R.')

            # account/risk preflight
            equity = None
            try:
                from vindex.monitoring.runtime_snapshot import get_runtime_snapshot_service
                snap = get_runtime_snapshot_service().get_health()
                acc = (snap.get('mt5') or {}).get('account') or {}
                equity = float(acc.get('equity') or acc.get('balance') or 0) or None
            except Exception:
                pass
            max_risk_pct = min(float(getattr(settings,'per_trade_risk_pct',1.0)), float(MAX_INITIAL_RISK_PCT))
            if equity and equity > 0:
                # rough XAUUSD risk estimate: $1 per 0.01 lot per $1 move (approx) - preflight only
                risk_usd_est = risk_dist * volume * 100
                risk_pct_est = (risk_usd_est / equity) * 100
                if risk_pct_est > max_risk_pct:
                    reasons.append(f'Estimated risk {risk_pct_est:.2f}% exceeds per-trade limit {max_risk_pct:.2f}%.')
                warnings.append(f'Preflight risk est: ${risk_usd_est:.2f} ({risk_pct_est:.2f}% of equity).')
            else:
                warnings.append('Equity unavailable; risk % preflight not fully verified.')

            approved = len(reasons) == 0
            self.wfile.write(json.dumps({
                'success': True, 'approved': approved,
                'reasons': reasons, 'warnings': warnings,
                'checks': {'symbol':'ok' if symbol=='XAUUSD' else 'fail','direction':'ok' if direction in ('BUY','SELL') else 'fail','sl_tp':'ok' if not any('SL' in r or 'TP1' in r or 'required' in r for r in reasons) else 'fail','risk':'ok' if not any('risk' in r.lower() for r in reasons) else 'fail'},
                'rr': rr, 'risk_distance': round(risk_dist,4),
                'note': 'Preflight validation only. No order executed. Full execution still requires VINDEX gateway/risk/data/idempotency checks.'
            }, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'approved': False, 'reasons': [str(e)], 'warnings': []}).encode())

    def _handle_api_session_current(self):
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            svc = self._get_session_service()
            data = svc.current()
            self.wfile.write(json.dumps(data, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'ok': False, 'error': str(e)}).encode())

    def _handle_api_session_memory(self):
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            svc = self._get_session_service()
            data = svc.list_memory(symbol='XAUUSD', limit=100)
            self.wfile.write(json.dumps(data, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'ok': False, 'error': str(e)}).encode())

    def _handle_api_market_symbols(self):
        """GET /api/market/symbols - authoritative runtime snapshot symbols."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            svc = get_runtime_snapshot_service()
            data = svc.get_symbols()
            self.wfile.write(json.dumps(data, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'status':'ERROR', 'error': str(e)}).encode())


    def _handle_api_system_health(self):
        """GET /api/system/health - System health of all components."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from vindex.monitoring.system_health import SystemHealthMonitor
            monitor = self._get_system_health_monitor()
            # Re-check all components
            monitor.check_all()
            data = monitor.get_overall_status()
            # TPS drift/build info
            try:
                import subprocess, os
                root = os.environ.get('VINDEX_BUNDLE_DIR') or os.environ.get('VINDEX_PROJECT_ROOT') or str(Path(__file__).resolve().parents[2])
                commit = ''
                try:
                    commit = subprocess.check_output(['git','rev-parse','--short','HEAD'], cwd=root, text=True, timeout=5, stderr=subprocess.DEVNULL).strip()
                except Exception:
                    pass
                tps_files = ['vindex/strategies/trend_pullback_scalp.py','vindex/execution/tps_exit_manager.py','vindex/execution/normalizer.py','vindex/autonomous/selector.py']
                mtimes = {}
                for f in tps_files:
                    fp = os.path.join(root, f)
                    if os.path.exists(fp):
                        mtimes[f] = os.path.getmtime(fp)
                data['tps_build'] = {'commit': commit, 'active_strategy': 'trend_pullback_scalp', 'file_mtimes': mtimes}
            except Exception:
                pass
            try:
                from vindex.narrator import get_narrator
                n=get_narrator()
                data['narrator'] = {'available': bool(n), 'db': str(getattr(n,'db_path','')) if n else ''}
                data['recovery_attempts'] = int(data.get('recovery_attempts', 0) or 0)
                data['autonomous_desired_state'] = (self._opportunity_store().bot_desired_state() if hasattr(self._opportunity_store(),'bot_desired_state') else 'UNKNOWN')
            except Exception:
                data['narrator'] = {'available': False}
            data['success'] = True
            self.wfile.write(json.dumps(data).encode())
        except Exception as e:
            data = {'success': False, 'error': str(e)}
            self.wfile.write(json.dumps(data).encode())

    def _handle_api_journal_decisions(self):
        """GET /api/journal/decisions - Strategy decision journal."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from vindex.monitoring.trade_journal import get_journal
            journal = get_journal()
            decisions = journal.get_decisions(limit=500)
            data = {'success': True, 'decisions': decisions, 'count': len(decisions)}
            self.wfile.write(json.dumps(data).encode())
        except Exception as e:
            data = {'success': False, 'error': str(e), 'decisions': []}
            self.wfile.write(json.dumps(data).encode())

    def _handle_api_journal_executions(self):
        """GET /api/journal/executions - Execution journal (orders, position changes)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from vindex.monitoring.trade_journal import get_journal
            journal = get_journal()
            executions = journal.get_executions(limit=500)
            data = {'success': True, 'executions': executions, 'count': len(executions)}
            self.wfile.write(json.dumps(data).encode())
        except Exception as e:
            data = {'success': False, 'error': str(e), 'executions': []}
            self.wfile.write(json.dumps(data).encode())

    def _handle_api_journal_system(self):
        """GET /api/journal/system - System event journal (disconnections, errors)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from vindex.monitoring.trade_journal import get_journal
            journal = get_journal()
            system_log = journal.get_system_log(limit=500)
            data = {'success': True, 'events': system_log, 'count': len(system_log)}
            self.wfile.write(json.dumps(data).encode())
        except Exception as e:
            data = {'success': False, 'error': str(e), 'events': []}
            self.wfile.write(json.dumps(data).encode())

    def _handle_api_journal_export(self):
        """GET /api/journal/export - Export journal to CSV."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from vindex.monitoring.trade_journal import get_journal
            journal = get_journal()
            journal_type = self.path.split('?')[1].split('=')[1] if '?' in self.path else 'decisions'
            csv_path = journal.export_to_csv(journal_type=journal_type)
            data = {'success': True, 'export_path': csv_path}
            self.wfile.write(json.dumps(data).encode())
        except Exception as e:
            data = {'success': False, 'error': str(e)}
            self.wfile.write(json.dumps(data).encode())

    # Helper methods for M15.24
    def _get_broker(self):
        """Get the broker adapter (creates new one if not available from integration)."""
        from vindex.brokers.mt5_broker import Mt5BrokerAdapter
        try:
            broker = Mt5BrokerAdapter()
            broker.initialize()
            return broker
        except Exception as e:
            # Return a disconnected broker as fallback
            return Mt5BrokerAdapter()

    def _get_account_monitor(self):
        """Get the account monitor singleton."""
        from vindex.monitoring.account_monitor import get_account_monitor
        return get_account_monitor(self._get_broker())

    def _get_history_adapter(self):
        """Get the MT5 history adapter."""
        broker = self._get_broker()
        from vindex.monitoring.mt5_history_adapter import create_history_adapter
        return create_history_adapter(broker)

    def _get_system_health_monitor(self):
        """Get or create the system health monitor."""
        from vindex.monitoring.system_health import SystemHealthMonitor
        # Reuse the same broker, account monitor, and history adapter
        broker = self._get_broker()
        account_monitor = self._get_account_monitor()
        history_adapter = self._get_history_adapter()

        # Get or create monitor
        global _system_health_monitor
        if _system_health_monitor is None:
            _system_health_monitor = SystemHealthMonitor(broker, account_monitor, history_adapter)

        return _system_health_monitor

    # ── POST endpoints ────────────────────────────────────────────────



    def _settings_path(self):
        return Path(__file__).resolve().parents[2] / 'vindex_settings.json'

    def _autonomous_disabled_flag(self):
        return Path(__file__).resolve().parents[2] / 'logs' / 'autonomous.disabled'

    def _bot_process_running(self):
        try:
            out = subprocess.check_output(['powershell','-NoProfile','-Command',
                "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Select-Object -ExpandProperty CommandLine"],
                text=True, errors='ignore', timeout=8)
            return 'vindex.main' in out
        except Exception:
            return False

    def _handle_api_get_risk_settings(self):
        try:
            from vindex.config.settings import load_settings, MAX_INITIAL_RISK_PCT, MAX_COMBINED_OPEN_RISK_PCT, MAX_DAILY_LOSS_PCT, MAX_WEEKLY_LOSS_PCT, MAX_MARGIN_ALLOCATION_PCT, MAX_SIMULTANEOUS_POSITIONS
            sp = self._settings_path()
            settings = load_settings(sp if sp.exists() else None)
            r = settings.risk
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'risk': {
                'max_initial_risk_pct': r.max_initial_risk_pct,
                'max_simultaneous_positions': r.max_simultaneous_positions,
                'max_combined_open_risk_pct': r.max_combined_open_risk_pct,
                'max_daily_loss_pct': r.max_daily_loss_pct,
                'max_weekly_loss_pct': r.max_weekly_loss_pct,
                'max_margin_allocation_pct': r.max_margin_allocation_pct,
            }, 'user': {
                'per_trade_risk_pct': getattr(settings,'per_trade_risk_pct',1.0),
                'daily_profit_target_usd': getattr(settings,'daily_profit_target_usd',0.0),
                'weekly_profit_target_usd': getattr(settings,'weekly_profit_target_usd',0.0),
                'monthly_profit_target_usd': getattr(settings,'monthly_profit_target_usd',0.0),
                'max_daily_drawdown_pct': getattr(settings,'max_daily_drawdown_pct',MAX_DAILY_LOSS_PCT),
                'max_weekly_drawdown_pct': getattr(settings,'max_weekly_drawdown_pct',MAX_WEEKLY_LOSS_PCT),
                'max_monthly_drawdown_pct': getattr(settings,'max_monthly_drawdown_pct',60.0),
            }, 'ceilings': {
                'max_initial_risk_pct': MAX_INITIAL_RISK_PCT,
                'max_simultaneous_positions': MAX_SIMULTANEOUS_POSITIONS,
                'max_combined_open_risk_pct': MAX_COMBINED_OPEN_RISK_PCT,
                'max_daily_loss_pct': MAX_DAILY_LOSS_PCT,
                'max_weekly_loss_pct': MAX_WEEKLY_LOSS_PCT,
                'max_margin_allocation_pct': MAX_MARGIN_ALLOCATION_PCT,
            }}).encode())
        except Exception as e:
            self.send_response(500); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _handle_api_set_risk_settings(self, params):
        try:
            from vindex.config.settings import RiskCeilings, load_settings, MAX_INITIAL_RISK_PCT, MAX_DAILY_LOSS_PCT, MAX_WEEKLY_LOSS_PCT
            sp = self._settings_path()
            settings = load_settings(sp if sp.exists() else None)
            data = dict(params or {})
            # risk ceiling keys
            allowed = {'max_initial_risk_pct','max_simultaneous_positions','max_combined_open_risk_pct','max_daily_loss_pct','max_weekly_loss_pct','max_margin_allocation_pct'}
            updates = {k: data[k] for k in allowed if k in data}
            cur = {
                'max_initial_risk_pct': settings.risk.max_initial_risk_pct,
                'max_simultaneous_positions': settings.risk.max_simultaneous_positions,
                'max_combined_open_risk_pct': settings.risk.max_combined_open_risk_pct,
                'max_daily_loss_pct': settings.risk.max_daily_loss_pct,
                'max_weekly_loss_pct': settings.risk.max_weekly_loss_pct,
                'max_margin_allocation_pct': settings.risk.max_margin_allocation_pct,
            }
            cur.update(updates)
            for k in ['max_initial_risk_pct','max_combined_open_risk_pct','max_daily_loss_pct','max_weekly_loss_pct','max_margin_allocation_pct']:
                cur[k] = float(cur[k])
            cur['max_simultaneous_positions'] = int(cur['max_simultaneous_positions'])
            rc = RiskCeilings(**cur)  # enforces hard ceilings
            # user settings (targets/limits) - clamp safely
            user = {
                'per_trade_risk_pct': max(0.01, min(float(data.get('per_trade_risk_pct', getattr(settings,'per_trade_risk_pct',1.0))), float(MAX_INITIAL_RISK_PCT))),
                'daily_profit_target_usd': max(0.0, float(data.get('daily_profit_target_usd', getattr(settings,'daily_profit_target_usd',0.0)))),
                'weekly_profit_target_usd': max(0.0, float(data.get('weekly_profit_target_usd', getattr(settings,'weekly_profit_target_usd',0.0)))),
                'monthly_profit_target_usd': max(0.0, float(data.get('monthly_profit_target_usd', getattr(settings,'monthly_profit_target_usd',0.0)))),
                'max_daily_drawdown_pct': max(0.1, min(float(data.get('max_daily_drawdown_pct', getattr(settings,'max_daily_drawdown_pct',MAX_DAILY_LOSS_PCT))), float(MAX_DAILY_LOSS_PCT))),
                'max_weekly_drawdown_pct': max(0.1, min(float(data.get('max_weekly_drawdown_pct', getattr(settings,'max_weekly_drawdown_pct',MAX_WEEKLY_LOSS_PCT))), float(MAX_WEEKLY_LOSS_PCT))),
                'max_monthly_drawdown_pct': max(0.1, min(float(data.get('max_monthly_drawdown_pct', getattr(settings,'max_monthly_drawdown_pct',60.0))), 100.0)),
            }
            # persist
            raw = {}
            if sp.exists():
                raw = json.loads(sp.read_text(encoding='utf-8'))
            raw['risk'] = {
                'max_initial_risk_pct': rc.max_initial_risk_pct,
                'max_simultaneous_positions': rc.max_simultaneous_positions,
                'max_combined_open_risk_pct': rc.max_combined_open_risk_pct,
                'max_daily_loss_pct': rc.max_daily_loss_pct,
                'max_weekly_loss_pct': rc.max_weekly_loss_pct,
                'max_margin_allocation_pct': rc.max_margin_allocation_pct,
            }
            raw.update(user)
            sp.write_text(json.dumps(raw, indent=2), encoding='utf-8')
            self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'risk': raw['risk'], 'user': user, 'note': 'Saved. Restart autonomous bot to apply to running process.'}).encode())
        except Exception as e:
            self.send_response(400); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _handle_api_bot_status(self):
        try:
            flag = self._autonomous_disabled_flag()
            running = self._bot_process_running()
            desired = 'RUNNING'
            paused_at = None
            try:
                store = self._opportunity_store()
                if store and hasattr(store,'bot_desired_state'):
                    desired = store.bot_desired_state()
                    paused_at = store.bot_state_get('paused_at')
            except Exception:
                desired = 'PAUSED' if flag.exists() else 'RUNNING'
            self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'running': running, 'disabled': flag.exists(), 'desired_state': desired, 'paused_at': paused_at}).encode())
        except Exception as e:
            self.send_response(500); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _handle_api_bot_control(self, params):
        try:
            action = str((params or {}).get('action','')).lower().strip()
            wd = Path(__file__).resolve().parents[2]
            flag = self._autonomous_disabled_flag()
            flag.parent.mkdir(parents=True, exist_ok=True)
            py = sys.executable
            store = None
            try: store = self._opportunity_store()
            except Exception: pass
            if action == 'stop':
                if store and hasattr(store,'bot_set_desired_state'):
                    store.bot_set_desired_state('PAUSED', updated_by='user', reason='user_pause')
                flag.write_text(f"stopped by user at {datetime.now(timezone.utc).isoformat()}", encoding='utf-8')
                subprocess.run(['powershell','-NoProfile','-Command',
                    "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match 'vindex\\.main' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"],
                    capture_output=True, text=True, timeout=15)
                msg = f'Bot paused by user at {datetime.now(timezone.utc).isoformat()}. It will stay PAUSED until you resume.'
            elif action == 'start':
                if store and hasattr(store,'bot_set_desired_state'):
                    store.bot_set_desired_state('RUNNING', updated_by='user', reason='user_resume')
                if flag.exists(): flag.unlink()
                if not self._bot_process_running():
                    log_dir = wd / 'logs'; log_dir.mkdir(parents=True, exist_ok=True)
                    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
                    alog = log_dir / f'autonomous_ui_{ts}.log'
                    aerr = log_dir / f'autonomous_ui_{ts}_err.log'
                    cflags = getattr(subprocess,'CREATE_NO_WINDOW',0) | getattr(subprocess,'DETACHED_PROCESS',0)
                    subprocess.Popen([py,'-m','vindex.main','run'], cwd=str(wd),
                                     stdout=open(alog,'a',encoding='utf-8'), stderr=open(aerr,'a',encoding='utf-8'),
                                     creationflags=cflags)
                msg = 'Bot set to RUNNING. It will start/resume automatically.'
            else:
                raise ValueError('action must be start or stop')
            desired = store.bot_desired_state() if store and hasattr(store,'bot_desired_state') else ('PAUSED' if flag.exists() else 'RUNNING')
            self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'message': msg, 'running': self._bot_process_running(), 'disabled': flag.exists(), 'desired_state': desired}).encode())
        except Exception as e:
            self.send_response(400); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _bot_heartbeat_path(self):
        return Path(__file__).resolve().parents[2] / 'logs' / 'heartbeat.json'

    def _bot_lock_path(self):
        return Path(__file__).resolve().parents[2] / 'logs' / 'vindex_autonomous.lock'

    def _read_heartbeat(self):
        hb = self._bot_heartbeat_path()
        if not hb.exists():
            return None
        try:
            import json as _j
            data = _j.loads(hb.read_text(encoding='utf-8'))
            ts = data.get('ts')
            age = None
            if ts:
                dt = datetime.fromisoformat(str(ts).replace('Z','+00:00'))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                age = (datetime.now(timezone.utc) - dt).total_seconds()
            data['age_seconds'] = age
            return data
        except Exception:
            return {'error': 'unreadable', 'age_seconds': None}

    def _process_cmdline(self, pid: int) -> str:
        try:
            out = subprocess.check_output(
                ['powershell','-NoProfile','-Command', f"(Get-CimInstance Win32_Process -Filter \"ProcessId={int(pid)}\").CommandLine"],
                text=True, errors='ignore', timeout=8
            )
            return (out or '').strip()
        except Exception:
            return ''

    def _pid_alive(self, pid: int) -> bool:
        try:
            out = subprocess.check_output(['powershell','-NoProfile','-Command', f"Get-Process -Id {int(pid)} -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id"], text=True, errors='ignore', timeout=8)
            return str(int(pid)) in (out or '')
        except Exception:
            return False

    def _is_vindex_autonomous_cmd(self, cmd: str) -> bool:
        c = (cmd or '').lower()
        return ('vindex.main' in c and 'run' in c)

    def _bot_process_running_detail(self):
        # returns (running, pids, cmds)
        try:
            out = subprocess.check_output(['powershell','-NoProfile','-Command',
                "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { \"$($_.ProcessId)|$($_.CommandLine)\" }"],
                text=True, errors='ignore', timeout=10)
            matches = []
            for line in (out or '').splitlines():
                line=line.strip()
                if not line or '|' not in line: continue
                pid_s, cmd = line.split('|',1)
                if self._is_vindex_autonomous_cmd(cmd):
                    try: pid=int(pid_s.strip())
                    except Exception: continue
                    matches.append({'pid': pid, 'cmd': cmd.strip()})
            return (len(matches)>0, matches)
        except Exception:
            return (False, [])

    def _bot_preflight(self):
        import json as _j
        wd = self._settings_path().resolve().parent
        checks = []
        hard_fail = False
        # settings
        try:
            from vindex.config.settings import load_settings
            sp = self._settings_path()
            settings = load_settings(sp if sp.exists() else None)
        except Exception as e:
            settings = None
            checks.append({'name':'settings', 'ok':False, 'hard':True, 'detail':f'Failed to load settings: {e}'})
            hard_fail = True

        trading_mode = str(getattr(settings, 'trading_mode', 'UNKNOWN')).upper() if settings else 'UNKNOWN'
        live_auth = bool(getattr(settings, 'live_authorized', False)) if settings else False
        symbol = str(getattr(settings, 'symbol', 'UNKNOWN')).upper() if settings else 'UNKNOWN'
        checks.append({'name':'trading_mode_demo', 'ok': trading_mode=='DEMO', 'hard':True, 'detail':f'trading_mode={trading_mode}'})
        checks.append({'name':'live_authorized_false', 'ok': (live_auth is False), 'hard':True, 'detail':f'live_authorized={live_auth}'})
        checks.append({'name':'symbol_xauusd', 'ok': symbol=='XAUUSD', 'hard':True, 'detail':f'symbol={symbol}'})
        if trading_mode != 'DEMO' or live_auth is not False or symbol != 'XAUUSD':
            hard_fail = True

        # emergency stop / disabled flag
        estop = wd / 'logs' / 'emergency_stop.json'
        disabled = self._autonomous_disabled_flag()
        estop_info = None
        if estop.exists():
            try: estop_info = _j.loads(estop.read_text(encoding='utf-8'))
            except Exception: estop_info = {'raw': estop.read_text(encoding='utf-8', errors='ignore')[:200]}
        checks.append({'name':'no_emergency_stop', 'ok': not estop.exists(), 'hard':True, 'detail':('present: '+str(estop_info)) if estop.exists() else 'no emergency_stop.json'})
        if estop.exists(): hard_fail = True
        disabled_info = None
        if disabled.exists():
            try:
                st = disabled.stat()
                disabled_info = {'path': str(disabled), 'mtime': datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(), 'content': disabled.read_text(encoding='utf-8', errors='ignore')[:200]}
            except Exception:
                disabled_info = {'path': str(disabled)}
        checks.append({'name':'no_autonomous_disabled', 'ok': not disabled.exists(), 'hard':False, 'detail':('present: '+_j.dumps(disabled_info)) if disabled.exists() else 'no autonomous.disabled'})
        # disabled flag is a soft block requiring confirmed clear action? task says show who/when and let user clear only through separate confirmed action; don't hard-fail start unless we treat as blocked - safer to hard-fail start until cleared
        if disabled.exists():
            hard_fail = True

        # MT5 connected and tick fresh.
        # RuntimeSnapshotService.get_health() exposes `market_data` (not `tick`)
        # and keeps account_type at the top level of `account`; the old code
        # read `tick`/`account.data`, so these hard checks failed even with a
        # healthy terminal. Accept both shapes for backward compatibility with
        # any older snapshot producers/tests.
        mt5_ok = False; mt5_detail = 'unknown'; account_type = None
        tick_age = None
        market_data = {}
        account_health = {}
        try:
            from vindex.monitoring.runtime_snapshot import get_runtime_snapshot_service
            svc = get_runtime_snapshot_service()
            h = svc.get_health()
            mt5_status = ((h.get('mt5') or {}).get('status')) if isinstance(h,dict) else None
            account_health = h.get('account') or {}
            acc_data = account_health.get('data') or {}
            account_type = str(
                account_health.get('account_type') or acc_data.get('account_type') or ''
            ).upper() or None
            market_data = h.get('market_data') or h.get('tick') or {}
            tick_age = market_data.get('data_age_seconds')
            if tick_age is None:
                # compute from timestamp
                tts = market_data.get('timestamp')
                if tts:
                    dt = datetime.fromisoformat(str(tts).replace('Z','+00:00'))
                    if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
                    tick_age = (datetime.now(timezone.utc)-dt).total_seconds()
            try:
                tick_age = float(tick_age) if tick_age is not None else None
            except (TypeError, ValueError):
                tick_age = None
            market_status = str(market_data.get('status') or '').upper()
            # Legacy fake snapshots omitted `status`; only enforce it when the
            # producer supplied one.
            market_ok = (market_status == 'CONNECTED') if market_status else True
            # Broker-offset rounding is to whole minutes, so a live tick can be
            # a few seconds "future" after normalization. Accept only a small
            # tolerance; real clock skew (minutes/hours) still fails.
            mt5_ok = (
                mt5_status == 'CONNECTED'
                and market_ok
                and tick_age is not None
                and -30.0 <= tick_age < 30.0
            )
            mt5_detail = (
                f'status={mt5_status}, market_status={market_status or None}, '
                f'tick_age_s={tick_age}, account_type={account_type}'
            )
        except Exception as e:
            mt5_ok = False; mt5_detail = f'error:{e}'
        checks.append({'name':'mt5_connected_tick_fresh', 'ok': bool(mt5_ok), 'hard':True, 'detail': mt5_detail})
        if not mt5_ok: hard_fail = True
        if account_type is not None:
            demo_ok = account_type == 'DEMO'
            checks.append({'name':'account_is_demo', 'ok': demo_ok, 'hard':True, 'detail':f'account_type={account_type}'})
            if not demo_ok: hard_fail = True
        else:
            checks.append({'name':'account_is_demo', 'ok': False, 'hard':True, 'detail':'account_type unknown'})
            hard_fail = True

        # Show the active risk ceilings so the UI and preflight cannot silently
        # disagree about what is actually enforced.
        try:
            risk = settings.risk
            checks.append({
                'name': 'risk_ceilings',
                'ok': True,
                'hard': False,
                'detail': (
                    f'initial={risk.max_initial_risk_pct}% combined={risk.max_combined_open_risk_pct}% '
                    f'daily={risk.max_daily_loss_pct}% weekly={risk.max_weekly_loss_pct}% '
                    f'max_positions={risk.max_simultaneous_positions}'
                ),
            })
        except Exception as e:
            checks.append({'name': 'risk_ceilings', 'ok': False, 'hard': False, 'detail': f'could not read: {e}'})

        # lock file
        lock_path = self._bot_lock_path()
        lock_info = {'path': str(lock_path), 'exists': lock_path.exists()}
        lock_ok = True
        lock_action = 'none'
        if lock_path.exists():
            try:
                pid_txt = lock_path.read_text(encoding='utf-8', errors='ignore').strip()
                lock_info['pid_text'] = pid_txt
                pid = int(pid_txt)
                alive = self._pid_alive(pid)
                cmd = self._process_cmdline(pid) if alive else ''
                lock_info['alive'] = alive
                lock_info['cmdline'] = cmd[:300]
                if alive and self._is_vindex_autonomous_cmd(cmd):
                    lock_ok = False
                    lock_action = 'already_running'
                    checks.append({'name':'lock_file', 'ok': False, 'hard':True, 'detail':f'alive vindex autonomous pid={pid}; already running'})
                    hard_fail = True
                else:
                    # stale or unrelated
                    lock_path.unlink(missing_ok=True)
                    lock_action = 'stale_deleted'
                    checks.append({'name':'lock_file', 'ok': True, 'hard':False, 'detail':f'stale lock removed (pid={pid}, alive={alive}, unrelated_or_dead)'})
            except Exception as e:
                lock_ok = False
                lock_action = 'error'
                checks.append({'name':'lock_file', 'ok': False, 'hard':True, 'detail':f'lock unreadable/error: {e}'})
                hard_fail = True
        else:
            checks.append({'name':'lock_file', 'ok': True, 'hard':False, 'detail':'no lock file'})

        # db path
        db_path = str(getattr(settings, 'db_path', '') or '')
        dbp = Path(db_path) if db_path else None
        db_exists = bool(dbp and dbp.exists())
        db_size = dbp.stat().st_size if db_exists else None
        checks.append({'name':'db_path', 'ok': True, 'hard':False, 'detail':f'db_path={db_path} exists={db_exists} size={db_size}'})

        # Min-lot risk and margin feasibility. Unknown values are treated as a
        # hard block: the bot must never start without a verified risk figure.
        min_lot_detail = 'not computed'
        try:
            from vindex.brokers.mt5_broker import Mt5BrokerAdapter
            from vindex.risk import RiskEngine
            from vindex.models import Direction
            broker = Mt5BrokerAdapter()
            caps = broker.discover(symbol='XAUUSD')
            spec = (caps.specs.get('XAUUSD') if hasattr(caps,'specs') else None) or getattr(caps,'instrument',None)
            acct = caps.account
            risk_engine = RiskEngine(settings, broker)
            # Typical stop from recent M5 ATR (1.2*ATR14). Prefer the runtime
            # snapshot (already fresh/read-only); fall back to the broker API.
            bars = []
            try:
                snap_svc = get_runtime_snapshot_service()
                snap_candles = snap_svc.get_candles(symbol='XAUUSD', timeframe='M5', count=60)
                bars = snap_candles.get('candles') or []
            except Exception:
                bars = []
            if not bars:
                try:
                    bars = broker.get_historical('XAUUSD', 'M5', 60)
                except Exception:
                    bars = []
            typical_stop = None
            if bars and len(bars) >= 15:
                def _ohlc(bar, key):
                    return float(bar.get(key) if isinstance(bar, dict) else getattr(bar, key))
                highs=[_ohlc(b,'high') for b in bars]
                lows=[_ohlc(b,'low') for b in bars]
                closes=[_ohlc(b,'close') for b in bars]
                trs=[]
                for i in range(1,len(bars)):
                    tr=max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1]))
                    trs.append(tr)
                atr14=sum(trs[-14:])/14 if len(trs)>=14 else (sum(trs)/len(trs) if trs else None)
                if atr14 and atr14>0:
                    typical_stop = 1.2*atr14
                    stop_note = f'typical stop={typical_stop:.4f} (1.2*ATR14 M5)'
                else:
                    stop_note = 'M5 ATR could not be computed'
            else:
                stop_note = 'M5 candles unavailable'
            min_vol = float(getattr(spec,'min_volume',0.0) or 0.0)
            # Prefer the already-fresh health tick; fall back to the broker API.
            entry = float(market_data.get('ask') or market_data.get('bid') or 0.0)
            if entry <= 0:
                try:
                    tick = broker.get_current_tick('XAUUSD')
                    entry = float(getattr(tick,'ask',0.0) or 0.0)
                except Exception:
                    entry = 0.0
            min_lot_risk = None
            margin_usd = None
            if typical_stop and typical_stop > 0 and entry > 0 and min_vol > 0:
                sl = entry - typical_stop
                min_lot_risk = risk_engine.calculate_position_risk_usd('XAUUSD', entry, sl, min_vol, Direction.BUY)
                try:
                    margin_usd = risk_engine.calculate_margin_usd('XAUUSD', min_vol, entry, Direction.BUY)
                except Exception:
                    margin_usd = None
            if min_lot_risk is not None and min_lot_risk > 0:
                cap = float(acct.equity) * float(settings.risk.max_initial_risk_pct) / 100.0
                will_skip = bool(min_lot_risk > cap + 1e-9)
                free_margin = float(getattr(acct, 'free_margin', 0.0) or 0.0)
                margin_ok = (margin_usd is None) or (margin_usd <= free_margin + 1e-9)
                ok = (not will_skip) and margin_ok
                min_lot_detail = (
                    f'min_vol={min_vol} entry={entry} {stop_note} min_lot_risk={min_lot_risk:.4f} '
                    f'initial_risk_cap={cap:.4f} ({settings.risk.max_initial_risk_pct}%) equity={acct.equity} '
                    f'margin={margin_usd} free_margin={free_margin} will_skip_MIN_LOT_EXCEEDS_RISK={will_skip}'
                )
                checks.append({'name':'min_lot_risk', 'ok': ok, 'hard': (not ok), 'detail': min_lot_detail})
                if not ok:
                    hard_fail = True
            else:
                min_lot_detail = (
                    f'min_vol={min_vol} entry={entry} {stop_note}: min-lot risk cannot be verified; '
                    'Run is blocked until a live M5 ATR and tick are available.'
                )
                checks.append({'name':'min_lot_risk', 'ok': False, 'hard': True, 'detail': min_lot_detail})
                hard_fail = True
        except Exception as e:
            checks.append({'name':'min_lot_risk', 'ok': False, 'hard':True, 'detail':f'could not verify min-lot risk: {e}'})
            hard_fail = True

        # alive process
        running, procs = self._bot_process_running_detail()
        checks.append({'name':'autonomous_process', 'ok': True, 'hard':False, 'detail':f'running={running} pids={[p["pid"] for p in procs]}'})

        hb = self._read_heartbeat()
        hb_age = hb.get('age_seconds') if isinstance(hb, dict) else None
        return {
            'ok': (not hard_fail),
            'hard_fail': hard_fail,
            'checks': checks,
            'lock_action': lock_action,
            'db_path': db_path,
            'db_exists': db_exists,
            'db_size': db_size,
            'heartbeat': hb,
            'heartbeat_age_seconds': hb_age,
            'running': running,
            'processes': procs,
        }

    def _handle_api_bot_preflight(self):
        try:
            result = self._bot_preflight()
            self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'preflight': result}).encode())
        except Exception as e:
            self.send_response(500); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _tail_file(self, path: Path, lines: int = 30) -> str:
        try:
            if not path.exists(): return ''
            data = path.read_text(encoding='utf-8', errors='ignore').splitlines()
            return '\n'.join(data[-max(1,lines):])
        except Exception:
            return ''

    def _spawn_autonomous(self):
        wd = self._settings_path().resolve().parent
        py = sys.executable
        log_dir = wd / 'logs'; log_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        alog = log_dir / f'autonomous_{ts}.log'
        aerr = log_dir / f'autonomous_{ts}_err.log'
        # same file for stdout+stderr is easier to tail
        out_f = open(alog, 'a', encoding='utf-8')
        err_f = open(aerr, 'a', encoding='utf-8')
        cflags = 0
        cflags |= getattr(subprocess, 'DETACHED_PROCESS', 0x00000008)
        cflags |= getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0x00000200)
        proc = subprocess.Popen([py,'-m','vindex.main','run','--mode','demo','--symbol','XAUUSD'], cwd=str(wd), stdout=out_f, stderr=err_f, creationflags=cflags, close_fds=True)
        return proc, alog, aerr

    def _handle_api_bot_run(self, params):
        try:
            pre = self._bot_preflight()
            if pre.get('hard_fail'):
                self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
                self.wfile.write(json.dumps({'success': False, 'refused': True, 'preflight': pre, 'error':'Preflight failed - fix hard checks before starting'}).encode())
                return
            store = None
            try: store = self._opportunity_store()
            except Exception: pass
            if store and hasattr(store,'bot_set_desired_state'):
                store.bot_set_desired_state('RUNNING', updated_by='user', reason='ui_run')
            flag = self._autonomous_disabled_flag()
            if flag.exists():
                # only clear if preflight already passed and this is explicit run; preflight hard-fails on disabled. so should not happen
                pass
            running, procs = self._bot_process_running_detail()
            if running:
                self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
                self.wfile.write(json.dumps({'success': True, 'already_running': True, 'processes': procs, 'preflight': pre}).encode())
                return
            proc, alog, aerr = self._spawn_autonomous()
            # wait up to 20s for fresh heartbeat
            deadline = time.time() + 20
            hb = None
            while time.time() < deadline:
                time.sleep(1)
                hb = self._read_heartbeat()
                age = hb.get('age_seconds') if isinstance(hb, dict) else None
                if age is not None and age < 15:
                    break
            hb = self._read_heartbeat()
            age = hb.get('age_seconds') if isinstance(hb, dict) else None
            started = age is not None and age < 15
            first_reason = None
            try:
                s2 = self._opportunity_store()
                if s2 and hasattr(s2, 'decision_ledger_recent'):
                    rows = s2.decision_ledger_recent(limit=5, symbol='XAUUSD')
                    if rows:
                        first_reason = rows[0].get('reason_code')
            except Exception:
                pass
            tail = ''
            if not started:
                tail = self._tail_file(alog, 30)
                if not tail.strip():
                    tail = self._tail_file(aerr, 30)
            self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': started, 'started': started, 'pid': proc.pid, 'stdout_log': str(alog), 'stderr_log': str(aerr), 'heartbeat': hb, 'heartbeat_age_seconds': age, 'first_ledger_reason': first_reason, 'log_tail': tail, 'preflight': pre}).encode())
        except Exception as e:
            self.send_response(500); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _handle_api_bot_pause(self, params):
        try:
            store = None
            try: store = self._opportunity_store()
            except Exception: pass
            if store and hasattr(store,'bot_set_desired_state'):
                store.bot_set_desired_state('PAUSED', updated_by='user', reason='ui_pause')
            flag = self._autonomous_disabled_flag()
            flag.parent.mkdir(parents=True, exist_ok=True)
            flag.write_text(f"paused by user at {datetime.now(timezone.utc).isoformat()}", encoding='utf-8')
            self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'desired_state': 'PAUSED', 'message': 'Bot paused. No new entries; open trades may still be managed by a running loop. Use Stop process only when 0 positions are open or you accept unmanaged open trades.'}).encode())
        except Exception as e:
            self.send_response(500); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _handle_api_bot_stop_process(self, params):
        try:
            force = bool((params or {}).get('force', False))
            open_positions = 0
            try:
                from vindex.monitoring.runtime_snapshot import get_runtime_snapshot_service
                h = get_runtime_snapshot_service().get_health()
                pos = h.get('positions') or {}
                open_positions = int(pos.get('count') or 0)
            except Exception:
                open_positions = -1
            if open_positions != 0 and not force:
                if open_positions > 0:
                    warning = f'{open_positions} open position(s). Stopping the process may leave them unmanaged. Re-send with force=true only if you accept this.'
                else:
                    warning = 'Open positions could not be verified. Stopping the process may leave unmanaged positions. Re-send with force=true only if you accept this.'
                self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
                self.wfile.write(json.dumps({'success': False, 'blocked': True, 'open_positions': open_positions, 'warning': warning}).encode())
                return
            store = None
            try: store = self._opportunity_store()
            except Exception: pass
            if store and hasattr(store,'bot_set_desired_state'):
                store.bot_set_desired_state('PAUSED', updated_by='user', reason='ui_stop_process')
            flag = self._autonomous_disabled_flag(); flag.parent.mkdir(parents=True, exist_ok=True)
            flag.write_text(f"stopped by user at {datetime.now(timezone.utc).isoformat()}", encoding='utf-8')
            subprocess.run(['powershell','-NoProfile','-Command',
                "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match 'vindex\\.main.*run' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"],
                capture_output=True, text=True, timeout=20)
            self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'desired_state': 'PAUSED', 'open_positions': open_positions, 'message': 'Stop process requested. Desired state PAUSED.'}).encode())
        except Exception as e:
            self.send_response(500); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

    def _handle_api_system_recover(self, params):
        actions = []
        ok = True
        try:
            wd = Path(__file__).resolve().parents[2]
            py = sys.executable
            # 1) Ensure WS server (8098) is listening
            try:
                import socket
                s=socket.socket(); s.settimeout(0.5)
                ws_up = s.connect_ex(('127.0.0.1',8098)) == 0
                s.close()
            except Exception:
                ws_up = False
            if not ws_up:
                try:
                    log_dir = wd / 'logs'; log_dir.mkdir(parents=True, exist_ok=True)
                    cflags = getattr(subprocess,'CREATE_NO_WINDOW',0) | getattr(subprocess,'DETACHED_PROCESS',0)
                    subprocess.Popen([py,'vindex/monitoring/ws_server_standalone.py'], cwd=str(wd),
                                     stdout=open(log_dir/'ws_8098.log','a',encoding='utf-8'),
                                     stderr=open(log_dir/'ws_8098_err.log','a',encoding='utf-8'),
                                     creationflags=cflags)
                    actions.append('ws_8098_started')
                except Exception as e:
                    actions.append(f'ws_8098_start_failed:{e}')
                    ok = False
            else:
                actions.append('ws_8098_ok')

            # 2) Ensure bot is running if desired RUNNING
            desired = 'RUNNING'
            store = None
            try:
                store = self._opportunity_store()
                if store and hasattr(store,'bot_desired_state'):
                    desired = store.bot_desired_state()
            except Exception:
                pass
            running = self._bot_process_running()
            if desired == 'RUNNING' and not running:
                try:
                    if store and hasattr(store,'bot_set_desired_state'):
                        store.bot_set_desired_state('RUNNING', updated_by='system', reason='health_recover')
                    flag = self._autonomous_disabled_flag()
                    if flag.exists(): flag.unlink()
                    log_dir = wd / 'logs'; log_dir.mkdir(parents=True, exist_ok=True)
                    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
                    cflags = getattr(subprocess,'CREATE_NO_WINDOW',0) | getattr(subprocess,'DETACHED_PROCESS',0)
                    subprocess.Popen([py,'-m','vindex.main','run'], cwd=str(wd),
                                     stdout=open(log_dir/f'autonomous_recover_{ts}.log','a',encoding='utf-8'),
                                     stderr=open(log_dir/f'autonomous_recover_{ts}_err.log','a',encoding='utf-8'),
                                     creationflags=cflags)
                    actions.append('bot_started')
                except Exception as e:
                    actions.append(f'bot_start_failed:{e}')
                    ok = False
            else:
                actions.append(f'bot_ok:{desired}:{running}')

            # 3) Check MT5 connection (read-only)
            try:
                from vindex.monitoring.runtime_snapshot import get_runtime_snapshot_service
                h = get_runtime_snapshot_service().get_health()
                mt5s = (h.get('mt5') or {}).get('status') if isinstance(h, dict) else None
                actions.append(f'mt5:{mt5s}')
            except Exception as e:
                actions.append(f'mt5_check_failed:{e}')

            self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': ok, 'message': '; '.join(actions), 'actions': actions}).encode())
        except Exception as e:
            self.send_response(500); self.send_header('Content-type','application/json'); self.end_headers()
            self.wfile.write(json.dumps({'success': False, 'error': str(e), 'actions': actions}).encode())

    def do_POST(self) -> None:
        global integration, performance  # MUST be first - before any use of integration/performance

        parsed = self.path.split('?')[0] if '?' in self.path else self.path
        content_len = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_len).decode('utf-8') if content_len else ''
        try:
            params = json.loads(post_data) if post_data else {}
        except Exception:
            params = {}

        if parsed == '/api/chat':
            self._handle_api_chat(params)
            return

        if parsed == '/api/trading/live-enable':
            self._handle_trading_live_enable(params)
            return
        if parsed == '/api/trading/live-disable':
            self._handle_trading_live_disable(params)
            return

        if parsed == '/api/play':

            action = params.get('action', '')

            if action == 'play':
                if integration:
                    integration.play()
                set_playback_state('playing')
            elif action == 'pause':
                if integration:
                    integration.pause()
                set_playback_state('paused')
            elif action == 'stop':
                if integration:
                    integration.stop()
                set_playback_state('stopped')
            elif action == 'step_forward':
                if integration:
                    # Process one tick manually
                    idx = min(integration.current_index + 1, integration.total_candles - 1)
                    result = integration.process_tick(idx)
                    # Send back result
                    self.send_response(200)
                    self.send_header('Content-type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps({
                        'success': True,
                        'index': idx,
                        'decision': result.decision.decision if result.decision else 'WAIT',
                        'state': result.state.value,
                    }).encode())
                    return
            elif action == 'set_speed':
                speed_name = params.get('speed', '1x')
                try:
                    speed_map = {
                        '1x': PlaybackSpeed.X1,
                        '2x': PlaybackSpeed.X2,
                        '5x': PlaybackSpeed.X5,
                        '10x': PlaybackSpeed.X10,
                        '20x': PlaybackSpeed.X20,
                        '50x': PlaybackSpeed.X50,
                    }
                    speed = speed_map.get(speed_name, PlaybackSpeed.X1)
                    if integration:
                        integration.set_speed(speed)
                    self.wfile.write(json.dumps({'success': True, 'speed': speed_name}).encode())
                except Exception as e:
                    self.wfile.write(json.dumps({'success': False, 'error': str(e)}).encode())

        elif parsed == '/api/reset':
            integration = initialise_integration()
            performance = PerformanceTracker(initial_balance=config.initial_balance)
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'message': 'Integration reset'}).encode())

        elif parsed == '/api/analysis/validate':
            self._handle_api_analysis_validate(params)
        elif parsed == '/api/analysis/planned_overlay':
            self._handle_api_analysis_planned_overlay(params)
        elif parsed == '/api/analysis/news':
            self._handle_api_analysis_news(params)
        elif parsed == '/api/analysis/economic_calendar':
            self._handle_api_analysis_economic_calendar(params)
        elif parsed == '/api/analysis/event_risk':
            self._handle_api_analysis_event_risk(params)


        elif parsed == '/api/settings/risk':
            self._handle_api_set_risk_settings(params)

        elif parsed == '/api/bot/control':
            self._handle_api_bot_control(params)
        elif parsed == '/api/bot/preflight':
            self._handle_api_bot_preflight()
        elif parsed == '/api/bot/run':
            self._handle_api_bot_run(params)
        elif parsed == '/api/bot/pause':
            self._handle_api_bot_pause(params)
        elif parsed == '/api/bot/stop-process':
            self._handle_api_bot_stop_process(params)

        elif parsed == '/api/system/recover':
            self._handle_api_system_recover(params)

        elif parsed == '/api/step':
            if integration:
                # Process one tick manually
                idx = min(integration.current_index + 1, len(integration.candles) - 1 if integration.candles else 0)
                result = integration.process_tick(idx)
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    'success': True,
                    'index': idx,
                    'decision': result.decision.decision if result.decision else 'WAIT',
                    'state': result.state.value,
                }).encode())
            else:
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'success': False, 'error': 'not_initialised'}).encode())

        else:
            self.send_response(404)
            self.end_headers()

    # ── Helper: set playback state UI ──────────────────────────────────

    def set_playback_state(self, state: str) -> None:
        """Update the playback state (called from handler, affects UI via JS)."""
        # This would be handled by the JS frontend polling /api/state
        # This method exists for symmetry with the thread-based approach
        pass


    def _send_json(self, payload, status=200):
        try:
            body = json.dumps(payload, default=str).encode('utf-8')
        except Exception:
            body = json.dumps({'ok': False, 'error': 'serialization_error'}).encode('utf-8')
            status = 500
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _trading_account_snapshot(self):
        account = {}
        mt5_connected = False
        try:
            import MetaTrader5 as mt5
            # Do NOT shutdown MT5 here; server/engine may own the session.
            ai = mt5.account_info()
            ti = mt5.terminal_info()
            if ai is not None:
                trade_mode = int(getattr(ai, 'trade_mode', -1))
                account = {
                    'login': str(getattr(ai, 'login', '')),
                    'trade_mode': trade_mode,
                    'account_mode': {0:'DEMO',1:'CONTEST',2:'LIVE'}.get(trade_mode,'UNKNOWN'),
                    'broker': str(getattr(ai, 'company', '') or ''),
                    'server': str(getattr(ai, 'server', '') or ''),
                    'currency': str(getattr(ai, 'currency', '') or ''),
                }
            mt5_connected = bool(getattr(ti, 'connected', False)) if ti is not None else ai is not None
        except Exception:
            account = {}
            mt5_connected = False
        return account, mt5_connected

    def _handle_trading_live_status(self):
        try:
            from vindex.config import load_settings
            from vindex.config.live_trading import get_live_trading_status
            sp = self._settings_path() if hasattr(self, '_settings_path') else Path(__file__).resolve().parents[2] / 'vindex_settings.json'
            settings = load_settings(sp if sp.exists() else None)
            account, mt5_connected = self._trading_account_snapshot()
            status = get_live_trading_status(settings=settings, account=account, mt5_connected=mt5_connected, bot_running=False)
            # explicit safety
            if str(status.get('account_mode','')).upper() != 'LIVE':
                status['live_authorized'] = False
                status['execution_allowed'] = False
            self._send_json(status)
        except Exception as e:
            self._send_json({'ok': False, 'error': str(e), 'live_authorized': False, 'execution_allowed': False, 'activation_blockers':['STATUS_ERROR']}, status=500)

    def _handle_trading_live_enable(self, params):
        try:
            ok, err, _origin_ok = self._admin_auth_ok()
            if not ok:
                self._send_json({'ok': False, 'error': err, 'live_authorized': False, 'activation_blockers':[err]}, status=403)
                return
            from vindex.config import load_settings
            from vindex.config.live_trading import enable_live_trading
            sp = self._settings_path() if hasattr(self, '_settings_path') else Path(__file__).resolve().parents[2] / 'vindex_settings.json'
            settings = load_settings(sp if sp.exists() else None)
            account, mt5_connected = self._trading_account_snapshot()
            confirm = str((params or {}).get('confirm',''))
            result = enable_live_trading(settings=settings, account=account, mt5_connected=mt5_connected, actor='admin', confirm=confirm)
            code = 200 if result.get('ok') else 403
            self._send_json(result, status=code)
        except Exception as e:
            self._send_json({'ok': False, 'error': str(e), 'live_authorized': False, 'activation_blockers':['ENABLE_ERROR']}, status=500)

    def _admin_auth_ok(self):
        import os, hmac
        token = os.environ.get('VINDEX_ADMIN_TOKEN','')
        supplied = self.headers.get('X-Vindex-Admin-Token','')
        origin = (self.headers.get('Origin') or '').lower()
        host = (self.headers.get('Host') or '').lower()
        # CSRF/origin: allow same-host localhost origins only for local UI; require token for state changes.
        origin_ok = (origin == '' ) or origin.startswith('http://localhost') or origin.startswith('http://127.0.0.1') or origin.startswith('https://' + host)
        if not token:
            return False, 'ADMIN_AUTH_NOT_CONFIGURED', origin_ok
        if not supplied or not hmac.compare_digest(supplied, token):
            return False, 'ADMIN_AUTH_REQUIRED', origin_ok
        if not origin_ok:
            return False, 'ORIGIN_REJECTED', origin_ok
        return True, None, origin_ok

    def _handle_trading_live_disable(self, params):
        try:
            ok, err, _origin_ok = self._admin_auth_ok()
            if not ok:
                self._send_json({'ok': False, 'error': err, 'live_authorized': False}, status=403)
                return
            from vindex.config import load_settings
            from vindex.config.live_trading import disable_live_trading
            sp = self._settings_path() if hasattr(self, '_settings_path') else Path(__file__).resolve().parents[2] / 'vindex_settings.json'
            settings = load_settings(sp if sp.exists() else None)
            account, mt5_connected = self._trading_account_snapshot()
            result = disable_live_trading(settings=settings, account=account, mt5_connected=mt5_connected, actor='admin', reason='manual_disable')
            self._send_json(result, status=200)
        except Exception as e:
            self._send_json({'ok': False, 'error': str(e)}, status=500)


# ── Server control ────────────────────────────────────────────────────────

def set_playback_state(state: str) -> None:
    """Set the playback state from API handlers."""
    global server_running
    server_running = state != 'stopped'


def run_server(port: int = 8080) -> None:
    """Start the HTTP server for the visual backtester."""
    global server_running, integration, performance

    # Initialise once at server start
    integration = initialise_integration()
    performance = PerformanceTracker(initial_balance=config.initial_balance)
    
    # Start MT5 Data Engine and WebSocket server (M15.25.5)
    _initialize_data_engine()
    # WebSocket server now runs as standalone process (M15.25.5)
    # See: vindex\monitoring\ws_server_standalone.py
    print("WebSocket server will be started separately on port 8098")

    server_running = True

    server_address = ('', port)
    httpd = ThreadingHTTPServer(server_address, VisualBacktestHandler)
    httpd.daemon_threads = True

    print(f'\n=== Vindex Trader Visual Backtester ===')
    print(f'Server running at http://localhost:{port}/')
    print(f'')
    print(f'Features:')
    print(f'  • Candlestick chart (TradingView Lightweight Charts)')
    print(f'  • PLAY / PAUSE / STOP controls')
    print(f'  • Speed: 1x, 2x, 5x, 10x, 20x, 50x')
    print(f'  • M1 / M5 / M15 timeframe selection')
    print(f'  • Performance metrics panel')
    print(f'  • Decision log')
    print(f'  • Open position display')
    print(f'  • Market regime info')
    print(f'')
    print(f'  API endpoints:')
    print(f'    GET  /              - HTML interface')
    print(f'    GET  /api/health    - Health check')
    print(f'    GET  /api/state     - Current state')
    print(f'    GET  /api/candles   - Candle data')
    print(f'    GET  /api/decision  - Strategy decision')
    print(f'    GET  /api/performance - Performance metrics')
    print(f'    GET  /api/regime    - Market regime')
    print(f'    GET  /api/position  - Open position')
    print(f'    POST /api/play      - Play/Pause/Stop')
    print(f'    POST /api/step      - Step forward one candle')
    print(f'    POST /api/set_speed - Change playback speed')
    print(f'    POST /api/reset     - Reset integration')
    print(f'')
    print(f'  Press Ctrl+C to stop the server')
    print()

    try:
        while server_running:
            httpd.handle_request()
    except KeyboardInterrupt:
        print('\nStopping visual backtester server...')
        server_running = False
        httpd.server_close()
        if integration:
            integration.stop()


# ── Entry point ──────────────────────────────────────────────────────────

if __name__ == '__main__':
    import sys
    port = 8080
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print('Invalid port number; using default 8080')
            port = 8080
    run_server(port)
