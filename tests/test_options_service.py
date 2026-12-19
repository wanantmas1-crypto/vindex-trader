from vindex.vei.options_intelligence.service import fetch_and_store_snapshot
from vindex.vei.store import VEIStore


class DummyProvider:
    name = 'dummy'
    def get_options_snapshot(self, symbol):
        return {
            'provider':'dummy','underlying':symbol,'feed':'indicative','proxy_label':'GLD_OPTIONS_PROXY',
            'fetched_at':'2026-12-18T00:00:00Z','total_contracts':2,'with_greeks':1,'contracts':[]
        }


def test_fetch_and_store_snapshot(tmp_path):
    store = VEIStore(str(tmp_path/'vei.db'))
    res = fetch_and_store_snapshot(provider=DummyProvider(), store=store, symbol='GLD')
    assert res['ok'] is True
    assert res['data_classification'] == 'GLD_OPTIONS_PROXY'
    latest = store.latest_options_snapshot()
    assert latest is not None
    assert latest['underlying'] == 'GLD'
