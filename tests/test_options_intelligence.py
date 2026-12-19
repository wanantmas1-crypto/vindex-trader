from vindex.vei.options_intelligence import build_options_intelligence

def test_options_intelligence_unavailable_safe():
    r = build_options_intelligence(None)
    d = r.to_dict()
    assert d['data_classification'] == 'GLD_OPTIONS_PROXY'
    assert d['options_evidence_quality'] == 'UNAVAILABLE'
    assert any('supplementary' in str(x).lower() or 'proxy' in str(x).lower() for x in d['options_limitations'])

def test_options_intelligence_with_sample_summary():
    summary = {
        'underlying':'GLD','feed':'indicative','fetched_at':'2026-12-18T00:00:00Z','pages':1,
        'contracts':[
            {'contract_symbol':'GLD261221C00330000','underlying':'GLD','expiry':'2026-12-21','option_type':'call','strike':330.0,'delta':0.5,'gamma':0.01,'theta':-0.1,'vega':0.2,'rho':0.01,'implied_volatility':0.25,'bid':1,'ask':2,'quote_time':'2026-12-18T00:00:00Z','trade_price':1.5,'trade_time':'2026-12-18T00:00:00Z'},
            {'contract_symbol':'GLD261221P00330000','underlying':'GLD','expiry':'2026-12-21','option_type':'put','strike':330.0,'delta':-0.25,'gamma':0.02,'theta':-0.2,'vega':0.3,'rho':-0.01,'implied_volatility':0.30,'bid':1,'ask':2,'quote_time':'2026-12-18T00:00:00Z','trade_price':1.5,'trade_time':'2026-12-18T00:00:00Z'},
        ]
    }
    r = build_options_intelligence(summary).to_dict()
    assert r['metrics']['greeks']['available'] is True
    assert r['metrics']['volatility']['available'] is True
    assert r['metrics']['gamma']['available'] is True
    assert r['options_confidence'] is None
    assert r['data_classification'] == 'GLD_OPTIONS_PROXY'
