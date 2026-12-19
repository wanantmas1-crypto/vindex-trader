from vindex.vei.options_intelligence.data_quality import classify_snapshot_quality

def test_quality_unavailable_empty():
    assert classify_snapshot_quality({'contracts':[]})['status'] == 'UNAVAILABLE'

def test_quality_invalid_bid_ask():
    r = classify_snapshot_quality({'fetched_at':'2026-12-18T00:00:00Z','contracts':[{'bid':2,'ask':1,'delta':1,'gamma':1,'implied_volatility':0.2,'quote_time':'2026-12-18T00:00:00Z','expiry':'2099-01-01'}]})
    assert r['status'] == 'INVALID'
    assert 'invalid_bid_ask' in r['issues']

def test_quality_stale():
    r = classify_snapshot_quality({'fetched_at':'2020-01-01T00:00:00Z','contracts':[{'bid':1,'ask':2,'delta':1,'gamma':1,'implied_volatility':0.2,'quote_time':'2020-01-01T00:00:00Z','expiry':'2099-01-01'}]})
    assert r['status'] in ('STALE','DEGRADED')
