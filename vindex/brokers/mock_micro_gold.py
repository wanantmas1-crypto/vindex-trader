"""Mock broker adapter with a broker-independent micro-gold spec (M15.12).

Used to verify that the VINDEX execution layer works correctly with
alternative gold contract specifications without connecting to another
broker. The spec mirrors the universal ``BrokerSpec`` interface (contract
size, min/max volume, volume step, tick size/value, margin, sessions), so
the strategy layer and risk engine consume it through the same code paths
as the FBS XAUUSD adapter.
"""

from __future__ import annotations

from typing import Optional

from vindex.brokers.base import BrokerAccount, BrokerAdapter, BrokerCapabilities, BrokerSpec, BrokerUnavailable
from vindex.models import Direction, OrderRequest, OrderResult, Position

# A micro-gold demo specification: standard gold shape (XAUUSD contract)
# but with a fractional minimum volume so the monetary risk is smaller.
MOCK_MICRO_GOLD_SPEC = BrokerSpec(
    symbol="XAUUSD-M",
    contract_size=100.0,
    tick_size=0.01,
    tick_value=1.0,
    min_volume=0.001,
    max_volume=2.0,
    volume_increment=0.001,
    precision_digits=2,
    extras={"spread_usd": 0.002, "commission_usd": 0.0, "account_currency": "USD"},
)

# A 10-ounce gold contract specification: smaller than standard 100-oz lot.
# Contract size 10 oz per lot, min volume 0.01 lot = 0.1 oz exposure.
# Max volume 0.05 lot = 0.5 oz exposure, risk at 2-tick stop ≈ $1.00 (within 0.5% ceiling).
# This allows smaller monetary risk per trade while keeping the familiar XAUUSD symbol name.
MOCK_10OUNCE_GOLD_SPEC = BrokerSpec(
    symbol="XAUUSD-10OZ",
    contract_size=10.0,
    tick_size=0.01,
    tick_value=1.0,
    min_volume=0.01,
    max_volume=0.05,
    volume_increment=0.01,
    precision_digits=2,
    extras={"spread_usd": 0.002, "commission_usd": 0.0, "account_currency": "USD"},
)

MOCK_BASE_PRICE = 3500.0
MOCK_LEVERAGE = 200


class MockMicroGoldAdapter(BrokerAdapter):
    """Universal adapter stub for a micro-gold instrument (no broker link).

    Exposed publicly so tests and previews can drive the full adaptive
    selection/validation stack against an alternative gold contract spec.
    Never used for live trading: ``place_order`` always reports failure.
    """

    name = "mock_micro_gold"

    def __init__(self, spec: Optional[BrokerSpec] = None, equity: float = 250.6,
                 free_margin: float = 250.6, base_price: float = MOCK_BASE_PRICE,
                 leverage: int = MOCK_LEVERAGE):
        self._spec = spec or MOCK_MICRO_GOLD_SPEC
        self._equity = equity
        self._free_margin = free_margin
        self._base_price = base_price
        self._leverage = leverage

    @staticmethod
    def is_available() -> bool:
        return True

    def discover(self, symbol: Optional[str] = None) -> BrokerCapabilities:
        spec = self._spec
        if symbol is not None and symbol != spec.symbol:
            raise BrokerUnavailable(f"mock micro-gold: unknown symbol {symbol!r}")
        account = BrokerAccount(
            account_number="MOCK-MICRO-GOLD",
            account_currency="USD",
            account_type="DEMO",
            account_leverage=self._leverage,
            balance=self._equity,
            equity=self._equity,
            margin_used=0.0,
            free_margin=self._free_margin,
            trading_allowed=True,
        )
        return BrokerCapabilities(
            broker_id="mock_micro_gold",
            broker_name="Mock Micro-Gold (M15.12)",
            account=account,
            specs={spec.symbol: spec},
            order_types=("BUY", "SELL"),
            execution_mode="instant",
            spreads_usd={spec.symbol: spec.extras.get("spread_usd", 0.0)},
            commissions_usd={spec.symbol: spec.extras.get("commission_usd", 0.0)},
            swaps_long_usd={spec.symbol: 0.0},
            swaps_short_usd={spec.symbol: 0.0},
            market_holidays=(),
            trading_sessions=(),
        )

    def spec_for(self, symbol: str) -> BrokerSpec:
        caps = self.discover(symbol)
        return caps.specs[symbol]

    def available_symbols(self) -> list[str]:
        return [self._spec.symbol]

    def live_status(self, symbol: str) -> bool:
        return symbol == self._spec.symbol

    def tick(self):
        from datetime import datetime, timezone

        class _Tick:
            def __init__(self, symbol, bid, ask):
                self.symbol = symbol
                self.bid = bid
                self.ask = ask
                self.time = datetime.now(timezone.utc)
                self.volume = 0
                self.spread = 0.0
                self.last = ask

        return _Tick(self._spec.symbol, self._base_price * 0.9995, self._base_price)

    def start(self) -> None:
        return None

    def stop(self) -> None:
        return None

    def subscribe_ticks(self, symbol: str, callback) -> None:
        return None

    def heartbeat(self) -> bool:
        return True

    def get_historical(self, symbol: str, timeframe: str, count: int) -> list:
        """Synthetic oscillating history so structure/regime analysis works."""
        from datetime import datetime, timedelta, timezone

        from vindex.models import Candle

        if symbol != self._spec.symbol or count <= 0:
            return []
        count = int(count)
        step = timedelta(minutes=1) if timeframe == "M1" else timedelta(hours=1)
        candles: list[Candle] = []
        start = datetime(2026, 11, 1, tzinfo=timezone.utc)
        for i in range(count):
            t = start + step * i
            mid = self._base_price + 0.05 * (i % 21 - 10) / 10.0
            o, c = mid - 0.1, mid + 0.1
            candles.append(
                Candle(
                    symbol=symbol, timeframe=timeframe, time=t,
                    open=o, high=mid + 0.05, low=mid - 0.05, close=c, volume=1.0,
                )
            )
        return candles

    def place_order(self, request: OrderRequest) -> OrderResult:
        return OrderResult(False, None, "mock_micro_gold: no live trading")

    def modify_order(self, request: OrderRequest) -> OrderResult:
        return OrderResult(False, None, "mock_micro_gold: no live trading")

    def cancel_order(self, ticket: int) -> OrderResult:
        return OrderResult(False, None, "mock_micro_gold: no live trading")

    def close_position(self, ticket: int, volume=None) -> OrderResult:
        return OrderResult(False, None, "mock_micro_gold: no live trading")

    def get_positions(self, symbol=None) -> list[Position]:
        return []

    def calc_profit(self, symbol: str, volume: float, entry: float, exit: float, direction: Direction) -> float:
        spec = self.spec_for(symbol)
        delta_ticks = abs(exit - entry) / spec.tick_size
        profit = delta_ticks * spec.tick_value * float(volume)
        return -profit if direction is Direction.SELL else profit

    def calc_margin(self, symbol: str, volume: float, price: float, direction: Direction) -> float:
        spec = self.spec_for(symbol)
        return float(volume) * float(price) * spec.contract_size / self._leverage
