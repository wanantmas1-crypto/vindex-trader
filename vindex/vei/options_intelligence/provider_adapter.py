from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any, Optional

def _utc_iso(v):
    if v is None: return None
    if isinstance(v, datetime):
        dt = v if v.tzinfo else v.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    return str(v)

@dataclass
class NormalizedOptionContract:
    provider: str
    data_classification: str  # GLD_OPTIONS_PROXY | GC_OPTIONS_PROXY
    underlying: str
    contract_symbol: str
    expiry: Optional[str]
    strike: Optional[float]
    option_type: Optional[str]  # call|put
    bid: Optional[float] = None
    ask: Optional[float] = None
    last: Optional[float] = None
    underlying_price: Optional[float] = None
    delta: Optional[float] = None
    gamma: Optional[float] = None
    theta: Optional[float] = None
    vega: Optional[float] = None
    rho: Optional[float] = None
    implied_volatility: Optional[float] = None
    open_interest: Optional[float] = None
    volume: Optional[float] = None
    contract_multiplier: Optional[float] = None
    provider_timestamp: Optional[str] = None
    ingestion_timestamp: Optional[str] = None
    snapshot_id: Optional[str] = None
    stale: bool = False
    missing_fields: list = None
    provenance: dict = None
    def to_dict(self):
        d = asdict(self)
        d['missing_fields'] = self.missing_fields or []
        d['provenance'] = self.provenance or {}
        return d

REQUIRED_GC_FIELDS = ['contract_symbol','expiry','strike','option_type','underlying_price','bid','ask','delta','gamma','theta','vega','implied_volatility','provider_timestamp']

def normalize_record(*, provider: str, classification: str, underlying: str, record: dict, snapshot_id: str = None) -> NormalizedOptionContract:
    missing = []
    def g(*keys):
        for k in keys:
            if k in record and record[k] is not None:
                return record[k]
        return None
    c = NormalizedOptionContract(
        provider=provider,
        data_classification=classification,
        underlying=underlying,
        contract_symbol=str(g('contract_symbol','symbol','contract') or ''),
        expiry=_utc_iso(g('expiry','expiration','expiration_date')),
        strike=float(g('strike','strike_price')) if g('strike','strike_price') is not None else None,
        option_type=str(g('option_type','type','putCall') or '').lower() or None,
        bid=float(g('bid','bp')) if g('bid','bp') is not None else None,
        ask=float(g('ask','ap')) if g('ask','ap') is not None else None,
        last=float(g('last','trade_price','p')) if g('last','trade_price','p') is not None else None,
        underlying_price=float(g('underlying_price','underlyingPrice')) if g('underlying_price','underlyingPrice') is not None else None,
        delta=float(g('delta')) if g('delta') is not None else None,
        gamma=float(g('gamma')) if g('gamma') is not None else None,
        theta=float(g('theta')) if g('theta') is not None else None,
        vega=float(g('vega')) if g('vega') is not None else None,
        rho=float(g('rho')) if g('rho') is not None else None,
        implied_volatility=float(g('implied_volatility','impliedVolatility','iv')) if g('implied_volatility','impliedVolatility','iv') is not None else None,
        open_interest=float(g('open_interest','openInterest','oi')) if g('open_interest','openInterest','oi') is not None else None,
        volume=float(g('volume','v')) if g('volume','v') is not None else None,
        contract_multiplier=float(g('contract_multiplier','multiplier')) if g('contract_multiplier','multiplier') is not None else None,
        provider_timestamp=_utc_iso(g('provider_timestamp','quote_time','timestamp','t')),
        ingestion_timestamp=_utc_iso(datetime.now(timezone.utc)),
        snapshot_id=snapshot_id,
        provenance={'provider':provider,'classification':classification,'raw_keys':sorted(list(record.keys()))[:30]},
    )
    for f in REQUIRED_GC_FIELDS:
        if getattr(c,f) is None or getattr(c,f)=='':
            missing.append(f)
    c.missing_fields = missing
    # staleness
    try:
        if c.provider_timestamp:
            dt = datetime.fromisoformat(c.provider_timestamp.replace('Z','+00:00'))
            age=(datetime.now(timezone.utc)-dt).total_seconds()
            c.stale = age > 900
    except Exception:
        c.stale = False
    return c
