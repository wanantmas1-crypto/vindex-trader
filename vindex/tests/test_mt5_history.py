"""Regression tests for reliable MT5 historical retrieval (M14.3, Sections 1-3).

Covers exact API arguments, UTC date boundaries, intermittent failures,
retries and fallback ordering, and rate cleaning (duplicates, invalid OHLC,
unordered rows, newest-N selection). These tests use a fake MT5 module and do
not connect to the terminal or place any orders.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from vindex.brokers import mt5_broker as module
from vindex.brokers.mt5_broker import Mt5BrokerAdapter
from vindex.models import Candle


RECENT_BASE = int(time.time()) - 3600  # approved 2026-12-01: recent timestamps avoid staleness guard


def _row(t: int, o=100.0, h=101.0, l=99.0, c=100.5, v=10):
    return {"time": t, "open": o, "high": h, "low": l, "close": c, "tick_volume": v}


class FakeMT5:
    """Fake MetaTrader5 module: per-method result queues (values or exceptions)."""

    def __init__(self, range_results=None, pos_results=None, from_results=None,
                 tick_time_msc=None):
        self.range_results = list(range_results or [])
        self.pos_results = list(pos_results or [])
        self.from_results = list(from_results or [])
        self.tick_time_msc = tick_time_msc
        self.calls = []

    def symbol_info_tick(self, symbol):
        msc = self.tick_time_msc
        if msc is None:
            msc = int(time.time() * 1000)
        return SimpleNamespace(time_msc=msc, bid=100.0, ask=100.1)

    @staticmethod
    def _next(name, args, queue):
        if not queue:
            return None
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def copy_rates_range(self, symbol, timeframe, date_from, date_to):
        self.calls.append(("copy_rates_range", symbol, timeframe, date_from, date_to))
        return self._next("copy_rates_range", None, self.range_results)

    def copy_rates_from_pos(self, symbol, timeframe, start_pos, count):
        self.calls.append(("copy_rates_from_pos", symbol, timeframe, start_pos, count))
        return self._next("copy_rates_from_pos", None, self.pos_results)

    def copy_rates_from(self, symbol, timeframe, date_from, count):
        self.calls.append(("copy_rates_from", symbol, timeframe, date_from, count))
        return self._next("copy_rates_from", None, self.from_results)


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(module.time, "sleep", lambda *_: None)


def _fetch(fake, count=5):
    monkeypatch_target = module.mt5
    module.mt5 = fake
    try:
        return Mt5BrokerAdapter()._fetch_rates("XAUUSD", 15, count)
    finally:
        module.mt5 = monkeypatch_target


def test_range_primary_returns_sorted_newest(no_sleep):
    b = RECENT_BASE
    fake = FakeMT5(range_results=[[
        _row(b+200), _row(b), _row(b+100),
    ]])
    result = _fetch(fake, count=2)
    assert [row["time"] for row in result] == [b+100, b+200]
    assert fake.calls and fake.calls[0][0] == "copy_rates_range"
    assert not any(call[0] == "copy_rates_from_pos" for call in fake.calls)


def test_utc_boundaries_are_timezone_aware(no_sleep):
    fake = FakeMT5(range_results=[[_row(1000)]])
    _fetch(fake, count=5)
    name, symbol, timeframe, date_from, date_to = fake.calls[0]
    assert name == "copy_rates_range"
    assert symbol == "XAUUSD" and timeframe == 15
    assert date_from.tzinfo is timezone.utc
    assert date_to.tzinfo is timezone.utc
    assert date_from < date_to


def test_range_window_uses_terminal_clock_domain(no_sleep):
    """MT5 compares dates against server-time epochs: add the measured offset.

    Without this the request window stops ~2h short of the genuine present on
    the FBS terminal (M14.3 root-cause finding).
    """
    offset = 7200.0
    fake = FakeMT5(
        range_results=[[_row(1000)]],
        tick_time_msc=int((time.time() + offset) * 1000),
    )
    before = time.time()
    _fetch(fake, count=5)
    date_to = fake.calls[0][4]
    assert date_to.timestamp() >= before + offset - 5
    assert date_to.timestamp() <= time.time() + offset + 5


def test_retries_intermittent_failures(no_sleep):
    b = RECENT_BASE  # approved 2026-12-01
    fake = FakeMT5(range_results=[None, RuntimeError("transient"), [_row(b+1000)]])
    result = _fetch(fake, count=5)
    assert result is not None
    range_calls = [c for c in fake.calls if c[0] == "copy_rates_range"]
    assert len(range_calls) == 3


def test_falls_back_to_from_pos(no_sleep):
    fake = FakeMT5(
        range_results=[None, None, None],
        pos_results=[[_row(1000), _row(1100)]],
    )
    result = _fetch(fake, count=5)
    assert result is not None
    assert len(result) == 2
    assert [c[0] for c in fake.calls][:3] == ["copy_rates_range"] * 3
    assert fake.calls[3][0] == "copy_rates_from_pos"
    assert fake.calls[3][3] == 0  # newest bars: start_pos = 0
    assert fake.calls[3][4] >= 5  # retrieval buffer covers the requested count


def test_all_methods_fail_returns_none(no_sleep):
    fake = FakeMT5(
        range_results=[None, None, None],
        pos_results=[RuntimeError("boom"), None, None],
        from_results=[None, None, None],
    )
    assert _fetch(fake, count=5) is None


def test_cleaning_drops_duplicates_and_invalid_ohlc(no_sleep):
    b = RECENT_BASE
    fake = FakeMT5(range_results=[[
        _row(b),
        _row(b),  # duplicate timestamp
        _row(b+100, o=100.0, h=90.0, l=95.0, c=100.0),  # high < low (invalid)
        _row(b+200),
    ]])
    result = _fetch(fake, count=5)
    assert [row["time"] for row in result] == [b, b+200]
    assert all(row["high"] >= row["low"] for row in result)


def test_old_raw_epoch_is_preserved_by_cleaning(no_sleep):
    """Cleaning must not rewrite an old raw epoch into a recent one."""  # approved 2026-12-01
    old = RECENT_BASE - 1800  # recent but older; avoids staleness guard  # approved 2026-12-01
    fake = FakeMT5(range_results=[[_row(old), _row(old + 3600)]])
    result = _fetch(fake, count=5)
    assert result[0]["time"] == old
    assert datetime.fromtimestamp(result[0]["time"], tz=timezone.utc).year == datetime.fromtimestamp(old, tz=timezone.utc).year  # approved 2026-12-01


# -- completed-candle filtering (M14.3) -----------------------------------------


def _candle(epoch: int, timeframe: str = "M15") -> Candle:
    return Candle(
        symbol="XAUUSD",
        timeframe=timeframe,
        time=datetime.fromtimestamp(epoch, tz=timezone.utc),
        open=100.0,
        high=101.0,
        low=99.0,
        close=100.5,
        volume=1.0,
    )


def test_completed_candles_excludes_forming_newest_bar():
    base = 1_000_000 - (1_000_000 % 900)
    candles = [_candle(base - 900 * i) for i in range(5, -1, -1)]  # base-4500 .. base
    completed = Mt5BrokerAdapter._completed_candles(candles, "M15", base + 450)
    assert [int(c.time.timestamp()) for c in completed] == [
        base - 4500, base - 3600, base - 2700, base - 1800, base - 900,
    ]


def test_completed_candles_includes_bar_closing_exactly_now():
    base = 1_000_000 - (1_000_000 % 900)
    candles = [_candle(base - 900), _candle(base)]
    completed = Mt5BrokerAdapter._completed_candles(candles, "M15", base)
    assert [int(c.time.timestamp()) for c in completed] == [base - 900]


def test_get_historical_drops_forming_bar_and_preserves_count(monkeypatch):
    base = int(time.time()) // 900 * 900
    rows = [_row(base - 900 * i) for i in range(5, -1, -1)]  # 5 complete + forming
    fetched_counts = []

    adapter = Mt5BrokerAdapter()
    adapter._require = lambda: None
    adapter._mt5_timeframe = lambda timeframe: 15
    adapter._terminal_clock = lambda symbol: SimpleNamespace(
        offset_seconds=0.0, normalize_candle=lambda epoch: epoch
    )

    def fake_fetch(symbol, timeframe, count):
        fetched_counts.append(count)
        return list(rows)

    adapter._fetch_rates = fake_fetch
    result = adapter.get_historical("XAUUSD", "M15", 5)

    assert fetched_counts == [6]  # one extra bar requested
    assert len(result) == 5
    assert int(result[-1].time.timestamp()) == base - 900
    assert int(result[0].time.timestamp()) == base - 4500
