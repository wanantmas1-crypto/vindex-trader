"""Micro-account intelligence layer (M15.3).

Adapts VINDEX to small accounts ($20 and above) without weakening any risk
ceiling. The classification guides strategy and instrument selection; actual
monetary risk remains governed by the immutable Section 10 ceilings.
"""

from __future__ import annotations

from dataclasses import dataclass

from vindex.config.settings import RiskCeilings


@dataclass(frozen=True)
class AccountSize:
    """Small-account operating profile; risk values are informational."""

    label: str
    min_equity: float
    max_equity: float
    initial_risk_usd: float
    combined_risk_usd: float
    daily_loss_usd: float
    weekly_loss_usd: float
    margin_allocation_usd: float


_ACCOUNT_SIZE_BUCKETS = (
    AccountSize("Micro", 0.0, 50.0, 0.10, 0.20, 0.30, 0.80, 5.00),
    AccountSize("Small", 50.0, 100.0, 0.25, 0.50, 0.75, 2.00, 12.50),
    AccountSize("Developing", 100.0, 250.0, 0.50, 1.00, 1.50, 4.00, 25.00),
    AccountSize("Standard", 250.0, 1000.0, 1.25, 2.50, 3.75, 10.00, 62.50),
    AccountSize("Larger", 1000.0, float("inf"), 5.00, 10.00, 15.00, 40.00, 250.00),
)


def account_size_for_equity(equity: float) -> AccountSize:
    """Classify an account equity into a micro-account operating profile."""
    equity = max(0.0, float(equity))
    for bucket in _ACCOUNT_SIZE_BUCKETS:
        if bucket.min_equity <= equity < bucket.max_equity:
            return bucket
    return _ACCOUNT_SIZE_BUCKETS[-1]


def risk_ceilings_for_equity(equity: float) -> RiskCeilings:
    """Hard Section 10 ceilings as percent limits; no limit is increased.

    This helper is for reporting the monetary implication of an account size.
    The executing system must still use `Settings.risk`.
    """
    return RiskCeilings()


def required_equity_for_min_volume(
    min_volume: float, risk_and_cost_per_unit_usd: float, max_initial_risk_pct: float = 0.5
) -> float:
    """Minimum account equity needed to open a broker-minimum lot safely.

    Uses the real risk ceilings, not account-size targets.
    """
    min_volume = max(0.0, float(min_volume))
    if min_volume <= 0 or max_initial_risk_pct <= 0:
        return 0.0
    min_risk = min_volume * max(0.0, float(risk_and_cost_per_unit_usd))
    return min_risk / (max_initial_risk_pct / 100.0)
