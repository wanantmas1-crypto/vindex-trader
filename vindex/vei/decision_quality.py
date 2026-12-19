from __future__ import annotations
from typing import Any


def _f(v, d=None):
    try:
        if v is None:
            return d
        return float(v)
    except Exception:
        return d


def assess_signal_quality(*, structure: dict | None = None, liquidity: dict | None = None,
                           momentum: dict | None = None, volatility: dict | None = None,
                           mtf: dict | None = None, confirmation: dict | None = None) -> dict:
    """Heuristic signal-quality assessment (NOT calibrated probability)."""
    score = 0.0
    reasons = []
    conflicts = []
    structure = structure or {}
    liquidity = liquidity or {}
    momentum = momentum or {}
    volatility = volatility or {}
    mtf = mtf or {}
    confirmation = confirmation or {}

    st = structure.get('trend')
    if st in ('uptrend', 'downtrend'):
        score += 20
        reasons.append(f'structure_{st}')
    elif st == 'range':
        score += 8
        reasons.append('structure_range')

    if liquidity.get('sweep_detected'):
        score += 10
        reasons.append('liquidity_sweep_context')
    if momentum.get('displacement'):
        score += 10
        reasons.append('momentum_displacement')
    if volatility.get('atr_ok'):
        score += 8
        reasons.append('volatility_acceptable')
    if mtf.get('aligned'):
        score += 15
        reasons.append('mtf_aligned')
    elif mtf.get('conflicting'):
        conflicts.append('mtf_conflict')
        score -= 10
    if confirmation.get('confirmed'):
        score += 15
        reasons.append('confirmation_present')
    elif confirmation.get('pending'):
        reasons.append('confirmation_pending')

    score = max(0.0, min(100.0, score))
    return {
        'signal_quality_score': round(score, 2),
        'quality_label': 'HIGH' if score >= 65 else 'MEDIUM' if score >= 40 else 'LOW',
        'reasons': reasons,
        'conflicts': conflicts,
        'basis': 'heuristic_evidence_score_not_probability',
    }


def assess_financial_executability(*, equity: float | None, entry: float | None, stop_loss: float | None,
                                   min_lot: float | None, lot_step: float | None,
                                   tick_size: float | None, tick_value: float | None,
                                   contract_size: float | None = None,
                                   spread: float | None = None, commission_per_lot: float | None = None,
                                   slippage_points: float | None = None,
                                   margin_required_per_lot: float | None = None,
                                   free_margin: float | None = None,
                                   max_risk_pct: float = 3.0) -> dict:
    """Financial executability using actual broker/symbol specs when available.
    Missing critical specs => UNKNOWN (not PASS)."""
    missing = []
    for k, v in [('equity', equity), ('entry', entry), ('stop_loss', stop_loss), ('min_lot', min_lot),
                 ('lot_step', lot_step), ('tick_size', tick_size), ('tick_value', tick_value)]:
        if v is None:
            missing.append(k)
    if missing:
        return {
            'executable': None,
            'status': 'UNKNOWN',
            'reason': 'missing_broker_specs',
            'missing_fields': missing,
            'basis': 'actual_specs_required',
        }
    entry = float(entry); stop_loss = float(stop_loss); equity = float(equity)
    min_lot = float(min_lot); lot_step = float(lot_step); tick_size = float(tick_size); tick_value = float(tick_value)
    stop_distance = abs(entry - stop_loss)
    if stop_distance <= 0 or tick_size <= 0 or lot_step <= 0:
        return {'executable': False, 'status': 'INVALID', 'reason': 'invalid_stop_or_specs'}
    # minimum executable risk at min lot
    ticks = stop_distance / tick_size
    loss_per_lot = ticks * tick_value
    min_lot_loss = loss_per_lot * min_lot
    spread_cost = ((float(spread) / tick_size) * tick_value * min_lot) if (spread is not None and tick_size > 0) else None
    commission_cost = (float(commission_per_lot) * min_lot) if commission_per_lot is not None else None
    slippage_cost = ((float(slippage_points) / tick_size) * tick_value * min_lot) if (slippage_points is not None and tick_size > 0) else None
    known_costs = sum(x for x in [spread_cost, commission_cost, slippage_cost] if x is not None)
    total_min_cost = min_lot_loss + known_costs
    risk_pct_at_min_lot = (min_lot_loss / equity * 100.0) if equity > 0 else None
    max_risk_amount = equity * (float(max_risk_pct) / 100.0)
    affordable = (min_lot_loss <= max_risk_amount + 1e-9)
    margin_ok = None
    if margin_required_per_lot is not None:
        margin_needed = float(margin_required_per_lot) * min_lot
        if free_margin is not None:
            margin_ok = float(free_margin) >= margin_needed
        else:
            margin_ok = None
    blockers = []
    if not affordable:
        blockers.append('min_lot_risk_exceeds_max_risk_pct')
    if margin_ok is False:
        blockers.append('insufficient_free_margin_for_min_lot')
    return {
        'executable': bool(affordable and (margin_ok is not False)),
        'status': 'OK' if (affordable and (margin_ok is not False)) else 'BLOCKED',
        'reason': None if (affordable and (margin_ok is not False)) else (';'.join(blockers) or 'blocked'),
        'stop_distance': round(stop_distance, 4),
        'min_lot': min_lot,
        'min_lot_loss_at_stop': round(min_lot_loss, 4),
        'spread_cost_estimate': round(spread_cost, 4) if spread_cost is not None else None,
        'commission_cost_estimate': round(commission_cost, 4) if commission_cost is not None else None,
        'slippage_cost_estimate': round(slippage_cost, 4) if slippage_cost is not None else None,
        'total_min_lot_cost_estimate': round(total_min_cost, 4),
        'risk_pct_at_min_lot': round(risk_pct_at_min_lot, 4) if risk_pct_at_min_lot is not None else None,
        'max_risk_pct': float(max_risk_pct),
        'max_risk_amount': round(max_risk_amount, 4),
        'affordable_at_min_lot': affordable,
        'margin_ok': margin_ok,
        'blockers': blockers,
        'basis': 'actual_specs_required',
    }


def validate_structural_stop(*, direction: str, entry: float | None, stop_loss: float | None,
                             invalidation: float | None = None, atr: float | None = None,
                             spread: float | None = None, min_stop_distance: float | None = None) -> dict:
    """Validates a stop against thesis/invalidation; never widens stops."""
    direction = 'BUY' if str(direction).upper() == 'BUY' else 'SELL'
    if entry is None or stop_loss is None:
        return {'valid': False, 'status': 'INVALID', 'reason': 'missing_entry_or_stop'}
    entry = float(entry); stop_loss = float(stop_loss)
    if direction == 'BUY' and stop_loss >= entry:
        return {'valid': False, 'status': 'INVALID', 'reason': 'buy_stop_must_be_below_entry'}
    if direction == 'SELL' and stop_loss <= entry:
        return {'valid': False, 'status': 'INVALID', 'reason': 'sell_stop_must_be_above_entry'}
    dist = abs(entry - stop_loss)
    reasons = []
    valid = True
    if min_stop_distance is not None and dist < float(min_stop_distance):
        valid = False
        reasons.append('stop_too_tight_for_min_distance')
    if atr is not None and spread is not None:
        # sanity: stop should at least cover spread; not a widening instruction
        if dist < float(spread):
            valid = False
            reasons.append('stop_distance_smaller_than_spread')
    if invalidation is not None:
        inv = float(invalidation)
        # stop should not be on wrong side of invalidation in a way that breaks thesis
        if direction == 'BUY' and stop_loss > inv:
            reasons.append('stop_inside_invalidation_zone_review_needed')
        if direction == 'SELL' and stop_loss < inv:
            reasons.append('stop_inside_invalidation_zone_review_needed')
    return {
        'valid': valid,
        'status': 'OK' if valid else 'INVALID',
        'direction': direction,
        'entry': entry,
        'stop_loss': stop_loss,
        'distance': round(dist, 4),
        'invalidation': float(invalidation) if invalidation is not None else None,
        'reasons': reasons,
        'note': 'Validator does not widen stops; it only reports validity.',
    }
