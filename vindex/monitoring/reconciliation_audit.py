from __future__ import annotations
from typing import Any


def classify_reconciliation_row(row: dict[str, Any]) -> str:
    """Classify a reconciliation row using broker-deal-authoritative evidence.
    Does not alter records.
    """
    status = str(row.get('status') or '').lower()
    broker_net = row.get('broker_net')
    journal_net = row.get('journal_net')
    diff = row.get('difference_net')
    deal_count = row.get('deal_count')

    if broker_net is None and journal_net is not None:
        return 'UNMATCHED_JOURNAL'
    if journal_net is None and broker_net is not None:
        return 'UNMATCHED_BROKER'
    if status == 'matched':
        return 'MATCHED'
    if diff is None:
        return 'UNRESOLVED'
    try:
        diff_f = abs(float(diff))
    except Exception:
        return 'UNRESOLVED'
    if diff_f < 0.01:
        return 'MATCHED'
    # both sides exist but differ
    if deal_count is not None:
        try:
            if int(deal_count) > 2:
                # could include partial closes; still amount mismatch unless proven otherwise
                return 'AMOUNT_MISMATCH'
        except Exception:
            pass
    return 'AMOUNT_MISMATCH'


def summarize_reconciliation(rows: list[dict[str, Any]]) -> dict:
    out = {
        'total': len(rows),
        'by_class': {},
        'broker_net_sum': 0.0,
        'journal_net_sum': 0.0,
        'difference_sum': 0.0,
        'matched': 0,
        'mismatched': 0,
    }
    for r in rows:
        cls = classify_reconciliation_row(r)
        out['by_class'][cls] = out['by_class'].get(cls, 0) + 1
        if cls == 'MATCHED':
            out['matched'] += 1
        else:
            out['mismatched'] += 1
        for k, dst in [('broker_net', 'broker_net_sum'), ('journal_net', 'journal_net_sum'), ('difference_net', 'difference_sum')]:
            try:
                if r.get(k) is not None:
                    out[dst] += float(r.get(k))
            except Exception:
                pass
    for k in ('broker_net_sum', 'journal_net_sum', 'difference_sum'):
        out[k] = round(out[k], 4)
    return out
