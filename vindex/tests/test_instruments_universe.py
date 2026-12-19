"""Tests for the adaptive instrument universe (M15.1)."""

from __future__ import annotations

from vindex.brokers.base import BrokerAccount, BrokerCapabilities
from vindex.brokers.demo_broker import DemoBrokerAdapter
from vindex.brokers.base import BrokerSpec
from vindex.config import Settings
from vindex.instruments.universe import InstrumentUniverseManager


class FakeBroker(DemoBrokerAdapter):
    def __init__(self, symbols, specs, spreads, equity=100000.0):
        super().__init__(symbol="XAUUSD")
        self._symbols = list(symbols)
        self._specs = dict(specs)
        self._spreads = dict(spreads)
        self._equity = equity

    def discover(self, symbol=None):
        account = BrokerAccount(
            account_number="FAKE-ADAPTIVE",
            account_type="DEMO",
            equity=self._equity,
            free_margin=self._equity,
        )
        return BrokerCapabilities(
            broker_id="fake_adaptive",
            broker_name="Fake Adaptive Broker",
            account=account,
            specs={symbol: self._specs[symbol] for symbol in self._symbols},
            spreads_usd={symbol: self._spreads.get(symbol, 0.0) for symbol in self._symbols},
            commissions_usd={},
            swaps_long_usd={},
            swaps_short_usd={},
        )

    def available_symbols(self):
        return list(self._symbols)

    def live_status(self, symbol):
        return symbol in self._symbols and symbol in self._specs

    def spec_for(self, symbol):
        return self._specs[symbol]

    def cost_metrics(self, symbol):
        return {
            "spread": self._spreads.get(symbol, 0.0),
            "commission": 0.0,
            "swap_long": 0.0,
            "swap_short": 0.0,
        }

    def calc_costs(self, symbol, volume, direction):
        return float(volume) * self._spreads.get(symbol, 0.0)


def _spec(symbol, spread=0.2):
    return BrokerSpec(
        symbol=symbol,
        contract_size=100.0,
        tick_size=0.01,
        tick_value=1.0,
        min_volume=0.01,
        max_volume=500.0,
        volume_increment=0.01,
        precision_digits=2,
        extras={"spread_usd": spread},
    )


class TestInstrumentUniverseManager:
    def test_ranking_puts_lower_spread_first_and_excludes_unavailable(self):
        symbols = ["XAUUSD", "EURUSD", "GBPUSD"]
        specs = {symbol: _spec(symbol, spread=spread) for symbol, spread in zip(symbols, [0.2, 0.5, 0.1])}
        spreads = {"XAUUSD": 0.2, "EURUSD": 0.5, "GBPUSD": 0.1}
        broker = FakeBroker(symbols, specs, spreads)
        manager = InstrumentUniverseManager(broker, Settings())
        ranked = manager.ranked()
        assert [instrument.symbol for instrument in ranked] == ["GBPUSD", "XAUUSD", "EURUSD"]
        assert ranked[0].spread_usd == 0.1

    def test_zero_affordability_when_min_volume_exceeds_budget(self):
        symbol = "XAUUSD"
        spec = _spec(symbol, spread=0.2)
        broker = FakeBroker([symbol], {symbol: spec}, {symbol: 0.2}, equity=0.001)
        manager = InstrumentUniverseManager(broker, Settings())
        instruments = manager.ranked()
        assert len(instruments) == 1
        assert instruments[0].affordability == 0.0

    def test_affordable_candidates_only(self):
        symbols = ["XAUUSD", "EURUSD"]
        specs = {symbol: _spec(symbol) for symbol in symbols}
        spreads = {"XAUUSD": 0.2, "EURUSD": 0.2}
        broker = FakeBroker(symbols, specs, spreads, equity=100000.0)
        manager = InstrumentUniverseManager(broker, Settings())
        assert {inst.symbol for inst in manager.affordable_candidates()} == {"XAUUSD", "EURUSD"}
