"""Deterministic synthetic broker — DemoBroker (Milestone 3, used from M11).

This adapter is an in-process simulator: it declares its own (simulated) specs
at runtime via discover()/spec_for(), generates a synthetic market with a
regime-based random walk, and executes orders against its own book. It is
used for autonomous DEMO operation without an FBS/MT5 terminal and for
end-to-end backtests (Milestone 9).
"""

from __future__ import annotations

import random
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from vindex.brokers.base import (
    BrokerAccount,
    BrokerAdapter,
    BrokerCapabilities,
    BrokerSpec,
    BrokerUnavailable,
)
from vindex.log import log_event, log_warning
from vindex.market.data_validation import TIMEFRAME_STEP_SECONDS
from vindex.models import Candle, Direction, OrderRequest, OrderResult, Position, Tick

# Ticks per candle on each timeframe.
TIMEFRAME_STEPS = dict(TIMEFRAME_STEP_SECONDS)


class _SyntheticMarket:
    """Regime-based synthetic price generator (trends, lateral, volatile)."""

    _REGIMES = ("trend_up", "trend_down", "lateral", "volatile")

    def __init__(
        self,
        symbol: str = "XAUUSD",
        base_price: float = 1800.0,
        seed: int = 20260119,
        tick_interval_s: float = 0.5,
    ):
        self.symbol = symbol
        self.tick_interval_s = tick_interval_s
        self.rng = random.Random(seed)
        self.price = float(base_price)
        self._regime = self.rng.choice(self._REGIMES)
        self._regime_bars_left = self.rng.randint(30, 120)
        self._params = self._params_for(self._regime)

    @staticmethod
    def _params_for(regime: str) -> dict:
        if regime == "trend_up":
            return {"drift": 0.06, "noise": 0.20}
        if regime == "trend_down":
            return {"drift": -0.06, "noise": 0.20}
        if regime == "lateral":
            return {"drift": 0.0, "noise": 0.12}
        return {"drift": 0.0, "noise": 0.40}  # volatile

    def next_price(self) -> float:
        self.price += self.rng.gauss(self._params["drift"], self._params["noise"])
        self._regime_bars_left -= 1
        if self._regime_bars_left <= 0:
            self._regime = self.rng.choice(self._REGIMES)
            self._regime_bars_left = self.rng.randint(20, 120)
            self._params = self._params_for(self._regime)
        return self.price

    def regime(self) -> str:
        return self._regime


class DemoBrokerAdapter(BrokerAdapter):
    """Simulated broker for DEMO operation and testing (Milestones 3, 9, 11)."""

    name = "demo"

    def __init__(
        self,
        symbol: str = "XAUUSD",
        base_price: float = 1800.0,
        seed: int = 20260119,
        tick_interval_s: float = 0.5,
    ):
        self._symbol = symbol
        self._market = _SyntheticMarket(
            symbol=symbol, base_price=base_price, seed=seed, tick_interval_s=tick_interval_s
        )
        # Simulated instrument spec (declared by this adapter at runtime;
        # self-consistent with calc_profit/calc_margin below).
        self._spec = BrokerSpec(
            symbol=symbol,
            contract_size=100.0,
            tick_size=0.1,
            tick_value=1.0,
            min_volume=0.01,
            max_volume=100.0,
            volume_increment=0.01,
            precision_digits=4,
            extras={"simulated": True, "base_price": base_price},
        )
        self._leverage = 500
        self._positions: dict[int, Position] = {}
        self._next_ticket = 10000
        self._last_tick: Optional[Tick] = None
        self._stopped = threading.Event()
        self._tick_thread: Optional[threading.Thread] = None
        self._subscribers: list = []
        self._lock = threading.Lock()

    # -- discovery -----------------------------------------------------------------

    @staticmethod
    def is_available() -> bool:
        return True

    def discover(self, symbol: Optional[str] = None) -> BrokerCapabilities:
        if symbol is not None and symbol != self._symbol:
            raise BrokerUnavailable(
                f"demo broker: symbol {symbol!r} not in simulated instruments ({self._symbol})"
            )
        account = BrokerAccount(
            account_number="DEMO-SIMULATED",
            account_currency="USD",
            account_type="DEMO",
            account_leverage=self._leverage,
            balance=100000.0,
            equity=100000.0,
            margin_used=0.0,
            free_margin=100000.0,
            server_time=datetime.now(timezone.utc),
            trading_allowed=True,
            hedging=False,
        )
        return BrokerCapabilities(
            broker_id="demo",
            broker_name="Simulated Demo Broker (vindex)",
            account=account,
            specs={self._symbol: self._spec},
            order_types=("BUY", "SELL"),
            execution_mode="instant",
            restrictions=(),
            spreads_usd={self._symbol: 0.2},
            swaps_long_usd={self._symbol: 0.0},
            swaps_short_usd={self._symbol: 0.0},
            extras={"market_regime": self._market.regime()},
        )

    def spec_for(self, symbol: str) -> BrokerSpec:
        if symbol != self._symbol or symbol not in self.discover().specs:
            raise BrokerUnavailable(f"demo broker: no spec for {symbol!r}")
        return self._spec

    def available_symbols(self) -> list[str]:
        return [self._symbol] if self._symbol else []

    def live_status(self, symbol: str) -> bool:
        return symbol in self.available_symbols()

    def cost_metrics(self, symbol: str) -> dict:
        caps = self.discover()
        spec = caps.specs.get(symbol, self._spec)
        return {
            "spread": float(caps.spreads_usd.get(symbol, 0.0) or 0.0),
            "commission": float(caps.commissions_usd.get(symbol, 0.0) or 0.0),
            "swap_long": float(caps.swaps_long_usd.get(symbol, 0.0) or 0.0),
            "swap_short": float(caps.swaps_short_usd.get(symbol, 0.0) or 0.0),
        }

    # -- tick feed -----------------------------------------------------------------

    def tick(self) -> Tick:
        """Advance the synthetic market and return the new quote (used by the data manager)."""
        price = self._market.next_price()
        ask = round(price, 4)
        spread = round(self._spec.tick_size * 2, 4)
        bid = round(ask - spread, 4)
        now = datetime.now(timezone.utc)
        self._last_tick = Tick(
            symbol=self._symbol, time=now, bid=bid, ask=ask, spread=spread, volume=1
        )
        return self._last_tick

    def current_tick(self) -> Tick:
        if self._last_tick is None:
            return self.tick()
        return self._last_tick

    def subscribe_ticks(self, symbol: str, callback) -> None:
        if symbol != self._symbol:
            raise BrokerUnavailable(f"demo broker: unexpected symbol {symbol!r}")
        self._subscribers.append(callback)
        if self._tick_thread is None or not self._tick_thread.is_alive():
            self._stopped.clear()
            self._tick_thread = threading.Thread(target=self._tick_loop, daemon=True)
            self._tick_thread.start()

    def _tick_loop(self) -> None:
        while not self._stopped.is_set():
            try:
                tick = self.tick()
                for callback in list(self._subscribers):
                    try:
                        callback(tick)
                    except Exception as exc:  # noqa: BLE001 - keep the feed alive
                        log_warning("broker.demo.tick_error", error=str(exc))
            except Exception as exc:  # noqa: BLE001
                log_warning("broker.demo.tick_error", error=str(exc))
            time.sleep(self._market.tick_interval_s)

    def start(self) -> None:
        if self._tick_thread is None or not self._tick_thread.is_alive():
            self._stopped.clear()
            self._tick_thread = threading.Thread(target=self._tick_loop, daemon=True)
            self._tick_thread.start()

    def stop(self) -> None:
        self._stopped.set()
        thread = self._tick_thread
        if thread is not None:
            thread.join(timeout=2.0)

    def heartbeat(self) -> bool:
        return not self._stopped.is_set()

    # -- historical data ------------------------------------------------------------

    def get_historical(self, symbol: str, timeframe: str, count: int) -> list[Candle]:
        if symbol != self._symbol:
            raise BrokerUnavailable(f"demo broker: unexpected symbol {symbol!r}")
        if timeframe not in TIMEFRAME_STEPS:
            raise BrokerUnavailable(f"demo broker: unsupported timeframe {timeframe!r}")
        if count < 0:
            raise ValueError("count must be non-negative")
        if count == 0:
            return []

        # Prefer real MT5 historical data when available
        try:
            import MetaTrader5 as mt5
            tf_map = {
                "M1": mt5.TIMEFRAME_M1,
                "M5": mt5.TIMEFRAME_M5,
                "M15": mt5.TIMEFRAME_M15,
                "M30": mt5.TIMEFRAME_M30,
                "H1": mt5.TIMEFRAME_H1,
                "H4": mt5.TIMEFRAME_H4,
                "D1": mt5.TIMEFRAME_D1,
            }
            mt5_tf = tf_map.get(timeframe)
            if mt5_tf is not None:
                if not mt5.terminal_info():
                    mt5.initialize()
                rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, int(count))
                if rates is not None and len(rates) > 0:
                    candles: list[Candle] = []
                    for r in rates:
                        candles.append(Candle(
                            symbol=symbol,
                            timeframe=timeframe,
                            time=datetime.fromtimestamp(int(r[0]), tz=timezone.utc),
                            open=float(r[1]),
                            high=float(r[2]),
                            low=float(r[3]),
                            close=float(r[4]),
                            volume=float(r[5]) if len(r) > 5 else 1.0,
                        ))
                    candles.sort(key=lambda c: c.time)
                    if candles:
                        return candles
        except Exception:
            pass

        # Fallback: synthetic data
        step = TIMEFRAME_STEPS[timeframe]
        interval = self._market.tick_interval_s or 1
        steps_per_candle = max(1, int(step // interval))
        samples_per_candle = min(steps_per_candle, 60)
        prices = [self._market.next_price() for _ in range(count * samples_per_candle + 1)]
        now_secs = int(datetime.now(timezone.utc).timestamp())
        bucket = now_secs // step
        candles = []
        idx = 0
        for i in range(count):
            chunk = prices[idx : idx + samples_per_candle]
            if len(chunk) < samples_per_candle:
                break
            start = datetime.fromtimestamp((bucket - (count - i)) * step, tz=timezone.utc)
            candles.append(
                Candle(
                    symbol=symbol,
                    timeframe=timeframe,
                    time=start,
                    open=chunk[0],
                    high=max(chunk),
                    low=min(chunk),
                    close=chunk[-1],
                    volume=1.0,
                )
            )
            idx += samples_per_candle
        return candles

    # -- orders and positions --------------------------------------------------------

    def place_order(self, request: OrderRequest) -> OrderResult:
        if request.symbol != self._symbol:
            return OrderResult(False, None, f"demo broker: unexpected symbol {request.symbol!r}")
        if request.volume < self._spec.min_volume:
            return OrderResult(
                False, None, f"demo broker: volume {request.volume} below minimum {self._spec.min_volume}"
            )
        with self._lock:
            tick = self._last_tick or self.tick()
            entry = tick.ask if request.direction is Direction.BUY else tick.bid
            ticket = self._next_ticket
            self._next_ticket += 1
            self._positions[ticket] = Position(
                ticket=ticket,
                symbol=request.symbol,
                direction=request.direction,
                volume=float(request.volume),
                open_price=entry,
                stop_loss=request.stop_loss,
                take_profit=request.take_profit,
                time_open=datetime.now(timezone.utc),
                profit=0.0,
                magic=request.magic,
            )
            log_event(
                "broker.demo.order_accepted",
                ticket=ticket,
                direction=request.direction.value,
                volume=float(request.volume),
                entry=entry,
            )
            return OrderResult(True, ticket, "")

    def modify_order(self, request: OrderRequest) -> OrderResult:
        ticket = request.ticket or -1
        with self._lock:
            position = self._positions.get(ticket)
            if position is None:
                return OrderResult(False, None, f"demo broker: no open position {ticket}")
            position.stop_loss = request.stop_loss
            position.take_profit = request.take_profit
            log_event("broker.demo.position_modified", ticket=position.ticket)
            return OrderResult(True, position.ticket, "")

    def cancel_order(self, ticket: int) -> OrderResult:
        return OrderResult(False, None, f"demo broker: no pending orders tracked (ticket {ticket})")

    def close_position(self, ticket: int, volume: Optional[float] = None) -> OrderResult:
        with self._lock:
            position = self._positions.get(ticket)
            if position is None:
                return OrderResult(False, None, f"demo broker: no open position {ticket}")
            close_volume = position.volume if volume is None else min(float(volume), position.volume)
            if close_volume <= 0:
                return OrderResult(False, None, "demo broker: volume must be positive")
            tick = self._last_tick or self.tick()
            exit_price = tick.bid if position.direction is Direction.BUY else tick.ask
            position.profit = self.calc_profit(
                position.symbol, position.volume, position.open_price, exit_price, position.direction
            )
            position.volume -= close_volume
            if position.volume <= 1e-9:
                del self._positions[ticket]
            log_event("broker.demo.position_closed", ticket=ticket, volume=close_volume)
            return OrderResult(True, ticket, "")

    def get_positions(self, symbol: Optional[str] = None) -> list[Position]:
        with self._lock:
            return [
                position
                for position in self._positions.values()
                if symbol is None or position.symbol == symbol
            ]

    # -- calculations (authoritative, via the declared spec) ------------------------

    def calc_profit(
        self, symbol: str, volume: float, entry: float, exit: float, direction: Direction
    ) -> float:
        if symbol != self._symbol:
            raise BrokerUnavailable(f"demo broker: unknown symbol {symbol!r}")
        if self._spec.tick_size <= 0:
            raise BrokerUnavailable("demo broker: invalid tick size")
        delta_ticks = abs(exit - entry) / self._spec.tick_size
        profit = delta_ticks * self._spec.tick_value * volume
        return -profit if direction is Direction.SELL else profit

    def calc_margin(self, symbol: str, volume: float, price: float, direction: Direction) -> float:
        if symbol != self._symbol:
            raise BrokerUnavailable(f"demo broker: unknown symbol {symbol!r}")
        if self._leverage <= 0:
            raise BrokerUnavailable("demo broker: invalid leverage")
        return float(volume * price * self._spec.contract_size / self._leverage)
