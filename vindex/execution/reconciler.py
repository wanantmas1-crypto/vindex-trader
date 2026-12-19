"""Position reconciliation (Milestone 10, Section 13).

Reconciles internal records with broker positions after reconnection: adds
tracking for broker positions without internal records (unknown exposure
detection) and records reconciliation outcomes.
"""

from __future__ import annotations

from typing import Optional

from vindex.brokers.base import BrokerAdapter, BrokerError
from vindex.config.settings import Settings
from vindex.log import log_event
from vindex.models import Position


class Reconciler:
    """Reconciles internal risk tracking with broker positions (Section 13)."""

    def __init__(
        self,
        broker: BrokerAdapter,
        exposure_monitor,
        settings: Optional[Settings] = None,
    ):
        self._broker = broker
        self._exposure_monitor = exposure_monitor
        self._settings = settings or Settings()

    def reconcile(self) -> dict:
        """Reconcile broker positions with internal tracking; returns a summary."""
        summary = {
            "reconciled": 0,      # tracked positions still on the broker
            "unknown_added": 0,  # broker positions without internal tracking
            "notes": [],
        }
        try:
            broker_positions = self._broker.get_positions()
        except BrokerError as exc:
            summary["notes"].append(f"reconciliation failed: {exc}")
            return summary

        for position in broker_positions:
            key = str(position.ticket)
            if self._exposure_monitor.has_open_key(key):
                summary["reconciled"] += 1
                continue
            risk = self._position_risk(position)
            if risk > 0:
                self._exposure_monitor.record_new_position(risk, key)
                summary["unknown_added"] += 1
                summary["notes"].append(f"added tracking for broker position {position.ticket} (risk {risk:.2f})")
                log_event("execution.reconciliation_added", ticket=position.ticket, risk_usd=risk)

        log_event(
            "execution.reconciled",
            reconciled=summary["reconciled"],
            unknown_added=summary["unknown_added"],
            broker_positions=len(broker_positions),
        )
        return summary

    def _position_risk(self, position: Position) -> float:
        """Monetary risk of an open position via the authoritative broker calc."""
        if not position.stop_loss:
            return 0.0
        try:
            profit = self._broker.calc_profit(
                position.symbol, position.volume, position.open_price, position.stop_loss, position.direction
            )
        except BrokerError:
            return 0.0
        return abs(float(profit))
