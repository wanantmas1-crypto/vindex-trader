# M15.25.1 — Browser Verification Report

## Status: MANUAL VERIFICATION REQUIRED

This environment does not have browser automation tools (Selenium, Playwright) or a browser (Chrome, Edge). Manual browser verification is required.

## How to Verify in Browser

### Step 1: Clear Browser Cache
1. Press `F12` to open Developer Tools
2. Go to **Network tab**
3. Check **"Disable cache"** option (if available)
4. Refresh the page (`F5` or `Ctrl+F5` for hard refresh)

### Step 2: Open the Dashboard
Navigate to: `http://localhost:8097/`

### Step 3: Check Console for Errors
1. Press `F12` to open Developer Tools
2. Go to **Console tab**
3. **No errors should appear** in the console (other than network warnings if any)
4. Look for:
   - `console.log('dashboard.js loaded')` — JavaScript is executing
   - `console.log('initDashboard called')` — Dashboard initialized
   - `console.log('Market Data: 500 candles, latest close: $3893.00')` — Data is flowing
   - `console.log('Performance stats loaded')` — Performance data loaded

### Step 4: Verify Account Display
Expected values on the dashboard:

| Element | Expected Value |
|---|---|
| Account Balance | `$250.60` |
| Account Equity | `$250.60` |
| Floating P/L | `$0.00` |
| Used Margin | `$0.00` |
| Free Margin | `$250.60` |
| Account Number | `106729590` |
| Account Type | `DEMO` |

### Step 5: Verify Chart Display
The XAUUSD chart should show:
- 500+ candlesticks rendered
- Current candle: Open `$3,888.11`, High `$3,897.56`, Low `$3,888.11`, Close `$3,893.00`
- Time scale showing recent market data

### Step 6: Verify System Health
The system health grid should show:
- **MT5 Connection**: `HEALTHY` (green indicator)
- **Broker Adapter**: `HEALTHY` (green indicator)
- **Account Monitor**: `HEALTHY` (green indicator)
- **Market Data Feed**: `HEALTHY` (green indicator)
- All other components: `HEALTHY` or `DEGRADED` (as appropriate)

### Step 7: Verify Network Activity
In the Network tab, verify:
- `/api/account` → HTTP 200, returns account data
- `/api/account` (repeated) → HTTP 200 (polling)
- `/api/market/xauusd/candles` → HTTP 200, returns candles
- `/api/system/health` → HTTP 200, returns health data

## What to Look For

### If Account Data is Missing
1. Check Console for errors
2. Verify `/api/account` is in Network tab with 200 status
3. Check if `formatCurrency` is defined (it should be in dashboard.js)

### If Chart is Empty
1. Check Console for `Chart library` errors
2. Verify `/api/market/xauusd/candles` returns data in Network tab
3. Check if `LightweightCharts` is available

### If System Health is Missing
1. Check `/api/system/health` in Network tab
2. Check Console for errors
3. Verify health grid HTML elements exist

## Manual Verification Checklist

- [ ] Page loads at `http://localhost:8097/`
- [ ] Account balance shows `$250.60`
- [ ] Account equity shows `$250.60`
- [ ] Account number shows `106729590`
- [ ] Account type shows `DEMO`
- [ ] Console has no JavaScript errors
- [ ] Network tab shows `/api/account` with 200 status
- [ ] Chart shows 500+ candlesticks
- [ ] Current candle displays O, H, L, C prices
- [ ] System health shows 10 health cards
- [ ] MT5 Connection status: `HEALTHY`

## Taking Screenshots

### Desktop (Windows)
1. Press `Win + Shift + S` for Snipping Tool
2. Navigate to `http://localhost:8097/`
3. Drag to select full page
4. Save as: `M15_25_1_SCREENSHOT_EVIDENCE/desktop.png`

### Tablet (Chrome DevTools)
1. Press `F12` → Toggle Device Toolbar
2. Select **Tablet** preset
3. Navigate to `http://localhost:8097/`
4. Take screenshot: Save as `M15_25_1_SCREENSHOT_EVIDENCE/tablet.png`

### Mobile (Chrome DevTools)
1. Press `F12` → Toggle Device Toolbar
2. Select **Mobile** preset (e.g., iPhone 12)
3. Navigate to `http://localhost:8097/`
4. Take screenshot: Save as `M15_25_1_SCREENSHOT_EVIDENCE/mobile.png`

## Expected Console Messages

If the new dashboard.js is working, you should see:

```
dashboard.js loaded
initDashboard called
Dashboard initialized
Market Data: 500 candles, latest close: $3893.00
Performance stats loaded
```

If you see these messages, the JavaScript is executing and data is flowing.

## Conclusion

Manual browser verification is REQUIRED for this task. If browser automation tools are installed in the future, automated screenshots can be added.
