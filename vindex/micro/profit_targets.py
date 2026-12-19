"""Adaptive daily-profit-target policy (M15.5/M12).

Seeks to maximise sustainable net profit, but raises the daily target only on
validated positive performance and favorable conditions. Hard risk limits are
never modified by this policy; it only publishes informational targets.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from vindex.config.settings import Settings


@dataclass
class ProfitTargetPlan:
    """Informational daily target: percent of account equity."""

    target_percent: float
    basis: str

    def target_usd(self, equity: float) -> float:
        return equity * self.target_percent / 100.0


class ProfitTargetManager:
    """Adaptive profit target based on validated strategy performance."""

    def __init__(self, settings: Optional[Settings] = None):
        self._settings = settings or Settings()

    def compute(
        self,
        account_equity: float,
        strategy_performances: Iterable[dict],
        market_trend_strength: float = 0.0,
        min_target_pct: Optional[float] = None,
        max_target_pct: Optional[float] = None,
    ) -> ProfitTargetPlan:
        """Return an informational daily profit target (percent of equity).

        Grow the target only when there is validated positive return and a
        favorable market trend. The executing system still obeys the hard
        Section 10 risk ceilings; this target is informational/logging.
        """
        min_pct = min_target_pct if min_target_pct is not None else 0.30
        max_pct = max_target_pct if max_target_pct is not None else 1.20
        base = 0.45
        validated = False
        underperforming = False
        for performance in strategy_performances:
            if not isinstance(performance, dict):
                continue
            if performance.get("validated_profit"):
                validated = True
            if performance.get("underperforming"):
                underperforming = True
        if validated and not underperforming:
            base += 0.20
        if market_trend_strength > 0.3:
            base += 0.10 * min(max(market_trend_strength - 0.3, 0.0) / 0.7, 1.0)
        if underperforming:
            base = max(0.0, base - 0.20)
        target = min(max(base, min_pct), max_pct)
        return ProfitTargetPlan(
            target_percent=target,
            basis="validated_performance" if validated else "base",
        )
