# M15.23.3 — Root Cause Report: UI Delivery Failure

## Executive Summary

The M15.23.2 redesign was implemented in `web/index.html`, `web/style.css`, and `web/chart.js`. The HTML document was correctly rewritten with the trading terminal markup. However, **`style.css` and `chart.js` are not served by the HTTP server**, causing the browser to display a default unstyled page.

An HTTP 200 response for `/` only confirms the server returned the HTML. The page was white and unstyled because:
1. `style.css` → HTTP 404 (file exists but not served)
2. `chart.js` → HTTP 404 (file exists but not served)

## Root Cause

**File**: `C:\Users\user\VINDEX_AI_TRADER\vindex\visual_backtest\server.py`

The `VisualBacktestHandler.do_GET()` method only handles the following paths:

```python
# Allowed paths:
# - / (serves index.html)
# - /api/health
# - /api/state
# - /api/candles
# - /api/decision
# - /api/performance
# - /api/regime
# - /api/position

# Anything else falls through to:
else:
    self.send_response(404)
    self.end_headers()
```

There are **no handlers** for:
- `/style.css`
- `/chart.js`

The server never reads from the `web/` directory for any static files.

## Files and Routes Responsible

| File | Issue |
|---|---|
| `vindex/visual_backtest/server.py` | `VisualBacktestHandler.do_GET()` only handles API endpoints and `/`. Missing static file handlers for `/style.css` and `/chart.js` |

## Evidence (From Diagnostics)

```
--- CSS files referenced ---
  CSS reference: style.css
    -> File exists locally: C:\Users\user\VINDEX_AI_TRADER\web\style.css
    -> Server error: HTTP Error 404: Not Found

--- JavaScript files referenced ---
  JS reference: chart.js
    -> File exists locally: C:\Users\user\VINDEX_AI_TRADER\web\chart.js
    -> Server error: HTTP Error 404: Not Found
```

## Files That Exist Locally (But Not Served)

| File | Local Path | Size |
|---|---|---|
| `style.css` | `C:\Users\user\VINDEX_AI_TRADER\web\style.css` | 13459 bytes |
| `chart.js` | `C:\Users\user\VINDEX_AI_TRADER\web\chart.js` | 18852 bytes |

## Files That Are Served Correctly

| File | Status | Notes |
|---|---|---|
| `/` | HTTP 200 | HTML content correct (trading terminal markup) |

## Starting Balance Audit ($100,000)

The displayed `$100,000.00` in the performance strip:

- **Source**: `web/index.html` line with `id="perf-starting"` — hardcoded initial value
- **Actual backend value**: `vindex/config/config.py` `VisualBacktestConfig.initial_balance = 100000.0`
- **Backend check**: `vindex/visual_backtest/server.py` line 77: `performance = PerformanceTracker(initial_balance=config.initial_balance)`
- **Classification**: This is a **configurable backtest parameter** (default `$100,000.00`), not an MT5 account balance.
- **Label**: The HTML label says "Starting Balance" — this is accurate. No MT5 account balance is being shown.
- **Conclusion**: The value is not fabricated. It is the simulated backtester's starting balance from configuration.

## Fix Summary

1. **Add static file handlers** to `server.py` `VisualBacktestHandler.do_GET()`:
   - Serve `/style.css` with `Content-Type: text/css`
   - Serve `/chart.js` with `Content-Type: application/javascript`
   - Set correct `Content-Length` header
   - Handle both relative and absolute paths (serve files from `web/` directory)

2. **Kill stale servers** and restart the server on port 8097

3. **Implement the actual trading terminal design** (Phase 3 of M15.23.3 task)

## Next Steps

After fixing the delivery problem:
- PHASE 2: Verify CSS and JS load at `http://localhost:8097/`
- PHASE 3: Implement actual design (already done in files, just needs serving)
- PHASE 4: Functional verification
- PHASE 5: Real browser screenshots
- PHASE 6: Regression and safety
- PHASE 7: Final deliverables
