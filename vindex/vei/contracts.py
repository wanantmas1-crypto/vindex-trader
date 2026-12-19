from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


class EvidenceStatus(str, Enum):
    AVAILABLE = 'AVAILABLE'
    DEGRADED = 'DEGRADED'
    STALE = 'STALE'
    UNAVAILABLE = 'UNAVAILABLE'
    INVALID = 'INVALID'


class DecisionType(str, Enum):
    ACCEPT = 'ACCEPT'
    WAIT = 'WAIT'
    REJECT = 'REJECT'
    EXPIRED = 'EXPIRED'


@dataclass
class EvidenceItem:
    name: str
    value: Any
    source: str
    source_timestamp: Optional[str] = None
    collected_at: Optional[str] = None
    data_age_seconds: Optional[float] = None
    freshness: str = 'UNKNOWN'
    reliability: str = 'UNKNOWN'  # HIGH/MEDIUM/LOW/UNKNOWN
    availability: str = EvidenceStatus.AVAILABLE.value
    confidence: Optional[float] = None
    reason_unavailable: str = ''
    supporting_timeframe: str = ''
    provenance: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class VEIDecision:
    decision_id: str
    setup_id: str
    strategy: str
    symbol: str
    direction: str
    decision: str
    decision_timestamp: str
    entry_zone: Optional[dict] = None
    preferred_entry: Optional[float] = None
    stop_loss: Optional[float] = None
    target_levels: list = field(default_factory=list)
    setup_quality_score: Optional[float] = None
    calibrated_probability: Optional[float] = None  # NULL until calibrated
    evidence_bundle: list = field(default_factory=list)
    supporting_factors: list = field(default_factory=list)
    contradicting_factors: list = field(default_factory=list)
    unavailable_evidence: list = field(default_factory=list)
    data_reliability: str = 'UNKNOWN'
    execution_affordable: Optional[bool] = None
    execution_blockers: list = field(default_factory=list)
    wait_conditions: list = field(default_factory=list)
    rejection_reasons: list = field(default_factory=list)
    expiry_conditions: list = field(default_factory=list)
    source_timestamps: dict = field(default_factory=dict)
    explanation: str = ''
    shadow_mode: bool = True
    # extra traceability
    original_vidollar: dict = field(default_factory=dict)
    proposed_alternative: dict = field(default_factory=dict)
    options_intelligence: dict | None = None
    entry_hypotheses: list = field(default_factory=list)
    mtf_context: dict = field(default_factory=dict)
    signal_quality: dict = field(default_factory=dict)
    financial_executability: dict = field(default_factory=dict)
    stop_quality: dict = field(default_factory=dict)
    quality_breakdown: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
