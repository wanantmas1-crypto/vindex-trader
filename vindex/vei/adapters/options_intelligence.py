"""Options/GEX adapter: genuine provider required for live data.
No values fabricated. Calculations available for verified fixtures only.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any, Optional
import math

# Black-Scholes helpers for fixture/calculation support (not live market data)
def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def _norm_pdf(x: float) -> float:
    return math.exp(-0.5*x*x) / math.sqrt(2*math.pi)

def bs_greeks(*, S: float, K: float, T: float, r: float, sigma: float, option_type: str, multiplier: float = 100.0) -> dict:
    """Return per-contract Black-Scholes Greeks for a verified fixture.
    Assumptions are explicit; caller must supply real inputs/provenance.
    """
    if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
        raise ValueError('invalid inputs')
    sqrtT = math.sqrt(T)
    d1 = (math.log(S/K) + (r + 0.5*sigma*sigma)*T) / (sigma*sqrtT)
    d2 = d1 - sigma*sqrtT
    if option_type.lower().startswith('c'):
        delta = _norm_cdf(d1)
        theta_annual = (-(S*_norm_pdf(d1)*sigma)/(2*sqrtT) - r*K*math.exp(-r*T)*_norm_cdf(d2))
    else:
        delta = _norm_cdf(d1) - 1.0
        theta_annual = (-(S*_norm_pdf(d1)*sigma)/(2*sqrtT) + r*K*math.exp(-r*T)*_norm_cdf(-d2))
    gamma = _norm_pdf(d1) / (S*sigma*sqrtT)
    vega = S*_norm_pdf(d1)*sqrtT / 100.0  # per 1% IV
    theta = theta_annual / 365.0           # per day
    return {
        'delta': delta,
        'gamma': gamma,
        'theta_per_day': theta,
        'vega_per_1pct_iv': vega,
        'd1': d1, 'd2': d2,
        'multiplier': multiplier,
        'assumptions': {'model':'black_scholes','r':r,'sigma':sigma,'T_years':T,'multiplier':multiplier,'note':'Fixture/calculation only; not live market data.'}
    }

@dataclass
class OptionsSnapshot:
    provider: str
    underlying: str
    contract_month: str
    expiry: str
    strike: float
    option_type: str
    multiplier: float
    open_interest: Optional[float] = None
    implied_vol: Optional[float] = None
    delta: Optional[float] = None
    gamma: Optional[float] = None
    theta: Optional[float] = None
    vega: Optional[float] = None
    source_timestamp: Optional[str] = None
    collected_at: Optional[str] = None
    freshness: str = 'UNKNOWN'
    availability: str = 'UNAVAILABLE'
    assumptions: dict = None
    provenance: dict = None
    def to_dict(self):
        d=asdict(self); d['assumptions']=self.assumptions or {}; d['provenance']=self.provenance or {}; return d

class OptionsIntelligenceAdapter:
    name = 'options_intelligence'
    def get_live_snapshot(self, symbol: str='XAUUSD') -> dict:
        return {
            'availability':'UNAVAILABLE',
            'provider': None,
            'symbol': symbol,
            'reason':'No licensed COMEX/CME gold options provider configured in environment. Adapter ready; live Greeks unavailable.',
            'required':['licensed options feed (e.g. CME/COMEX gold options or broker-approved vendor)','API credentials via env vars','contract specs+multiplier verification','XAUUSD/GC basis mapping'],
            'source_timestamp': None,
            'collected_at': datetime.now(timezone.utc).isoformat(),
        }
