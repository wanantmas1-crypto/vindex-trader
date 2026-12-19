from vindex.monitoring.backtest_readiness import evaluate_backtest_readiness


def test_backtest_gate_blocks_on_missing_and_unknown():
    r = evaluate_backtest_readiness(historical_audit={'datasets': {'M1': {'status':'DEGRADED'}, 'M5':{'status':'DEGRADED'}}}, reconciliation={'difference_sum':418.67,'broker_recon_net_sum':-39.14,'journal_net_sum':379.53})
    assert r['overall_status'] == 'BLOCKED'
    names = {c['name'] for c in r['checks']}
    assert 'accounting_reconciliation' in names
    assert any(c['status']=='BLOCKED' for c in r['checks'])
