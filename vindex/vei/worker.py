from __future__ import annotations
import argparse, json, os, signal, time, traceback, urllib.request
from datetime import datetime, timezone
from pathlib import Path

STOP = False
BASE = 'http://127.0.0.1:8097'

def _now():
    return datetime.now(timezone.utc).isoformat()

def _log(msg, log_path: Path):
    line = f"[{_now()}] {msg}"
    print(line, flush=True)
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open('a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass

def _heartbeat(path: Path, payload: dict):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, default=str), encoding='utf-8')
    except Exception:
        pass

def _acquire_lock(lock_path: Path) -> int:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
    os.write(fd, str(os.getpid()).encode('utf-8'))
    return fd

def _release_lock(fd: int, lock_path: Path):
    try: os.close(fd)
    except Exception: pass
    try: lock_path.unlink(missing_ok=True)
    except Exception: pass

def _http_json(url, timeout=15):
    req = urllib.request.Request(url, headers={'Accept':'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', errors='replace'))

class _C:
    def __init__(self, d):
        self.time = d.get('time')
        self.open = float(d.get('open'))
        self.high = float(d.get('high'))
        self.low = float(d.get('low'))
        self.close = float(d.get('close'))
        self.volume = d.get('volume', d.get('tick_volume', 0)) or 0

class HTTPDataManager:
    """Read-only market data bridge using the running dashboard's MT5-backed API."""
    def __init__(self, base=BASE, symbol='XAUUSD'):
        self.base = base.rstrip('/')
        self.symbol = symbol
        self.source = f'http:{self.base}'
    def historical(self, symbol, timeframe, n=120):
        url = f"{self.base}/api/candles?symbol={symbol}&timeframe={timeframe}&count={int(n)}"
        d = _http_json(url, timeout=20)
        candles = d.get('candles') or d.get('data') or []
        out = []
        for c in candles:
            try: out.append(_C(c))
            except Exception: continue
        return out
    def latest_tick(self, symbol):
        # use health/affordability/analysis endpoints as tick source fallback
        try:
            d = _http_json(f"{self.base}/api/health", timeout=10)
            md = d.get('market_data') or {}
            bid = md.get('bid'); ask = md.get('ask')
            ts = md.get('timestamp') or md.get('tick_time') or d.get('timestamp')
            if bid is not None and ask is not None:
                t = type('T', (), {})()
                t.bid=float(bid); t.ask=float(ask); t.time=datetime.now(timezone.utc)
                t.timestamp=t.time
                return t
        except Exception:
            pass
        return None

def _latest_closed_candle_time(dm, symbol='XAUUSD', tf='M1'):
    try:
        candles = list(dm.historical(symbol, tf, 5) or [])
        if not candles: return None
        c = candles[-1]
        ts = getattr(c,'time',None)
        if isinstance(ts, datetime):
            return (ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)).isoformat()
        return str(ts) if ts else None
    except Exception:
        return None

def run_once(dm=None, symbol='XAUUSD') -> dict:
    # READ-ONLY analysis worker. No broker orders, no bot start, no execution.
    from vindex.vei.service import scan_shadow_opportunities
    if dm is None:
        dm = HTTPDataManager(BASE, symbol)
    decisions = scan_shadow_opportunities(data_manager=dm, symbol=symbol)
    candle_time = _latest_closed_candle_time(dm, symbol, 'M1')
    counts = {}
    for tf in ['M1','M5','M15','M30','H1','H4','D1']:
        try: counts[tf] = len(dm.historical(symbol, tf, 120) or [])
        except Exception: counts[tf] = 0
    tick = None
    try:
        t = dm.latest_tick(symbol)
        if t: tick = {'bid':t.bid,'ask':t.ask,'time':_now()}
    except Exception:
        tick = None
    return {'success': True, 'timestamp_utc': _now(), 'symbol': symbol, 'data_source': getattr(dm,'source',None), 'count': len(decisions), 'candle_time': candle_time, 'candle_counts': counts, 'tick': tick, 'decisions': decisions}

def main():
    global BASE
    ap = argparse.ArgumentParser()
    ap.add_argument('--once', action='store_true')
    ap.add_argument('--interval', type=float, default=20.0)
    ap.add_argument('--symbol', default='XAUUSD')
    ap.add_argument('--base', default=BASE)
    args = ap.parse_args()
    BASE = args.base
    base = Path.home() / '.vindex'
    lock_path = base / 'vei_worker.lock'
    hb_path = base / 'vei_worker_heartbeat.json'
    pid_path = base / 'vei_worker.pid'
    log_path = base / 'logs' / 'vei_worker.log'
    try:
        lock_fd = _acquire_lock(lock_path)
    except Exception as e:
        print(json.dumps({'success':False,'error':'lock_held','detail':str(e)}))
        return 2
    pid_path.write_text(str(os.getpid()), encoding='utf-8')
    def _stop(*_a):
        global STOP
        STOP = True
    try:
        signal.signal(signal.SIGTERM, _stop)
        signal.signal(signal.SIGINT, _stop)
    except Exception:
        pass
    last_candle = None
    _log(f'VEI worker started pid={os.getpid()} once={args.once} symbol={args.symbol} base={BASE}', log_path)
    try:
        while True:
            dm = HTTPDataManager(BASE, args.symbol)
            try:
                candle_time = _latest_closed_candle_time(dm, args.symbol, 'M1')
                should_run = args.once or candle_time is None or candle_time != last_candle
                result = None
                if should_run:
                    result = run_once(dm=dm, symbol=args.symbol)
                    # only mark candle as processed if we actually got market data
                    if (result.get('candle_counts') or {}).get('M1',0) > 0:
                        last_candle = candle_time or last_candle
                        _log(f"scan ok count={result.get('count')} candle={candle_time} m1={result['candle_counts'].get('M1')}", log_path)
                    else:
                        result['success'] = False
                        result['error'] = 'no_valid_market_data'
                        _log(f"scan skipped/failed no_valid_market_data candle={candle_time}", log_path)
                hb = {'pid': os.getpid(), 'timestamp_utc': _now(), 'alive': True, 'last_candle_time': last_candle, 'last_result_count': (result or {}).get('count'), 'last_scan_utc': _now() if should_run else None, 'last_success': bool(result and result.get('success') and (result.get('candle_counts') or {}).get('M1',0) > 0), 'last_error': (result or {}).get('error'), 'data_source': BASE, 'mode':'once' if args.once else 'loop', 'symbol': args.symbol, 'no_orders': True}
                _heartbeat(hb_path, hb)
                if args.once:
                    print(json.dumps(result, default=str)[:4000])
                    return 0 if result and result.get('success') else 1
            except Exception as e:
                _log('error ' + str(e), log_path)
                _log(traceback.format_exc()[-1000:], log_path)
                _heartbeat(hb_path, {'pid': os.getpid(), 'timestamp_utc': _now(), 'alive': True, 'error': str(e), 'data_source': BASE, 'no_orders': True})
            if STOP:
                break
            time.sleep(max(5.0, args.interval))
    finally:
        _heartbeat(hb_path, {'pid': os.getpid(), 'timestamp_utc': _now(), 'alive': False, 'stopped': True, 'no_orders': True})
        _release_lock(lock_fd, lock_path)
        try: pid_path.unlink(missing_ok=True)
        except Exception: pass
        _log('VEI worker stopped', log_path)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
