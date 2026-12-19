"""Adaptive instrument-universe manager (M15.1).

Discovers every instrument the broker advertises, evaluates static instrument
capability (volume, tick, spread, cost, session, data availability) and ranks
candidates by monetary affordability and liquidity. The autonomous selection
engine consumes the ranked universe before scanning market history.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from vindex.brokers.base import BrokerAdapter, BrokerUnavailable
from vindex.config import Settings
from vindex.micro.account_size import required_equity_for_min_volume
from vindex.models import Direction


@dataclass
class Instrument:
    """Static, broker-authoritative characteristics of one instrument."""

    symbol: str
    spec_contract_size: float
    spec_tick_size: float
    spec_tick_value: float
    spec_min_volume: float
    spec_max_volume: float
    spec_volume_increment: float
    spread_usd: float
    commission_usd: float
    swap_long_usd: float
    swap_short_usd: float
    liquidity: float
    affordability: float
    rank: int
    available: bool = True
    minimum_equity_for_min_volume: float = 0.0
    micro_candidate: bool = False

    def as_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "contract_size": self.spec_contract_size,
            "tick_size": self.spec_tick_size,
            "tick_value": self.spec_tick_value,
            "min_volume": self.spec_min_volume,
            "max_volume": self.spec_max_volume,
            "volume_increment": self.spec_volume_increment,
            "spread_usd": self.spread_usd,
            "commission_usd": self.commission_usd,
            "swap_long_usd": self.swap_long_usd,
            "swap_short_usd": self.swap_short_usd,
            "liquidity": self.liquidity,
            "affordability": round(self.affordability, 3),
            "rank": self.rank,
            "available": self.available,
            "minimum_equity_for_min_volume": round(self.minimum_equity_for_min_volume, 2),
            "micro_candidate": self.micro_candidate,
        }


class InstrumentUniverseManager:
    """Discovers and ranks the set of instruments that may be traded."""

    def __init__(self, broker: BrokerAdapter, settings: Optional[Settings] = None):
        self._broker = broker
        self._settings = settings or Settings()

    def discover_all(self) -> list[Instrument]:
        try:
            capabilities = self._broker.discover()
        except BrokerUnavailable:
            return []
        account = capabilities.account
        equity = float(account.equity or 0.0) if account else 0.0
        budget = equity * self._settings.risk.max_initial_risk_pct / 100.0
        instruments: list[Instrument] = []
        for symbol in self._broker.available_symbols():
            try:
                if not self._broker.live_status(symbol):
                    continue
                spec = self._broker.spec_for(symbol)
                costs = self._broker.cost_metrics(symbol)
                spread = float(costs.get("spread", 0.0) or 0.0)
                commission = float(costs.get("commission", 0.0) or 0.0)
                swap_long = float(costs.get("swap_long", 0.0) or 0.0)
                swap_short = float(costs.get("swap_short", 0.0) or 0.0)
                # Broker monetary risk for a 2-tick stop at 1.0 lot.
                risk_per_unit = 2.0 * spec.tick_size * spec.tick_value
                cost_per_unit = self._broker.calc_costs(symbol, 1.0, Direction.BUY)
                total_per_unit = max(risk_per_unit + cost_per_unit, 1e-9)
                affordability = budget / total_per_unit
                if affordability < spec.min_volume - 1e-9:
                    affordability = 0.0
                liquidity = spec.contract_size * spec.tick_value + spec.max_volume
                minimum_equity = required_equity_for_min_volume(
                    spec.min_volume, total_per_unit, self._settings.risk.max_initial_risk_pct
                )
                if equity < minimum_equity - 1e-6:
                    affordability = 0.0
                instruments.append(Instrument(
                    symbol=symbol,
                    spec_contract_size=spec.contract_size,
                    spec_tick_size=spec.tick_size,
                    spec_tick_value=spec.tick_value,
                    spec_min_volume=spec.min_volume,
                    spec_max_volume=spec.max_volume,
                    spec_volume_increment=spec.volume_increment,
                    spread_usd=spread,
                    commission_usd=commission,
                    swap_long_usd=swap_long,
                    swap_short_usd=swap_short,
                    liquidity=liquidity,
                    affordability=affordability,
                    rank=0,
                    available=True,
                    minimum_equity_for_min_volume=minimum_equity,
                    micro_candidate=spec.min_volume <= 0.001 + 1e-9,
                ))
            except Exception:  # noqa: BLE001 - skip unusable instruments
                instruments.append(Instrument(
                    symbol=symbol,
                    spec_contract_size=0.0,
                    spec_tick_size=0.0,
                    spec_tick_value=0.0,
                    spec_min_volume=0.0,
                    spec_max_volume=0.0,
                    spec_volume_increment=0.0,
                    spread_usd=0.0,
                    commission_usd=0.0,
                    swap_long_usd=0.0,
                    swap_short_usd=0.0,
                    liquidity=0.0,
                    affordability=0.0,
                    rank=0,
                    available=False,
                ))
        return instruments

    def ranked(self, limit: Optional[int] = None) -> list[Instrument]:
        """Instruments ranked by affordability then liquidity (best first)."""
        instruments = self.discover_all()
        instruments.sort(
            key=lambda inst: (
                -inst.affordability,
                -inst.liquidity,
                -inst.spread_usd,
                inst.symbol,
            )
        )
        for index, instrument in enumerate(instruments, start=1):
            instrument.rank = index
        if limit is not None:
            instruments = instruments[:limit]
        return instruments

    def affordable_candidates(self, limit: Optional[int] = None) -> list[Instrument]:
        return [inst for inst in self.ranked(limit) if inst.available and inst.affordability > 0]
