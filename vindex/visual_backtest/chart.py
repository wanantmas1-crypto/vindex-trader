"""Chart data manager for visual backtesting (M15.21.1).

Manages candlestick data, indicator calculations, and chart rendering data
for TradingView Lightweight Charts integration.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from vindex.intelligence.indicators import ema, atr, adx, rsi, macd, bollinger_bands
from vindex.intelligence.regime import RegimeDetector
from vindex.intelligence.structure import analyse_structure
from vindex.intelligence.volatility import volatility_stats
from vindex.models import Candle


@dataclass
class CandleData:
    """Candle data formatted for TradingView Lightweight Charts."""
    time: int  # Unix timestamp in seconds
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


@dataclass
class IndicatorData:
    """Indicator data series for chart overlay."""
    name: str
    color: str
    data: list[dict]  # [{time: int, value: float}, ...]
    visible: bool = True
    line_width: int = 1


@dataclass
class TradeMarker:
    """Trade entry/exit marker for chart."""
    time: int
    position: str  # 'aboveBar' or 'belowBar'
    color: str
    shape: str  # 'arrowUp', 'arrowDown', 'circle'
    text: str
    size: int = 1


@dataclass
class PriceLine:
    """Horizontal price line (SL, TP, entry)."""
    price: float
    color: str
    line_width: int = 1
    line_style: int = 0  # 0=solid, 1=dotted, 2=dashed
    text: str = ""
    axis_label_visible: bool = True


@dataclass
class ChartSnapshot:
    """Complete chart data snapshot for rendering."""
    candles: list[CandleData] = field(default_factory=list)
    indicators: list[IndicatorData] = field(default_factory=list)
    trade_markers: list[TradeMarker] = field(default_factory=list)
    price_lines: list[PriceLine] = field(default_factory=list)
    regime_background: list[dict] = field(default_factory=list)
    sr_levels: list[PriceLine] = field(default_factory=list)
    breakout_zones: list[dict] = field(default_factory=list)
    pullback_zones: list[dict] = field(default_factory=list)


class ChartDataManager:
    """Manages chart data preparation for visual backtesting."""

    def __init__(self, config):
        self.config = config
        self._all_candles: list[Candle] = []
        self._indicator_cache: dict[str, list[Optional[float]]] = {}
        self._regime_cache: list = []
        self._structure_cache: list = []
        self._volatility_cache: list = []

    def load_candles(self, candles: list[Candle]) -> None:
        """Load and precompute all data for the candle series."""
        self._all_candles = candles
        self._precompute_indicators()
        self._precompute_regimes()
        self._precompute_structure()

    def _precompute_indicators(self) -> None:
        """Precompute all indicators without look-ahead bias."""
        if not self._all_candles:
            return

        closes = [c.close for c in self._all_candles]
        highs = [c.high for c in self._all_candles]
        lows = [c.low for c in self._all_candles]

        # EMAs
        self._indicator_cache["ema20"] = ema(closes, 20)
        self._indicator_cache["ema50"] = ema(closes, 50)
        self._indicator_cache["ema200"] = ema(closes, 200)

        # ATR
        self._indicator_cache["atr"] = atr(highs, lows, closes, 14)

        # ADX
        self._indicator_cache["adx"] = adx(highs, lows, closes, 14)

        # RSI
        self._indicator_cache["rsi"] = rsi(closes, 14)

        # MACD
        macd_line, signal_line, histogram = macd(closes)
        self._indicator_cache["macd"] = macd_line
        self._indicator_cache["macd_signal"] = signal_line
        self._indicator_cache["macd_hist"] = histogram

        # Bollinger Bands
        bb_upper, bb_middle, bb_lower = bollinger_bands(closes, 20, 2.0)
        self._indicator_cache["bb_upper"] = bb_upper
        self._indicator_cache["bb_middle"] = bb_middle
        self._indicator_cache["bb_lower"] = bb_lower

    def _precompute_regimes(self) -> None:
        """Precompute regime detection for each candle (no look-ahead)."""
        self._regime_cache = []
        for i in range(len(self._all_candles)):
            candles_up_to_i = self._all_candles[:i+1]
            if len(candles_up_to_i) < 50:
                self._regime_cache.append(None)
                continue
            structure = analyse_structure(candles_up_to_i)
            volatility = volatility_stats(candles_up_to_i)
            regime = RegimeDetector().detect(candles_up_to_i, structure, volatility)
            self._regime_cache.append(regime)

    def _precompute_structure(self) -> None:
        """Precompute market structure for each candle."""
        self._structure_cache = []
        self._volatility_cache = []
        for i in range(len(self._all_candles)):
            candles_up_to_i = self._all_candles[:i+1]
            if len(candles_up_to_i) < 20:
                self._structure_cache.append(None)
                self._volatility_cache.append(None)
                continue
            self._structure_cache.append(analyse_structure(candles_up_to_i))
            self._volatility_cache.append(volatility_stats(candles_up_to_i))

    def get_candle_data(self, index: int) -> Optional[CandleData]:
        """Get single candle data for chart."""
        if index < 0 or index >= len(self._all_candles):
            return None
        c = self._all_candles[index]
        return CandleData(
            time=int(c.time.timestamp()),
            open=c.open,
            high=c.high,
            low=c.low,
            close=c.close,
            volume=c.volume,
        )

    def get_candles_up_to(self, index: int) -> list[CandleData]:
        """Get all candles up to index for progressive rendering."""
        return [self.get_candle_data(i) for i in range(min(index + 1, len(self._all_candles)))]

    def get_indicator_data(self, name: str, up_to_index: int) -> IndicatorData:
        """Get indicator data series up to index."""
        colors = {
            "ema20": "#2196F3",
            "ema50": "#FF9800",
            "ema200": "#9C27B0",
            "atr": "#607D8B",
            "adx": "#795548",
            "rsi": "#E91E63",
            "macd": "#3F51B5",
            "macd_signal": "#009688",
            "macd_hist": "#4CAF50",
            "bb_upper": "#FF5722",
            "bb_middle": "#FFC107",
            "bb_lower": "#FF5722",
        }

        values = self._indicator_cache.get(name, [])
        data = []
        for i in range(min(up_to_index + 1, len(values))):
            if values[i] is not None:
                data.append({"time": int(self._all_candles[i].time.timestamp()), "value": values[i]})

        return IndicatorData(
            name=name,
            color=colors.get(name, "#000000"),
            data=data,
        )

    def get_regime_at(self, index: int):
        """Get regime at specific index."""
        if index < 0 or index >= len(self._regime_cache):
            return None
        return self._regime_cache[index]

    def get_structure_at(self, index: int):
        """Get market structure at specific index."""
        if index < 0 or index >= len(self._structure_cache):
            return None
        return self._structure_cache[index]

    def get_volatility_at(self, index: int):
        """Get volatility stats at specific index."""
        if index < 0 or index >= len(self._volatility_cache):
            return None
        return self._volatility_cache[index]

    def get_support_resistance(self, index: int) -> list[PriceLine]:
        """Get support/resistance levels at index."""
        structure = self.get_structure_at(index)
        if not structure:
            return []

        lines = []
        for level in structure.support_levels:
            lines.append(PriceLine(
                price=level,
                color="#4CAF50",
                line_width=1,
                line_style=1,
                text=f"Support {level:.2f}",
            ))
        for level in structure.resistance_levels:
            lines.append(PriceLine(
                price=level,
                color="#F44336",
                line_width=1,
                line_style=1,
                text=f"Resistance {level:.2f}",
            ))
        return lines

    def get_breakout_zones(self, index: int) -> list[dict]:
        """Get breakout zones at index."""
        structure = self.get_structure_at(index)
        if not structure or not structure.break_of_structure:
            return []

        bos = structure.break_of_structure
        return [{
            "time": int(self._all_candles[index].time.timestamp()),
            "price": bos.level,
            "direction": bos.direction,
            "color": "#2196F3" if bos.direction == "bullish" else "#F44336",
        }]

    def get_pullback_zones(self, index: int) -> list[dict]:
        """Get pullback zones at index."""
        structure = self.get_structure_at(index)
        if not structure:
            return []

        zones = []
        # Use available structure attributes for pullback zones
        # swing points can serve as pullback reference levels
        swing_history = structure.swings if structure.swings else []
        for swing in swing_history[-5:]:
            zones.append({
                "start_time": int(swing.time.timestamp()) if hasattr(swing, 'time') else int(self._all_candles[index].time.timestamp()),
                "end_time": int(self._all_candles[index].time.timestamp()),
                "price": swing.level if hasattr(swing, 'level') else 0.0,
                "direction": swing.direction if hasattr(swing, 'direction') else "unknown",
            })
        return zones

    def build_snapshot(self, index: int, open_trade: Optional[dict] = None) -> ChartSnapshot:
        """Build complete chart snapshot for rendering at index."""
        candles = self.get_candles_up_to(index)

        snapshot = ChartSnapshot(
            candles=candles,
        )

        # Add indicators if enabled
        if self.config.show_indicators:
            for name in ["ema20", "ema50", "ema200"]:
                snapshot.indicators.append(self.get_indicator_data(name, index))

        # Add regime background if enabled
        if self.config.show_regime:
            regime = self.get_regime_at(index)
            if regime:
                snapshot.regime_background.append({
                    "time": int(self._all_candles[index].time.timestamp()),
                    "regime": regime.regime.value,
                    "confidence": regime.confidence,
                })

        # Add S/R levels
        if self.config.show_sr_levels:
            snapshot.sr_levels = self.get_support_resistance(index)

        # Add breakout zones
        if self.config.show_breakout_zones:
            snapshot.breakout_zones = self.get_breakout_zones(index)

        # Add pullback zones
        if self.config.show_pullback_zones:
            snapshot.pullback_zones = self.get_pullback_zones(index)

        # Add trade markers and price lines if trade is open
        if open_trade:
            entry_time = int(open_trade["entry_time"].timestamp()) if hasattr(open_trade["entry_time"], 'timestamp') else open_trade["entry_time"]
            direction = open_trade["direction"]

            # Entry marker
            snapshot.trade_markers.append(TradeMarker(
                time=entry_time,
                position="belowBar" if direction == "BUY" else "aboveBar",
                color="#4CAF50" if direction == "BUY" else "#F44336",
                shape="arrowUp" if direction == "BUY" else "arrowDown",
                text=f"Entry {open_trade['entry_price']:.2f}",
            ))

            # SL/TP lines
            if open_trade.get("stop_loss"):
                snapshot.price_lines.append(PriceLine(
                    price=open_trade["stop_loss"],
                    color="#F44336",
                    line_width=2,
                    line_style=2,
                    text=f"SL {open_trade['stop_loss']:.2f}",
                ))
            if open_trade.get("take_profit"):
                snapshot.price_lines.append(PriceLine(
                    price=open_trade["take_profit"],
                    color="#4CAF50",
                    line_width=2,
                    line_style=2,
                    text=f"TP {open_trade['take_profit']:.2f}",
                ))

        return snapshot

    @property
    def total_candles(self) -> int:
        return len(self._all_candles)