"""Central risk engine (Milestone 8, Section 10).

Hard risk ceilings (never optimisation parameters):
- MAX_INITIAL_RISK_PCT 0.5% equity per position
- MAX_SIMULTANEOUS_POSITIONS 2
- MAX_COMBINED_OPEN_RISK_PCT 1.0% equity
- MAX_DAILY_LOSS_PCT 1.5%
- MAX_WEEKLY_LOSS_PCT 4.0%
- MAX_MARGIN_ALLOCATION_PCT 25% of free margin per new trade

Calculations use the broker's authoritative functions (Section 10):
`calc_profit` and `calc_margin` where available.
"""

from __future__ import annotations

import math
import threading
from typing import Optional

from vindex.brokers.base import BrokerAdapter, BrokerSpec
from vindex.config.settings import Settings
from vindex.risk.emergency_stop import EmergencyStop


class RiskEngine:
    """Central risk engine — independent of the strategy and execution layers."""

    def __init__(
        self,
        settings: Settings,
        broker: BrokerAdapter,
        emergency_stop: Optional[EmergencyStop] = None,
    ):
        self._settings = settings
        self._broker = broker
        self._emergency_stop = emergency_stop or EmergencyStop(settings.emergency_stop_file)
        self._lock = threading.Lock()

    def emergency_stop(self) -> EmergencyStop:
        return self._emergency_stop

    def ceilings(self):
        return self._settings.risk

    def spec_for(self, symbol: str) -> BrokerSpec:
        """Instrument spec via the broker adapter (Milestone 8: universal interface)."""
        return self._broker.spec_for(symbol)

    # -- monetary calculations (authoritative broker functions, Section 10) -------------

    def calculate_position_risk_usd(
        self,
        symbol: str,
        entry_price: float,
        stop_loss: Optional[float],
        volume: float,
        direction,
    ) -> float:
        """Monetary initial risk of a position: |calc_profit(entry, stop)|."""
        if stop_loss is None:
            raise ValueError("Section 10: every new position must have a valid stop-loss")
        if entry_price is None or entry_price <= 0:
            raise ValueError("Section 10: a valid entry price is required")
        profit = self._broker.calc_profit(symbol, float(volume), float(entry_price), float(stop_loss), direction)
        risk = abs(float(profit))
        if risk <= 0:
            raise ValueError("Section 10: calculated risk must be positive; refuse the trade")
        return risk

    def calculate_margin_usd(self, symbol: str, volume: float, price: float, direction) -> float:
        """Margin via the authoritative broker calculation."""
        return float(self._broker.calc_margin(symbol, float(volume), float(price), direction))

    def expected_costs_usd(
        self,
        symbol: str,
        volume: float,
        direction,
        spread_usd: float = 0.0,
        commission_usd: float = 0.0,
        slippage_price: Optional[float] = None,
    ) -> float:
        """Estimated execution costs: spread + commission + slippage (Section 10).

        Simplification: slippage estimated as a multiple of the broker tick size
        (2 ticks), scaled by tick value.
        """
        spec = self._broker.spec_for(symbol)
        if slippage_price is None:
            slippage_price = 2.0 * spec.tick_size if spec.tick_size else 0.0
        tick_value = spec.tick_value if spec.tick_value else 1.0
        slippage_cost = slippage_price * float(volume) * tick_value
        return float(volume) * (float(spread_usd) + float(commission_usd)) + slippage_cost

    # -- dynamic position sizing (Section 10, 8) -------------------------------------------

    def size_position(
        self,
        spec: BrokerSpec,
        equity: float,
        risk_usd_per_unit: float,
        margin_usd_per_unit: float,
        free_margin: float,
        open_exposure_usd: float,
        cost_usd_per_unit: float = 0.0,
    ) -> float:
        """Dynamic position sizing: Section 10 hard ceilings + broker volume steps.

        - volume = risk budget (0.5% equity) / (risk + execution cost) per unit,
          further limited by the combined-open-risk ceiling (1% equity) and the
          margin ceiling (25% free margin).
        - volume is rounded DOWN to the broker's volume step.
        - returns 0 when the position cannot be opened safely (never exceeds budgets).
        """
        if equity <= 0 or risk_usd_per_unit <= 0:
            return 0.0
        ceilings = self._settings.risk
        # Include spread/commission/slippage/financing in the risk budget.
        risk_and_cost_per_unit = risk_usd_per_unit + max(float(cost_usd_per_unit), 0.0)
        if risk_and_cost_per_unit <= 0:
            return 0.0
        # Ceilings are stored as percentages (Section 10): divide by 100.
        volume = (equity * ceilings.max_initial_risk_pct / 100.0) / risk_and_cost_per_unit

        # Combined open risk ceiling (Section 10).
        combined_headroom = equity * ceilings.max_combined_open_risk_pct / 100.0 - open_exposure_usd
        if combined_headroom < 0:
            return 0.0
        volume = min(volume, combined_headroom / risk_and_cost_per_unit)

        # Margin allocation ceiling: 25% of free margin (Section 10).
        if margin_usd_per_unit > 0 and free_margin > 0:
            margin_headroom = free_margin * ceilings.max_margin_allocation_pct / 100.0
            volume = min(volume, margin_headroom / margin_usd_per_unit)

        # Volume limits: round DOWN to the broker's valid volume step.
        if spec.max_volume > 0:
            volume = min(volume, spec.max_volume)
        if spec.volume_increment > 0:
            volume = math.floor(volume / spec.volume_increment) * spec.volume_increment

        # Never increase size to satisfy the minimum when the risk budget doesn't allow it.
        if volume < spec.min_volume - 1e-9:
            return 0.0
        return max(volume, 0.0)
