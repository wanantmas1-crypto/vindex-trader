"""Pure price indicators (Milestone 5: market intelligence).

All functions are pure over lists of prices/highs/lows/closes: no side
effects, no look-ahead (completed candles only). Aligned lists return None
where the indicator is not yet computable (insufficient window).
"""

from __future__ import annotations

from typing import Optional


def _validate_period(period: int) -> None:
    if not isinstance(period, int) or period < 1:
        raise ValueError(f"period must be an integer >= 1, got {period!r}")


def sma(prices: list[float], period: int) -> list[Optional[float]]:
    """Simple moving average aligned with prices: result[i] = mean of
    prices[i-period+1..i]; None before the first full window."""
    _validate_period(period)
    result: list[Optional[float]] = [None] * len(prices)
    running = 0.0
    for i, price in enumerate(prices):
        running += price
        if i >= period:
            running -= prices[i - period]
        if i >= period - 1:
            result[i] = running / period
    return result


def ema(prices: list[float], period: int) -> list[Optional[float]]:
    """Exponential moving average (Wilder smoothing), aligned.

    result[period-1] = mean of prices[:period]; then ema[i] = ema[i-1] +
    2/(period+1) * (prices[i] - ema[i-1]).
    """
    _validate_period(period)
    result: list[Optional[float]] = [None] * len(prices)
    if len(prices) < period:
        return result
    result[period - 1] = sum(prices[:period]) / period
    k = 2.0 / (period + 1.0)
    for i in range(period, len(prices)):
        result[i] = result[i - 1] + k * (prices[i] - result[i - 1])
    return result


def _ema_series(values: list[Optional[float]], period: int) -> list[Optional[float]]:
    """EMA over a series that may contain None entries (aligned to non-None)."""
    _validate_period(period)
    result: list[Optional[float]] = [None] * len(values)
    indices = [i for i, value in enumerate(values) if value is not None]
    if len(indices) < period:
        return result
    ema_values: list[Optional[float]] = [None] * len(indices)
    ema_values[period - 1] = sum(values[i] for i in indices[:period]) / period
    k = 2.0 / (period + 1.0)
    for j in range(period, len(indices)):
        ema_values[j] = ema_values[j - 1] + k * (values[indices[j]] - ema_values[j - 1])
    for j, i in enumerate(indices):
        if ema_values[j] is not None:
            result[i] = ema_values[j]
    return result


def _rsi_value(avg_gain: float, avg_loss: float) -> float:
    if avg_loss <= 0 and avg_gain <= 0:
        return 50.0
    if avg_loss <= 0:
        return 100.0
    if avg_gain <= 0:
        return 0.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def rsi(prices: list[float], period: int = 14) -> list[Optional[float]]:
    """Relative Strength Index (Wilder), aligned; first valid at index `period`."""
    _validate_period(period)
    n = len(prices)
    result: list[Optional[float]] = [None] * n
    if n <= period:
        return result
    gains = [0.0] * n
    losses = [0.0] * n
    for i in range(1, n):
        diff = prices[i] - prices[i - 1]
        if diff > 0:
            gains[i] = diff
        elif diff < 0:
            losses[i] = -diff
    avg_gain = sum(gains[1 : period + 1]) / period
    avg_loss = sum(losses[1 : period + 1]) / period
    result[period] = _rsi_value(avg_gain, avg_loss)
    for i in range(period + 1, n):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        result[i] = _rsi_value(avg_gain, avg_loss)
    return result


def atr(highs: list[float], lows: list[float], closes: list[float], period: int = 14) -> list[Optional[float]]:
    """Average True Range (Wilder), aligned; first valid at index `period`."""
    n = len(closes)
    result: list[Optional[float]] = [None] * n
    if n <= period:
        return result
    trs = [0.0] * n
    for i in range(1, n):
        trs[i] = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
    avg_tr = sum(trs[1 : period + 1]) / period
    result[period] = avg_tr
    for i in range(period + 1, n):
        avg_tr = (avg_tr * (period - 1) + trs[i]) / period
        result[i] = avg_tr
    return result


def bollinger_bands(prices: list[float], period: int = 20, deviations: float = 2.0):
    """Bollinger bands as (upper, middle, lower), each aligned with prices."""
    _validate_period(period)
    mid = sma(prices, period)
    upper: list[Optional[float]] = [None] * len(prices)
    lower: list[Optional[float]] = [None] * len(prices)
    for i in range(period - 1, len(prices)):
        window = prices[i - period + 1 : i + 1]
        mean = sum(window) / period
        variance = sum((p - mean) ** 2 for p in window) / period
        sd = variance**0.5
        upper[i] = mean + deviations * sd
        lower[i] = mean - deviations * sd
    return upper, mid, lower


def macd(prices: list[float], fast: int = 12, slow: int = 26, signal_period: int = 9):
    """MACD as (macd_line, signal_line, histogram), aligned with prices."""
    _validate_period(fast)
    _validate_period(slow)
    _validate_period(signal_period)
    ema_fast = ema(prices, fast)
    ema_slow = ema(prices, slow)
    macd_line: list[Optional[float]] = [None] * len(prices)
    for i in range(len(prices)):
        if ema_fast[i] is not None and ema_slow[i] is not None:
            macd_line[i] = ema_fast[i] - ema_slow[i]
    signal_line = _ema_series(macd_line, signal_period)
    histogram = [
        (m - s) if (m is not None and s is not None) else None
        for m, s in zip(macd_line, signal_line)
    ]
    return macd_line, signal_line, histogram


def _dx(avg_plus: float, avg_minus: float, avg_tr: float) -> float:
    if avg_tr <= 0:
        return 0.0
    di_plus = 100.0 * avg_plus / avg_tr
    di_minus = 100.0 * avg_minus / avg_tr
    total = di_plus + di_minus
    if total <= 0:
        return 0.0
    return 100.0 * abs(di_plus - di_minus) / total


def adx(highs: list[float], lows: list[float], closes: list[float], period: int = 14) -> list[Optional[float]]:
    """Average Directional Index (simplified ADX), aligned; first valid at `period`.

    PlusDM/MinusDM per Wilder; ADX = smoothed DX of +DI/-DI spread.
    """
    n = len(closes)
    result: list[Optional[float]] = [None] * n
    if n <= period:
        return result
    plus_dm = [0.0] * n
    minus_dm = [0.0] * n
    trs = [0.0] * n
    for i in range(1, n):
        up = highs[i] - highs[i - 1]
        down = lows[i - 1] - lows[i]
        plus_dm[i] = up if (up > 0 and up > down) else 0.0
        minus_dm[i] = down if (down > 0 and down > up) else 0.0
        trs[i] = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
    avg_plus = sum(plus_dm[1 : period + 1]) / period
    avg_minus = sum(minus_dm[1 : period + 1]) / period
    avg_tr = sum(trs[1 : period + 1]) / period
    adx_value = _dx(avg_plus, avg_minus, avg_tr)
    result[period] = adx_value
    for i in range(period + 1, n):
        avg_plus = ((period - 1) * avg_plus + plus_dm[i]) / period
        avg_minus = ((period - 1) * avg_minus + minus_dm[i]) / period
        avg_tr = ((period - 1) * avg_tr + trs[i]) / period
        adx_value = ((period - 1) * adx_value + _dx(avg_plus, avg_minus, avg_tr)) / period
        result[i] = adx_value
    return result


def vwap(highs: list[float], lows: list[float], closes: list[float], volumes: list[float], period: int = 20) -> list[Optional[float]]:
    """Rolling VWAP over typical price * volume."""
    _validate_period(period)
    n = min(len(highs), len(lows), len(closes), len(volumes))
    out: list[Optional[float]] = [None] * n
    for i in range(n):
        start = max(0, i - period + 1)
        pv = 0.0
        vv = 0.0
        ok = True
        for j in range(start, i + 1):
            h,l,c,v = highs[j], lows[j], closes[j], volumes[j]
            if None in (h,l,c,v):
                ok = False; break
            vol = float(v) if float(v) > 0 else 1.0
            tp = (float(h)+float(l)+float(c))/3.0
            pv += tp * vol
            vv += vol
        if ok and vv > 0:
            out[i] = pv / vv
    return out
