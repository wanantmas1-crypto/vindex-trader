from __future__ import annotations
import json, os, time, urllib.request, urllib.parse
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

BASE_URL = 'https://data.alpaca.markets'
DEFAULT_UNDERLYING = 'GLD'
FEED = 'indicative'

def _now_iso():
    return datetime.now(timezone.utc).isoformat()

def _load_secret_dpapi(path: Path) -> Optional[dict]:
    try:
        import ctypes, ctypes.wintypes as wt
        class DATA_BLOB(ctypes.Structure):
            _fields_ = [('cbData', wt.DWORD), ('pbData', ctypes.POINTER(ctypes.c_char))]
        CryptUnprotectData = ctypes.windll.crypt32.CryptUnprotectData
        CryptUnprotectData.argtypes = [ctypes.POINTER(DATA_BLOB), ctypes.c_wchar_p, ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(DATA_BLOB)]
        CryptUnprotectData.restype = wt.BOOL
        raw = path.read_bytes()
        in_blob = DATA_BLOB(len(raw), ctypes.cast(ctypes.create_string_buffer(raw), ctypes.POINTER(ctypes.c_char)))
        out_blob = DATA_BLOB()
        if not CryptUnprotectData(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)):
            return None
        data = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        ctypes.windll.kernel32.LocalFree(out_blob.pbData)
        return json.loads(data.decode('utf-8'))
    except Exception:
        return None

def _save_secret_dpapi(path: Path, obj: dict):
    import ctypes, ctypes.wintypes as wt
    class DATA_BLOB(ctypes.Structure):
        _fields_ = [('cbData', wt.DWORD), ('pbData', ctypes.POINTER(ctypes.c_char))]
    CryptProtectData = ctypes.windll.crypt32.CryptProtectData
    CryptProtectData.argtypes = [ctypes.POINTER(DATA_BLOB), ctypes.c_wchar_p, ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(DATA_BLOB)]
    CryptProtectData.restype = wt.BOOL
    raw = json.dumps(obj).encode('utf-8')
    in_blob = DATA_BLOB(len(raw), ctypes.cast(ctypes.create_string_buffer(raw), ctypes.POINTER(ctypes.c_char)))
    out_blob = DATA_BLOB()
    if not CryptProtectData(ctypes.byref(in_blob), 'VINDEX_ALPACA', None, None, None, 0, ctypes.byref(out_blob)):
        raise RuntimeError('DPAPI protect failed')
    data = ctypes.string_at(out_blob.pbData, out_blob.cbData)
    ctypes.windll.kernel32.LocalFree(out_blob.pbData)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

class AlpacaCredentials:
    def __init__(self, key_id: str, secret_key: str, source: str):
        self.key_id = key_id
        self.secret_key = secret_key
        self.source = source

def load_alpaca_credentials() -> Optional[AlpacaCredentials]:
    # env override first (never log values)
    kid = os.environ.get('APCA_API_KEY_ID')
    sec = os.environ.get('APCA_API_SECRET_KEY')
    if kid and sec:
        return AlpacaCredentials(kid, sec, 'env')
    # DPAPI local storage
    path = Path.home() / '.vindex' / 'secrets' / 'alpaca_options.dpapi'
    if path.exists():
        obj = _load_secret_dpapi(path) or {}
        kid = obj.get('APCA_API_KEY_ID'); sec = obj.get('APCA_API_SECRET_KEY')
        if kid and sec:
            return AlpacaCredentials(kid, sec, 'dpapi')
    # Windows Credential Manager (best-effort, optional)
    try:
        import ctypes, ctypes.wintypes as wt
        CredReadW = ctypes.windll.advapi32.CredReadW
        CredReadW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.POINTER(ctypes.c_void_p)]
        CredReadW.restype = wt.BOOL
        pcred = ctypes.c_void_p()
        # not implemented fully; DPAPI file is primary persistent store
    except Exception:
        pass
    return None

def store_alpaca_credentials_dpapi(key_id: str, secret_key: str) -> str:
    path = Path.home() / '.vindex' / 'secrets' / 'alpaca_options.dpapi'
    _save_secret_dpapi(path, {'APCA_API_KEY_ID': key_id, 'APCA_API_SECRET_KEY': secret_key, 'saved_at': _now_iso()})
    return str(path)

class AlpacaOptionsClient:
    def __init__(self, credentials: AlpacaCredentials, base_url: str = BASE_URL, feed: str = FEED, timeout: int = 20):
        self.creds = credentials
        self.base_url = base_url.rstrip('/')
        self.feed = feed
        self.timeout = timeout
        self.last_status = None
        self.last_error = None
        self.last_ok_at = None

    def _get(self, path: str, params: dict) -> dict:
        qs = urllib.parse.urlencode({k:v for k,v in params.items() if v is not None})
        url = f"{self.base_url}{path}?{qs}"
        req = urllib.request.Request(url, headers={
            'APCA-API-KEY-ID': self.creds.key_id,
            'APCA-API-SECRET-KEY': self.creds.secret_key,
            'Accept': 'application/json',
        })
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                self.last_status = r.status
                body = r.read().decode('utf-8', errors='replace')
                self.last_ok_at = _now_iso()
                return json.loads(body)
        except urllib.error.HTTPError as e:
            self.last_status = e.code
            self.last_error = f'http_{e.code}'
            raise
        except Exception as e:
            self.last_error = str(e)[:200]
            raise

    def fetch_chain(self, underlying: str = DEFAULT_UNDERLYING, limit: int = 1000, max_pages: int = 5) -> dict:
        all_snaps = {}
        page_token = None
        pages = 0
        for _ in range(max_pages):
            params = {'feed': self.feed, 'limit': limit}
            if page_token: params['page_token'] = page_token
            d = self._get(f'/v1beta1/options/snapshots/{urllib.parse.quote(underlying)}', params)
            snaps = d.get('snapshots') or {}
            all_snaps.update(snaps)
            pages += 1
            page_token = d.get('next_page_token')
            if not page_token:
                break
            time.sleep(0.1)  # gentle throttle
        return {'snapshots': all_snaps, 'pages': pages, 'next_page_token': page_token, 'underlying': underlying, 'feed': self.feed, 'fetched_at': _now_iso()}

def parse_contract_symbol(sym: str) -> dict:
    # OCC-like: GLD261218C00205000
    try:
        root = sym[:-15]
        ymd = sym[-15:-9]
        cp = sym[-9]
        strike = int(sym[-8:]) / 1000.0
        expiry = f"20{ymd[0:2]}-{ymd[2:4]}-{ymd[4:6]}"
        return {'root': root, 'expiry': expiry, 'type': 'call' if cp=='C' else 'put', 'strike': strike}
    except Exception:
        return {'root': sym, 'expiry': None, 'type': None, 'strike': None}

def summarize_chain(result: dict) -> dict:
    snaps = result.get('snapshots') or {}
    rows = []
    with_greeks = with_iv = 0
    for sym, s in snaps.items():
        meta = parse_contract_symbol(sym)
        greeks = s.get('greeks') or {}
        iv = s.get('impliedVolatility')
        quote = s.get('latestQuote') or {}
        trade = s.get('latestTrade') or {}
        has_greeks = bool(greeks) and greeks.get('delta') is not None
        if has_greeks: with_greeks += 1
        if iv is not None: with_iv += 1
        rows.append({
            'contract_symbol': sym,
            'underlying': result.get('underlying'),
            'expiry': meta.get('expiry'),
            'option_type': meta.get('type'),
            'strike': meta.get('strike'),
            'delta': greeks.get('delta'),
            'gamma': greeks.get('gamma'),
            'theta': greeks.get('theta'),
            'vega': greeks.get('vega'),
            'rho': greeks.get('rho'),
            'implied_volatility': iv,
            'bid': quote.get('bp'), 'ask': quote.get('ap'),
            'quote_time': quote.get('t'),
            'trade_price': trade.get('p'), 'trade_time': trade.get('t'),
            'source': 'alpaca', 'feed': result.get('feed'), 'proxy_label': 'GLD_OPTIONS_PROXY',
            'fetched_at': result.get('fetched_at'),
        })
    return {'underlying': result.get('underlying'), 'feed': result.get('feed'), 'fetched_at': result.get('fetched_at'), 'pages': result.get('pages'), 'total_contracts': len(rows), 'with_greeks': with_greeks, 'with_iv': with_iv, 'next_page_token_present': bool(result.get('next_page_token')), 'contracts': rows}

def compute_basic_analytics(summary: dict) -> dict:
    contracts = [c for c in summary.get('contracts',[]) if c.get('delta') is not None]
    if not contracts:
        return {'available': False, 'reason': 'no_greeks'}
    calls = [c for c in contracts if c.get('option_type')=='call']
    puts = [c for c in contracts if c.get('option_type')=='put']
    def nearest_delta(arr, target, absval=True):
        best=None; bestd=1e9
        for c in arr:
            d=c.get('delta')
            if d is None: continue
            v=abs(d) if absval else d
            dd=abs(v-target)
            if dd < bestd: bestd=dd; best=c
        return best
    call25 = nearest_delta(calls, 0.25)
    put25 = nearest_delta(puts, 0.25)
    rr25 = None
    if call25 and put25 and call25.get('implied_volatility') is not None and put25.get('implied_volatility') is not None:
        rr25 = put25['implied_volatility'] - call25['implied_volatility']  # put IV - call IV
    # gross GEX proxy (per 1% underlying move proxy): gamma * OI? OI not in snapshot; use gamma concentration by strike/expiry
    gamma_by_expiry = {}
    for c in contracts:
        k=c.get('expiry') or 'unknown'
        gamma_by_expiry[k] = gamma_by_expiry.get(k, 0.0) + float(c.get('gamma') or 0.0)
    top_gamma_expiry = sorted(gamma_by_expiry.items(), key=lambda x: abs(x[1]), reverse=True)[:5]
    return {
        'available': True,
        'proxy_label': 'GLD_OPTIONS_PROXY',
        'total_with_greeks': len(contracts),
        'calls_with_greeks': len(calls),
        'puts_with_greeks': len(puts),
        'rr25_put_iv_minus_call_iv': rr25,
        'call25': {'strike': (call25 or {}).get('strike'), 'expiry': (call25 or {}).get('expiry'), 'iv': (call25 or {}).get('implied_volatility'), 'delta': (call25 or {}).get('delta')} if call25 else None,
        'put25': {'strike': (put25 or {}).get('strike'), 'expiry': (put25 or {}).get('expiry'), 'iv': (put25 or {}).get('implied_volatility'), 'delta': (put25 or {}).get('delta')} if put25 else None,
        'gamma_concentration_top_expiries': [{'expiry':k,'gamma_sum':v} for k,v in top_gamma_expiry],
        'gross_gex_note': 'Gross GEX not fully computed because OI/contract multiplier not present in snapshot response; gamma concentration shown instead. Do not interpret as net dealer positioning.',
    }
