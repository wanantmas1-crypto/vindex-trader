from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Any, Optional

@dataclass
class EntryHypothesis:
    id: str
    model: str
    direction: str  # BUY/SELL/WAIT/NO_TRADE
    symbol: str = 'XAUUSD'
    timeframe: str = ''
    entry_zone: dict = field(default_factory=dict)
    invalidation: Optional[float] = None
    structural_stop: Optional[float] = None
    candidate_targets: list = field(default_factory=list)
    expected_costs: dict = field(default_factory=dict)
    risk_reward: Optional[float] = None
    evidence: list = field(default_factory=list)
    confidence: Optional[float] = None  # not calibrated probability unless stated
    confidence_basis: str = 'heuristic_unverified'
    rejection_reasons: list = field(default_factory=list)
    wait_conditions: list = field(default_factory=list)
    status: str = 'CANDIDATE'
    notes: list = field(default_factory=list)
    def to_dict(self):
        return asdict(self)
