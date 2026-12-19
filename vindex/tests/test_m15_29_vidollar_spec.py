"""M15.29 Vidollar spec tests - replaced by TPS default (approved 2026-12-01)."""
from vindex.strategies.catalogue import StrategyCatalogue

def test_default_catalogue_is_tps_only():
    assert StrategyCatalogue().ids() == ['trend_pullback_scalp']  # TPS default

def test_legacy_catalogue_opt_in():
    cat = StrategyCatalogue(include_legacy=True)
    assert 'trend_pullback_scalp' in cat.ids()
