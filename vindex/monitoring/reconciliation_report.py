from __future__ import annotations
import sqlite3, json, csv
from pathlib import Path
from collections import defaultdict
from typing import Any


def generate_reconciliation_report(db_path: str, out_dir: str) -> dict[str, Any]:
    """Read-only reconciliation artifact generator. Does not modify DB."""
    outdir = Path(out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(f'file:{db_path}?mode=ro', uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    cur.execute('SELECT * FROM broker_deals ORDER BY deal_time_utc, id')
    deals = [dict(r) for r in cur.fetchall()]
    cur.execute('SELECT * FROM trade_journal')
    journals = [dict(r) for r in cur.fetchall()]
    cur.execute('SELECT * FROM trade_reconciliation')
    recons = [dict(r) for r in cur.fetchall()]
    journal_by_pos = {}
    for j in journals:
        for k in (str(j.get('mt5_position_id') or ''), str(j.get('ticket') or '')):
            if k and k != 'None':
                journal_by_pos.setdefault(k, j)
    recon_by_pos = {}
    for r in recons:
        for k in (str(r.get('mt5_position_id') or ''), str(r.get('journal_ticket') or '')):
            if k and k != 'None':
                recon_by_pos.setdefault(k, r)

    deal_rows = []
    for d in deals:
        pos = str(d.get('position_id') or '')
        j = journal_by_pos.get(pos)
        rr = recon_by_pos.get(pos)
        net = float(d.get('profit') or 0) + float(d.get('commission') or 0) + float(d.get('swap') or 0) + float(d.get('fee') or 0)
        if j is None and rr is None:
            cls = 'UNMATCHED_BROKER'
            reason = 'Broker deal position has no matching journal/reconciliation row (historical or non-journaled position).'
        elif rr and str(rr.get('status')).lower() == 'matched':
            cls = 'MATCHED'
            reason = 'Position reconciled as matched by broker-deal authoritative reconciliation.'
        elif rr:
            diff = rr.get('difference_net')
            cls = 'AMOUNT_MISMATCH' if diff is not None and abs(float(diff)) >= 0.01 else 'MATCHED'
            reason = 'Position linked to journal but broker-deal net differs from journal net; MT5 deal net authoritative.'
        else:
            cls = 'UNRESOLVED'
            reason = 'Journal link found but no reconciliation row.'
        deal_rows.append({
            'deal_row_id': d.get('id'), 'deal_ticket': d.get('deal_id'), 'position_id': d.get('position_id'), 'order_id': d.get('order_id'),
            'symbol': d.get('symbol'), 'deal_type': d.get('deal_type'), 'entry_type': d.get('entry_type'), 'volume': d.get('volume'), 'price': d.get('price'),
            'profit': d.get('profit'), 'commission': d.get('commission'), 'swap': d.get('swap'), 'fee': d.get('fee'),
            'net_deal_contribution': round(net, 6), 'deal_time_utc': d.get('deal_time_utc'),
            'journal_ticket': (j or {}).get('ticket'), 'journal_net_profit': (j or {}).get('net_profit'),
            'recon_status': (rr or {}).get('status'), 'recon_broker_net': (rr or {}).get('broker_net'), 'recon_journal_net': (rr or {}).get('journal_net'),
            'recon_difference_net': (rr or {}).get('difference_net'), 'classification': cls, 'explanation': reason,
        })

    pos_map = defaultdict(lambda: {'position_id': None, 'symbol': None, 'deal_count': 0, 'profit': 0.0, 'commission': 0.0, 'swap': 0.0, 'fee': 0.0, 'net': 0.0, 'first_deal_time_utc': None, 'last_deal_time_utc': None, 'deal_ids': []})
    for r in deal_rows:
        p = str(r['position_id'])
        m = pos_map[p]
        m['position_id'] = r['position_id']; m['symbol'] = m['symbol'] or r['symbol']; m['deal_count'] += 1
        m['profit'] += float(r['profit'] or 0); m['commission'] += float(r['commission'] or 0); m['swap'] += float(r['swap'] or 0); m['fee'] += float(r['fee'] or 0); m['net'] += float(r['net_deal_contribution'] or 0)
        m['deal_ids'].append(r['deal_ticket'])
        t = r.get('deal_time_utc')
        if t:
            m['first_deal_time_utc'] = t if not m['first_deal_time_utc'] or t < m['first_deal_time_utc'] else m['first_deal_time_utc']
            m['last_deal_time_utc'] = t if not m['last_deal_time_utc'] or t > m['last_deal_time_utc'] else m['last_deal_time_utc']
    pos_rows = []
    for p, m in pos_map.items():
        j = journal_by_pos.get(p); rr = recon_by_pos.get(p)
        cls = 'MATCHED' if rr and str(rr.get('status')).lower() == 'matched' else ('AMOUNT_MISMATCH' if rr else ('UNMATCHED_BROKER' if not j else 'UNRESOLVED'))
        pos_rows.append({**m, 'profit': round(m['profit'], 6), 'commission': round(m['commission'], 6), 'swap': round(m['swap'], 6), 'fee': round(m['fee'], 6), 'net': round(m['net'], 6), 'journal_ticket': (j or {}).get('ticket'), 'recon_status': (rr or {}).get('status'), 'recon_difference_net': (rr or {}).get('difference_net'), 'classification': cls})
    pos_rows = sorted(pos_rows, key=lambda x: (str(x['last_deal_time_utc'] or ''), str(x['position_id'])))

    journal_rows = []
    for j in journals:
        pos = str(j.get('mt5_position_id') or j.get('ticket') or '')
        rr = recon_by_pos.get(pos)
        journal_rows.append({
            'ticket': j.get('ticket'), 'mt5_position_id': j.get('mt5_position_id'), 'symbol': j.get('symbol'), 'direction': j.get('direction'),
            'volume': j.get('volume'), 'entry_price': j.get('entry_price'), 'exit_price': j.get('exit_price'), 'exit_time': j.get('exit_time'),
            'gross_profit': j.get('gross_profit'), 'cost': j.get('cost'), 'net_profit': j.get('net_profit'),
            'recon_status': (rr or {}).get('status'), 'broker_net': (rr or {}).get('broker_net'), 'difference_net': (rr or {}).get('difference_net'),
            'classification': ('MATCHED' if rr and str(rr.get('status')).lower() == 'matched' else ('AMOUNT_MISMATCH' if rr else 'UNMATCHED_JOURNAL')),
        })

    agg = {
        'deal_count': len(deal_rows), 'position_count': len(pos_rows), 'journal_count': len(journal_rows),
        'deal_net_sum': round(sum(r['net_deal_contribution'] for r in deal_rows), 6),
        'position_net_sum': round(sum(r['net'] for r in pos_rows), 6),
        'journal_net_sum': round(sum(float(r['net_profit'] or 0) for r in journal_rows), 6),
        'broker_recon_net_sum': round(sum(float(r.get('broker_net') or 0) for r in recons), 6),
        'recon_difference_sum': round(sum(float(r.get('difference_net') or 0) for r in recons), 6),
        'class_counts_deals': {}, 'class_counts_positions': {}, 'class_counts_journal': {},
    }
    for r in deal_rows: agg['class_counts_deals'][r['classification']] = agg['class_counts_deals'].get(r['classification'], 0) + 1
    for r in pos_rows: agg['class_counts_positions'][r['classification']] = agg['class_counts_positions'].get(r['classification'], 0) + 1
    for r in journal_rows: agg['class_counts_journal'][r['classification']] = agg['class_counts_journal'].get(r['classification'], 0) + 1

    (outdir / 'deal_level_reconciliation.json').write_text(json.dumps(deal_rows, ensure_ascii=False, indent=2), encoding='utf-8')
    (outdir / 'position_level_reconciliation.json').write_text(json.dumps(pos_rows, ensure_ascii=False, indent=2), encoding='utf-8')
    (outdir / 'journal_level_reconciliation.json').write_text(json.dumps(journal_rows, ensure_ascii=False, indent=2), encoding='utf-8')
    (outdir / 'aggregate_summary.json').write_text(json.dumps(agg, ensure_ascii=False, indent=2), encoding='utf-8')
    with (outdir / 'deal_level_reconciliation.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(deal_rows[0].keys()) if deal_rows else []); w.writeheader(); w.writerows(deal_rows)
    with (outdir / 'position_level_reconciliation.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(pos_rows[0].keys()) if pos_rows else []); w.writeheader(); w.writerows(pos_rows)
    con.close()
    return agg
