from pathlib import Path
p=Path('vindex/analysis/pro_analyst.py')
s=p.read_text(encoding='utf-8')
old='''    report={
        'generated_at':now.isoformat(),'symbol':symbol,'data_status':data_status,'last_update':last_update,
        'market_overview':{
            'price':price,'spread':spread,'overall_condition':overall,'volatility_atr_m15':_f(m15.get('atr14')),
            'data_age_seconds':_f((tick or {}).get('age_seconds')),
            'fundamental_note':'Check economic calendar/news feed; no live news feed integrated in this endpoint unless provided separately.'
        },
        'timeframes':tf_results,
        'levels':{
            'major_resistance':h1.get('resistance') or m15.get('resistance') or [],
            'major_support':h1.get('support') or m15.get('support') or [],
            'buy_side_liquidity':'Potential equal highs / swing highs above price (unconfirmed unless swept+rejected).',
            'sell_side_liquidity':'Potential equal lows / swing lows below price (unconfirmed unless swept+rejected).'
        },
        'signal':decision,'reasons':reasons,'trade_plan':plan,
        'invalidation':invalidation,
        'disclaimer':'Advisory/decision-support only. Not a guarantee. No orders placed.'
    }'''
new='''    age=_f((tick or {}).get('age_seconds'))
    stale = age is not None and age > 120
    data_quality={'stale':stale,'missing_timeframes':missing,'high_spread': bool(spread is not None and spread>0.5),'data_status':data_status}
    if stale: reasons.append(f'Stale data: age_seconds={age}.')
    if stale and decision in ('BUY','SELL','STRONG BUY','STRONG SELL'):
        decision='WAIT'; plan['direction']='WAIT'; plan['entry_price']=None; plan['stop_loss']=None; plan['take_profit_1']=None; plan['take_profit_2']=None; reasons.append('WAIT due to stale market data.')
    entry_ready = decision in ('BUY','SELL','STRONG BUY','STRONG SELL')
    report={
        'generated_at':now.isoformat(),'symbol':symbol,'data_status':data_status,'last_update':last_update,
        'market_overview':{
            'price':price,'spread':spread,'overall_condition':overall,'volatility_atr_m15':_f(m15.get('atr14')),
            'data_age_seconds':age,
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
    }'''
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
