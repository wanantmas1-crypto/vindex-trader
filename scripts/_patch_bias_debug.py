from pathlib import Path
p=Path('vindex/visual_backtest/server.py')
s=p.read_text(encoding='utf-8')
old='''            self.wfile.write(json.dumps({
                'valid': True, 'reason': 'OK', 'side': bias.direction.value,
                'entry': round(ref,2), 'sl': round(sl,2), 'tp1': round(tp1,2), 'tp2': round(tp2,2),
                'lot': 0.01, 'trigger': trigger_type, 'atr_m1': round(atr_m1,4),
                'tp1_rule':'max(1R,3*total_cost)','total_cost_price':round(total_cost,4),
                'advisory': True, 'note': 'Planning only. This tool never places orders.'
            }).encode())'''
new='''            self.wfile.write(json.dumps({
                'valid': True, 'reason': 'OK', 'side': bias.direction.value,
                'entry': round(ref,2), 'sl': round(sl,2), 'tp1': round(tp1,2), 'tp2': round(tp2,2),
                'lot': 0.01, 'trigger': trigger_type, 'atr_m1': round(atr_m1,4),
                'tp1_rule':'max(1R,3*total_cost)','total_cost_price':round(total_cost,4),
                'bias_reason': getattr(bias,'reason',''), 'm5_ema20': round(float(getattr(bias,'ema20',0)),4), 'm5_ema50': round(float(getattr(bias,'ema50',0)),4), 'm5_close': round(float(m5_closes[-1]),4),
                'advisory': True, 'note': 'Planning only. This tool never places orders.'
            }).encode())'''
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
