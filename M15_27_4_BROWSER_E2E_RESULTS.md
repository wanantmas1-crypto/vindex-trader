# M15.27.4 — Browser E2E Results

## Status: PARTIAL

## Post-refactor checks (2026-11-22)
- Dashboard loaded at http://localhost:8097/, no console errors at T+0/T+end.
- Account: $275.60, DEMO, 106729590, 1:200 visible.
- Chart: MARKET_CLOSED, close 3534.82, 7 canvases, source MT5, age/last update shown.
- Provenance panel: CONNECTED with real source/status/age/bid/ask/spread.
- WS: connected; initial_snapshot with snapshot_id observed via python WS client; browser lastEvt account_update/health_update.
- 21 TF API regression PASS post-refactor. Browser 21-TF click-through PASS in M15.27.2; not fully rerun after this refactor.

## Gaps
- No per-checkpoint browser console/network capture during 5-min run.
- No screenshot bundle.
- No full 21-TF browser rerun post-refactor.