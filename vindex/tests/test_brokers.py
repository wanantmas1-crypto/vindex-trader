"""Tests for the universal broker interface and adapters (Milestone 2)."""

from __future__ import annotations

import time

import pytest

from vindex.brokers import (
    BrokerAdapter,
    BrokerUnavailable,
    DemoBrokerAdapter,
    Mt5BrokerAdapter,
    available_brokers,
    get_broker_adapter,
    select_broker,
)
from vindex.brokers import mt5_broker
from vindex.config import Settings
from vindex.models import Direction, OrderRequest


def _mt5_terminal_connected() -> bool:
    """True only when the MetaTrader 5 terminal answers terminal_info()."""
    mt5 = mt5_broker.mt5
    if mt5 is None:
        return False
    try:
        if mt5.terminal_info():
            return True
        # Terminal may be running but not initialized in this process.
        return bool(mt5.initialize())
    except Exception:
        return False


class TestRegistry:
    def test_get_broker_adapter_demo(self):
        adapter = get_broker_adapter("demo")
        assert isinstance(adapter, BrokerAdapter)
        assert adapter.name == "demo"

    def test_get_broker_adapter_mt5(self):
        adapter = get_broker_adapter("fbs_mt5")
        assert isinstance(adapter, BrokerAdapter)
        assert adapter.name == "fbs_mt5"

    def test_get_broker_adapter_default_is_fbs_mt5(self):
        assert get_broker_adapter().name == "fbs_mt5"

    def test_get_broker_adapter_unknown_raises(self):
        with pytest.raises(BrokerUnavailable):
            get_broker_adapter("no_such_broker")

    def test_available_brokers_returns_dict(self):
        available = available_brokers()
        assert set(available) == {"fbs_mt5", "demo"}
        assert all(isinstance(value, bool) for value in available.values())

    def test_select_broker_demo(self):
        adapter = select_broker(Settings(broker_name="demo"))
        assert adapter.name == "demo"

    def test_select_broker_fails_safe_when_mt5_unavailable(self):
        # Section 5: fail safe — trading is blocked when the broker cannot
        # provide essential information (no terminal); never guessed.
        try:
            select_broker(Settings(broker_name="fbs_mt5"))
        except BrokerUnavailable:
            pass  # acceptable: blocked safely
        else:
            # If MT5 is available and connected, selection is fine too.
            adapter = select_broker(Settings(broker_name="fbs_mt5"))
            assert adapter.name == "fbs_mt5"


class TestDemoBrokerAdapter:
    def test_is_available(self):
        assert DemoBrokerAdapter.is_available() is True

    def test_implements_broker_interface(self):
        adapter = DemoBrokerAdapter()
        assert isinstance(adapter, BrokerAdapter)
        for method in (
            "discover",
            "subscribe_ticks",
            "start",
            "stop",
            "get_historical",
            "place_order",
            "modify_order",
            "cancel_order",
            "close_position",
            "get_positions",
            "calc_profit",
            "calc_margin",
            "heartbeat",
        ):
            assert callable(getattr(adapter, method, None)), method

    def test_discover_returns_capabilities(self):
        adapter = DemoBrokerAdapter()
        capabilities = adapter.discover()
        assert capabilities.broker_id == "demo"
        assert capabilities.account is not None
        assert capabilities.account.account_type == "DEMO"
        assert capabilities.account.account_currency == "USD"
        assert "XAUUSD" in capabilities.specs
        spec = capabilities.specs["XAUUSD"]
        assert spec.contract_size > 0
        assert spec.tick_size > 0
        assert spec.tick_value > 0
        assert spec.min_volume > 0
        assert spec.volume_increment > 0
        assert spec.precision_digits > 0

    def test_spec_for_known_and_unknown_symbols(self):
        adapter = DemoBrokerAdapter()
        assert adapter.spec_for("XAUUSD").symbol == "XAUUSD"
        with pytest.raises(BrokerUnavailable):
            adapter.spec_for("EURUSD")

    def test_place_order_is_accepted(self):
        adapter = DemoBrokerAdapter()
        request = OrderRequest("XAUUSD", Direction.BUY, 1.0, stop_loss=1790.0, take_profit=1810.0)
        result = adapter.place_order(request)
        assert result.accepted is True
        assert isinstance(result.ticket, int)
        assert result.error == ""

    def test_place_order_rejects_below_minimum_volume(self):
        adapter = DemoBrokerAdapter()
        request = OrderRequest("XAUUSD", Direction.BUY, 0.00001)
        result = adapter.place_order(request)
        assert result.accepted is False

    def test_place_order_rejects_unexpected_symbol(self):
        adapter = DemoBrokerAdapter()
        request = OrderRequest("EURUSD", Direction.BUY, 1.0)
        result = adapter.place_order(request)
        assert result.accepted is False

    def test_get_positions_returns_open_positions(self):
        adapter = DemoBrokerAdapter()
        assert adapter.get_positions() == []
        ticket = adapter.place_order(OrderRequest("XAUUSD", Direction.BUY, 1.0)).ticket
        positions = adapter.get_positions("XAUUSD")
        assert len(positions) == 1
        assert positions[0].ticket == ticket
        assert positions[0].direction is Direction.BUY

    def test_close_position(self):
        adapter = DemoBrokerAdapter()
        ticket = adapter.place_order(OrderRequest("XAUUSD", Direction.BUY, 1.0)).ticket
        result = adapter.close_position(ticket)
        assert result.accepted is True
        assert adapter.get_positions() == []

    def test_calc_profit_directional(self):
        adapter = DemoBrokerAdapter()
        spec = adapter.spec_for("XAUUSD")
        entry = 1800.0
        delta = 2 * spec.tick_size  # two ticks up
        buy_profit = adapter.calc_profit("XAUUSD", 1.0, entry, entry + delta, Direction.BUY)
        assert buy_profit == pytest.approx(2 * spec.tick_value)
        sell_profit = adapter.calc_profit("XAUUSD", 1.0, entry, entry + delta, Direction.SELL)
        assert sell_profit == pytest.approx(-2 * spec.tick_value)

    def test_calc_margin_positive(self):
        adapter = DemoBrokerAdapter()
        margin = adapter.calc_margin("XAUUSD", 1.0, 1800.0, Direction.BUY)
        assert margin > 0

    def test_tick_returns_quote(self):
        adapter = DemoBrokerAdapter()
        tick = adapter.tick()
        assert tick.symbol == "XAUUSD"
        assert tick.bid < tick.ask
        assert tick.spread > 0

    def test_get_historical_returns_candles(self):
        adapter = DemoBrokerAdapter()
        candles = adapter.get_historical("XAUUSD", "M1", 5)
        assert len(candles) == 5
        assert all(candle.timeframe == "M1" for candle in candles)
        assert all(candle.close > 0 for candle in candles)
        assert all(candle.high >= candle.low for candle in candles)
        with pytest.raises(BrokerUnavailable):
            adapter.get_historical("XAUUSD", "Y9", 5)

    def test_start_stop_and_tick_feed(self):
        adapter = DemoBrokerAdapter()
        received = []
        adapter.subscribe_ticks("XAUUSD", received.append)
        adapter.start()
        time.sleep(0.2)
        adapter.stop()
        assert len(received) >= 1


class TestMt5BrokerAdapter:
    def test_is_available_returns_bool(self):
        assert isinstance(Mt5BrokerAdapter.is_available(), bool)

    @pytest.mark.skipif(not _mt5_terminal_connected(), reason="MetaTrader 5 terminal is not connected")
    def test_mt5_discover_returns_capabilities(self):
        adapter = Mt5BrokerAdapter()
        capabilities = adapter.discover()
        assert capabilities.broker_id == "fbs_mt5"

    def test_unavailable_broker_raises_safely(self):
        # Section 5: fail safe. When the MT5 API/terminal is not available,
        # essential information is missing and trading is blocked rather than
        # guessed. When connected, verify the adapter is actually available
        # (executable in both environments without mocks).
        adapter = Mt5BrokerAdapter()
        if _mt5_terminal_connected():
            caps = adapter.discover()
            assert caps.broker_id == "fbs_mt5"
            return
        with pytest.raises(BrokerUnavailable):
            adapter.discover()
        with pytest.raises(BrokerUnavailable):
            adapter.place_order(OrderRequest("XAUUSD", Direction.BUY, 1.0))
