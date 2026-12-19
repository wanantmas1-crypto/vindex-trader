import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

from vindex.models import Candle
from tps_replay import run_replay


def make_bar(t, o, h, l, c, spread=20):
    b = Candle(symbol='XAUUSD', timeframe='M1', time=t, open=o, high=h, low=l, close=c, volume=100)
    b.spread_points = spread
    return b


def make_series():
    t0 = datetime(2026, 1, 5, 8, 0, tzinfo=timezone.utc)
    m1 = []
    price = 2000.0
    # build uptrend M1/M5 base
    for i in range(200):
        # gentle uptrend with pullbacks
        c = price + 0.02 * i + (0.3 if i % 10 == 0 else 0)
        o = c - 0.05
        h = c + 0.10
        l = c - 0.10
        m1.append(make_bar(t0 + timedelta(minutes=i), o, h, l, c))
    return m1


def make_m5_from_m1(m1):
    m5 = []
    for i in range(0, len(m1), 5):
        chunk = m1[i:i+5]
        if len(chunk) < 5: break
        m5.append(Candle(symbol='XAUUSD', timeframe='M5', time=chunk[0].time,
                         open=chunk[0].open, high=max(c.high for c in chunk), low=min(c.low for c in chunk), close=chunk[-1].close, volume=sum(c.volume for c in chunk)))
    return m5


def test_no_lookahead_signal_uses_only_past():
    m1 = make_series()
    m5 = make_m5_from_m1(m1)
    mid = 150
    m1_trunc = m1[:mid]
    r_trunc = run_replay(m1_trunc, make_m5_from_m1(m1_trunc), slippage=0.05)
    # same prefix, wildly different future suffix - prefix trade count must be identical
    m1c = m1[:mid] + [make_bar(m1[mid-1].time + timedelta(minutes=k+1), 3000, 3010, 2990, 3005, spread=20) for k in range(30)]
    r3 = run_replay(m1c, make_m5_from_m1(m1c), slippage=0.05)
    assert r_trunc['trades'] == r3['trades']
    assert r_trunc['net_r'] == r3['net_r']
