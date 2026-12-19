#!/usr/bin/env python
"""Export XAUUSD M1/M5 history from MT5 terminal to CSV.

Closed bars only, UTC times. Includes per-bar spread (points) from MT5 rates.
Reports row counts, date range, gaps. Does not invent data.
"""
from __future__ import annotations
import argparse, csv, json, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

try:
    import MetaTrader5 as mt5
except Exception as e:
    print(f"MT5_IMPORT_ERROR: {e}")
    sys.exit(2)

TF_MAP = {
    'M1': (mt5.TIMEFRAME_M1, 60),
    'M5': (mt5.TIMEFRAME_M5, 300),
}


def fetch_closed(symbol: str, tf_name: str, target: int):
    tf, step = TF_MAP[tf_name]
    if not mt5.initialize():
        raise RuntimeError(f"mt5.initialize failed: {mt5.last_error()}")
    try:
        days = 120 if tf_name == 'M1' else 365
        now = datetime.now(timezone.utc)
        utc_from = now - timedelta(days=days)
        rates = mt5.copy_rates_range(symbol, tf, utc_from, now)
        method = 'copy_rates_range'
        if rates is None or len(rates) == 0:
            # try smaller ranges for M1
            for d in ([90,60,30,14,7] if tf_name=='M1' else [180,90,30]):
                r = mt5.copy_rates_range(symbol, tf, now - timedelta(days=d), now)
                if r is not None and len(r) > 0:
                    rates = r; method = f'copy_rates_range_{d}d'; break
        if rates is None or len(rates) == 0:
            rates = mt5.copy_rates_from_pos(symbol, tf, 0, min(target, 200000))
            method = 'copy_rates_from_pos'
        if rates is None or len(rates) == 0:
            rates = mt5.copy_rates_from(symbol, tf, utc_from, min(target, 200000))
            method = 'copy_rates_from'
        if rates is None or len(rates) == 0:
            return [], {'method': method, 'error': str(mt5.last_error())}
        now_ts = now.timestamp()
        rows = []
        for r in rates:
            t = int(r['time'])
            if t + step > now_ts:
                continue
            rows.append({
                'time': datetime.fromtimestamp(t, tz=timezone.utc).isoformat(),
                'open': float(r['open']),
                'high': float(r['high']),
                'low': float(r['low']),
                'close': float(r['close']),
                'tick_volume': int(r['tick_volume']),
                'spread': int(r['spread']),
                '_t': t,
            })
        seen = set()
        dedup = []
        for r in sorted(rows, key=lambda x: x['_t']):
            if r['_t'] in seen:
                continue
            seen.add(r['_t'])
            dedup.append(r)
        gaps = 0
        for a, b in zip(dedup, dedup[1:]):
            dt = b['_t'] - a['_t']
            if dt > step:
                gaps += (dt // step) - 1
        meta = {'method': method, 'requested_days': days, 'raw': len(rates), 'closed': len(dedup), 'gaps': int(gaps)}
        return dedup, meta
    finally:
        mt5.shutdown()


def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['time', 'open', 'high', 'low', 'close', 'tick_volume', 'spread'])
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in w.fieldnames})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--symbol', default='XAUUSD')
    ap.add_argument('--m1-target', type=int, default=90 * 24 * 60)
    ap.add_argument('--m5-target', type=int, default=90 * 24 * 12)
    ap.add_argument('--outdir', default='data')
    args = ap.parse_args()
    outdir = Path(args.outdir)
    report = {}
    for tf, target, fname in [('M1', args.m1_target, 'xauusd_m1.csv'), ('M5', args.m5_target, 'xauusd_m5.csv')]:
        rows, meta = fetch_closed(args.symbol, tf, target)
        path = outdir / fname
        if rows:
            write_csv(path, rows)
            meta['file'] = str(path)
            meta['start'] = rows[0]['time']
            meta['end'] = rows[-1]['time']
            meta['rows'] = len(rows)
            if len(rows) < target:
                meta['limit_note'] = f'Terminal returned {len(rows)} closed bars, target was {target}. Hit terminal/history limit or symbol availability.'
        else:
            meta['file'] = str(path)
            meta['rows'] = 0
            meta['limit_note'] = 'No data returned from terminal.'
        report[tf] = meta
        print(f"{tf}: rows={meta.get('rows',0)} start={meta.get('start')} end={meta.get('end')} gaps={meta.get('gaps')} method={meta.get('method')}")
        if meta.get('limit_note'):
            print(f"  NOTE: {meta['limit_note']}")
    (outdir / 'export_report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
