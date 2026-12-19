"""Position manager (Milestone 10).

Manages open positions: dynamic stop-loss placement via the broker adapter
when a position has none (Section 10), and exposure reduction on caller
request (Section 7, Section 10).
"""

from __future__ import annotations

from typing import Optional

from vindex.brokers.base import BrokerAdapter
from vindex.config.settings import Settings
from vindex.execution.reconciler import Reconciler
from vindex.models import Direction, ExecutionResult, OrderRequest, OrderResult, Position, VINDEX_BOT_MAGIC


class PositionManager:
    """Manages open positions: dynamic stops, exposure reduction."""

    def __init__(
        self,
        broker: BrokerAdapter,
        risk_engine,
        exposure_monitor,
        settings: Optional[Settings] = None,
        store=None,
    ):
        self._broker = broker
        self._risk_engine = risk_engine
        self._exposure_monitor = exposure_monitor
        self._settings = settings or Settings()
        self._store = store
        self._reconciler = Reconciler(broker, exposure_monitor, self._settings)

    def open_positions(self) -> list[Position]:
        return self._broker.get_positions()

    def _is_bot_owned(self, position: Position) -> bool:
        if int(getattr(position, 'magic', 0) or 0) == int(VINDEX_BOT_MAGIC):
            return True
        comment = str(getattr(position, 'comment', '') or '')
        has_tps_tag = 'TPS' in comment
        if not has_tps_tag:
            return False
        store = self._store
        if store is None:
            return False
        try:
            ticket = int(getattr(position, 'ticket', 0) or 0)
            row = store.tps_state_get(ticket) if hasattr(store, 'tps_state_get') else None
            return row is not None
        except Exception:
            return False

    def reconcile(self) -> dict:
        return self._reconciler.reconcile()

    def place_dynamic_stop(self, ticket: int, stop_loss: float) -> ExecutionResult:
        """Place a stop-loss via the broker adapter (Section 10: dynamic stops)."""
        position = next((p for p in self.open_positions() if p.ticket == ticket), None)
        if position is None:
            return ExecutionResult(False, ticket, None, 0.0, 0.0, "no open position")
        if not self._is_bot_owned(position):
            return ExecutionResult(False, ticket, None, 0.0, 0.0, "foreign magic; not bot-owned")
        # Sanity: the stop must not be beyond the entry against the trade direction.
        if position.direction is Direction.BUY and stop_loss >= position.open_price:
            return ExecutionResult(False, ticket, None, 0.0, 0.0, "stop_loss at/above entry for BUY")
        if position.direction is Direction.SELL and stop_loss <= position.open_price:
            return ExecutionResult(False, ticket, None, 0.0, 0.0, "stop_loss at/below entry for SELL")
        result = self._broker.modify_order(
            OrderRequest(
                symbol=position.symbol,
                direction=position.direction,
                volume=position.volume,
                ticket=ticket,
                action="modify",
                stop_loss=stop_loss,
                take_profit=position.take_profit,
            )
        )
        return ExecutionResult(result.accepted, result.ticket, None, 0.0, 0.0, result.error)

    def trailing_stop(self, ticket: int, trail_distance_usd: float) -> ExecutionResult:
        """Raise the stop-loss of a BUY position or lower it for a SELL position.

        Only moves the stop when the new level is within `trail_distance_usd`
        of the current stop; never moves a stop further away (risk is not
        increased). Useful for short-term scalping trade management.
        """
        if trail_distance_usd < 0:
            return ExecutionResult(False, ticket, None, 0.0, 0.0, "trail_distance_usd must be non-negative")
        position = next((p for p in self.open_positions() if p.ticket == ticket), None)
        if position is None:
            return ExecutionResult(False, ticket, None, 0.0, 0.0, "no open position")
        if not self._is_bot_owned(position):
            return ExecutionResult(False, ticket, None, 0.0, 0.0, "foreign magic; not bot-owned")
        if position.stop_loss is None:
            return ExecutionResult(False, ticket, None, 0.0, 0.0, "position has no stop-loss")
        current_stop = position.stop_loss
        if position.direction is Direction.BUY:
            new_stop = current_stop + trail_distance_usd
            if new_stop <= current_stop:
                return ExecutionResult(True, ticket, None, 0.0, 0.0, "stop-loss already within trail")
        else:
            new_stop = current_stop - trail_distance_usd
            if new_stop >= current_stop:
                return ExecutionResult(True, ticket, None, 0.0, 0.0, "stop-loss already within trail")
        result = self._broker.modify_order(
            OrderRequest(
                symbol=position.symbol,
                direction=position.direction,
                volume=position.volume,
                ticket=ticket,
                action="modify",
                stop_loss=new_stop,
                take_profit=position.take_profit,
            )
        )
        return ExecutionResult(result.accepted, result.ticket, None, 0.0, 0.0, result.error)

    def close_partial(self, ticket: int, fraction: float) -> ExecutionResult:
        """Close a fraction (0 < fraction <= 1) of the open position (Section 7)."""
        if not (0 < fraction <= 1.0):
            return ExecutionResult(False, ticket, None, 0.0, 0.0, "fraction must be in (0, 1]")
        position = next((p for p in self.open_positions() if p.ticket == ticket), None)
        if position is None:
            return ExecutionResult(False, ticket, None, 0.0, 0.0, "no open position")
        if not self._is_bot_owned(position):
            return ExecutionResult(False, ticket, None, 0.0, 0.0, "foreign magic; not bot-owned")
        result = self._broker.close_position(ticket, position.volume * fraction)
        return ExecutionResult(result.accepted, result.ticket, None, 0.0, 0.0, result.error)

    def close_managed(self, ticket: int, volume: float | None = None) -> OrderResult:
        """Close position only if bot-owned (magic check). Used by loop/TPS."""
        position = next((p for p in self.open_positions() if p.ticket == ticket), None)
        if position is None:
            return OrderResult(False, ticket, "no open position")
        if not self._is_bot_owned(position):
            return OrderResult(False, ticket, "foreign magic; not bot-owned")
        return self._broker.close_position(ticket, volume)

    def modify_managed(self, ticket: int, stop_loss=None, take_profit=None) -> OrderResult:
        """Modify SL/TP only if bot-owned (magic check)."""
        position = next((p for p in self.open_positions() if p.ticket == ticket), None)
        if position is None:
            return OrderResult(False, ticket, "no open position")
        if not self._is_bot_owned(position):
            return OrderResult(False, ticket, "foreign magic; not bot-owned")
        req = OrderRequest(
            symbol=position.symbol,
            direction=position.direction,
            volume=position.volume,
            ticket=ticket,
            action="modify",
            stop_loss=stop_loss,
            take_profit=take_profit,
        )
        return self._broker.modify_order(req)
