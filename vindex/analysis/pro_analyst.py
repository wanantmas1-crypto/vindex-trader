from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Optional
import math

from vindex.intelligence.indicators import ema, rsi, macd, atr, vwap

def _utcnow(): return datetime.now(timezone.utc)
def _f(x):
    try:
        v=float(x); return v if math.isfinite(v) else None
    except Exception: return None

def _drop_forming(candles, as_of_ts: int | None = None, tf_seconds: int | None = None):
    if not candles: return []
    out=list(candles)
    # filter by as_of if provided (no look-ahead)
    if as_of_ts is not None:
        out=[c for c in out if int(c.get('time',0)) <= int(as_of_ts)]
    if not out: return []
    # drop forming candle: if last candle start + tf_seconds > as_of or we can't prove closed, drop last
    if tf_seconds is not None and as_of_ts is not None:
        last=int(out[-1].get('time',0))
        if last + int(tf_seconds) > int(as_of_ts):
            out=out[:-1]
    elif len(out)>2:
        out=out[:-1]
    return out

_TF_SECONDS={'M1':60,'M5':300,'M15':900,'H1':3600,'H4':14400,'D1':86400}

def _last_valid(arr):
    for v in reversed(arr or []):
        if v is not None and math.isfinite(float(v)): return float(v)
    return None

def _swing_points(highs, lows, lookback=2):
    sh=[]; sl=[]
    n=len(highs)
    for i in range(lookback, n-lookback):
        h=highs[i]; l=lows[i]
        if h is None or l is None: continue
        if all(h>=highs[i-j] and h>=highs[i+j] for j in range(1,lookback+1)):
            sh.append((i,float(h)))
        if all(l<=lows[i-j] and l<=lows[i+j] for j in range(1,lookback+1)):
            sl.append((i,float(l)))
    return sh, sl

def _detect_fvg(candles, lookback=60):
    # 3-candle FVG: bullish if candle[i-2].high < candle[i].low; bearish if candle[i-2].low > candle[i].high
    out=[]
    c=candles[-lookback:] if len(candles)>lookback else candles
    off=max(0,len(candles)-len(c))
    for i in range(2,len(c)):
        h2=_f(c[i-2].get('high')); l2=_f(c[i-2].get('low'))
        h0=_f(c[i].get('high')); l0=_f(c[i].get('low'))
        if None in (h2,l2,h0,l0): continue
        if l0>h2:
            out.append({'type':'BULLISH_FVG','start_idx':off+i-2,'end_idx':off+i,'low':h2,'high':l0,'confirmed':True})
        elif h0<l2:
            out.append({'type':'BEARISH_FVG','start_idx':off+i-2,'end_idx':off+i,'low':h0,'high':l2,'confirmed':True})
    return out[-10:]

def _detect_order_blocks(candles, lookback=80):
    # simple OB: last opposite candle before displacement move; marked potential unless price later respected
    out=[]
    c=candles[-lookback:] if len(candles)>lookback else candles
    off=max(0,len(candles)-len(c))
    for i in range(1,len(c)-2):
        o=_f(c[i].get('open')); cl=_f(c[i].get('close')); h=_f(c[i].get('high')); l=_f(c[i].get('low'))
        if None in (o,cl,h,l): continue
        body=abs(cl-o); rng=max(1e-9,h-l)
        # bullish displacement after bearish candle
        if cl<o:
            n1=_f(c[i+1].get('close')); n2=_f(c[i+2].get('close'))
            if n1 is not None and n2 is not None and n2>h and (n2-n1)>body*0.5:
                out.append({'type':'BULLISH_OB','idx':off+i,'low':l,'high':h,'confirmed':False,'status':'potential'})
        # bearish displacement after bullish candle
        if cl>o:
            n1=_f(c[i+1].get('close')); n2=_f(c[i+2].get('close'))
            if n1 is not None and n2 is not None and n2<l and (n1-n2)>body*0.5:
                out.append({'type':'BEARISH_OB','idx':off+i,'low':l,'high':h,'confirmed':False,'status':'potential'})
    return out[-10:]

def _detect_liquidity_sweep(candles, swing_highs, swing_lows, lookback=20):
    if len(candles)<3: return []
    c=candles[-lookback:] if len(candles)>lookback else candles
    out=[]
    recent=c[-3:]
    last=c[-1]
    lh=_f(last.get('high')); ll=_f(last.get('low')); lc=_f(last.get('close')); lo=_f(last.get('open'))
    if None in (lh,ll,lc,lo): return []
    # buy-side sweep: wick above recent swing high then close back below
    for _,lvl in swing_highs[-5:]:
        if lh>lvl and lc<lvl:
            out.append({'type':'BUY_SIDE_SWEEP_REJECTION','level':lvl,'confirmed':lc<lvl,'status':'confirmed'})
    for _,lvl in swing_lows[-5:]:
        if ll<lvl and lc>lvl:
            out.append({'type':'SELL_SIDE_SWEEP_REJECTION','level':lvl,'confirmed':lc>lvl,'status':'confirmed'})
    return out[-5:]

def _market_structure(closes, highs, lows):
    sh, sl = _swing_points(highs,lows,2)
    structure='Neutral'
    bos=None; choch=None
    if len(sh)>=2 and len(sl)>=2:
        last_sh, prev_sh = sh[-1][1], sh[-2][1]
        last_sl, prev_sl = sl[-1][1], sl[-2][1]
        hh=last_sh>prev_sh; hl=last_sl>prev_sl
        lh=last_sh<prev_sh; ll=last_sl<prev_sl
        if hh and hl: structure='Bullish (HH/HL)'
        elif lh and ll: structure='Bearish (LH/LL)'
        else: structure='Mixed'
        c=closes[-1]
        # BOS validated by closed candle
        if hh and c>prev_sh: bos={'type':'BOS_UP','level':prev_sh,'confirmed':True,'status':'confirmed'}
        if ll and c<prev_sl: bos={'type':'BOS_DOWN','level':prev_sl,'confirmed':True,'status':'confirmed'}
        # CHoCH: against prior structure, confirmed by close through key level
        if structure.startswith('Bullish') and c<prev_sl: choch={'type':'CHOCH_DOWN','level':prev_sl,'confirmed':True,'status':'confirmed'}
        if structure.startswith('Bearish') and c>prev_sh: choch={'type':'CHOCH_UP','level':prev_sh,'confirmed':True,'status':'confirmed'}
        # potential CHoCH: wick break but close not confirmed
        if structure.startswith('Bullish') and lows[-1]<prev_sl and c>=prev_sl: choch={'type':'CHOCH_DOWN','level':prev_sl,'confirmed':False,'status':'potential'}
        if structure.startswith('Bearish') and highs[-1]>prev_sh and c<=prev_sh: choch={'type':'CHOCH_UP','level':prev_sh,'confirmed':False,'status':'potential'}
    return {'structure':structure,'bos':bos,'choch':choch,'swing_highs':[{'i':i,'price':p} for i,p in sh[-5:]],'swing_lows':[{'i':i,'price':p} for i,p in sl[-5:]]}

def _sr_levels(highs,lows,closes):
    sh,sl=_swing_points(highs,lows,2)
    res=sorted([p for _,p in sh[-8:]], reverse=True)
    sup=sorted([p for _,p in sl[-8:]])
    cur=closes[-1]
    major_res=[r for r in res if r>=cur][:3]
    major_sup=[s for s in sorted(sup, reverse=True) if s<=cur][:3]
    return major_res, major_sup

def _tf_stale_seconds(tf: str) -> int:
    # Conservative freshness limits (closed-bar analysis). M1 gets 5 min; higher TFs scale.
    base = _TF_SECONDS.get(tf, 60)
    return max(300, base * 3)

def analyze_timeframe(tf, candles, now, as_of_ts=None):
    raw_count = len(candles or [])
    candles=_drop_forming(candles, as_of_ts=as_of_ts, tf_seconds=_TF_SECONDS.get(tf))
    min_bars=60 if tf!='M1' else 120
    if len(candles)<min_bars:
        return {'timeframe':tf,'status':'INSUFFICIENT_DATA','bias':'Neutral','trend':'Neutral','setup_state':'invalidated','bars_available':len(candles),'bars_required':min_bars,'bars_raw':raw_count}
    opens=[_f(c.get('open')) for c in candles]
    highs=[_f(c.get('high')) for c in candles]
    lows=[_f(c.get('low')) for c in candles]
    closes=[_f(c.get('close')) for c in candles]
    vols=[_f(c.get('volume')) or 0.0 for c in candles]
    if any(v is None for v in closes+highs+lows+opens):
        return {'timeframe':tf,'status':'INSUFFICIENT_DATA','bias':'Neutral','trend':'Neutral','setup_state':'invalidated'}
    e50=ema(closes,50); e200=ema(closes,200)
    r14=rsi(closes,14)
    macd_line, macd_sig, macd_hist = macd(closes,12,26,9)
    a14=atr(highs,lows,closes,14)
    vw=vwap(highs,lows,closes,vols,20)
    c=closes[-1]; e50v=_last_valid(e50); e200v=_last_valid(e200); r14v=_last_valid(r14)
    ml=_last_valid(macd_line); ms=_last_valid(macd_sig); mh=_last_valid(macd_hist); a14v=_last_valid(a14); vwv=_last_valid(vw)
    trend='Bullish' if (e50v and e200v and c>e50v and e50v>e200v) else 'Bearish' if (e50v and e200v and c<e50v and e50v<e200v) else 'Neutral'
    ema50_pos='Above' if e50v and c>e50v else 'Below' if e50v else 'Unavailable'
    ema200_pos='Above' if e200v and c>e200v else 'Below' if e200v else 'Unavailable'
    macd_cond='Bullish' if (ml is not None and ms is not None and ml>ms and (mh or 0)>=0) else 'Bearish' if (ml is not None and ms is not None and ml<ms and (mh or 0)<=0) else 'Neutral'
    rsi_cond='Overbought' if (r14v is not None and r14v>=70) else 'Oversold' if (r14v is not None and r14v<=30) else 'Bullish momentum' if (r14v is not None and r14v>55) else 'Bearish momentum' if (r14v is not None and r14v<45) else 'Neutral'
    msr=_market_structure(closes,highs,lows)
    major_res, major_sup = _sr_levels(highs,lows,closes)
    fvgs=_detect_fvg(candles)
    obs=_detect_order_blocks(candles)
    sweeps=_detect_liquidity_sweep(candles, [(i,p) for i,p in [(x['i'],x['price']) for x in msr['swing_highs']]], [(i,p) for i,p in [(x['i'],x['price']) for x in msr['swing_lows']]])
    # bias score - not a signal by itself
    score=0
    if trend=='Bullish': score+=2
    if trend=='Bearish': score-=2
    if ema50_pos=='Above': score+=1
    if ema50_pos=='Below': score-=1
    if ema200_pos=='Above': score+=1
    if ema200_pos=='Below': score-=1
    if macd_cond=='Bullish': score+=1
    if macd_cond=='Bearish': score-=1
    if r14v is not None and r14v>55: score+=1
    if r14v is not None and r14v<45: score-=1
    bos=msr.get('bos') or {}; choch=msr.get('choch') or {}
    if bos.get('type')=='BOS_UP': score+=1
    if bos.get('type')=='BOS_DOWN': score-=1
    bias='Bullish' if score>=3 else 'Bearish' if score<=-3 else 'Neutral'
    # setup state
    setup_state='potential'
    if choch.get('confirmed'): setup_state='invalidated'
    if bias in ('Bullish','Bearish') and (bos or choch or fvgs or obs or sweeps): setup_state='potential'
    if bias in ('Bullish','Bearish') and bos.get('confirmed'): setup_state='confirmed'
    last_ts=candles[-1].get('time')
    last_dt=datetime.fromtimestamp(int(last_ts),tz=timezone.utc).isoformat() if last_ts else None
    age_s = None
    stale_tf = None
    if last_ts is not None:
        try:
            age_s = max(0.0, float(as_of_ts - int(last_ts)) if as_of_ts is not None else (now - datetime.fromtimestamp(int(last_ts),tz=timezone.utc)).total_seconds())
            stale_limit = _tf_stale_seconds(tf)
            stale_tf = age_s > stale_limit
        except Exception:
            age_s = None
            stale_tf = None
    return {
        'timeframe':tf,'status':'OK','last_candle_time':last_dt,'last_candle_age_seconds':round(age_s,2) if age_s is not None else None,'stale':bool(stale_tf) if stale_tf is not None else None,'stale_limit_seconds':_tf_stale_seconds(tf),'bars_used':len(candles),'bars_raw':raw_count,'close':c,
        'trend':trend,'ema50':e50v,'ema200':e200v,'ema50_pos':ema50_pos,'ema200_pos':ema200_pos,
        'rsi':r14v,'rsi_condition':rsi_cond,'macd':{'line':ml,'signal':ms,'hist':mh,'condition':macd_cond},
        'atr14':a14v,'vwap':vwv,'vwap_position':'Above VWAP' if (vwv and c>vwv) else 'Below VWAP' if vwv else 'Unavailable',
        'market_structure':msr['structure'],'bos':msr['bos'],'choch':msr['choch'],
        'swing_highs':msr['swing_highs'],'swing_lows':msr['swing_lows'],
        'resistance':major_res,'support':major_sup,'bias':bias,'bias_score':score,
        'fair_value_gaps':fvgs,'order_blocks':obs,'liquidity_sweeps':sweeps,
        'setup_state':setup_state
    }

def build_pro_analyst_report(symbol='XAUUSD', candles_by_tf: dict[str,list]=None, tick:dict=None, account:dict=None, as_of:datetime|None=None):
    now=as_of or _utcnow()
    as_of_ts=int(now.timestamp())
    candles_by_tf=candles_by_tf or {}
    tfs=['H4','H1','M15','M5','M1']
    tf_results={tf: analyze_timeframe(tf, candles_by_tf.get(tf,[]), now, as_of_ts=as_of_ts) for tf in tfs}
    missing=[tf for tf,r in tf_results.items() if r.get('status')!='OK']
    stale_tfs=[tf for tf,r in tf_results.items() if r.get('status')=='OK' and r.get('stale') is True]
    data_status='OK' if not missing else 'PARTIAL' if len(missing)<len(tfs) else 'UNAVAILABLE'
    last_update=max([r.get('last_candle_time') for r in tf_results.values() if r.get('last_candle_time')], default=None)
    bid=_f((tick or {}).get('bid'))
    ask=_f((tick or {}).get('ask'))
    last=_f((tick or {}).get('last'))
    price=bid or ask or last
    spread=_f((tick or {}).get('spread'))
    if spread is None and bid is not None and ask is not None and ask >= bid:
        spread = ask - bid
    tick_ts=_f((tick or {}).get('time')) or _f((tick or {}).get('timestamp'))
    h4=tf_results.get('H4',{}); h1=tf_results.get('H1',{}); m15=tf_results.get('M15',{}); m5=tf_results.get('M5',{}); m1=tf_results.get('M1',{})
    overall='Unavailable'
    if h4.get('status')=='OK' and h1.get('status')=='OK':
        if h4.get('bias')=='Bullish' and h1.get('bias')=='Bullish': overall='Bullish bias (H4/H1 aligned)'
        elif h4.get('bias')=='Bearish' and h1.get('bias')=='Bearish': overall='Bearish bias (H4/H1 aligned)'
        elif h4.get('bias')=='Bullish' or h1.get('bias')=='Bullish': overall='Mixed / Bullish lean'
        elif h4.get('bias')=='Bearish' or h1.get('bias')=='Bearish': overall='Mixed / Bearish lean'
        else: overall='Ranging / Neutral'
    decision='NO TRADE' if data_status=='UNAVAILABLE' else 'WAIT'
    reasons=[]; invalidation=[]
    # bias vs entry opportunity
    market_bias='Neutral'
    if h4.get('bias')=='Bullish' and h1.get('bias')=='Bullish': market_bias='Bullish'
    elif h4.get('bias')=='Bearish' and h1.get('bias')=='Bearish': market_bias='Bearish'
    elif h4.get('bias')=='Bullish' or h1.get('bias')=='Bullish': market_bias='Bullish lean'
    elif h4.get('bias')=='Bearish' or h1.get('bias')=='Bearish': market_bias='Bearish lean'
    conflicts=[]
    biases=[tf_results[t].get('bias') for t in ['H4','H1','M15','M5','M1'] if tf_results[t].get('status')=='OK']
    if 'Bullish' in biases and 'Bearish' in biases: conflicts.append('Conflicting timeframe biases.')
    m5_conf = m5.get('status')=='OK' and m5.get('setup_state') in ('confirmed','potential')
    m1_conf = m1.get('status')=='OK' and m1.get('bias') in ('Bullish','Bearish')
    aligned_buy = market_bias=='Bullish' and m15.get('bias')=='Bullish' and m5.get('bias') in ('Bullish','Neutral')
    aligned_sell = market_bias=='Bearish' and m15.get('bias')=='Bearish' and m5.get('bias') in ('Bearish','Neutral')
    entry_ready_buy = aligned_buy and m5_conf and m1.get('bias')=='Bullish'
    entry_ready_sell = aligned_sell and m5_conf and m1.get('bias')=='Bearish'
    strong_buy = entry_ready_buy and h4.get('bias')=='Bullish' and h1.get('bias')=='Bullish' and m5.get('setup_state')=='confirmed'
    strong_sell = entry_ready_sell and h4.get('bias')=='Bearish' and h1.get('bias')=='Bearish' and m5.get('setup_state')=='confirmed'
    if data_status=='UNAVAILABLE':
        reasons.append('Market data unavailable - no signal.')
    else:
        if conflicts: reasons.extend(conflicts)
        if strong_buy: decision='STRONG BUY'; reasons.append('H4/H1/M15/M5/M1 bullish alignment with confirmed M5 setup and M1 confirmation.')
        elif entry_ready_buy: decision='BUY'; reasons.append('Bullish bias with M5 setup and M1 confirmation; entry-ready (advisory).')
        elif strong_sell: decision='STRONG SELL'; reasons.append('H4/H1/M15/M5/M1 bearish alignment with confirmed M5 setup and M1 confirmation.')
        elif entry_ready_sell: decision='SELL'; reasons.append('Bearish bias with M5 setup and M1 confirmation; entry-ready (advisory).')
        else:
            decision='WAIT'
            if market_bias in ('Bullish','Bullish lean'): reasons.append('Bullish bias present but entry confirmation insufficient (M5/M1/setup).')
            elif market_bias in ('Bearish','Bearish lean'): reasons.append('Bearish bias present but entry confirmation insufficient (M5/M1/setup).')
            else: reasons.append('Timeframes conflicting or confirmation incomplete.')
        if missing: reasons.append(f'Missing/insufficient data: {", ".join(missing)}.')
        if spread is not None and spread>0.5: reasons.append(f'Spread caution: {spread}.')
        # invalidate on opposite CHoCH
        if decision in ('BUY','STRONG BUY') and (m5.get('choch') or {}).get('type')=='CHOCH_DOWN' and (m5.get('choch') or {}).get('confirmed'):
            decision='WAIT'; reasons.append('Invalidated: confirmed bearish CHoCH on M5.')
        if decision in ('SELL','STRONG SELL') and (m5.get('choch') or {}).get('type')=='CHOCH_UP' and (m5.get('choch') or {}).get('confirmed'):
            decision='WAIT'; reasons.append('Invalidated: confirmed bullish CHoCH on M5.')
    plan={'direction':decision if decision in ('BUY','SELL','STRONG BUY','STRONG SELL') else 'WAIT','entry_price':None,'entry_zone':None,'entry_note':'Preferred entry may be a pullback, not necessarily current market price.','stop_loss':None,'take_profit_1':None,'take_profit_2':None,'risk_to_reward':None,'stop_loss_distance':None,'entry_timeframe':'M5','confirmation':'Closed M5 candle confirmation required','confidence':'Not statistically proven','setup_state':m5.get('setup_state','potential')}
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
            plan.update({'entry_price':round(entry,2),'entry_zone':[round(min(zone_low,zone_high),2), round(max(zone_low,zone_high),2)],'stop_loss':round(sl,2),'take_profit_1':round(tp1,2),'take_profit_2':round(tp2,2),'risk_to_reward':round(rr,2) if rr else None,'stop_loss_distance':round(risk,2),'direction':decision,'entry_note':'Preferred pullback entry (not necessarily current market price). Wait for confirmation at zone.'})
    if not invalidation:
        invalidation=['Confirmed opposite CHoCH/BOS on M5/M15','Major news spike against setup','Spread/volatility exceeds safe threshold']
    age=_f((tick or {}).get('age_seconds'))
    stale = age is not None and age > 120
    if stale_tfs:
        reasons.append(f'Stale timeframe data: {", ".join(stale_tfs)}.')
    data_quality={'stale':stale,'stale_timeframes':stale_tfs,'missing_timeframes':missing,'high_spread': bool(spread is not None and spread>0.5),'data_status':data_status,'tick_age_seconds':age,'timeframe_ages':{tf:r.get('last_candle_age_seconds') for tf,r in tf_results.items()}}
    if stale: reasons.append(f'Stale tick data: age_seconds={age}.')
    if stale and decision in ('BUY','SELL','STRONG BUY','STRONG SELL'):
        decision='WAIT'; plan['direction']='WAIT'; plan['entry_price']=None; plan['entry_zone']=None; plan['stop_loss']=None; plan['take_profit_1']=None; plan['take_profit_2']=None; plan['risk_to_reward']=None; reasons.append('WAIT due to stale market data.')
    if stale_tfs and decision in ('BUY','SELL','STRONG BUY','STRONG SELL'):
        decision='WAIT'; plan['direction']='WAIT'; plan['entry_price']=None; plan['entry_zone']=None; plan['stop_loss']=None; plan['take_profit_1']=None; plan['take_profit_2']=None; plan['risk_to_reward']=None; reasons.append('WAIT due to stale timeframe candles.')
    entry_ready = decision in ('BUY','SELL','STRONG BUY','STRONG SELL')
    report={
        'generated_at':now.isoformat(),'symbol':symbol,'data_status':data_status,'last_update':last_update,
        'as_of':now.isoformat(),
        'market_overview':{
            'price':price,'bid':bid,'ask':ask,'spread':spread,'overall_condition':overall,'volatility_atr_m15':_f(m15.get('atr14')),
            'data_age_seconds':age,'tick_timestamp':tick_ts,
            'fundamental_note':'Check economic calendar/news feed; no live news feed integrated in this endpoint unless provided separately.'
        },
        'data_quality':data_quality,
        'market_bias':market_bias,'entry_ready':entry_ready,
        'timeframes':tf_results,
        'levels':{
            'major_resistance':h1.get('resistance') or m15.get('resistance') or [],
            'major_support':h1.get('support') or m15.get('support') or [],
            'buy_side_liquidity':'Potential equal highs / swing highs above price (unconfirmed unless swept+rejected).',
            'sell_side_liquidity':'Potential equal lows / swing lows below price (unconfirmed unless swept+rejected).'
        },
        'signal':decision,'reasons':reasons,'trade_plan':plan,
        'position_sizing':{'status':'UNAVAILABLE','reason':'Broker contract specification required; no guessed contract values used.'},
        'invalidation':invalidation,
        'disclaimer':'Advisory/decision-support only. Not a guarantee. No orders placed.'
    }
    return report
