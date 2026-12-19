"""Universal broker interface (Milestone 2: Universal broker independence).

`BrokerAdapter` is the common interface the trading intelligence uses (Section 5
of the specification). Nothing else may depend on FBS/MT5 specifics: everything
essential comes through this interface. All discovery methods raise
`BrokerError`/`BrokerUnavailable` instead of returning missing data — the
system must not fabricate broker information (Section 5).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Optional

from vindex.models import Candle, Direction, OrderRequest, OrderResult, Position, Tick


class BrokerError(Exception):
    """Broker communication or specification error."""


class BrokerUnavailable(BrokerError):
    """The broker adapter cannot provide required information or is not connected."""


@dataclass
class BrokerSpec:
    """Instrument specification discovered at runtime (Section 5)."""

    symbol: str
    contract_size: float
    tick_size: float
    tick_value: float
    min_volume: float
    max_volume: float
    volume_increment: float
    precision_digits: int
    extras: dict = field(default_factory=dict)


@dataclass
class BrokerAccount:
    """Account information discovered at runtime (Section 5)."""

    account_number: str = ""
    account_currency: str = ""
    account_type: str = ""
    account_leverage: int = 0
    balance: float = 0.0
    equity: float = 0.0
    margin_used: float = 0.0
    free_margin: float = 0.0
    server_time: Optional[datetime] = None
    trading_allowed: bool = True
    hedging: bool = True


@dataclass
class BrokerCapabilities:
    """Everything the system discovered about the broker/account/symbol."""

    broker_id: str
    broker_name: str
    account: Optional[BrokerAccount] = None
    specs: dict = field(default_factory=dict)  # symbol -> BrokerSpec
    order_types: tuple = ()
    execution_mode: str = ""
    restrictions: tuple = ()
    spreads_usd: dict = field(default_factory=dict)
    commissions_usd: dict = field(default_factory=dict)
    swaps_long_usd: dict = field(default_factory=dict)
    swaps_short_usd: dict = field(default_factory=dict)
    market_holidays: tuple = ()
    trading_sessions: tuple = ()
    extras: dict = field(default_factory=dict)


class BrokerAdapter(ABC):
    """Universal broker adapter interface.

    Discovery methods raise `BrokerUnavailable` when essential information is
    unavailable (Section 5). Adapter implementations must read values from
    their broker API at runtime; never hard-code another broker's specs.
    """

    name: str

    def initialize(self) -> None:
        """Best-effort adapter/connection initialization before discovery.

        The default is a no-op; adapters such as ``Mt5BrokerAdapter`` override it
        to establish an API connection. Initialization must remain fail-safe:
        it raises ``BrokerUnavailable`` when the connection cannot be made.
        """

    @staticmethod
    def is_available() -> bool:
        """Whether the adapter can run in this environment (cheap, safe check)."""
        return True

    @abstractmethod
    def discover(self, symbol: Optional[str] = None) -> BrokerCapabilities:
        """Discover account, instrument specs and capabilities at runtime."""

    def spec_for(self, symbol: str) -> BrokerSpec:
        """Return the instrument spec, raising BrokerUnavailable if unknown."""
        capabilities = self.discover(symbol)
        if symbol not in capabilities.specs:
            raise BrokerUnavailable(f"{self.name}: no discovered spec for {symbol}")
        return capabilities.specs[symbol]

    @abstractmethod
    def subscribe_ticks(self, symbol: str, callback: Callable[[Optional[Tick]], None]) -> None:
        """Subscribe a callback receiving Tick objects for symbol."""

    @abstractmethod
    def start(self) -> None:
        """Start the adapter (tick feeds, connection health monitoring)."""

    @abstractmethod
    def stop(self) -> None:
        """Stop the adapter. Never closes the broker connection."""

    @abstractmethod
    def get_historical(self, symbol: str, timeframe: str, count: int) -> list[Candle]:
        """Return the last `count` closed candles for symbol/timeframe."""

    @abstractmethod
    def place_order(self, request: OrderRequest) -> OrderResult:
        """Place an order; request.idempotency_key must prevent duplicates (Section 13)."""

    @abstractmethod
    def modify_order(self, request: OrderRequest) -> OrderResult:
        """Modify a pending order or an open position's SL/TP."""

    @abstractmethod
    def cancel_order(self, ticket: int) -> OrderResult:
        """Cancel a pending order by ticket."""

    @abstractmethod
    def close_position(self, ticket: int, volume: Optional[float] = None) -> OrderResult:
        """Close (fully or partially) the open position with the given ticket."""

    @abstractmethod
    def get_positions(self, symbol: Optional[str] = None) -> list[Position]:
        """Return broker-reported open positions (optionally for one symbol)."""

    @abstractmethod
    def calc_profit(
        self, symbol: str, volume: float, entry: float, exit: float, direction: Direction
    ) -> float:
        """Monetary profit of a closed trade (authoritative broker calculation)."""

    @abstractmethod
    def calc_margin(self, symbol: str, volume: float, price: float, direction: Direction) -> float:
        """Monetary margin required (authoritative broker calculation)."""

    def calc_costs(self, symbol: str, volume: float, direction: Direction) -> float:
        """Estimated execution costs in account currency (Section 10).

        Includes spread, commission, two-tick slippage and one day of
        financing (swap). Adapters publish the components through
        ``BrokerCapabilities``; the default implementation keeps the
        universal interface functional for brokers that expose none.
        """
        capabilities = self.discover(symbol)
        spec = capabilities.specs[symbol]
        contract = float(spec.contract_size or 1.0)
        spread = float(capabilities.spreads_usd.get(symbol, 0.0) or 0.0)
        commission = float(capabilities.commissions_usd.get(symbol, 0.0) or 0.0)
        swaps = (
            capabilities.swaps_long_usd
            if direction is Direction.BUY
            else capabilities.swaps_short_usd
        )
        swap = abs(float(swaps.get(symbol, 0.0) or 0.0))
        slippage_ticks = 2.0 * float(spec.tick_size or 0.0)
        volume = float(volume)
        return (
            (spread + commission) * contract * volume
            + slippage_ticks * contract * volume
            + swap * volume
        )

    def available_symbols(self) -> list[str]:
        """Symbols the broker advertises as eligible for trading (Section 5)."""
        return []

    def live_status(self, symbol: str) -> bool:
        """Whether a symbol is currently available and tradable at the broker."""
        return symbol in self.available_symbols()

    def cost_metrics(self, symbol: str) -> dict:
        """Broker-authoritative spread/slippage/swap/commission metrics (USD)."""
        return {}

    def heartbeat(self) -> bool:
        """Broker connection heartbeat; False when the connection is suspect."""
        return True
