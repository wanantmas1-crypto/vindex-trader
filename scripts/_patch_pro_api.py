from pathlib import Path
p=Path('vindex/visual_backtest/server.py')
s=p.read_text(encoding='utf-8')
old_route="""        elif parsed == '/api/analysis/ev_stats':
            self._handle_api_analysis_ev_stats(params)"""
new_route="""        elif parsed == '/api/analysis/ev_stats':
            self._handle_api_analysis_ev_stats(params)
        elif parsed == '/api/analysis/pro':
            self._handle_api_analysis_pro(params)"""
if old_route in s:
    s=s.replace(old_route,new_route,1)
    print('route ok')
else:
    print('route no')

handler=r'''
    def _handle_api_analysis_pro(self, params):
        """GET /api/analysis/pro - read-only professional MTF analyst report (advisory, no execution)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            symbol = (params.get('symbol', ['XAUUSD'])[0] or 'XAUUSD').upper()
            svc = get_runtime_snapshot_service()
            tfs = ['H4','H1','M15','M5']
            candles_by_tf = {}
            for tf in tfs:
                r = svc.get_candles(symbol=symbol, timeframe=tf, count=300)
                candles_by_tf[tf] = r.get('candles') or []
            tick = svc.get_tick() or {}
            td = tick.get('data') if isinstance(tick, dict) else {}
            account = svc.get_account() if hasattr(svc,'get_account') else {}
            from vindex.analysis.pro_analyst import build_pro_analyst_report
            report = build_pro_analyst_report(symbol=symbol, candles_by_tf=candles_by_tf, tick=td or {}, account=account or {})
            report['advisory'] = True
            report['note'] = 'Read-only decision support. No orders placed.'
            self.wfile.write(json.dumps(report, default=str).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'success': False, 'data_status':'ERROR', 'error': str(e), 'signal':'NO TRADE', 'advisory': True}).encode())
'''
if 'def _handle_api_analysis_pro' not in s:
    anchor='    def _handle_api_analysis_ev_stats(self, params):'
    idx=s.find(anchor)
    if idx!=-1:
        s=s[:idx]+handler+s[idx:]
        print('handler ok')
    else:
        print('handler no')
else:
    print('handler exists')
p.write_text(s,encoding='utf-8')
