from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
import hashlib
import json

from .store import VEIStore

# Non-executing shadow ledger. NEVER imports/calls ExecutionGateway or broker order functions.


def _stable_id(parts: dict[str, Any]) -> str:
    raw = json.dumps(parts, sort_keys=True, default=str).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()[:32]


def classify_options_influence(options_intel: Any) -> dict:
    """Non-authoritative options/Greeks influence classification.
    Never triggers BUY/SELL. Missing/stale => UNAVAILABLE/STALE/NEUTRAL.
    """
    if not isinstance(options_intel, dict):
        return {'classification': 'UNAVAILABLE', 'reason': 'no_options_intelligence', 'authoritative': False}
    quality = str(options_intel.get('options_evidence_quality') or 'UNAVAILABLE').upper()
    age = options_intel.get('options_data_age_seconds')
    stale = quality == 'STALE' or (isinstance(age, (int, float)) and age > 900)
    if stale:
        return {'classification': 'STALE', 'reason': 'stale_or_old_options_data', 'authoritative': False, 'data_age_seconds': age}
    if quality in ('UNAVAILABLE', 'INVALID'):
        return {'classification': 'UNAVAILABLE', 'reason': f'options_quality_{quality.lower()}', 'authoritative': False}
    # supplementary context only
    gamma = str(options_intel.get('options_gamma_regime') or 'UNAVAILABLE').upper()
    vol = str(options_intel.get('options_volatility_regime') or 'UNAVAILABLE').upper()
    cls = 'NEUTRAL'
    reason = 'options_context_available_but_non_directional'
    if 'HIGH' in gamma or 'ELEVATED' in gamma:
        cls = 'CAUTIONARY'
        reason = 'high_gamma_or_elevated_regime_context'
    return {
        'classification': cls,
        'reason': reason,
        'authoritative': False,
        'options_evidence_quality': quality,
        'options_gamma_regime': options_intel.get('options_gamma_regime'),
        'options_volatility_regime': options_intel.get('options_volatility_regime'),
        'data_age_seconds': age,
        'proxy_label': options_intel.get('data_classification'),
    }


def shadow_recording_enabled(config: Any = None) -> bool:
    # backward-compatible default: enabled
    if config is None:
        return True
    val = getattr(config, 'shadow_ledger_enabled', None)
    if val is None and isinstance(config, dict):
        val = config.get('shadow_ledger_enabled')
    if val is None:
        return True
    return bool(val)


def record_shadow_evaluation(
    *,
    store: VEIStore,
    enabled: bool = True,
    evaluation_id: str | None = None,
    candidate_id: str | None = None,
    symbol: str = 'XAUUSD',
    market_data_source: str | None = None,
    market_data_ts: str | None = None,
    data_age_seconds: float | None = None,
    vidollar_decision: Any = None,
    selector_decision: Any = None,
    orchestrator_decision: Any = None,
    unified_decision: Any = None,
    entry_hypotheses: Any = None,
    mtf_context: Any = None,
    signal_quality: Any = None,
    financial_executability: Any = None,
    stop_validation: Any = None,
    tp_candidates: Any = None,
    costs: Any = None,
    net_rr: Any = None,
    conflicts: Any = None,
    rejection_wait: Any = None,
    missing_data: Any = None,
    options_intelligence: Any = None,
    options_influence: Any = None,
    component_versions: dict | None = None,
) -> dict:
    """Persist a shadow decision record. Safe by design: no execution calls.
    On failure returns {'ok': False, 'error': ...} without raising.
    """
    if not enabled:
        return {'ok': True, 'skipped': True, 'reason': 'shadow_ledger_disabled'}
    try:
        import uuid
        evaluation_ts_utc = datetime.now(timezone.utc).isoformat()
        cand_id = candidate_id or _stable_id({'symbol': symbol, 'market_data_ts': market_data_ts, 'vidollar': vidollar_decision, 'selector': selector_decision})
        eval_id = str(evaluation_id or uuid.uuid4())
        base = {
            'candidate_id': cand_id,
            'evaluation_id': eval_id,
            'evaluation_ts_utc': evaluation_ts_utc,
            'symbol': symbol,
        }
        ledger_id = _stable_id(base)
        differences = {
            'vidollar_vs_unified': vidollar_decision != unified_decision,
            'selector_vs_unified': selector_decision != unified_decision,
            'orchestrator_vs_unified': orchestrator_decision != unified_decision,
        }
        if options_influence is None:
            options_influence = classify_options_influence(options_intelligence if isinstance(options_intelligence, dict) else (unified_decision.get('options_intelligence') if isinstance(unified_decision, dict) else None))
        # store options context in existing JSON columns (no destructive schema change)
        if isinstance(missing_data, dict):
            missing_data = {**missing_data, 'options_influence': options_influence}
        else:
            missing_data = {'options_influence': options_influence, 'original_missing_data': missing_data}
        comp = component_versions or {'ledger': 'm18', 'mode': 'shadow_non_executing'}
        if isinstance(comp, dict):
            comp = {**comp, 'options_influence': options_influence, 'options_intelligence_present': isinstance(options_intelligence, dict) or isinstance((unified_decision or {}).get('options_intelligence') if isinstance(unified_decision, dict) else None, dict)}
        entry = {
            'ledger_id': ledger_id,
            'evaluation_id': eval_id,
            'candidate_id': cand_id,
            'evaluation_ts_utc': evaluation_ts_utc,
            'symbol': symbol,
            'market_data_source': market_data_source,
            'market_data_ts': market_data_ts,
            'data_age_seconds': data_age_seconds,
            'vidollar_decision': vidollar_decision,
            'selector_decision': selector_decision,
            'orchestrator_decision': orchestrator_decision,
            'unified_decision': unified_decision,
            'entry_hypotheses': entry_hypotheses,
            'mtf_context': mtf_context,
            'signal_quality': signal_quality,
            'financial_executability': financial_executability,
            'stop_validation': stop_validation,
            'tp_candidates': tp_candidates,
            'costs': costs,
            'net_rr': net_rr,
            'conflicts': conflicts,
            'rejection_wait': rejection_wait,
            'missing_data': missing_data,
            'differences': differences,
            'component_versions': component_versions or {'ledger': 'm17.4', 'mode': 'shadow_non_executing'},
        }
        saved_id = store.save_shadow_ledger_entry(entry)
        return {'ok': True, 'ledger_id': saved_id, 'evaluation_id': eval_id, 'candidate_id': cand_id}
    except Exception as e:
        return {'ok': False, 'error': str(e)[:300]}
