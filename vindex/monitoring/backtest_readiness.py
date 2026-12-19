from __future__ import annotations
from datetime import datetime, timezone
from typing import Any


def evaluate_backtest_readiness(*, historical_audit: dict | None = None, reconciliation: dict | None = None) -> dict[str, Any]:
    """Machine-readable backtest readiness gate. Conservative by default."""
    datasets = (historical_audit or {}).get('datasets') or {}
    required_tfs = ['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1']
    checks = []

    def add(name, status, reason, severity, evidence=None):
        checks.append({'name': name, 'status': status, 'reason': reason, 'blocking_severity': severity, 'evidence': evidence})

    # timeframe coverage
    missing = [tf for tf in required_tfs if datasets.get(tf, {}).get('status') == 'BLOCKED']
    degraded = [tf for tf in required_tfs if datasets.get(tf, {}).get('status') == 'DEGRADED']
    if missing:
        add('timeframe_coverage', 'BLOCKED', f'Missing required timeframe audits/data: {missing}', 'HIGH', {'missing': missing})
    elif degraded:
        add('timeframe_coverage', 'DEGRADED', f'Timeframes present but not fully verified: {degraded}', 'MEDIUM', {'degraded': degraded})
    else:
        add('timeframe_coverage', 'UNKNOWN', 'No dataset audit provided', 'HIGH')

    # semantics/costs
    add('forming_closed_semantics', 'UNKNOWN', 'Forming vs closed candle semantics not proven from CSV artifacts.', 'HIGH')
    add('contract_specifications', 'UNKNOWN', 'Historical contract size/tick size/tick value/min lot not verified per period.', 'HIGH')
    add('spread_history', 'UNKNOWN', 'Spread column may exist but historical spread correctness not verified.', 'HIGH')
    add('commission_swap', 'UNKNOWN', 'Commission/swap history not verified.', 'HIGH')
    add('slippage_model', 'UNKNOWN', 'No verified slippage evidence; assumptions would be speculative.', 'HIGH')
    add('intrabar_execution_model', 'UNKNOWN', 'Intrabar stop/target ambiguity not validated.', 'HIGH')
    add('lookahead_bias_tests', 'UNKNOWN', 'No backtest lookahead test evidence supplied in this gate.', 'HIGH')

    # accounting
    recon = reconciliation or {}
    diff = recon.get('difference_sum')
    if diff is not None and abs(float(diff)) > 0.01:
        add('accounting_reconciliation', 'BLOCKED', 'Journal PnL mismatches MT5 broker-deal authoritative net; journal unusable as truth.', 'HIGH', {'difference_sum': diff, 'broker_recon_net_sum': recon.get('broker_recon_net_sum'), 'journal_net_sum': recon.get('journal_net_sum')})
    else:
        add('accounting_reconciliation', 'UNKNOWN', 'No reconciliation summary provided to gate.', 'HIGH')

    blocked = [c for c in checks if c['status'] == 'BLOCKED']
    unknown = [c for c in checks if c['status'] == 'UNKNOWN']
    overall = 'BLOCKED' if blocked or unknown else 'READY_WITH_LIMITATIONS'
    return {
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'overall_status': overall,
        'checks': checks,
        'blocked_count': len(blocked),
        'unknown_count': len(unknown),
        'notes': [
            'A backtest must not be described as realistic or financially validated when essential data is missing.',
            'Broker deals remain authoritative for realised broker PnL.',
        ],
    }
