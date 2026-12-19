from pathlib import Path
p=Path('vindex/visual_backtest/server.py')
s=p.read_text(encoding='utf-8')
old='''            m1c = m1.get('candles') or []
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
            last = m1_ctx[-1]; ref = float(last.get('close'))'''
new='''            m1c = m1.get('candles') or []
            m5c = m5.get('candles') or []
            # drop likely forming last bars for closed-bar analysis
            if len(m1c) > 2: m1c = m1c[:-1]
            if len(m5c) > 2: m5c = m5c[:-1]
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
            last = m1_ctx[-1]; ref = float(last.get('close'))'''
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
