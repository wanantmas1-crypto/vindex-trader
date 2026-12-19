from pathlib import Path
p=Path('vindex/analysis/pro_analyst.py')
s=p.read_text(encoding='utf-8')
old='''    plan={'direction':decision if decision in ('BUY','SELL','STRONG BUY','STRONG SELL') else 'WAIT','entry_price':None,'stop_loss':None,'take_profit_1':None,'take_profit_2':None,'risk_to_reward':None,'stop_loss_distance':None,'entry_timeframe':'M5','confirmation':'Closed M5 candle confirmation required','confidence':'Not statistically proven','setup_state':m5.get('setup_state','potential')}
    if decision in ('BUY','SELL','STRONG BUY','STRONG SELL') and price is not None and m15.get('status')=='OK':
        atrv=_f(m15.get('atr14')) or _f(m5.get('atr14')) or 0.0
        sup=(m15.get('support') or [None])[0]; res=(m15.get('resistance') or [None])[0]
        if decision in ('BUY','STRONG BUY'):
            sl = (sup - 0.2*atrv) if sup else (price - 1.5*atrv)
            risk = abs(price-sl)
            tp1 = price + 1.5*risk
            tp2 = price + 2.0*risk
            if res and tp1>res: reasons.append('TP1 may be constrained by nearby resistance.')
            invalidation.append(f'Close below {round(sl,2)} or confirmed bearish CHoCH invalidates BUY.')
        else:
            sl = (res + 0.2*atrv) if res else (price + 1.5*atrv)
            risk = abs(sl-price)
            tp1 = price - 1.5*risk
            tp2 = price - 2.0*risk
            if sup and tp1<sup: reasons.append('TP1 may be constrained by nearby support.')
            invalidation.append(f'Close above {round(sl,2)} or confirmed bullish CHoCH invalidates SELL.')
        rr = (abs(tp2-price)/risk) if risk>0 else None
        min_rr=1.5
        if rr is not None and rr < min_rr:
            decision='WAIT'; reasons.append(f'R:R {rr:.2f} below minimum {min_rr}.')
            plan.update({'direction':'WAIT','entry_price':None,'stop_loss':None,'take_profit_1':None,'take_profit_2':None,'risk_to_reward':round(rr,2) if rr else None})
        else:
            plan.update({'entry_price':round(price,2),'stop_loss':round(sl,2),'take_profit_1':round(tp1,2),'take_profit_2':round(tp2,2),'risk_to_reward':round(rr,2) if rr else None,'stop_loss_distance':round(risk,2),'direction':decision})'''
new='''    plan={'direction':decision if decision in ('BUY','SELL','STRONG BUY','STRONG SELL') else 'WAIT','entry_price':None,'entry_zone':None,'entry_note':'Preferred entry may be a pullback, not necessarily current market price.','stop_loss':None,'take_profit_1':None,'take_profit_2':None,'risk_to_reward':None,'stop_loss_distance':None,'entry_timeframe':'M5','confirmation':'Closed M5 candle confirmation required','confidence':'Not statistically proven','setup_state':m5.get('setup_state','potential')}
    if decision in ('BUY','SELL','STRONG BUY','STRONG SELL') and price is not None and m15.get('status')=='OK':
        atrv=_f(m15.get('atr14')) or _f(m5.get('atr14')) or 0.0
        sup=(m15.get('support') or [None])[0]; res=(m15.get('resistance') or [None])[0]
        ema50_m5=_f(m5.get('ema50')); vwap_m5=_f(m5.get('vwap'))
        if decision in ('BUY','STRONG BUY'):
            # prefer pullback entry (not forced to current market price)
            candidates=[]
            for v in [sup, ema50_m5, vwap_m5]:
                if v is not None and v < price: candidates.append(v)
            entry = max(candidates) if candidates else price  # closest pullback below price
            # keep entry reasonable (not too far)
            if entry < price - 2.0*atrv: entry = price - 1.0*atrv
            sl = (sup - 0.2*atrv) if sup else (entry - 1.5*atrv)
            if sl >= entry: sl = entry - 1.0*atrv
            risk = abs(entry-sl)
            tp1 = entry + 1.5*risk
            tp2 = entry + 2.0*risk
            zone_low = min(entry, (sup if sup else entry-0.3*atrv))
            zone_high = max(entry, min(price, entry+0.3*atrv))
            if res and tp1>res: reasons.append('TP1 may be constrained by nearby resistance.')
            invalidation.append(f'Close below {round(sl,2)} or confirmed bearish CHoCH invalidates BUY.')
        else:
            candidates=[]
            for v in [res, ema50_m5, vwap_m5]:
                if v is not None and v > price: candidates.append(v)
            entry = min(candidates) if candidates else price  # closest pullback above price
            if entry > price + 2.0*atrv: entry = price + 1.0*atrv
            sl = (res + 0.2*atrv) if res else (entry + 1.5*atrv)
            if sl <= entry: sl = entry + 1.0*atrv
            risk = abs(sl-entry)
            tp1 = entry - 1.5*risk
            tp2 = entry - 2.0*risk
            zone_low = min(entry, max(price, entry-0.3*atrv))
            zone_high = max(entry, (res if res else entry+0.3*atrv))
            if sup and tp1<sup: reasons.append('TP1 may be constrained by nearby support.')
            invalidation.append(f'Close above {round(sl,2)} or confirmed bullish CHoCH invalidates SELL.')
        rr = (abs(tp2-entry)/risk) if risk>0 else None
        min_rr=1.5
        if rr is not None and rr < min_rr:
            decision='WAIT'; reasons.append(f'R:R {rr:.2f} below minimum {min_rr}.')
            plan.update({'direction':'WAIT','entry_price':None,'entry_zone':None,'stop_loss':None,'take_profit_1':None,'take_profit_2':None,'risk_to_reward':round(rr,2) if rr else None})
        else:
            plan.update({'entry_price':round(entry,2),'entry_zone':[round(min(zone_low,zone_high),2), round(max(zone_low,zone_high),2)],'stop_loss':round(sl,2),'take_profit_1':round(tp1,2),'take_profit_2':round(tp2,2),'risk_to_reward':round(rr,2) if rr else None,'stop_loss_distance':round(risk,2),'direction':decision,'entry_note':'Preferred pullback entry (not necessarily current market price). Wait for confirmation at zone.'})'''
if old not in s:
    print('NOT FOUND')
else:
    p.write_text(s.replace(old,new),encoding='utf-8')
    print('ok')
