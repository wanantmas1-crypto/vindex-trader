# M15.27.2 — WebSocket Recovery

## Status: PASS (controlled recovery), PARTIAL (full spec)

## Controlled test (2026-11-22)
1. **Initial state**: 8098 LISTENING PID 3464, browser showed `WS: Connected` / `Live Streaming`, debug lastEvent `account_update`.
2. **Disruption**: terminated standalone WS process `taskkill /PID 3464 /F` (SUCCESS).
3. **Detection**: browser UI changed to `statusText="Reconnecting..."`, `apiStatus="WS: Disconnected"` (observed via browser evaluate).
4. **Recovery**: restarted `vindex/monitoring/ws_server_standalone.py` via `Start-Process`; 8098 LISTENING PID 1564.
5. **Reconnection**: browser debug showed recent `account_update` events with `connected:1` timestamps 1795348205280/1795348207325. WS data flowing.
6. **UI caveat found/fixed**: polling `updateStatus()` overwrote WS status to `Disconnected` because account payload lacked `is_connected`. Fixed in `web/dashboard.js` (treat success/non-error as connected). After reload with cache-busted JS, UI showed `Live`/`DEMO`/`API: Online` and balance correct.

## Evidence
- netstat before: 8098 PID 3464 ESTABLISHED.
- after kill: browser `WS: Disconnected`, `Reconnecting...`.
- after restart: 8098 PID 1564 LISTENING; browser WS events `account_update` received.
- no JS console errors.

## Gaps
- Did not verify "fresh snapshot requested" at protocol level (dashboard.js sends subscribe on open; standalone sends initial snapshot on connect - code supports it, but not packet-captured).
- Did not prove no duplicate subscriptions beyond observed behavior.
- Did not test repeated disconnect/reconnect cycles over 5 minutes.
- MT5 was not disconnected (correct; read-only/safety).