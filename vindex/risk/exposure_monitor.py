"""Exposure monitor (Section 10, 8: exposure monitoring, loss tracking).

Tracks: open risk, open positions, daily and weekly P&L, with the hard
ceilings of Section 10 applied as `daily_loss_exceeded` / `weekly_loss_exceeded`.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import date

from vindex.config.settings import Settings


@dataclass
class ExposureSummary:
    open_risk_usd: float
    open_positions: int
    daily_pnl_usd: float
    weekly_pnl_usd: float
    free_margin_usd: float
    daily_loss_exceeded: bool
    weekly_loss_exceeded: bool


class ExposureMonitor:
    """Tracks open risk, open positions and daily/weekly P&L (Section 10)."""

    def __init__(self, settings: Settings | None = None):
        self._settings = settings or Settings()
        self._open_risk_usd = 0.0
        self._open_positions = 0
        self._daily_pnl_usd = 0.0
        self._weekly_pnl_usd = 0.0
        self._week_start = date.today()
        self._open_keys: set[str] = set()
        self._lock = threading.Lock()

    # -- position tracking -----------------------------------------------------------
    def record_new_position(
        self, risk_usd: float, idempotency_key: str = "", ticket=None
    ) -> None:
        """Register an open position. Registers the idempotency key and the
        broker ticket (when known) so reconciliation can match positions."""
        with self._lock:
            self._open_risk_usd += float(risk_usd)
            self._open_positions += 1
            if idempotency_key:
                self._open_keys.add(idempotency_key)
            if ticket is not None:
                self._open_keys.add(str(ticket))

    def record_closed_position(
        self, risk_usd: float, idempotency_key: str = "", ticket=None
    ) -> None:
        with self._lock:
            self._open_risk_usd = max(0.0, self._open_risk_usd - float(risk_usd))
            self._open_positions = max(0, self._open_positions - 1)
            if idempotency_key:
                self._open_keys.discard(idempotency_key)
            if ticket is not None:
                self._open_keys.discard(str(ticket))

    def has_open_key(self, key: str) -> bool:
        with self._lock:
            return key in self._open_keys

    # -- P&L tracking -------------------------------------------------------------------
    def record_pnl(self, net_profit: float) -> None:
        with self._lock:
            if date.today() != self._week_start and date.today().weekday() == 0:
                # New week (Monday): reset the weekly rolling loss window.
                self._weekly_pnl_usd = 0.0
                self._week_start = date.today()
            self._daily_pnl_usd += float(net_profit)
            self._weekly_pnl_usd += float(net_profit)

    def reset_daily(self) -> None:
        with self._lock:
            self._daily_pnl_usd = 0.0

    # -- accessors ------------------------------------------------------------------------
    def open_risk_usd(self) -> float:
        with self._lock:
            return self._open_risk_usd

    def open_positions(self) -> int:
        with self._lock:
            return self._open_positions

    def daily_pnl_usd(self) -> float:
        with self._lock:
            return self._daily_pnl_usd

    def weekly_pnl_usd(self) -> float:
        with self._lock:
            return self._weekly_pnl_usd

    def summary(self, equity: float, free_margin: float) -> ExposureSummary:
        ceilings = self._settings.risk
        with self._lock:
            return ExposureSummary(
                open_risk_usd=self._open_risk_usd,
                open_positions=self._open_positions,
                daily_pnl_usd=self._daily_pnl_usd,
                weekly_pnl_usd=self._weekly_pnl_usd,
                free_margin_usd=free_margin,
                daily_loss_exceeded=self._daily_pnl_usd < -equity * ceilings.max_daily_loss_pct / 100.0,
                weekly_loss_exceeded=self._weekly_pnl_usd < -equity * ceilings.max_weekly_loss_pct / 100.0,
            )
