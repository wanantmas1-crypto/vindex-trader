"""Broker compatibility intelligence (M15.3).

Evaluates whether a broker/instrument can safely support a small account under
the immutable Section 10 risk policy. Reports include minimum executable risk,
margin, volume increments and suitability reasons; none are used to bypass
risk validation.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from vindex.brokers.base import BrokerAdapter, BrokerUnavailable
from vindex.config import Settings
from vindex.micro.account_size import required_equity_for_min_volume
from vindex.models import Direction


@dataclass
class InstrumentSuitability:
    """Broker/instrument suitability report for a small-account scenario."""

    symbol: str
    can_trade_at_equity: bool
    minimum_equity_for_min_volume: float
    min_executable_risk_usd: float
    min_volume: float
    volume_increment: float
    contract_size: float
    tick_value: float
    margin_requirements_usd: float
    spread_and_commission_usd: float
    estimated_slippage_usd: float
    stop_distance_constraints_usd: float
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "can_trade_at_equity": self.can_trade_at_equity,
            "minimum_equity_for_min_volume": round(self.minimum_equity_for_min_volume, 2),
            "min_executable_risk_usd": round(self.min_executable_risk_usd, 4),
            "min_volume": self.min_volume,
            "volume_increment": self.volume_increment,
            "contract_size": self.contract_size,
            "tick_value": self.tick_value,
            "margin_requirements_usd": round(self.margin_requirements_usd, 2),
            "spread_and_commission_usd": round(self.spread_and_commission_usd, 4),
            "estimated_slippage_usd": round(self.estimated_slippage_usd, 4),
            "stop_distance_constraints_usd": round(self.stop_distance_constraints_usd, 4),
            "reasons": list(self.reasons),
        }


class BrokerSuitabilityEvaluator:
    """Evaluates every broker-advertised instrument for small-account use."""

    def __init__(self, broker: BrokerAdapter, settings: Optional[Settings] = None):
        self._broker = broker
        self._settings = settings or Settings()

    def evaluate(self, equity: float | None = None) -> list[InstrumentSuitability]:
        try:
            capabilities = self._broker.discover()
        except BrokerUnavailable:
            return []
        account_equity = float(
            equity if equity is not None
            else (capabilities.account.equity if capabilities.account else 0.0)
        )
        results: list[InstrumentSuitability] = []
        for symbol in self._broker.available_symbols():
            results.append(self._evaluate_symbol(symbol, account_equity))
        return results

    def _evaluate_symbol(self, symbol: str, account_equity: float) -> InstrumentSuitability:
        try:
            spec = self._broker.spec_for(symbol)
            costs = self._broker.cost_metrics(symbol) or {}
            risk_per_unit = 2.0 * spec.tick_size * spec.tick_value
            cost_per_unit = float(self._broker.calc_costs(symbol, 1.0, Direction.BUY))
            total_per_unit = risk_per_unit + cost_per_unit
            min_volume = max(0.0, float(spec.min_volume or 0.0))
            min_executable_risk = min_volume * total_per_unit
            minimum_equity = required_equity_for_min_volume(
                min_volume, total_per_unit, self._settings.risk.max_initial_risk_pct
            )
            margin_requirements = float(
                self._broker.calc_margin(symbol, min_volume, spec.tick_size, Direction.BUY)
            ) if min_volume > 0 else 0.0
            spread_commission = float(costs.get("spread", 0.0)) + float(costs.get("commission", 0.0))
            slippage = 2.0 * spec.tick_size * spec.tick_value * min_volume
            stop_constraints = float(costs.get("stop_level", 0.0))
            reasons = []
            if not self._broker.live_status(symbol):
                reasons.append("symbol not live/tradable")
            if min_volume <= 0:
                reasons.append("broker minimum volume is zero/unknown")
            if spec.volume_increment <= 0:
                reasons.append("broker volume step is zero/unknown")
            if minimum_equity > account_equity + 1e-6:
                reasons.append(
                    f"broker minimum lot requires {minimum_equity:.2f} equity; account has {account_equity:.2f}"
                )
            return InstrumentSuitability(
                symbol=symbol,
                can_trade_at_equity=not reasons,
                minimum_equity_for_min_volume=minimum_equity,
                min_executable_risk_usd=min_executable_risk,
                min_volume=min_volume,
                volume_increment=max(0.0, float(spec.volume_increment or 0.0)),
                contract_size=spec.contract_size,
                tick_value=spec.tick_value,
                margin_requirements_usd=margin_requirements,
                spread_and_commission_usd=spread_commission,
                estimated_slippage_usd=slippage,
                stop_distance_constraints_usd=stop_constraints,
                reasons=reasons,
            )
        except Exception as exc:  # noqa: BLE001 - broker compatibility issue
            return InstrumentSuitability(
                symbol=symbol,
                can_trade_at_equity=False,
                minimum_equity_for_min_volume=float("inf"),
                min_executable_risk_usd=0.0,
                min_volume=0.0,
                volume_increment=0.0,
                contract_size=0.0,
                tick_value=0.0,
                margin_requirements_usd=0.0,
                spread_and_commission_usd=0.0,
                estimated_slippage_usd=0.0,
                stop_distance_constraints_usd=0.0,
                reasons=[f"instrument incompatible: {exc}"],
            )


from typing import Optional  # noqa: E402 - kept close to usage for readability
