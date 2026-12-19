from __future__ import annotations
from dataclasses import dataclass

@dataclass
class VEIConfig:
    enabled: bool = True
    shadow_mode: bool = True  # MUST remain True in this milestone
    symbol: str = 'XAUUSD'
    max_spread_points: float = 80.0
    stale_tick_seconds: float = 15.0
    stale_m1_seconds: float = 180.0
    min_structure_score: float = 0.35
    min_quality_for_accept: float = 0.62
    wait_quality_floor: float = 0.45
