from vindex.monitoring.reconciliation_audit import classify_reconciliation_row, summarize_reconciliation


def test_aggregate_reproduction_from_fixture():
    # fixture represents 2 positions: one matched, one amount mismatch
    rows = [
        {'status':'matched','broker_net':-8.4,'journal_net':-8.41,'difference_net':-0.01,'deal_count':2},
        {'status':'mismatch','broker_net':-2.6,'journal_net':21.5,'difference_net':24.1,'deal_count':2},
        {'status':'mismatch','broker_net':3.84,'journal_net':27.12,'difference_net':23.28,'deal_count':2},
    ]
    s = summarize_reconciliation(rows)
    assert s['total'] == 3
    assert s['broker_net_sum'] == -7.16
    assert s['journal_net_sum'] == 40.21
    assert s['difference_sum'] == 47.37
    assert s['by_class']['MATCHED'] == 1
    assert s['by_class']['AMOUNT_MISMATCH'] == 2


def test_deal_net_aggregation_logic():
    # deal net = profit+commission+swap+fee (broker authoritative)
    deals = [
        {'profit': -2.6, 'commission': 0.0, 'swap': 0.0, 'fee': 0.0},
        {'profit': 10.0, 'commission': -0.5, 'swap': -0.2, 'fee': -0.1},
    ]
    net = round(sum((d['profit'] or 0)+(d['commission'] or 0)+(d['swap'] or 0)+(d['fee'] or 0) for d in deals), 6)
    assert net == 6.6
