"""SL/TP geometry normalizer - single path before every broker order.

Section 7A: enforce direction, stops/freeze/spread distance, tick/digit rounding.
Never widen risk beyond ceiling; skip with STOP_LEVEL_RISK if cannot satisfy.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from vindex.models import Direction, OrderRequest


@dataclass
class NormalizedOrder:
    request: OrderRequest
    ok: bool
    reason: str = ""


def _round_to_tick(price: float, tick: float) -> float:
    if tick <= 0:
        return price
    return round(round(price / tick) * tick, 10)


def normalize_order_geometry(
    request: OrderRequest,
    *,
    bid: float,
    ask: float,
    tick_size: float,
    digits: int,
    stops_level_points: float = 0.0,
    freeze_level_points: float = 0.0,
    point: float = 0.0,
    spread: float = 0.0,
    max_risk_usd: Optional[float] = None,
    risk_usd_per_price: Optional[float] = None,
) -> NormalizedOrder:
    """Normalize SL/TP geometry. Returns ok=False with reason if unsafe/unsatisfiable."""
    req = OrderRequest(**{**request.__dict__})
    if req.stop_loss is None or req.take_profit is None:
        return NormalizedOrder(req, False, "STOP_LEVEL_RISK:missing_sl_tp")
    if point <= 0:
        point = tick_size if tick_size > 0 else 0.01
    min_dist = max(stops_level_points, freeze_level_points, 0.0) * point
    # add spread buffer for market orders
    min_dist = max(min_dist, spread, tick_size)
    price = ask if req.direction is Direction.BUY else bid
    if price <= 0:
        return NormalizedOrder(req, False, "STOP_LEVEL_RISK:no_price")

    sl = float(req.stop_loss)
    tp = float(req.take_profit)

    if req.direction is Direction.BUY:
        # BUY: SL < price < TP
        if sl >= price:
            sl = price - min_dist
        if tp <= price:
            tp = price + min_dist
        if (price - sl) < min_dist:
            new_sl = price - min_dist
            # widening SL increases risk - check ceiling
            if max_risk_usd is not None and risk_usd_per_price and risk_usd_per_price > 0:
                new_risk = (price - new_sl) * risk_usd_per_price
                if new_risk > max_risk_usd + 1e-9:
                    return NormalizedOrder(req, False, "STOP_LEVEL_RISK")
            sl = new_sl
        if (tp - price) < min_dist:
            tp = price + min_dist
        if not (sl < price < tp):
            return NormalizedOrder(req, False, "STOP_LEVEL_RISK:geometry")
    else:
        # SELL: TP < price < SL
        if sl <= price:
            sl = price + min_dist
        if tp >= price:
            tp = price - min_dist
        if (sl - price) < min_dist:
            new_sl = price + min_dist
            if max_risk_usd is not None and risk_usd_per_price and risk_usd_per_price > 0:
                new_risk = (new_sl - price) * risk_usd_per_price
                if new_risk > max_risk_usd + 1e-9:
                    return NormalizedOrder(req, False, "STOP_LEVEL_RISK")
            sl = new_sl
        if (price - tp) < min_dist:
            tp = price - min_dist
        if not (tp < price < sl):
            return NormalizedOrder(req, False, "STOP_LEVEL_RISK:geometry")

    sl = _round_to_tick(sl, tick_size)
    tp = _round_to_tick(tp, tick_size)
    # recheck after rounding
    if req.direction is Direction.BUY and not (sl < price < tp):
        return NormalizedOrder(req, False, "STOP_LEVEL_RISK:rounding")
    if req.direction is Direction.SELL and not (tp < price < sl):
        return NormalizedOrder(req, False, "STOP_LEVEL_RISK:rounding")
    req.stop_loss = round(sl, max(digits, 0))
    req.take_profit = round(tp, max(digits, 0))
    return NormalizedOrder(req, True, "ok")
