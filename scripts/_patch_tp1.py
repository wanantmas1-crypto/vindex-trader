from pathlib import Path
p=Path('vindex/visual_backtest/server.py')
s=p.read_text(encoding='utf-8')
old='''            rdist=abs(ref-sl)
            if rdist<=0:
                self.wfile.write(json.dumps({'valid': False, 'reason': 'STOP_LEVEL_RISK'}).encode()); return
            tp1 = ref+rdist if bias.direction.value=='BUY' else ref-rdist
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
                'advisory': True, 'note': 'Planning only. This tool never places orders.'
            }).encode())'''
new='''            rdist=abs(ref-sl)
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
                'advisory': True, 'note': 'Planning only. This tool never places orders.'
            }).encode())'''
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
