"""Truncated risk model (Milestone 12).

Risk estimates derived from real data - journal expectations or loss budgets -
are truncated at the hard Section 10 ceilings: extreme events are capped, and
a position's risk can never exceed what the daily/weekly loss ceilings
permit. The model never weakens the hard lines: the ceilings used are the
same validated `Settings.risk` limits (see `RiskCeilings.__post_init__`).
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Iterable, Optional

from vindex.config.settings import Settings
from vindex.models import TradeRecord


@dataclass
class TruncatedRiskEstimate:
    """One truncated risk estimate: nominal risk capped at the loss budget."""

    symbol: str
    base_risk_usd: float        # nominal risk of the candidate position
    tail_cap_usd: float         # truncated maximum risk used for the estimate
    loss_headroom_usd: float    # remaining daily+weekly loss headroom (truncated at ceilings)
    truncated: bool             # True when nominal risk exceeded the loss budget
    verdict: str                # "TRUNCATED" | "WITHIN_BUDGET" | "NO_BUDGET"

    @property
    def effective_risk_usd(self) -> float:
        """The risk after truncation."""
        if self.truncated:
            return self.tail_cap_usd
        return self.base_risk_usd

    def volume_for_risk(self, risk_per_unit: float) -> float:
        """Volume whose risk is the truncated estimate (0 when no risk)."""
        if risk_per_unit <= 0:
            return 0.0
        return self.effective_risk_usd / risk_per_unit

    def volume_for_nominal_risk(self, risk_per_unit: float) -> float:
        """Volume for the nominal risk, truncated to the budget."""
        return self.volume_for_risk(risk_per_unit)


class TruncatedRiskModel:
    """Truncated risk model: risk capped at the Section 10 loss ceilings.

    The truncation points are the hard loss ceilings themselves: the model
    never produces risk that exceeds what the Section 10 daily/weekly loss
    limits allow (truncation, not optimisation - the ceilings are immutable).
    """

    def __init__(self, settings: Optional[Settings] = None):
        self._settings = settings or Settings()

    @property
    def ceilings(self):
        """The validated hard risk ceilings (Section 10)."""
        return self._settings.risk

    # -- loss budget -----------------------------------------------------------------

    def loss_headroom_usd(self, exposure_summary, equity: float) -> float:
        """Remaining loss headroom, truncated at the hard ceilings.

        Headroom = min(daily_ceiling, weekly_ceiling) minus the recorded
        losses, never negative: a position may not be sized so its initial
        risk exceeds the remaining allowed loss.
        """
        ceilings = self._settings.risk
        equity = max(0.0, float(equity))
        daily_cap = equity * ceilings.max_daily_loss_pct / 100.0
        weekly_cap = equity * ceilings.max_weekly_loss_pct / 100.0
        daily_loss = max(0.0, -float(exposure_summary.daily_pnl_usd))
        weekly_loss = max(0.0, -float(exposure_summary.weekly_pnl_usd))
        daily_headroom = max(0.0, daily_cap - daily_loss)
        weekly_headroom = max(0.0, weekly_cap - weekly_loss)
        return min(daily_headroom, weekly_headroom)

    def truncate_risk_usd(
        self,
        symbol: str,
        nominal_risk_usd: float,
        exposure_summary,
        equity: float,
    ) -> TruncatedRiskEstimate:
        """Truncate a nominal position risk to the remaining loss headroom."""
        base = max(0.0, float(nominal_risk_usd))
        headroom = self.loss_headroom_usd(exposure_summary, equity)
        if base <= headroom + 1e-9:
            return TruncatedRiskEstimate(
                symbol=symbol,
                base_risk_usd=base,
                tail_cap_usd=headroom,
                loss_headroom_usd=headroom,
                truncated=False,
                verdict="WITHIN_BUDGET",
            )
        return TruncatedRiskEstimate(
            symbol=symbol,
            base_risk_usd=base,
            tail_cap_usd=headroom,
            loss_headroom_usd=headroom,
            truncated=True,
            verdict="TRUNCATED",
        )

    def estimate(
        self,
        symbol: str,
        nominal_risk_usd: float,
        exposure_summary,
        equity: float,
    ) -> TruncatedRiskEstimate:
        """Alias of `truncate_risk_usd` - the truncated risk estimate."""
        return self.truncate_risk_usd(symbol, nominal_risk_usd, exposure_summary, equity)

    # -- journal-based risk expectations (controlled estimates) -----------------------

    def expected_risk_usd(self, trades: Iterable[TradeRecord], tail_quantile: float = 0.95) -> float:
        """Expected per-trade risk from the journal with the loss tail truncated.

        Losses beyond the `tail_quantile` of the distribution are capped at
        that quantile value (truncation): a single catastrophic trade cannot
        dominate the risk expectation. Empty/None risks yield 0.
        """
        risks = sorted(
            float(t.risk_usd) for t in trades
            if t.risk_usd is not None and float(t.risk_usd) > 0
        )
        if not risks:
            return 0.0
        idx = min(len(risks) - 1, max(0, int(tail_quantile * (len(risks) - 1))))
        cap = risks[idx]
        capped = [min(r, cap) for r in risks]
        return float(statistics.fmean(capped))
