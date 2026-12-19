# M15.27.2 — Browser E2E Results

## Status: PARTIAL

## Environment
- Browser tool (Playwright/Chromium via OpenCode) on `http://localhost:8097/`
- Date: 2026-11-22 UTC

## Checks performed
| Check | Result | Evidence |
|---|---|---|
| Dashboard loads | PASS | Title `Vindex Trader — Live Trading Dashboard M15.24` |
| No JS console errors on load | PASS | console level=error empty |
| Account data displayed | PASS | $275.60 balance/equity, DEMO, 106729590, 1:200 |
| WS connected | PASS | `WS: Connected`, `Live Streaming`, debug lastEvent `account_update` |
| Chart renders | PASS | 7 canvas elements in `#chart-container`; candle OHLC shown |
| Chart meta/status | PASS | Source MT5, Status MARKET_CLOSED, Age/Last update shown |
| Timeframe selector 21 options | PASS | M1..MN1 present; all 21 browser-interaction tested |
| Timeframe switch updates data | PASS | chart age/close/status updated per TF |
| WS disconnect detected | PASS | after killing standalone WS: `Reconnecting...`, `WS: Disconnected` |
| WS recovery | PASS | restarted standalone; account_update events received; UI Live after reload |
| Network requests successful | PASS (observed) | account, positions, candles, health, journals, symbols, session fetched; no console errors |

## Not tested / gaps
- No screenshot artifacts attached in repo (browser tool screenshot returned but model cannot view image inline).
- No full 5-minute continuous browser observation.
- No manual mouse-click recording; used programmatic select/change dispatch.
- No mobile/responsive test.
- No visual regression baseline.