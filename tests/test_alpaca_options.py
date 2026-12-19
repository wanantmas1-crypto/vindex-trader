from vindex.vei.adapters.alpaca_options import parse_contract_symbol, summarize_chain, compute_basic_analytics

def test_parse_contract_symbol_call():
    p = parse_contract_symbol('GLD261221C00330000')
    assert p['root'] == 'GLD'
    assert p['expiry'] == '2026-12-21'
    assert p['type'] == 'call'
    assert p['strike'] == 330.0

def test_parse_contract_symbol_put():
    p = parse_contract_symbol('GLD261221P00330000')
    assert p['type'] == 'put'

def test_summarize_and_analytics():
    result = {
        'underlying':'GLD','feed':'indicative','fetched_at':'2026-12-18T00:00:00Z','pages':1,'next_page_token':None,
        'snapshots':{
            'GLD261221C00330000': {'greeks':{'delta':0.5,'gamma':0.01,'theta':-0.1,'vega':0.2,'rho':0.01}, 'impliedVolatility':0.25, 'latestQuote':{'bp':1,'ap':2,'t':'2026-12-18T00:00:00Z'}, 'latestTrade':{'p':1.5,'t':'2026-12-18T00:00:00Z'}},
            'GLD261221P00330000': {'greeks':{'delta':-0.25,'gamma':0.02,'theta':-0.2,'vega':0.3,'rho':-0.01}, 'impliedVolatility':0.30, 'latestQuote':{'bp':1,'ap':2,'t':'2026-12-18T00:00:00Z'}, 'latestTrade':{'p':1.5,'t':'2026-12-18T00:00:00Z'}},
        }
    }
    s = summarize_chain(result)
    assert s['total_contracts']==2
    assert s['with_greeks']==2
    a = compute_basic_analytics(s)
    assert a['available'] is True
    assert a['proxy_label']=='GLD_OPTIONS_PROXY'
    assert a['rr25_put_iv_minus_call_iv'] is not None

def test_missing_greeks_and_iv_handled():
    result = {
        'underlying':'GLD','feed':'indicative','fetched_at':'2026-12-18T00:00:00Z','pages':1,'next_page_token':None,
        'snapshots':{
            'GLD261221C00330000': {'latestQuote':{'bp':1,'ap':2,'t':'2026-12-18T00:00:00Z'}, 'latestTrade':{'p':1.5,'t':'2026-12-18T00:00:00Z'}},
        }
    }
    s = summarize_chain(result)
    assert s['total_contracts']==1
    assert s['with_greeks']==0
    a = compute_basic_analytics(s)
    assert a['available'] is False
    assert a['reason'] == 'no_greeks'

def test_invalid_symbol_parse_safe():
    p = parse_contract_symbol('BAD')
    assert p['root'] == 'BAD'
    assert p['strike'] is None
