"""M15.28 Vidollar tests - replaced by TPS default (approved 2026-12-01)."""
from vindex.strategies.catalogue import StrategyCatalogue

def test_tps_default_catalogue():
    assert StrategyCatalogue().ids() == ['trend_pullback_scalp']  # TPS default
