from __future__ import annotations
import csv, json
from pathlib import Path
from datetime import datetime, timezone
from typing import Any


def audit_xauusd_csvs(data_dir: str | Path = 'data') -> dict[str, Any]:
    """Audit available local XAUUSD CSV history files. Read-only.
    Does not invent missing records. Structural validity != full market-data correctness.
    """
    data_dir = Path(data_dir)
    out = {'generated_at_utc': datetime.now(timezone.utc).isoformat(), 'symbol': 'XAUUSD', 'datasets': {}, 'notes': []}
    files = {'M1': 'xauusd_m1.csv', 'M5': 'xauusd_m5.csv', 'M15': 'xauusd_m15.csv', 'M30': 'xauusd_m30.csv', 'H1': 'xauusd_h1.csv', 'H4': 'xauusd_h4.csv', 'D1': 'xauusd_d1.csv'}
    intervals = {'M1': 60, 'M5': 300, 'M15': 900, 'M30': 1800, 'H1': 3600, 'H4': 14400, 'D1': 86400}
    for tf, fn in files.items():
        p = data_dir / fn
        if not p.exists():
            out['datasets'][tf] = {'status': 'BLOCKED', 'reason': 'file missing', 'file': str(p)}
            continue
        rows = []
        with p.open(encoding='utf-8', errors='replace') as f:
            for r in csv.DictReader(f):
                rows.append(r)
        times = []
        bad = dups = 0
        seen = set()
        spreads = set(); vols_zero = 0
        for r in rows:
            t = r.get('time')
            try:
                dt = datetime.fromisoformat(str(t).replace('Z', '+00:00'))
                times.append(dt)
            except Exception:
                bad += 1
                continue
            if t in seen:
                dups += 1
            seen.add(t)
            try:
                o, h, l, c = float(r['open']), float(r['high']), float(r['low']), float(r['close'])
                if h < max(o, c) or l > min(o, c) or h < l:
                    bad += 1
            except Exception:
                bad += 1
            try:
                if float(r.get('tick_volume') or 0) == 0:
                    vols_zero += 1
            except Exception:
                pass
            spreads.add(r.get('spread'))
        times.sort()
        gaps = 0
        expected = intervals[tf]
        for i in range(1, len(times)):
            delta = (times[i] - times[i - 1]).total_seconds()
            if delta > expected * 1.5:
                gaps += 1
        # structural only; critical semantics unknown
        status = 'DEGRADED' if (bad == 0 and dups == 0 and rows) else ('DEGRADED' if rows else 'BLOCKED')
        # We do not claim fully VERIFIED because forming/closed, specs, costs, broker provenance unknown.
        out['datasets'][tf] = {
            'status': status,
            'file': str(p),
            'rows': len(rows),
            'first_timestamp': times[0].isoformat() if times else None,
            'last_timestamp': times[-1].isoformat() if times else None,
            'duplicate_timestamps': dups,
            'invalid_ohlc_rows': bad,
            'gap_count_over_1_5x_interval': gaps,
            'zero_tick_volume_rows': vols_zero,
            'spread_values_present_sample': sorted([s for s in spreads if s is not None])[:10],
            'timezone': 'UTC offset present in timestamps',
            'forming_vs_closed': 'UNKNOWN (not labeled in CSV)',
            'contract_spec_coverage': 'UNKNOWN',
            'commission_swap_coverage': 'UNKNOWN',
            'slippage_evidence': 'UNKNOWN',
            'market_data_correctness': 'UNKNOWN (structural check only)',
        }
    out['notes'] = [
        'Read-only local file audit; no MT5 history pull performed.',
        'Structural CSV validity is not proof of market-data correctness.',
        'Journal PnL remains untrusted for financial ground truth (MT5 broker deals authoritative).',
        'Backtest gate remains BLOCKED until forming/closed semantics, costs, and full timeframe coverage are validated.',
    ]
    return out


def write_historical_data_audit(out_path: str | Path, data_dir: str | Path = 'data') -> dict[str, Any]:
    out = audit_xauusd_csvs(data_dir)
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    return out
