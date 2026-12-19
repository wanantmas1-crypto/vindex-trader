"""VINDEX configuration (Milestone 1)."""

from vindex.config.settings import (
    MAX_COMBINED_OPEN_RISK_PCT,
    MAX_DAILY_LOSS_PCT,
    MAX_INITIAL_RISK_PCT,
    MAX_MARGIN_ALLOCATION_PCT,
    MAX_SIMULTANEOUS_POSITIONS,
    MAX_WEEKLY_LOSS_PCT,
    Settings,
    RiskCeilings,
    load_settings,
    save_settings,
)

__all__ = [
    "Settings",
    "RiskCeilings",
    "load_settings",
    "save_settings",
    "MAX_INITIAL_RISK_PCT",
    "MAX_SIMULTANEOUS_POSITIONS",
    "MAX_COMBINED_OPEN_RISK_PCT",
    "MAX_DAILY_LOSS_PCT",
    "MAX_WEEKLY_LOSS_PCT",
    "MAX_MARGIN_ALLOCATION_PCT",
]
