"""Learning records (Milestone 6, Section 7-8).

Every learning observation must contain: timestamp, source, instrument,
broker context where relevant, market regime, strategy, observation,
outcome, confidence, data quality and evidence supporting the conclusion.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

SOURCE_MARKET = "market"
SOURCE_STRATEGY = "strategy"
SOURCE_TRADE = "trade"
SOURCE_MISTAKE = "mistake"
SOURCE_BROKER = "broker"
SOURCE_SYSTEM = "system"

SOURCES = (SOURCE_MARKET, SOURCE_STRATEGY, SOURCE_TRADE, SOURCE_MISTAKE, SOURCE_BROKER, SOURCE_SYSTEM)

DEFAULT_CONFIDENCE = 0.5


@dataclass
class LearningRecord:
    """A single validated learning observation (Section 7)."""

    source: str
    instrument: str
    observation: str
    timestamp: Optional[datetime] = None
    broker: str = ""
    market_regime: str = ""
    strategy: str = ""
    outcome: str = ""
    confidence: float = DEFAULT_CONFIDENCE
    data_quality: str = ""
    evidence: str = ""
    details: dict = field(default_factory=dict)
    record_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def __post_init__(self) -> None:
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc)

    def validate(self) -> list[str]:
        errors = []
        if self.source not in SOURCES:
            errors.append(f"source {self.source!r} must be one of {SOURCES}")
        if not self.instrument:
            errors.append("instrument is required")
        if not self.observation:
            errors.append("observation is required")
        if not isinstance(self.confidence, (int, float)) or not (0.0 <= self.confidence <= 1.0):
            errors.append("confidence must be in [0, 1]")
        if self.timestamp is None:
            errors.append("timestamp is required")
        return errors

    def to_dict(self) -> dict:
        return {
            "record_id": self.record_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "source": self.source,
            "instrument": self.instrument,
            "broker": self.broker,
            "market_regime": self.market_regime,
            "strategy": self.strategy,
            "observation": self.observation,
            "outcome": self.outcome,
            "confidence": self.confidence,
            "data_quality": self.data_quality,
            "evidence": self.evidence,
            "details": self.details,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LearningRecord":
        timestamp = data.get("timestamp")
        if timestamp:
            timestamp = datetime.fromisoformat(timestamp)
        return cls(
            record_id=data.get("record_id") or uuid.uuid4().hex[:12],
            timestamp=timestamp,
            source=data.get("source", ""),
            instrument=data.get("instrument", ""),
            broker=data.get("broker", ""),
            market_regime=data.get("market_regime", ""),
            strategy=data.get("strategy", ""),
            observation=data.get("observation", ""),
            outcome=data.get("outcome", ""),
            confidence=data.get("confidence", DEFAULT_CONFIDENCE),
            data_quality=data.get("data_quality", ""),
            evidence=data.get("evidence", ""),
            details=data.get("details") or {},
        )
