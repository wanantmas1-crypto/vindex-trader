from __future__ import annotations
from dataclasses import dataclass, asdict, field
from typing import Any, Optional

@dataclass
class OptionsMetric:
    name: str
    value: Any
    source: str  # provider|calculated|estimated|unavailable
    method: str
    timestamp: Optional[str] = None
    units: Optional[str] = None
    valid: bool = True
    quality: str = 'UNKNOWN'
    notes: str = ''
    def to_dict(self):
        return asdict(self)

@dataclass
class OptionsIntelligenceResult:
    underlying_source: str = 'GLD'
    data_classification: str = 'GLD_OPTIONS_PROXY'
    feed: str = 'indicative'
    options_directional_context: str = 'UNAVAILABLE'
    options_gamma_regime: str = 'UNAVAILABLE'
    options_volatility_regime: str = 'UNAVAILABLE'
    options_skew: dict = field(default_factory=dict)
    options_term_structure: dict = field(default_factory=dict)
    options_expiry_pressure: str = 'UNAVAILABLE'
    options_positioning_context: dict = field(default_factory=dict)
    options_evidence_quality: str = 'UNAVAILABLE'
    options_data_age_seconds: Optional[float] = None
    options_confidence: Optional[float] = None  # NOT a win probability
    options_sensitivity_zones: list = field(default_factory=list)
    options_limitations: list = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    def to_dict(self):
        return asdict(self)
