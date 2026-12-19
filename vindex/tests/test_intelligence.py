"""Tests for market intelligence: indicators, structure, volatility, regime, MTF (Milestone 5)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from vindex.intelligence import (
    Evidence,
    Regime,
    RegimeDetection,
    RegimeDetector,
    MTFAlignment,
    align_timeframes,
    SwingKind,
    SwingPoint,
    StructureResult,
    BreakOfStructure,
    ChangeOfCharacter,
    FairValueGap,
    LiquiditySweep,
    SupplyDemandZone,
    adx,
    atr,
    analyse_structure,
    break_of_structure,
    change_of_character,
    detect_fair_value_gaps,
    detect_liquidity_sweeps,
    detect_support_resistance,
    detect_supply_demand_zones,
    find_swing_points,
    higher_highs,
    lower_lows,
    macd,
    rsi,
    sma,
    ema,
    bollinger_bands,
    VolatilityStats,
    volatility_stats,
)
from vindex.models import Candle


def _candle(index: int, open_: float, high: float, low: float, close: float) -> Candle:
    return Candle(
        "XAUUSD",
        "H1",
        datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(hours=index),
        open_,
        high,
        low,
        close,
    )


class TestIndicators:
    def test_sma(self):
        assert sma([1.0, 2.0, 3.0, 4.0], 2) == [None, 1.5, 2.5, 3.5]

    def test_sma_invalid_period(self):
        with pytest.raises(ValueError):
            sma([1.0], 0)

    def test_ema(self):
        result = ema([1.0, 2.0, 3.0], 2)
        assert result[0] is None
        assert result[1] == pytest.approx(1.5)
        assert result[2] == pytest.approx(2.5)

    def test_rsi_all_gains(self):
        result = rsi([100.0, 101.0, 102.0, 103.0, 104.0], period=3)
        assert result[3] is not None
        assert result[3] == pytest.approx(100.0)

    def test_rsi_flat_series_50(self):
        result = rsi([5.0, 5.0, 5.0, 5.0], period=2)
        assert result[2] is not None
        assert result[2] == pytest.approx(50.0)

    def test_rsi_declining_series_zero(self):
        result = rsi([10.0, 9.0, 8.0, 7.0, 6.0], period=3)
        assert result[3] is not None
        assert result[3] == pytest.approx(0.0)

    def test_atr_flat_series(self):
        highs = [110.0] * 20
        lows = [90.0] * 20
        closes = [100.0] * 20
        values = atr(highs, lows, closes, period=3)
        assert values[3] is not None
        assert values[3] == pytest.approx(20.0)

    def test_bollinger_bands_shape(self):
        prices = [1.0, 2.0, 3.0, 4.0]
        upper, mid, lower = bollinger_bands(prices, period=2)
        assert mid[1] == pytest.approx(1.5)
        assert upper[1] == pytest.approx(2.5)
        assert lower[1] == pytest.approx(0.5)

    def test_macd_known_values(self):
        prices = [10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0]
        line, signal, hist = macd(prices, fast=5, slow=10, signal_period=4)
        assert line[8] is None
        assert line[9] == pytest.approx(2.5)
        assert line[12] == pytest.approx(2.5)
        assert signal[12] == pytest.approx(2.5)
        assert hist[12] == pytest.approx(0.0)

    def test_adx_strong_uptrend(self):
        n = 40
        closes = [100.0 + 0.5 * i for i in range(n)]
        highs = [c + 0.3 for c in closes]
        lows = [c - 0.2 for c in closes]
        values = adx(highs, lows, closes, period=14)
        assert values[14] is not None
        assert values[14] == pytest.approx(100.0)

    def test_adx_flat_series_zero(self):
        n = 20
        closes = [100.0] * n
        highs = [110.0] * n
        lows = [90.0] * n
        values = adx(highs, lows, closes, period=3)
        assert values[3] is not None
        assert values[3] == pytest.approx(0.0)


class TestStructure:
    def test_find_swing_points(self):
        highs = [10.0, 12.0, 11.0, 13.0, 12.0, 14.0, 13.0, 15.0]
        lows = [8.0, 9.0, 7.0, 9.0, 8.0, 10.0, 9.0, 11.0]
        swings = find_swing_points(highs, lows, lookback=1)
        kinds = [(s.index, s.price, s.kind) for s in swings]
        assert (1, 12.0, SwingKind.HIGH) in kinds
        assert (2, 7.0, SwingKind.LOW) in kinds

    def test_higher_highs_and_lower_lows(self):
        swings = [
            SwingPoint(0, 100.0, SwingKind.HIGH),
            SwingPoint(1, 80.0, SwingKind.LOW),
            SwingPoint(2, 120.0, SwingKind.HIGH),
            SwingPoint(3, 70.0, SwingKind.LOW),
        ]
        assert [s.price for s in higher_highs(swings)] == [100.0, 120.0]
        assert [s.price for s in lower_lows(swings)] == [80.0, 70.0]

    def test_break_of_structure(self):
        swings = [
            SwingPoint(0, 100.0, SwingKind.HIGH),
            SwingPoint(1, 80.0, SwingKind.LOW),
            SwingPoint(2, 120.0, SwingKind.HIGH),
            SwingPoint(3, 90.0, SwingKind.LOW),
            SwingPoint(4, 110.0, SwingKind.HIGH),
            SwingPoint(5, 60.0, SwingKind.LOW),
        ]
        bos = break_of_structure(swings)
        assert bos is not None
        assert bos.direction == "bearish"
        assert bos.level == 60.0

    def test_change_of_character_bearish(self):
        swings = [
            SwingPoint(0, 100.0, SwingKind.HIGH),
            SwingPoint(1, 80.0, SwingKind.LOW),
            SwingPoint(2, 120.0, SwingKind.HIGH),
            SwingPoint(3, 70.0, SwingKind.LOW),
            SwingPoint(4, 90.0, SwingKind.HIGH),
        ]
        choch = change_of_character(swings)
        assert choch is not None
        assert choch.direction == "bearish"

    def test_detect_short_sweep(self):
        candles = [
            _candle(0, 100.0, 105.0, 95.0, 100.0),
            _candle(1, 100.0, 105.0, 95.0, 100.0),
            _candle(2, 100.0, 105.0, 95.0, 100.0),
            _candle(3, 100.0, 110.0, 80.0, 94.6),
        ]
        sweeps = detect_liquidity_sweeps(candles)
        assert any(sweep.direction == "short" for sweep in sweeps)

    def test_detect_long_sweep(self):
        candles = [
            _candle(0, 100.0, 105.0, 95.0, 100.0),
            _candle(1, 100.0, 105.0, 95.0, 100.0),
            _candle(2, 100.0, 105.0, 95.0, 100.0),
            _candle(3, 100.0, 110.0, 90.0, 94.0),
        ]
        sweeps = detect_liquidity_sweeps(candles)
        assert any(sweep.direction == "long" for sweep in sweeps)

    def test_detect_support_resistance(self):
        swings = [
            SwingPoint(0, 100.0, SwingKind.HIGH),
            SwingPoint(1, 90.0, SwingKind.LOW),
            SwingPoint(2, 95.0, SwingKind.HIGH),
            SwingPoint(3, 80.0, SwingKind.LOW),
        ]
        supports, resistances = detect_support_resistance(swings)
        assert supports == [80.0, 90.0]
        assert resistances == [95.0, 100.0]

    def test_detect_supply_demand_zones(self):
        candles = [_candle(0, 100.0, 105.0, 95.0, 100.0) for _ in range(6)]
        zones = detect_supply_demand_zones(candles)
        assert all(zone.direction in ("bull", "bear") for zone in zones)
        for zone in zones:
            assert zone.top >= zone.bottom

    def test_detect_fair_value_gaps(self):
        candles = [
            _candle(0, 100.0, 100.0, 90.0, 90.0),
            _candle(1, 95.0, 98.0, 92.0, 93.0),
            _candle(2, 111.0, 115.0, 110.0, 112.0),
        ]
        gaps = detect_fair_value_gaps(candles)
        assert len(gaps) == 1
        assert gaps[0].direction == "bull"
        assert gaps[0].top == pytest.approx(110.0)
        assert gaps[0].bottom == pytest.approx(100.0)

    def test_analyse_structure_flat(self):
        candles = [_candle(i, 100.0, 101.0, 99.0, 100.0) for i in range(6)]
        result = analyse_structure(candles)
        assert result.swings
        assert result.break_of_structure is None


class TestVolatility:
    def test_volatility_stats_flat_series(self):
        candles = [_candle(i, 100.0, 110.0, 90.0, 100.0) for i in range(20)]
        stats = volatility_stats(candles, period=3)
        assert stats.atr_mean is not None
        assert stats.atr_mean == pytest.approx(20.0)
        assert stats.atr_max == pytest.approx(20.0)
        assert stats.compression_ratio is not None
        assert stats.compressed is False

    def test_volatility_stats_no_data(self):
        stats = volatility_stats([_candle(0, 100.0, 101.0, 99.0, 100.0)], period=3)
        assert stats.atr_mean is None
        assert stats.compressed is False


class TestRegimeDetector:
    def _detect(self, candles, structure, volatility):
        return RegimeDetector().detect(candles, structure, volatility)

    def test_strong_bullish_trend(self):
        candles = [
            _candle(i, 100.0 + 0.5 * i + 0.3, 100.0 + 0.5 * i + 0.3, 100.0 + 0.5 * i - 0.2, 100.0 + 0.5 * i + 0.3)
            for i in range(40)
        ]
        structure = analyse_structure(candles)
        volatility = VolatilityStats([], None, None, None, None, False)
        detection = self._detect(candles, structure, volatility)
        assert detection.regime is Regime.STRONG_BULLISH_TREND
        assert detection.confidence > 0.9
        assert metrics_contains(detection, "adx", 100.0)

    def test_sideways_regime(self):
        candles = [_candle(i, 100.0, 101.0, 99.0, 100.0) for i in range(20)]
        structure = analyse_structure(candles)
        volatility = VolatilityStats([], None, None, None, None, False)
        detection = self._detect(candles, structure, volatility)
        assert detection.regime is Regime.SIDEWAYS

    def test_reversal_regime(self):
        structure = StructureResult(
            swings=[],
            break_of_structure=None,
            change_of_character=ChangeOfCharacter("bearish", 70.0, 3),
            liquidity_sweeps=[],
            support_levels=[],
            resistance_levels=[],
            supply_zones=[],
            demand_zones=[],
            fair_value_gaps=[],
        )
        candles = [_candle(i, 100.0, 101.0, 99.0, 100.0) for i in range(20)]
        detection = RegimeDetector().detect(candles, structure, VolatilityStats([], None, None, None, None, False))
        assert detection.regime is Regime.REVERSAL

    def test_uncertain_on_insufficient_data(self):
        detection = RegimeDetector().detect([_candle(0, 100.0, 101.0, 99.0, 100.0)], StructureResult([], None, None, [], [], [], [], [], []), VolatilityStats([], None, None, None, None, False))
        assert detection.regime is Regime.UNCERTAIN

    def test_high_volatility_evidence(self):
        volatility = VolatilityStats([], 50.0, 60.0, 40.0, 0.4, True)
        structure = StructureResult([], None, None, [], [], [], [], [], [])
        candles = [_candle(i, 100.0, 101.0, 99.0, 100.0) for i in range(20)]
        detection = RegimeDetector().detect(candles, structure, volatility)
        names = {e.name for e in detection.evidence}
        assert "low_volatility" in names


def metrics_contains(detection: RegimeDetection, key: str, value: float) -> bool:
    actual = detection.metrics.get(key)
    return actual is not None and actual >= value * 0.99


class TestMultiTimeframe:
    def test_aligned_same_direction(self):
        d = RegimeDetection(Regime.SIDEWAYS, 0.5, [Evidence("t", "bullish", 1.0)])
        alignment = align_timeframes({"H1": d, "H4": d})
        assert alignment.aligned is True
        assert alignment.directions["H1"] == "bullish"

    def test_misaligned_directions(self):
        bull = RegimeDetection(Regime.SIDEWAYS, 0.5, [Evidence("t", "bullish", 1.0)])
        bear = RegimeDetection(Regime.SIDEWAYS, 0.5, [Evidence("t", "bearish", 1.0)])
        alignment = align_timeframes({"H1": bull, "H4": bear})
        assert alignment.aligned is False

    def test_neutral_timeframe_not_aligned(self):
        bull = RegimeDetection(Regime.SIDEWAYS, 0.5, [Evidence("t", "bullish", 1.0)])
        neutral = RegimeDetection(Regime.SIDEWAYS, 0.5, [])
        alignment = align_timeframes({"H1": bull, "H4": neutral})
        assert alignment.aligned is False

    def test_all_neutral_is_not_aligned(self):
        neutral = RegimeDetection(Regime.SIDEWAYS, 0.5, [])
        alignment = align_timeframes({"H1": neutral, "H4": neutral})
        assert alignment.aligned is False


def test_import_surface():
    # Regression guard for the package surface (Section 16).
    import vindex.intelligence as i

    assert i.Regime.STRONG_BULLISH_TREND is not None
    assert i.SwingKind.HIGH is not None
