"""Strategy base types (Milestone 7).

Strategies:
- never submit orders directly (the orchestrator recommends BUY/SELL/WAIT);
- generate independent trade hypotheses from a MarketContext;
- confirm hypotheses with independent evidence (no double counting — the
  orchestrator dedupes equivalent hypotheses).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from vindex.intelligence import Regime, StructureResult
from vindex.models import Direction
from vindex.strategies.context import MarketContext


@dataclass
class Evidence:
    """One piece of independent evidence for/against a hypothesis."""

    name: str  # e.g. "structure.bos", "volatility.atr"
    direction: str  # "bullish" | "bearish" | "neutral"
    strength: float  # 0.0..1.0
    source: str = ""


@dataclass
class Hypothesis:
    """An independent trade hypothesis from one strategy (Section 6)."""

    strategy_id: str
    direction: Direction
    entry_price: float | None = None
    stop_loss: float | None = None
    target_price: float | None = None
    confidence: float = 0.5
    evidence: list[Evidence] = field(default_factory=list)
    rationale: str = ""

    @property
    def reward_risk_ratio(self) -> float | None:
        """Reward-to-risk of the hypothesis, or None when not computable."""
        if self.entry_price is None or self.target_price is None or self.stop_loss is None:
            return None
        if self.entry_price <= 0 or self.direction is Direction.BUY:
            risk = self.entry_price - self.stop_loss
            reward = self.target_price - self.entry_price
        else:
            risk = self.stop_loss - self.entry_price
            reward = self.entry_price - self.target_price
        if risk <= 0:
            return None
        return reward / risk


@dataclass
class Confirmation:
    """Strategy confirmation of a hypothesis: confirmed + score + rationale."""

    confirmed: bool
    score: float  # 0.0..1.0
    rationale: str


class Strategy(ABC):
    """Base class for all strategies. No order methods — recommendation only."""

    id: str
    name: str
    regimes: frozenset = frozenset()

    def applicable(self, context: MarketContext) -> bool:
        """Whether this strategy applies to the current market regime."""
        return context.regime.regime in self.regimes

    @abstractmethod
    def generate_hypotheses(self, context: MarketContext) -> list[Hypothesis]:
        """Generate independent hypotheses from the market context."""

    @abstractmethod
    def confirm(self, context: MarketContext, hypothesis: Hypothesis) -> Confirmation:
        """Confirm/refute a hypothesis with independent evidence."""

    def describe(self) -> str:
        return f"{self.id}: {self.name}"
