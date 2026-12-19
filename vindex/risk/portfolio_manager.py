"""Portfolio manager (Section 8): aggregate exposure views."""

from __future__ import annotations

from vindex.models import Position


class PortfolioManager:
    """Aggregate exposure across positions (Section 8).

    Positions may carry a `broker` attribute when the broker supplies it;
    otherwise they are attributed to "unknown" (Section 8: broker exposure
    attribution when available).
    """

    def total_exposure(self, positions) -> float:
        """Total absolute exposure (sum of |profit| of open positions)."""
        return float(sum(abs(position.profit) for position in positions))

    def exposure_by_symbol(self, positions) -> dict:
        result: dict[str, float] = {}
        for position in positions:
            result[position.symbol] = result.get(position.symbol, 0.0) + abs(position.profit)
        return result

    def exposure_by_broker(self, positions) -> dict:
        result: dict[str, float] = {}
        for position in positions:
            broker = getattr(position, "broker", None) or "unknown"
            result[broker] = result.get(broker, 0.0) + abs(position.profit)
        return result
