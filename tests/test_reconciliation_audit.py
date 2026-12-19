from vindex.monitoring.reconciliation_audit import classify_reconciliation_row, summarize_reconciliation


def test_classify_matched():
    assert classify_reconciliation_row({'status':'matched','broker_net':-8.4,'journal_net':-8.41,'difference_net':-0.01,'deal_count':2}) == 'MATCHED'


def test_classify_amount_mismatch():
    assert classify_reconciliation_row({'status':'mismatch','broker_net':-2.6,'journal_net':21.5,'difference_net':24.1,'deal_count':2}) == 'AMOUNT_MISMATCH'


def test_classify_unmatched_journal():
    assert classify_reconciliation_row({'status':'missing','broker_net':None,'journal_net':10.0,'difference_net':None,'deal_count':0}) == 'UNMATCHED_JOURNAL'


def test_summarize():
    rows = [
        {'status':'matched','broker_net':-8.4,'journal_net':-8.41,'difference_net':-0.01,'deal_count':2},
        {'status':'mismatch','broker_net':-2.6,'journal_net':21.5,'difference_net':24.1,'deal_count':2},
    ]
    s = summarize_reconciliation(rows)
    assert s['total'] == 2
    assert s['by_class']['MATCHED'] == 1
    assert s['by_class']['AMOUNT_MISMATCH'] == 1
    assert s['difference_sum'] == 24.09
