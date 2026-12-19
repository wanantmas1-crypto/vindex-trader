from pathlib import Path
p=Path('vindex/visual_backtest/server.py')
s=p.read_text(encoding='utf-8')
changes=0

# route
old_route='''        elif parsed == '/api/analysis/validate':
            self._handle_api_analysis_validate()'''
new_route='''        elif parsed == '/api/analysis/validate':
            self._handle_api_analysis_validate()
        elif parsed == '/api/analysis/planned_overlay':
            self._handle_api_analysis_planned_overlay()'''
if old_route in s:
    s=s.replace(old_route,new_route); changes+=1

handler=r'''
    def _handle_api_analysis_planned_overlay(self):
        """GET /api/analysis/planned_overlay - read-only planned TPS overlay (advisory, no execution)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            symbol = (qs.get('symbol', ['XAUUSD'])[0] or 'XAUUSD').upper()
            svc = get_runtime_snapshot_service()
            m1 = svc.get_candles(symbol=symbol, timeframe='M1', count=260)
            m5 = svc.get_candles(symbol=symbol, timeframe='M5', count=120)
            m1c = m1.get('candles') or []
            m5c = m5.get('candles') or []
            if len(m1c) < 60 or len(m5c) < 55:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'INSUFFICIENT_DATA'}).encode()); return
            from vindex.strategies.trend_pullback_scalp import TrendPullbackScalpStrategy
            from vindex.intelligence.indicators import atr, ema
            strat = TrendPullbackScalpStrategy()
            m5_closes=[float(c['close']) for c in m5c]; m5_highs=[float(c['high']) for c in m5c]; m5_lows=[float(c['low']) for c in m5c]
            bias = strat.detect_bias(m5_closes, m5_highs, m5_lows)
            if not bias or bias.direction is None:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'NO_BIAS'}).encode()); return
            m1_ctx = m1c[-260:]
            m1_closes=[float(c['close']) for c in m1_ctx]; m1_highs=[float(c['high']) for c in m1_ctx]; m1_lows=[float(c['low']) for c in m1_ctx]
            e20 = ema(m1_closes,20); atrv = atr(m1_highs,m1_lows,m1_closes,14)
            atr_m1 = float(atrv[-1]) if atrv and atrv[-1] is not None else 0.0
            if atr_m1 <= 0:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'DEAD_MARKET'}).encode()); return
            ok, trigger_type, _ = strat.find_trigger(m1_ctx, bias.direction, e20 or [], atr_m1)
            if not ok:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'NO_TRIGGER'}).encode()); return
            last = m1_ctx[-1]; ref = float(last.get('close'))
            last5 = m1_ctx[-5:]
            spread = 0.30
            try:
                tick = svc.get_tick() or {}
                td = tick.get('data') if isinstance(tick, dict) else None
                if td and td.get('spread') is not None: spread = float(td.get('spread'))
            except Exception: pass
            if bias.direction.value == 'BUY':
                swing=min(float(c['low']) for c in last5); sl=min(ref-1.2*atr_m1, swing)-spread
            else:
                swing=max(float(c['high']) for c in last5); sl=max(ref+1.2*atr_m1, swing)+spread
            rdist=abs(ref-sl)
            if rdist<=0:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'STOP_LEVEL_RISK'}).encode()); return
            tp1 = ref+rdist if bias.direction.value=='BUY' else ref-rdist
            tp2 = ref+1.5*rdist if bias.direction.value=='BUY' else ref-1.5*rdist
            # normalize geometry (read-only)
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
                'advisory': True, 'note': 'Planning only. This tool never places orders.'
            }).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'valid': False, 'reason': 'ERROR', 'error': str(e)}).encode())
'''
if 'def _handle_api_analysis_planned_overlay' not in s:
    # insert before _handle_api_analysis_validate or near analysis handlers
    anchor='    def _handle_api_analysis_validate(self):'
    idx=s.find(anchor)
    if idx!=-1:
        s=s[:idx]+handler+s[idx:]
        changes+=1
    else:
        print('anchor not found')

p.write_text(s,encoding='utf-8')
print('changes',changes)