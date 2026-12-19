from __future__ import annotations
import asyncio, json, os, time, hmac, hashlib, base64, urllib.parse, urllib.request, urllib.error, threading
from collections import defaultdict, deque
from http import HTTPStatus

import websockets
from websockets.asyncio.server import serve
from websockets.datastructures import Headers
from websockets.http11 import Response
from websockets.exceptions import ConnectionClosed

API_UPSTREAM = os.environ.get("VINDEX_API_UPSTREAM", "http://127.0.0.1:8097")
WS_UPSTREAM = os.environ.get("VINDEX_WS_UPSTREAM", "ws://127.0.0.1:8098/ws")
HOST = os.environ.get("VINDEX_REMOTE_HOST", "127.0.0.1")
PORT = int(os.environ.get("VINDEX_REMOTE_PORT", "18099"))
ALLOWED_ORIGINS = {o.strip() for o in os.environ.get("VINDEX_ALLOWED_ORIGINS", "https://vindex-trader.vercel.app").split(",") if o.strip()}
TOKEN_ENV = "VINDEX_REMOTE_TOKEN"
TOKEN_FILE_ENV = "VINDEX_REMOTE_TOKEN_FILE"
RATE_LIMIT_WINDOW = int(os.environ.get("VINDEX_REMOTE_RATE_WINDOW_SEC", "60"))
RATE_LIMIT_MAX = int(os.environ.get("VINDEX_REMOTE_RATE_MAX", "300"))
MAX_BODY_BYTES = int(os.environ.get("VINDEX_REMOTE_MAX_BODY_BYTES", "1048576"))
SESSION_COOKIE = "vindex_remote_session"
SESSION_TTL = int(os.environ.get("VINDEX_REMOTE_SESSION_TTL_SEC", "28800"))  # 8h

ALLOW_GET_PREFIXES = (
    "/api/health", "/api/runtime/snapshot", "/api/account", "/api/positions",
    "/api/analysis", "/api/session", "/api/market", "/api/system/health",
    "/api/trading/statistics", "/api/trading/history", "/api/journal",
    "/api/decision-ledger", "/api/opportunities", "/api/narrator",
    "/api/backtest", "/api/vei", "/api/pro-analyst", "/api/news",
    "/api/remote/session", "/api/remote/logout",
)
DENY_PREFIXES = (
    "/api/trading/live-enable", "/api/trading/live-disable", "/api/bot",
    "/api/settings", "/api/system/recover", "/api/chat", "/api/orders",
    "/api/position", "/api/execute", "/api/admin",
)

_rate_lock = threading.Lock()
_rate_buckets = defaultdict(deque)

def _log(event, **fields):
    safe = {k:v for k,v in fields.items() if k.lower() not in {"token","authorization","cookie","secret","set-cookie"}}
    print(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "event": event, **safe}), flush=True)

def _load_token():
    tok = os.environ.get(TOKEN_ENV, "").strip()
    if tok: return tok
    path = os.environ.get(TOKEN_FILE_ENV, "").strip()
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f: return f.read().strip()
    return ""

def _check_token(provided: str) -> bool:
    expected = _load_token()
    return bool(expected and provided) and hmac.compare_digest(provided, expected)

def _sign_session(exp: int) -> str:
    key = _load_token().encode("utf-8")
    msg = f"v1|{exp}".encode("utf-8")
    sig = hmac.new(key, msg, hashlib.sha256).hexdigest()
    payload = base64.urlsafe_b64encode(msg).decode().rstrip("=")
    return f"{payload}.{sig}"

def _verify_session(value: str) -> bool:
    try:
        payload_b64, sig = value.split(".", 1)
        pad = "=" * (-len(payload_b64) % 4)
        msg = base64.urlsafe_b64decode(payload_b64 + pad)
        exp = int(msg.decode().split("|")[1])
        if exp < int(time.time()): return False
        key = _load_token().encode("utf-8")
        good = hmac.new(key, msg, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, good)
    except Exception:
        return False

def _get_cookie(headers, name: str) -> str:
    cookie = headers.get("Cookie", "") or ""
    for part in cookie.split(";"):
        if "=" in part:
            k,v = part.split("=",1)
            if k.strip() == name: return v.strip()
    return ""

def _session_ok(headers) -> bool:
    v = _get_cookie(headers, SESSION_COOKIE)
    return bool(v) and _verify_session(v)

def _origin_allowed(origin: str) -> bool:
    return bool(origin) and origin in ALLOWED_ORIGINS

def _rate_ok(key: str) -> bool:
    now = time.time()
    with _rate_lock:
        q = _rate_buckets[key]
        cutoff = now - RATE_LIMIT_WINDOW
        while q and q[0] < cutoff: q.popleft()
        if len(q) >= RATE_LIMIT_MAX: return False
        q.append(now)
        return True

def _path_allowed(method: str, path: str) -> bool:
    p = urllib.parse.urlsplit(path).path
    for d in DENY_PREFIXES:
        if p == d or p.startswith(d + "/"):
            return False
    if method in ("GET","HEAD","OPTIONS"):
        return any(p == a or p.startswith(a + "/") for a in ALLOW_GET_PREFIXES)
    return False

def _cors(origin: str, allow_credentials=False):
    h = []
    if _origin_allowed(origin):
        h += [("Access-Control-Allow-Origin", origin), ("Vary", "Origin"), ("Access-Control-Allow-Headers", "Authorization, Content-Type, ngrok-skip-browser-warning"), ("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")]
        if allow_credentials:
            h += [("Access-Control-Allow-Credentials", "true")]
    return h

def _json_response(status, obj, origin="", extra_headers=None):
    body = json.dumps(obj).encode()
    headers = Headers([("Content-Type","application/json"),("Content-Length",str(len(body))),("Cache-Control","no-store"),* _cors(origin, allow_credentials=True)])
    for k,v in (extra_headers or []):
        headers[k] = v
    reason = getattr(status, 'phrase', 'OK')
    return Response(status.value if hasattr(status,'value') else int(status), reason, headers, body)

def _proxy_http(method, path, headers, body=b""):
    origin = headers.get("Origin", "")
    p = urllib.parse.urlsplit(path).path
    if origin and not _origin_allowed(origin):
        _log("deny_origin", path=p); return _json_response(HTTPStatus.FORBIDDEN, {"error":"origin_not_allowed"}, origin)
    if method == "OPTIONS":
        if not _origin_allowed(origin): return _json_response(HTTPStatus.FORBIDDEN, {"error":"origin_not_allowed"}, origin)
        return _json_response(HTTPStatus.NO_CONTENT, {}, origin)
    ip = headers.get("X-Forwarded-For", "local").split(",")[0].strip()
    if not _rate_ok(ip):
        _log("rate_limited", ip=ip); return _json_response(HTTPStatus.TOO_MANY_REQUESTS, {"error":"rate_limited"}, origin)

    # session/login endpoints
    if p == "/api/remote/session":
        auth = headers.get("Authorization", "")
        bearer_ok = auth.lower().startswith("bearer ") and _check_token(auth[7:].strip())
        if bearer_ok:
            exp = int(time.time()) + SESSION_TTL
            val = _sign_session(exp)
            cookie = f"{SESSION_COOKIE}={val}; Path=/; HttpOnly; Secure; SameSite=None; Max-Age={SESSION_TTL}"
            _log("session_created", ip=ip)
            # Return session token for cross-site browsers that block third-party cookies.
            # This is a short-lived signed session token (not the permanent remote token).
            return _json_response(HTTPStatus.OK, {"ok": True, "expires_in": SESSION_TTL, "session_token": val, "token_type": "session"}, origin, [("Set-Cookie", cookie)])
        if _session_ok(headers):
            return _json_response(HTTPStatus.OK, {"ok": True, "authenticated": True}, origin)
        _log("auth_failed", ip=ip, path=p); return _json_response(HTTPStatus.UNAUTHORIZED, {"error":"unauthorized"}, origin)
    if p == "/api/remote/logout":
        cookie = f"{SESSION_COOKIE}=; Path=/; HttpOnly; Secure; SameSite=None; Max-Age=0"
        return _json_response(HTTPStatus.OK, {"ok": True}, origin, [("Set-Cookie", cookie)])

    # normal auth: cookie session OR bearer session token OR permanent token
    auth = headers.get("Authorization", "")
    bearer = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    bearer_ok = bool(bearer) and (_check_token(bearer) or _verify_session(bearer))
    if not (bearer_ok or _session_ok(headers)):
        _log("auth_failed", ip=ip, path=p); return _json_response(HTTPStatus.UNAUTHORIZED, {"error":"unauthorized"}, origin)
    if not _path_allowed(method, path):
        _log("deny_path", ip=ip, method=method, path=p); return _json_response(HTTPStatus.FORBIDDEN, {"error":"forbidden_read_only"}, origin)
    url = API_UPSTREAM + path
    req = urllib.request.Request(url, data=None, method=method)
    for h in ("Accept","Content-Type"):
        v = headers.get(h)
        if v: req.add_header(h, v)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read(); status = resp.status; ctype = resp.headers.get("Content-Type", "application/json")
    except urllib.error.HTTPError as e:
        data = e.read(); status = e.code; ctype = e.headers.get("Content-Type", "application/json")
    except Exception:
        _log("upstream_error", ip=ip, path=p); return _json_response(HTTPStatus.BAD_GATEWAY, {"error":"upstream_unavailable"}, origin)
    resp_headers = Headers([("Content-Type", ctype), ("Content-Length", str(len(data))), ("Cache-Control","no-store"), * _cors(origin, allow_credentials=True)])
    from http import HTTPStatus as _HS
    try:
        reason = _HS(status).phrase
    except Exception:
        reason = 'OK'
    return Response(status, reason, resp_headers, data)

async def process_request(connection, request):
    headers = request.headers
    method = getattr(request, 'method', 'GET') or 'GET'
    path = request.path
    if urllib.parse.urlsplit(path).path == '/ws' and str(headers.get("Upgrade", "")).lower() == "websocket":
        return None
    body = b''
    return _proxy_http(method, path, headers, body)

async def ws_handler(ws, path=None):
    request = getattr(ws, 'request', None)
    headers = request.headers if request else getattr(ws, 'request_headers', Headers())
    origin = headers.get("Origin", "")
    peer = getattr(ws, 'remote_address', ('unknown',0))[0]
    req_path = urllib.parse.urlsplit((getattr(request, 'path', None) or path or '/ws')).path
    if req_path != '/ws':
        await ws.close(1008, "forbidden"); return
    if origin and not _origin_allowed(origin):
        _log("ws_deny_origin", ip=peer); await ws.close(1008, "origin not allowed"); return
    # allow cookie session OR first auth message
    cookie_ok = _session_ok(headers)
    if not cookie_ok:
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=10)
            msg = json.loads(raw)
            tok = str(msg.get("token","")) if isinstance(msg, dict) else ""
            token_ok = isinstance(msg, dict) and msg.get("type") == "auth" and (_check_token(tok) or _verify_session(tok))
            if not token_ok:
                _log("ws_auth_failed", ip=peer); await ws.close(1008, "unauthorized"); return
        except Exception:
            _log("ws_auth_failed", ip=peer); await ws.close(1008, "unauthorized"); return
    _log("ws_auth_ok", ip=peer)
    try:
        async with websockets.connect(WS_UPSTREAM) as upstream:
            async def c2u():
                async for m in ws:
                    try:
                        obj = json.loads(m)
                        if isinstance(obj, dict) and obj.get("type") in ("subscribe","ping"):
                            await upstream.send(m)
                    except Exception:
                        pass
            async def u2c():
                async for m in upstream:
                    await ws.send(m)
            await asyncio.gather(c2u(), u2c())
    except ConnectionClosed:
        pass
    except Exception:
        _log("ws_upstream_error", ip=peer)

async def main():
    token = _load_token()
    if not token:
        raise SystemExit("VINDEX_REMOTE_TOKEN or VINDEX_REMOTE_TOKEN_FILE must be set")
    _log("remote_proxy_starting", host=HOST, port=PORT, api_upstream=API_UPSTREAM, ws_upstream=WS_UPSTREAM, allowed_origins=sorted(ALLOWED_ORIGINS))
    async with serve(ws_handler, HOST, PORT, process_request=process_request, max_size=MAX_BODY_BYTES):
        _log("remote_proxy_started", host=HOST, port=PORT)
        await asyncio.Future()

if __name__ == '__main__':
    asyncio.run(main())
