from pathlib import Path
p=Path('vindex/analysis/pro_analyst.py')
s=p.read_text(encoding='utf-8')
old='''    decision='NO TRADE' if data_status=='UNAVAILABLE' else 'WAIT'
    reasons=[]; invalidation=[]
    aligned_buy = h4.get('bias')=='Bullish' and h1.get('bias') in ('Bullish','Neutral') and m15.get('bias')=='Bullish' and m5.get('bias') in ('Bullish','Neutral')
    aligned_sell = h4.get('bias')=='Bearish' and h1.get('bias') in ('Bearish','Neutral') and m15.get('bias')=='Bearish' and m5.get('bias') in ('Bearish','Neutral')
    strong_buy = aligned_buy and m1.get('bias')=='Bullish' and m5.get('setup_state') in ('confirmed','potential')
    strong_sell = aligned_sell and m1.get('bias')=='Bearish' and m5.get('setup_state') in ('confirmed','potential')
    if data_status=='UNAVAILABLE':
        reasons.append('Market data unavailable - no signal.')
    else:
        if strong_buy and h4.get('bias')=='Bullish' and h1.get('bias')=='Bullish': decision='STRONG BUY'; reasons.append('H4/H1/M15/M5/M1 bullish alignment with setup confirmation/potential.')
        elif aligned_buy: decision='BUY'; reasons.append('Higher timeframe bullish bias with M15/M5 setup context.')
        elif strong_sell and h4.get('bias')=='Bearish' and h1.get('bias')=='Bearish': decision='STRONG SELL'; reasons.append('H4/H1/M15/M5/M1 bearish alignment with setup confirmation/potential.')
        elif aligned_sell: decision='SELL'; reasons.append('Higher timeframe bearish bias with M15/M5 setup context.')
        else:
            decision='WAIT'; reasons.append('Timeframes conflicting or confirmation incomplete.')
        if missing: reasons.append(f'Missing/insufficient data: {", ".join(missing)}.')
        if spread is not None and spread>0.5: reasons.append(f'Spread caution: {spread}.')
        # invalidate on opposite CHoCH
        if decision in ('BUY','STRONG BUY') and m5.get('choch',{}).get('type')=='CHOCH_DOWN' and m5.get('choch',{}).get('confirmed'):
            decision='WAIT'; reasons.append('Invalidated: confirmed bearish CHoCH on M5.')
        if decision in ('SELL','STRONG SELL') and m5.get('choch',{}).get('type')=='CHOCH_UP' and m5.get('choch',{}).get('confirmed'):
            decision='WAIT'; reasons.append('Invalidated: confirmed bullish CHoCH on M5.')'''
new='''    decision='NO TRADE' if data_status=='UNAVAILABLE' else 'WAIT'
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
            decision='WAIT'; reasons.append('Invalidated: confirmed bullish CHoCH on M5.')'''
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
