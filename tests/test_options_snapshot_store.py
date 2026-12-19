from vindex.vei.store import VEIStore

def test_save_and_load_options_snapshot(tmp_path):
    store = VEIStore(str(tmp_path/'vei.db'))
    sid = store.save_options_snapshot({'provider':'alpaca','underlying':'GLD','feed':'indicative','proxy_label':'GLD_OPTIONS_PROXY','fetched_at':'2026-12-18T00:00:00Z','total_contracts':10,'with_greeks':5,'contracts':[]})
    assert sid
    latest = store.latest_options_snapshot()
    assert latest is not None
    assert latest['underlying'] == 'GLD'
    assert latest['data_classification'] == 'GLD_OPTIONS_PROXY'

def test_asof_prevents_lookahead(tmp_path):
    store = VEIStore(str(tmp_path/'vei.db'))
    store.save_options_snapshot({'provider':'alpaca','underlying':'GLD','feed':'indicative','proxy_label':'GLD_OPTIONS_PROXY','fetched_at':'2026-12-18T00:00:00Z','total_contracts':1,'with_greeks':1,'contracts':[]})
    store.save_options_snapshot({'provider':'alpaca','underlying':'GLD','feed':'indicative','proxy_label':'GLD_OPTIONS_PROXY','fetched_at':'2026-12-18T01:00:00Z','total_contracts':2,'with_greeks':2,'contracts':[]})
    # decision at 00:30 must not see 01:00 snapshot
    snap = store.latest_options_snapshot(as_of_utc='2026-12-18T00:30:00+00:00')
    assert snap is not None
    assert snap['fetched_at_utc'].startswith('2026-12-18T00:00:00')
    # future-only query returns none
    none = store.latest_options_snapshot(as_of_utc='2026-12-17T23:59:59+00:00')
    assert none is None

def test_provider_filter_and_max_age(tmp_path):
    store = VEIStore(str(tmp_path/'vei.db'))
    store.save_options_snapshot({'provider':'alpaca','underlying':'GLD','feed':'indicative','proxy_label':'GLD_OPTIONS_PROXY','fetched_at':'2026-12-18T00:00:00Z','total_contracts':1,'with_greeks':1,'contracts':[]})
    assert store.latest_options_snapshot(provider='other') is None
    assert store.latest_options_snapshot(provider='alpaca', max_age_seconds=60, as_of_utc='2026-12-18T00:10:00+00:00') is None
