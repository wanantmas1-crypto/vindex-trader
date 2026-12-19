"""Shared data models (Milestone 1: foundation).

All prices are in the instrument's native precision as reported by the broker
adapter. Volumes are in broker volume units (lots).
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


class Direction(enum.Enum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass
class Tick:
    """A single market quote from a broker adapter."""

    symbol: str
    time: datetime
    bid: float
    ask: float
    spread: float = 0.0
    volume: Optional[float] = None  # broker-reported volume units, if any


@dataclass
class Candle:
    """An OHLCV candle on a timeframe ('M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1')."""

    symbol: str
    timeframe: str
    time: datetime  # candle start, tz-aware
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


VINDEX_BOT_MAGIC = 20261201


@dataclass
class OrderRequest:
    """A request sent to the broker adapter.

    action: 'market', 'pending', 'modify', 'cancel' or 'close'.
    idempotency_key: prevents duplicate orders (Milestone 9, section 13).
    """

    symbol: str
    direction: Direction
    volume: float
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    magic: int = VINDEX_BOT_MAGIC
    ticket: Optional[int] = None
    action: str = "market"
    limit_price: Optional[float] = None
    comment: str = ""
    idempotency_key: str = ""
    bar_time: str = ""  # M1 closed bar timestamp for entry claims
    pending_orders: int = 0


@dataclass
class OrderResult:
    accepted: bool
    ticket: Optional[int] = None
    error: str = ""


@dataclass
class Position:
    """A broker-reported open position."""

    ticket: int
    symbol: str
    direction: Direction
    volume: float
    open_price: float
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    time_open: Optional[datetime] = None
    profit: float = 0.0  # current monetary profit, broker currency
    swap: float = 0.0
    magic: int = 0


@dataclass
class ExecutionResult:
    """Result of executing (or attempting) an execution at a broker."""

    success: bool
    ticket: Optional[int] = None
    filled_price: Optional[float] = None
    slippage_price: float = 0.0
    cost: float = 0.0  # commission + swap estimate at execution time
    error: str = ""


@dataclass
class TradeRecord:
    """Journal record of an executed trade (Milestones 9-11)."""

    record_id: str
    timestamp: datetime
    symbol: str
    direction: Direction
    volume: float
    entry_price: float
    ticket: Optional[int] = None  # broker ticket (set once execution is confirmed)
    exit_price: Optional[float] = None
    exit_time: Optional[datetime] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    gross_profit: float = 0.0
    cost: float = 0.0
    net_profit: float = 0.0
    strategy_id: str = ""
    regime: str = ""
    risk_usd: float = 0.0  # initial risk (at stop loss), monetary
    idempotency_key: str = ""
    broker: str = ""
    notes: str = ""
    # Instrument contract size (units per lot). Defaults to 1.0 so callers that
    # price in account currency per lot are unchanged; XAUUSD passes 100.0 so
    # price-move x lots is converted to USD correctly.
    contract_size: float = 1.0
    # P0c authoritative accounting (additive). Historical rows may leave these unset.
    mt5_position_id: Optional[int] = None
    broker_net_profit: Optional[float] = None
    broker_gross_profit: Optional[float] = None
    broker_commission: Optional[float] = None
    broker_swap: Optional[float] = None
    broker_fee: Optional[float] = None
    accounting_source: str = "estimated"  # estimated|mt5_deals|mt5_calc|unresolved
    reconciled_status: str = "pending"    # pending|matched|mismatch|unresolved|open
    reconciled_at_utc: Optional[str] = None
    reconciliation_note: str = ""

    def close_record(
        self,
        exit_price: float,
        exit_time: datetime,
        cost: float = 0.0,
        notes: str = "",
    ) -> None:
        """Close the record: set exit fields and compute monetary results."""
        if self.exit_price is not None:
            raise ValueError("trade record already closed")
        self.exit_price = float(exit_price)
        self.exit_time = exit_time
        self.cost = float(cost)
        multiplier = float(self.contract_size or 1.0)
        if self.direction is Direction.BUY:
            self.gross_profit = (self.exit_price - self.entry_price) * self.volume * multiplier
        else:
            self.gross_profit = (self.entry_price - self.exit_price) * self.volume * multiplier
        self.net_profit = self.gross_profit - self.cost
        self.notes = notes

    def apply_broker_accounting(
        self,
        *,
        net_profit: float,
        gross_profit: float = 0.0,
        commission: float = 0.0,
        swap: float = 0.0,
        fee: float = 0.0,
        source: str = "mt5_deals",
        position_id: Optional[int] = None,
        reconciled_status: str = "matched",
        reconciled_at_utc: Optional[str] = None,
        note: str = "",
    ) -> None:
        """Apply MT5/broker-authoritative realised P&L without fabricating missing values."""
        self.broker_net_profit = float(net_profit)
        self.broker_gross_profit = float(gross_profit)
        self.broker_commission = float(commission)
        self.broker_swap = float(swap)
        self.broker_fee = float(fee)
        self.accounting_source = str(source)
        self.reconciled_status = str(reconciled_status)
        self.reconciled_at_utc = reconciled_at_utc
        self.reconciliation_note = note
        if position_id is not None:
            self.mt5_position_id = int(position_id)
        self.cost = float(-(commission + swap + fee))
        self.net_profit = float(net_profit)
        if gross_profit != 0.0 or commission != 0.0 or swap != 0.0 or fee != 0.0:
            self.gross_profit = float(gross_profit) if gross_profit != 0.0 else float(net_profit - (commission + swap + fee))
