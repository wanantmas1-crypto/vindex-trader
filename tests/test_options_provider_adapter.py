from vindex.vei.options_intelligence.provider_adapter import normalize_record

def test_normalize_record_marks_missing_and_proxy():
    c = normalize_record(provider='barchart', classification='GC_OPTIONS_PROXY', underlying='GC', record={
        'contract_symbol':'GCZ6C2500','expiry':'2026-12-28','strike':2500,'option_type':'call','delta':0.5
    }, snapshot_id='s1').to_dict()
    assert c['data_classification']=='GC_OPTIONS_PROXY'
    assert c['provider']=='barchart'
    assert 'gamma' in c['missing_fields']
    assert c['snapshot_id']=='s1'

def test_normalize_record_stale_detection():
    c = normalize_record(provider='alpaca', classification='GLD_OPTIONS_PROXY', underlying='GLD', record={
        'contract_symbol':'GLD261221C00330000','expiry':'2026-12-21','strike':330,'option_type':'call','bid':1,'ask':2,'underlying_price':300,'delta':0.5,'gamma':0.01,'theta':-0.1,'vega':0.2,'implied_volatility':0.2,'provider_timestamp':'2020-01-01T00:00:00Z'
    }).to_dict()
    assert c['stale'] is True
