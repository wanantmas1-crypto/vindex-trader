"""FBS / MetaTrader 5 broker adapter (Milestones 2, 3: universal broker independence).

Everything read from the broker is discovered at runtime through the MetaTrader 5
API (Section 5 of the specification: account type/currency, instrument specs,
tick size/value, contract size, volume limits, profit/margin calculations,
order types, execution modes, restrictions, precision, etc.). When essential
information is missing or the terminal is not connected, this adapter raises
`BrokerUnavailable` and trading is blocked rather than guessed.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from vindex.brokers.base import (
    BrokerAccount,
    BrokerAdapter,
    BrokerCapabilities,
    BrokerSpec,
    BrokerUnavailable,
)
from vindex.instruments.restriction import filter_instruments
from vindex.config.settings import Settings
from vindex.log import log_event, log_warning
from vindex.market.data_validation import timeframe_step_seconds
from vindex.market.terminal_time import TerminalClock
from vindex.models import Candle, Direction, OrderRequest, OrderResult, Position, Tick

try:  # The user's MetaTrader 5 installation provides this module.
    import MetaTrader5 as mt5  # type: ignore
except Exception:  # pragma: no cover - depends on user's MT5 installation
    mt5 = None

_TIMEFRAMES = ("M1", "M5", "M15", "M30", "H1", "H4", "D1")


def _rate_value(rate, name: str, default):
    """Read a field from an MT5 rates row (dict, object or numpy void)."""
    if isinstance(rate, dict):
        value = rate.get(name)
    else:
        try:
            value = rate[name]
        except Exception:  # noqa: BLE001 - structured rows vary by build
            value = getattr(rate, name, None)
    return default if value is None else value


class Mt5BrokerAdapter(BrokerAdapter):
    """FBS/MT5 adapter: universal broker adapter backed by the MT5 Python API."""

    name = "fbs_mt5"

    def __init__(self) -> None:
        # Suppresses republishing the identical live quote every feed poll;
        # a no-change poll is not a real tick and must not trigger duplicate
        # validation warnings (Section 11). Keys are per symbol.
        self._last_feed_keys: dict[str, tuple] = {}

    @staticmethod
    def is_available() -> bool:
        return mt5 is not None

    def initialize(self) -> None:
        """Idempotently establish the MetaTrader 5 API connection (Section 5)."""
        if mt5 is None:
            raise BrokerUnavailable(
                "MetaTrader 5 API is not available in this environment "
                "(install the MetaTrader 5 Python package and connect the terminal)"
            )
        if mt5.terminal_info():
            return
        try:
            mt5.initialize()
        except Exception as exc:  # noqa: BLE001 - fail safe
            raise BrokerUnavailable(f"MetaTrader 5 initialize failed: {exc}") from exc
        if not mt5.terminal_info():
            raise BrokerUnavailable("MetaTrader 5 terminal is not connected")

    def _require(self) -> None:
        if mt5 is None:
            raise BrokerUnavailable(
                "MetaTrader 5 API is not available in this environment "
                "(install the MetaTrader 5 Python package and connect the terminal)"
            )
        if not mt5.terminal_info():
            raise BrokerUnavailable("MetaTrader 5 terminal is not connected")

    @staticmethod
    def _field(obj, *names, default=None):
        """Defensive attribute read: returns the first non-None attribute, or default."""
        for name in names:
            value = getattr(obj, name, None)
            if value is not None:
                return value
        return default

    # -- discovery -----------------------------------------------------------------

    def discover(self, symbol: Optional[str] = None) -> BrokerCapabilities:
        self._require()
        account = mt5.account_info()
        if account is None:
            raise BrokerUnavailable("MetaTrader 5 account info is unavailable")

        trade_mode = self._field(account, "trade_mode")
        account_type = "real"
        if trade_mode is not None:
            demo_mode = getattr(mt5, "ACCOUNT_TRADE_MODE_DEMO", None)
            if demo_mode is None:
                demo_mode = getattr(mt5, "ACCOUNT_TRADEMODE_DEMO", None)
            if demo_mode is not None and trade_mode == demo_mode:
                account_type = "DEMO"
        account_currency = self._field(account, "currency") or ""
        account_number = self._field(account, "login", "account_login", default="") or ""

        # The universal interface requires discover() to report the
        # configured instrument even when no symbol is passed: use the
        # system default symbol (Section 5).
        if symbol is None:
            symbol = Settings().symbol
        specs = {}
        spreads_usd: dict = {}
        commissions_usd: dict = {}
        swaps_long_usd: dict = {}
        swaps_short_usd: dict = {}
        if symbol:
            spec = self._read_spec(symbol)
            specs[symbol] = spec
            spreads_usd[symbol] = float(spec.extras.get("spread_usd", 0.0) or 0.0)
            commissions_usd[symbol] = float(spec.extras.get("commission_usd", 0.0) or 0.0)
            swaps_long_usd[symbol] = float(spec.extras.get("swap_long_usd", 0.0) or 0.0)
            swaps_short_usd[symbol] = float(spec.extras.get("swap_short_usd", 0.0) or 0.0)

        account_info = BrokerAccount(
            account_number=str(account_number),
            account_currency=account_currency,
            account_type=account_type,
            account_leverage=int(self._field(account, "leverage", "account_leverage", default=0) or 0),
            balance=float(self._field(account, "balance", default=0.0) or 0.0),
            equity=float(self._field(account, "equity", default=0.0) or 0.0),
            margin_used=float(self._field(account, "margin", default=0.0) or 0.0),
            free_margin=float(self._field(account, "margin_free", default=0.0) or 0.0),
            trading_allowed=bool(self._field(account, "trade_allowed", default=True)),
            hedging=bool(self._field(account, "hedge_mode", default=True)),
        )

        return BrokerCapabilities(
            broker_id="fbs_mt5",
            broker_name="FBS via MetaTrader 5",
            account=account_info,
            specs=specs,
            order_types=self._field(account, "order_types", default=("BUY", "SELL")),
            execution_mode="instant",
            spreads_usd=spreads_usd,
            commissions_usd=commissions_usd,
            swaps_long_usd=swaps_long_usd,
            swaps_short_usd=swaps_short_usd,
        )

    def _read_spec(self, symbol: str) -> BrokerSpec:
        info = mt5.symbol_info(symbol)
        if info is None:
            raise BrokerUnavailable(f"MetaTrader 5 has no symbol info for {symbol!r}")
        tick_size = self._field(info, "point", "tick_size")
        contract_size = self._field(info, "contract_size", "trade_contract_size")
        min_volume = self._field(info, "min_volume", "volume_min")
        if tick_size is None or contract_size is None or min_volume is None:
            raise BrokerUnavailable(
                f"MetaTrader 5 did not provide tick size, contract size and min volume for {symbol!r}"
            )
        max_volume = self._field(info, "max_volume", "trade_max_volume", "volume_max")
        volume_increment = self._field(info, "volume_increment", "volume_step", "min_volume")
        contract = float(contract_size)
        point = float(tick_size)
        # Cost components (Section 10): MT5 publishes spread and swaps in
        # points; convert to account currency per unit of volume.
        spread_points = float(self._field(info, "spread", default=0.0) or 0.0)
        commission = float(self._field(info, "trade_commission", default=0.0) or 0.0)
        swap_long = abs(float(self._field(info, "swap_long", default=0.0) or 0.0))
        swap_short = abs(float(self._field(info, "swap_short", default=0.0) or 0.0))
        return BrokerSpec(
            symbol=symbol,
            contract_size=contract,
            tick_size=point,
            tick_value=float(self._field(info, "trade_tick_value", default=1.0) or 1.0),
            min_volume=float(min_volume),
            max_volume=float(max_volume) if max_volume is not None else 0.0,
            volume_increment=float(volume_increment) if volume_increment else 0.0,
            precision_digits=int(self._field(info, "digits", default=5) or 5),
            extras={
                "spread_usd": spread_points * point,
                "commission_usd": commission,
                "swap_long_usd": swap_long * point * contract,
                "swap_short_usd": swap_short * point * contract,
            },
        )

    def spec_for(self, symbol: str) -> BrokerSpec:
        capabilities = self.discover(symbol)
        return capabilities.specs[symbol]

    def available_symbols(self) -> list[str]:
        """All visible, selected, tradable symbols advertised by the terminal.

        PERMANENT INSTRUMENT RESTRICTION (2026-11-21): XAUUSD ONLY.
        Returns only XAUUSD and validated XAUUSD suffixes.
        """
        symbols: list[str] = []
        try:
            names = mt5.symbols_get() or []
        except Exception:  # noqa: BLE001
            return symbols
        for info in names:
            if info is None:
                continue
            name = getattr(info, "name", "")
            if not name:
                continue
            if getattr(info, "visible", True) and getattr(info, "select", True):
                symbols.append(name)
        # Filter to XAUUSD only (including validated suffixes)
        return filter_instruments(symbols)

    def live_status(self, symbol: str) -> bool:
        try:
            info = mt5.symbol_info(symbol)
        except Exception:  # noqa: BLE001
            return False
        return info is not None and bool(getattr(info, "visible", True)) and bool(getattr(info, "select", True))

    def cost_metrics(self, symbol: str) -> dict:
        info = mt5.symbol_info(symbol)
        if info is None:
            raise BrokerUnavailable(f"MetaTrader 5 has no symbol info for {symbol!r}")
        point = float(self._field(info, "point", default=0.0) or 0.0)
        spread_points = float(self._field(info, "spread", default=0.0) or 0.0)
        commission = float(self._field(info, "trade_commission", default=0.0) or 0.0)
        swap_long = abs(float(self._field(info, "swap_long", default=0.0) or 0.0)) * point
        swap_short = abs(float(self._field(info, "swap_short", default=0.0) or 0.0)) * point
        return {
            "spread": spread_points * point,
            "commission": commission,
            "swap_long": swap_long,
            "swap_short": swap_short,
        }

    # -- tick feed -----------------------------------------------------------------

    def _terminal_clock(self, symbol: str) -> TerminalClock:
        """Terminal clock: the measured terminal-vs-system offset (M14.2).

        The FBS terminal stamps quote timestamps ~2h ahead of the system
        clock; the offset is measured against a live tick and reused so
        ticks/candle times are normalized into the system domain.

        Guard: if the tick used for measurement is stale (e.g. weekend/startup
        before market open), the computed offset can be wildly wrong. Reject
        implausible offsets and retry on next call instead of caching them.
        """
        clock = getattr(self, "_clock", None)
        if clock is not None:
            return clock

        info = mt5.symbol_info_tick(symbol)
        if info is not None and info.time_msc:
            measured = TerminalClock.measure(info.time_msc / 1000.0)
            # Normal broker/server TZ offsets are within ~14h; stale-tick
            # measurement can produce multi-day offsets. Do not cache those.
            if abs(float(measured.offset_seconds)) <= 14 * 3600:
                self._clock = measured
                log_event("broker.mt5.terminal_clock", offset_seconds=measured.offset_seconds)
                return self._clock
            log_event(
                "broker.mt5.terminal_clock_rejected",
                offset_seconds=measured.offset_seconds,
                tick_time_msc=int(info.time_msc),
                reason="implausible_offset_stale_tick",
            )
            return TerminalClock(offset_seconds=0.0)

        # No tick available; don't cache so we can measure when tick arrives.
        return TerminalClock(offset_seconds=0.0)

    def subscribe_ticks(self, symbol: str, callback: Callable[[Optional[Tick]], None]) -> None:
        self._require()
        thread = threading.Thread(target=self._tick_loop, args=(symbol, callback), daemon=True)
        thread.start()

    def _tick_loop(self, symbol: str, callback: Callable[[Optional[Tick]], None]) -> None:
        while True:
            try:
                self._require()
                info = mt5.symbol_info_tick(symbol)
                if info is not None and info.time_msc:
                    new_key = (int(info.time_msc), float(info.bid), float(info.ask))
                    if self._last_feed_keys.get(symbol) == new_key:
                        time.sleep(0.1)
                        continue
                    self._last_feed_keys[symbol] = new_key
                    clock = self._terminal_clock(symbol)
                    time_dt = datetime.fromtimestamp(clock.normalize_msc(info.time_msc), tz=timezone.utc)
                    tick = Tick(
                        symbol=symbol,
                        time=time_dt,
                        bid=float(info.bid),
                        ask=float(info.ask),
                        spread=float(info.ask - info.bid),
                        volume=getattr(info, "volume", None),
                    )
                    callback(tick)
            except BrokerUnavailable:
                return  # terminal gone: stop the feed thread.
            except Exception as exc:  # noqa: BLE001 - keep the feed alive on errors
                log_warning("broker.mt5.tick_error", symbol=symbol, error=str(exc))
            time.sleep(0.1)

    def start(self) -> None:
        self._require()
        log_event("broker.mt5.start")

    def stop(self) -> None:
        log_event("broker.mt5.stop")

    def heartbeat(self) -> bool:
        try:
            self._require()
            return bool(mt5.terminal_info() is not None)
        except BrokerUnavailable:
            return False

    # -- historical data ------------------------------------------------------------

    def get_historical(self, symbol: str, timeframe: str, count: int) -> list[Candle]:
        self._require()
        mt5_timeframe = self._mt5_timeframe(timeframe)
        if mt5_timeframe is None:
            raise BrokerUnavailable(f"MetaTrader 5 has no timeframe mapping for {timeframe!r}")
        # Request one extra bar: MT5 includes the currently forming bar,
        # which must not enter analysis (Section 6 analyses completed
        # candles only). The extra bar keeps the returned count intact after
        # the incomplete newest bar is dropped.
        rates = self._fetch_rates(symbol, mt5_timeframe, count + 1)
        if rates is None or len(rates) == 0:
            raise BrokerUnavailable(
                f"MetaTrader 5 returned no historical data for {symbol!r} on {timeframe}"
            )
        clock = self._terminal_clock(symbol)
        # Plausibility check BEFORE normalization (M14.3, Section 1): the
        # terminal stamps candle times ~clock.offset_seconds ahead of the
        # system clock, so a plausible raw time is <= system_now + offset +
        # tolerance; implausible epochs are rejected rather than masked by
        # normalization. Old (but plausible) data is handled by the data-
        # quality gate (maximum candle age per timeframe).
        now = datetime.now(timezone.utc)
        raw_ceiling = now.timestamp() + clock.offset_seconds + 300.0
        plausible_rates = []
        for rate in rates:
            raw = int(_rate_value(rate, "time", 0))
            if raw > 0 and raw <= raw_ceiling:
                plausible_rates.append(rate)
            else:
                log_warning(
                    "broker.mt5.implausible_candle_time",
                    symbol=symbol, timeframe=timeframe, raw_time=raw,
                )
        if not plausible_rates:
            raise BrokerUnavailable(
                f"MetaTrader 5 returned no plausible historical data for {symbol!r} on {timeframe}"
            )
        candles = []
        for rate in plausible_rates:
            candles.append(
                Candle(
                    symbol=symbol,
                    timeframe=timeframe,
                    time=datetime.fromtimestamp(
                        clock.normalize_candle(int(_rate_value(rate, "time", 0))), tz=timezone.utc
                    ),
                    open=float(_rate_value(rate, "open", 0.0)),
                    high=float(_rate_value(rate, "high", 0.0)),
                    low=float(_rate_value(rate, "low", 0.0)),
                    close=float(_rate_value(rate, "close", 0.0)),
                    volume=float(_rate_value(rate, "tick_volume", 0.0) or 0),
                )
            )
        completed = self._completed_candles(candles, timeframe, now.timestamp())
        return completed[-count:]

    @staticmethod
    def _completed_candles(
        candles: list[Candle], timeframe: str, now_epoch: float
    ) -> list[Candle]:
        """Keep only candles whose full period has elapsed (M14.3).

        MT5 returns the currently forming bar as the newest row. Its close is
        provisional and must not drive structure, volatility or decisions.
        A bar is complete once ``open_time + timeframe_step <= now``.
        """
        step = timeframe_step_seconds(timeframe)
        return [candle for candle in candles if candle.time.timestamp() + step <= now_epoch]

    def _fetch_rates(self, symbol: str, mt5_timeframe: int, count: int):
        """Retrieve MT5 rates with priority given to the most reliable method.

        Priority (M14.3, based on diagnostic evidence):
        1. copy_rates_range with appropriate UTC date range — proven to return
           thousands of candles on the FBS terminal.
        2. copy_rates_from_pos — fallback for recent bars when range fails.
        3. copy_rates_from — fallback when date-from works but range doesn't.

        Returns validated, deduplicated, chronologically sorted rates, or None.
        """
        now = datetime.now(timezone.utc)
        clock = self._terminal_clock(symbol)
        # MT5 compares date arguments against bar epochs in the terminal's
        # server clock domain (the FBS terminal runs ~7200s ahead of the
        # system clock). Convert the UTC request window into that domain so
        # the range actually includes bars up to the genuine present instead
        # of silently stopping ~2h short (M14.3 root-cause fix).
        server_now = datetime.fromtimestamp(
            now.timestamp() + clock.offset_seconds, tz=timezone.utc
        )

        # Determine lookback window based on timeframe to avoid over-requesting.
        # We request enough bars to satisfy count + buffer for gaps/validation.
        buffer = max(count * 2, 100)
        lookback_days = self._lookback_days_for_timeframe(mt5_timeframe, buffer)
        date_from = server_now - timedelta(days=lookback_days)

        methods = [
            ("copy_rates_range", lambda: mt5.copy_rates_range(
                symbol, mt5_timeframe, date_from, server_now
            )),
            ("copy_rates_from_pos", lambda: mt5.copy_rates_from_pos(symbol, mt5_timeframe, 0, buffer)),
            ("copy_rates_from", lambda: mt5.copy_rates_from(
                symbol, mt5_timeframe, date_from, buffer
            )),
        ]

        for method_name, fn in methods:
            if method_name != "copy_rates_from_pos":
                log_event(
                    "broker.mt5.rates_request",
                    symbol=symbol,
                    timeframe=mt5_timeframe,
                    method=method_name,
                    date_from=date_from.isoformat(),
                    date_to=server_now.isoformat(),
                    count=buffer,
                )
            for attempt in range(3):
                try:
                    rates = fn()
                    if rates is not None and len(rates) > 0:
                        validated = self._validate_and_clean_rates(rates, mt5_timeframe, count)
                        if validated is not None and len(validated) > 0:
                            # If result is stale relative to current terminal time, try next method.
                            # copy_rates_range can return old history ending at weekend while
                            # copy_rates_from_pos returns fresh bars.
                            try:
                                newest_raw = int(_rate_value(validated[-1], "time", 0) or 0)
                                age_sec = float(server_now.timestamp()) - float(newest_raw)
                                # MT5 timeframe is minutes for standard TFs; handle D1/W1/MN1.
                                tf_min = int(mt5_timeframe)
                                if tf_min >= 43200: step_sec = 30 * 86400
                                elif tf_min >= 10080: step_sec = 7 * 86400
                                elif tf_min >= 16384: step_sec = 86400
                                else: step_sec = max(60, tf_min * 60)
                                stale_limit = max(step_sec * 5, 3600)
                                if age_sec > stale_limit and method_name != "copy_rates_from_pos":
                                    log_event("broker.mt5.stale_rates_skipped", symbol=symbol, timeframe=mt5_timeframe, method=method_name, newest_age_sec=age_sec, stale_limit=stale_limit)
                                    continue
                            except Exception:
                                pass
                            log_event(
                                "broker.mt5.rates_retrieved",
                                symbol=symbol,
                                timeframe=mt5_timeframe,
                                method=method_name,
                                requested=count,
                                returned=len(validated),
                                attempt=attempt + 1,
                            )
                            return validated
                except Exception as exc:  # noqa: BLE001
                    log_warning("broker.mt5.rates_method_error", method=method_name, error=str(exc))
                time.sleep(0.3)

        log_warning(
            "broker.mt5.rates_all_methods_failed",
            symbol=symbol,
            timeframe=mt5_timeframe,
            requested=count,
        )
        return None

    def _lookback_days_for_timeframe(self, mt5_timeframe: int, buffer: int) -> int:
        """Estimate lookback days needed for a timeframe to get `buffer` bars."""
        # MT5 timeframe constants to seconds
        tf_seconds = {
            getattr(mt5, "TIMEFRAME_M1", 1): 60,
            getattr(mt5, "TIMEFRAME_M5", 5): 300,
            getattr(mt5, "TIMEFRAME_M15", 15): 900,
            getattr(mt5, "TIMEFRAME_M30", 16385): 1800,
            getattr(mt5, "TIMEFRAME_H1", 16385): 3600,
            getattr(mt5, "TIMEFRAME_H4", 16388): 14400,
            getattr(mt5, "TIMEFRAME_D1", 16408): 86400,
        }
        step = tf_seconds.get(mt5_timeframe, 3600)
        # Trading days ~5/7 of calendar days; add 50% margin
        days = int(buffer * step / 86400 * 1.5 * 7 / 5) + 5
        return min(max(days, 30), 3650)  # 1 month to 10 years

    def _validate_and_clean_rates(self, rates, mt5_timeframe: int, count: int):
        """Validate, deduplicate, and sort MT5 rates; return newest `count` candles."""
        if rates is None or len(rates) == 0:
            return None

        # Extract and validate fields
        cleaned = []
        seen_times = set()
        for rate in rates:
            t = _rate_value(rate, "time", None)
            if t is None or t <= 0:
                continue
            # Deduplicate by timestamp
            if t in seen_times:
                continue
            seen_times.add(t)
            o = _rate_value(rate, "open", None)
            h = _rate_value(rate, "high", None)
            l = _rate_value(rate, "low", None)
            c = _rate_value(rate, "close", None)
            v = _rate_value(rate, "tick_volume", None)
            if o is None or h is None or l is None or c is None:
                continue
            if not (h >= l and h >= o and h >= c and l <= o and l <= c):
                log_warning("broker.mt5.invalid_ohlc", time=t, O=o, H=h, L=l, C=c)
                continue
            cleaned.append((t, o, h, l, c, v if v is not None else 0.0))

        if not cleaned:
            return None

        # Sort chronologically (oldest first)
        cleaned.sort(key=lambda x: x[0])

        # Detect gaps larger than expected step (log but don't reject)
        tf_seconds = {
            getattr(mt5, "TIMEFRAME_M1", 1): 60,
            getattr(mt5, "TIMEFRAME_M5", 5): 300,
            getattr(mt5, "TIMEFRAME_M15", 15): 900,
            getattr(mt5, "TIMEFRAME_M30", 16385): 1800,
            getattr(mt5, "TIMEFRAME_H1", 16385): 3600,
            getattr(mt5, "TIMEFRAME_H4", 16388): 14400,
            getattr(mt5, "TIMEFRAME_D1", 16408): 86400,
        }
        step = tf_seconds.get(mt5_timeframe, 3600)
        for i in range(1, len(cleaned)):
            gap = cleaned[i][0] - cleaned[i-1][0]
            if gap > step * 2:
                log_warning("broker.mt5.candle_gap", gap_seconds=gap, expected=step)

        # Return newest `count` candles (converted back to MT5 rate-like objects)
        # We reconstruct minimal dict-like objects for the existing pipeline
        newest = cleaned[-count:] if len(cleaned) >= count else cleaned
        return [
            {"time": int(t), "open": o, "high": h, "low": l, "close": c, "tick_volume": v}
            for t, o, h, l, c, v in newest
        ]

    @staticmethod
    def _mt5_timeframe(timeframe: str):
        if mt5 is None:
            return None
        mapping = {
            "M1": "TIMEFRAME_M1",
            "M5": "TIMEFRAME_M5",
            "M15": "TIMEFRAME_M15",
            "M30": "TIMEFRAME_M30",
            "H1": "TIMEFRAME_H1",
            "H4": "TIMEFRAME_H4",
            "D1": "TIMEFRAME_D1",
        }
        attr = mapping.get(timeframe)
        return getattr(mt5, attr) if attr else None

    # -- orders and positions --------------------------------------------------------

    @staticmethod
    def _type_map():
        if mt5 is None:
            raise BrokerUnavailable("MetaTrader 5 API is not available")
        return {
            Direction.BUY: getattr(mt5, "ORDER_TYPE_BUY", 0),
            Direction.SELL: getattr(mt5, "ORDER_TYPE_SELL", 1),
        }

    def place_order(self, request: OrderRequest) -> OrderResult:
        self._require()
        order_types = self._type_map()
        if request.direction not in order_types:
            return OrderResult(False, None, f"unsupported direction {request.direction}")
        if request.action != "market":
            return OrderResult(False, None, f"demo of market orders only; got action {request.action!r}")
        tick = mt5.symbol_info_tick(request.symbol)
        if tick is None:
            return OrderResult(False, None, f"MetaTrader 5 could not get tick for {request.symbol}")
        info = mt5.symbol_info(request.symbol)
        digits = int(getattr(info, "digits", 2) or 2) if info is not None else 2
        point = float(getattr(info, "point", 0.01) or 0.01) if info is not None else 0.01
        stops_level = int(getattr(info, "trade_stops_level", 0) or 0) if info is not None else 0
        freeze_level = int(getattr(info, "trade_freeze_level", 0) or 0) if info is not None else 0
        min_dist = max(stops_level, freeze_level) * point
        price = float(tick.ask if request.direction == Direction.BUY else tick.bid)
        sl = float(request.stop_loss) if request.stop_loss is not None else None
        tp = float(request.take_profit) if request.take_profit is not None else None
        if sl is None or tp is None:
            return OrderResult(False, None, "SL and TP are required")
        # validate stop distances and side
        if request.direction == Direction.BUY:
            if sl >= tick.bid - min_dist:
                return OrderResult(False, None, f"Invalid stops: BUY SL too close/high (sl={sl}, bid={tick.bid}, min_dist={min_dist})")
            if tp <= tick.ask + min_dist:
                return OrderResult(False, None, f"Invalid stops: BUY TP too close/low (tp={tp}, ask={tick.ask}, min_dist={min_dist})")
        else:
            if sl <= tick.ask + min_dist:
                return OrderResult(False, None, f"Invalid stops: SELL SL too close/low (sl={sl}, ask={tick.ask}, min_dist={min_dist})")
            if tp >= tick.bid - min_dist:
                return OrderResult(False, None, f"Invalid stops: SELL TP too close/high (tp={tp}, bid={tick.bid}, min_dist={min_dist})")
        sl = round(sl, digits)
        tp = round(tp, digits)
        price = round(price, digits)
        # Determine filling mode
        filling = getattr(mt5, "ORDER_FILLING_IOC", 1)
        if info is not None:
            fm = int(getattr(info, "filling_mode", 0) or 0)
            # SYMBOL_FILLING_MODE flags: 1=FOK, 2=IOC, 4=RETURN (values vary by broker; try supported)
            for candidate in (
                getattr(mt5, "ORDER_FILLING_FOK", 0),
                getattr(mt5, "ORDER_FILLING_IOC", 1),
                getattr(mt5, "ORDER_FILLING_RETURN", 2),
            ):
                if fm == 0 or (fm & (1 << int(candidate)) if candidate < 3 else False) or candidate == filling:
                    filling = candidate
                    break
            # simpler: prefer IOC, then FOK, then RETURN
            if fm & 2:
                filling = getattr(mt5, "ORDER_FILLING_IOC", filling)
            elif fm & 1:
                filling = getattr(mt5, "ORDER_FILLING_FOK", filling)
            elif fm & 4:
                filling = getattr(mt5, "ORDER_FILLING_RETURN", filling)
        request_dict = {
            "action": getattr(mt5, "TRADE_ACTION_DEAL", 1),
            "symbol": request.symbol,
            "volume": float(request.volume),
            "type": order_types[request.direction],
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": 20,
            "magic": int(request.magic),
            "comment": (request.comment or "")[:20],
            "type_time": getattr(mt5, "ORDER_TIME_GTC", 0),
            "type_filling": filling,
        }
        result = mt5.order_send(request_dict)
        terminal_error = ""
        try:
            terminal_error = str(mt5.last_error())
        except Exception:  # noqa: BLE001
            terminal_error = ""
        if result is None:
            log_event(
                "broker.mt5.order_send_none",
                symbol=request.symbol,
                direction=request.direction.value,
                volume=float(request.volume),
                stoploss=request.stop_loss,
                takeprofit=request.take_profit,
                request=request_dict,
                terminal_error=terminal_error,
            )
            return OrderResult(False, None, f"MetaTrader 5 order_send returned None: {terminal_error}")
        retcode = getattr(mt5, "TRADE_RETCODE_DONE", 10009)
        accepted = result.retcode == retcode
        error = result.comment or f"retcode {result.retcode}"
        log_event(
            "broker.mt5.order_send_result",
            accepted=accepted,
            symbol=request.symbol,
            direction=request.direction.value,
            volume=float(request.volume),
            retcode=result.retcode,
            comment=result.comment,
            terminal_error=terminal_error,
        )
        log_event(
            "broker.mt5.order_result",
            accepted=accepted,
            retcode=result.retcode,
            ticket=int(result.order) if result.order else None,
            error=error,
        )
        return OrderResult(accepted, int(result.order) if result.order else None, error)

    def _action(self, names: tuple, default=None):
        for name in names:
            value = getattr(mt5, name, None)
            if value is not None:
                return value
        if default is not None:
            return default
        raise BrokerUnavailable(f"MetaTrader 5 does not expose the action {names[0]!r}")

    def modify_order(self, request: OrderRequest) -> OrderResult:
        self._require()
        ticket = int(request.ticket or -1)
        # Position SL/TP modification:
        if any(p.ticket == ticket for p in mt5.positions_get(symbol=request.symbol or "") or []):
            action = self._action(("TRADE_ACTION_SLTP", "ORDER_ACTION_SLTP"))
            request_dict = {
                "action": action,
                "order": ticket,
                "symbol": request.symbol,
                "stoploss": request.stop_loss,
                "takeprofit": request.take_profit,
            }
        else:
            # Pending order modification:
            action = self._action(("TRADE_ACTION_MODIFY", "ORDER_ACTION_MODIFY"))
            request_dict = {
                "action": action,
                "order": ticket,
                "symbol": request.symbol,
                "price": request.limit_price or request.stop_loss or 0.0,
                "stoploss": request.stop_loss,
                "takeprofit": request.take_profit,
            }
        result = mt5.order_send(request_dict)
        accepted = result is not None and result.retcode == getattr(mt5, "TRADE_RETCODE_DONE", "TRADE_RETCODE_DONE")
        error = (getattr(result, "comment", "") or "") if result is not None else "None result"
        return OrderResult(accepted, int(result.order) if result and result.order else ticket, error)

    def cancel_order(self, ticket: int) -> OrderResult:
        self._require()
        action = self._action(("TRADE_ACTION_REMOVE", "ORDER_ACTION_REMOVE"))
        result = mt5.order_send({"action": action, "order": int(ticket)})
        accepted = result is not None and result.retcode == getattr(mt5, "TRADE_RETCODE_DONE", "TRADE_RETCODE_DONE")
        return OrderResult(accepted, int(ticket), "" if accepted else (getattr(result, "comment", "") or "cancel rejected"))

    def close_position(self, ticket: int, volume: Optional[float] = None) -> OrderResult:
        self._require()
        order_types = self._type_map()
        positions = mt5.positions_get() or []
        position = next((p for p in positions if p.ticket == int(ticket)), None)
        if position is None:
            return OrderResult(False, int(ticket), "no open position found")
        close_type = order_types[Direction.SELL if position.type == order_types[Direction.BUY] else Direction.BUY]
        request_dict = {
            "action": getattr(mt5, "TRADE_ACTION_DEAL", "TRADE_ACTION_DEAL"),
            "symbol": position.symbol,
            "volume": float(volume if volume is not None else position.volume),
            "type": close_type,
            "position": int(ticket),
        }
        result = mt5.order_send(request_dict)
        accepted = result is not None and result.retcode == getattr(mt5, "TRADE_RETCODE_DONE", "TRADE_RETCODE_DONE")
        error = (getattr(result, "comment", "") or "") if result is not None else "None result"
        return OrderResult(accepted, int(ticket), error)

    def get_positions(self, symbol: Optional[str] = None) -> list[Position]:
        self._require()
        result = mt5.positions_get(symbol=symbol) if symbol else mt5.positions_get()
        if not result:
            return []
        position_types = {
            getattr(mt5, "POSITION_TYPE_BUY", 0): Direction.BUY,
            getattr(mt5, "POSITION_TYPE_SELL", 1): Direction.SELL,
        }
        positions = []
        for p in result:
            direction = position_types.get(getattr(p, "type", None), Direction.BUY)
            positions.append(
                Position(
                    ticket=int(p.ticket),
                    symbol=p.symbol,
                    direction=direction,
                    volume=float(p.volume),
                    open_price=float(p.price_open),
                    stop_loss=float(p.sl) if p.sl else None,
                    take_profit=float(p.tp) if p.tp else None,
                    time_open=datetime.fromtimestamp(int(p.time), tz=timezone.utc) if p.time else None,
                    profit=float(p.profit),
                    swap=float(p.swap) if p.swap else 0.0,
                    magic=int(p.magic) if p.magic else 0,
                )
            )
        return positions

    # -- calculations (authoritative, via MT5 APIs) ----------------------------------

    def calc_profit(
        self, symbol: str, volume: float, entry: float, exit: float, direction: Direction
    ) -> float:
        self._require()
        order_types = self._type_map()
        if direction not in order_types:
            raise BrokerUnavailable(f"unsupported direction {direction}")
        value = mt5.order_calc_profit(order_types[direction], symbol, float(volume), entry, exit)
        if value is None:
            raise BrokerUnavailable(f"MetaTrader 5 could not calculate profit for {symbol!r}")
        return float(value)

    def get_position_deals(self, position_id: int, *, symbol: Optional[str] = None, days_back: int = 30) -> list[dict]:
        """Return MT5 deal rows for a position_id (authoritative source). Read-only."""
        self._require()
        pid = int(position_id)
        if pid <= 0:
            return []
        now = datetime.now(timezone.utc)
        from_time = now - timedelta(days=max(1, int(days_back)))
        deals = mt5.history_deals_get(from_time, now)
        out = []
        for d in (deals or []):
            try:
                if int(getattr(d, 'position_id', 0) or 0) != pid:
                    continue
                sym = str(getattr(d, 'symbol', '') or '')
                if symbol and sym.upper() != str(symbol).upper():
                    continue
                out.append({
                    'provider': 'mt5',
                    'deal_id': int(getattr(d, 'ticket', 0) or 0),
                    'position_id': int(getattr(d, 'position_id', 0) or 0),
                    'order_id': int(getattr(d, 'order', 0) or 0),
                    'symbol': sym,
                    'deal_type': str(getattr(d, 'type', '')),
                    'entry_type': str(getattr(d, 'entry', '')),
                    'volume': float(getattr(d, 'volume', 0.0) or 0.0),
                    'price': float(getattr(d, 'price', 0.0) or 0.0),
                    'profit': float(getattr(d, 'profit', 0.0) or 0.0),
                    'commission': float(getattr(d, 'commission', 0.0) or 0.0),
                    'swap': float(getattr(d, 'swap', 0.0) or 0.0),
                    'fee': float(getattr(d, 'fee', 0.0) or 0.0),
                    'magic': int(getattr(d, 'magic', 0) or 0),
                    'comment': str(getattr(d, 'comment', '') or ''),
                    'deal_time_utc': datetime.fromtimestamp(int(getattr(d, 'time', 0) or 0), tz=timezone.utc).isoformat() if int(getattr(d, 'time', 0) or 0) > 0 else None,
                })
            except Exception:
                continue
        # de-dup by deal_id, keep stable order
        uniq = {}
        for d in out:
            uniq[int(d['deal_id'])] = d
        return [uniq[k] for k in sorted(uniq.keys())]


    def calc_margin(self, symbol: str, volume: float, price: float, direction: Direction) -> float:
        self._require()
        order_types = self._type_map()
        if direction not in order_types:
            raise BrokerUnavailable(f"unsupported direction {direction}")
        value = mt5.order_calc_margin(order_types[direction], symbol, float(volume), float(price))
        if value is None:
            raise BrokerUnavailable(f"MetaTrader 5 could not calculate margin for {symbol!r}")
        return float(value)
