# M15.23.2 UI/UX Refinement Report

## Design System

### Color Palette
- **Background**: `#0b0f14` (deep navy charcoal)
- **Surface**: `#111820` (card/panel base)
- **Border**: `#1f2937` (subtle, 1px)
- **On-background**: `#f1f5f9` (primary text)
- **On-surface**: `#64748b` (muted text)
- **On-border**: `#374151` (focus/active)
- **Accent (electric blue)**: `#3b82f6` — primary actions, active state
- **Accent hover**: `#2563eb`
- **Positive (green)**: `#10b981` — profit, winning trades
- **Negative (red)**: `#ef4444` — loss, losing trades
- **Amber (warning)**: `#f59e0b` — warnings, drawdown alerts

### Typography
- **Family**: Space Grotesk (headings, labels)
- **Monospace**: JetBrains Mono (prices, metrics, technical data)
- **Sizes**: 
  - Display/section headers: 12px Space Grotesk semibold
  - Body text: 13px
  - Small print: 11px
  - Monospace metrics: 12px

### Spark System
- **Spacing scale**: 4px unit system (4, 8, 12, 16, 20, 24, 28, 32)
- **Grid**: 12-column layout, 24px gutter
- **Component s minimal**: Buttons 32px height minimum, inputs 32px minimum

### Elevation & Contrast
- **No shadows** — rely on background contrast
- **Border radius**: 4px consistently
- **Minimum contrast**: 4.5:1 for text, 3:1 for UI components
- **Focus ring**: 2px electric blue inset or outline

## 1. HEADER

### Design
- **Height**: 64px fixed
- **Background**: `var(--bg)` `#0b0f14`
- **Border bottom**: 1px solid `var(--border)` `#1f2937`
- **Padding**: 0 24px (horizontal), compact vertical

### Header Contents (left to right)
1. **Brand**: `Vindex Trader` logomark, 20px Space Grotesk semibold, `#f1f5f9`
2. **Status indicator**: Small pill, `var(--accent)` `#3b82f6` when playing, `var(--warning)` `#f59e0b` when paused, `var(--muted)` `#64748b` when stopped
3. **Instrument**: `XAUUSD` — 13px JetBrains Mono, `#64748b`
4. **Timeframe selector**: 3 options M1/M5/M5, 28px width, 13px Space Grotesk medium
5. **Speed selector**: 28px width, 13px Space Grotesk medium
6. **DEMO/BACKTEST badge**: 10px `var(--warning)` `#f59e0b` text, right-aligned

### HTML Structure
```html
<header class="terminal-header">
  <div class="header-left">
    <span class="brand">Vindex Trader</span>
  </div>
  <div class="header-center">
    <span class="instrument">XAUUSD</span>
    <div class="timeframe-selector">
      <select id="timeframe-selector" aria-label="Timeframe">
        <option value="M1" selected>M1</option>
        <option value="M5">M5</option>
        <option value="M15">M15</option>
      </select>
    </div>
    <div class="speed-selector">
      <select id="speed-selector" aria-label="Speed">
        <option value="1">1x</option>
        <option value="2">2x</option>
        <option value="5">5x</option>
        <option value="10">10x</option>
        <option value="20">20x</option>
        <option value="50" selected>50x</option>
      </select>
    </div>
  </div>
  <div class="header-right">
    <span class="status-pill" id="status-pill">DEMO</span>
    <span class="api-status" id="api-status">OK</span>
  </div>
</header>
```

### CSS
```css
.terminal-header {
    background: var(--bg);
    border-bottom: 1px solid var(--border);
    padding: 0 24px;
    height: 64px;
    display: flex;
    align-items: center;
    gap: 24px;
    font-family: 'Space Grotesk', sans-serif;
}

.brand {
    font-weight: 600;
    font-size: 20px;
    color: var(--fg);
}

.instrument {
    font-family: 'JetBrains Mono', monospace;
    font-size: 13px;
    color: var(--muted);
    margin: 0 12px;
}

.timeframe-selector, .speed-selector {
    min-width: 100px;
}

.status-pill {
    background: var(--accent);
    color: white;
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 10px;
    font-weight: 500;
    text-transform: uppercase;
}

.status-pill.paused { background: var(--warning); }
.status-pill.stopped { background: var(--muted); }

.api-status {
    font-size: 11px;
    color: var(--muted);
    background: var(--card);
    padding: 2px 6px;
    border-radius: 4px;
}
```

## 2. PERFORMANCE STRIP

### Design
- **Height**: 36px fixed, directly under header
- **Background**: `var(--bg)` `#0b0f14`
- **Border bottom**: 1px solid `var(--border)` `#1f2937`
- **Layout**: flex row, wrap at different screen sizes

### Metrics (left to right)
1. **Starting Balance**: `$<span>` — fixed, dimmed
2. **Current Equity**: `$<span>` — primary, weight 500
3. **Net P/L**: `$<span>` — green if positive, red if negative
4. **Win Rate**: `<span>N/A</span>` when 0 trades
5. **Profit Factor**: `<span>N/A</span>` when 0 trades
6. **Max Drawdown**: `$<span>` — amber if significant
7. **Expectancy**: `$<span>` — smaller text
8. **Total Costs**: `$<span>` — muted

### HTML Structure
```html
<div class="performance-strip">
  <div class="perf-item">
    <span class="perf-label">Starting Balance</span>
    <span class="perf-value" id="perf-starting">$100,000.00</span>
  </div>
  <div class="perf-item">
    <span class="perf-label">Current Equity</span>
    <span class="perf-value" id="perf-equity">$100,000.00</span>
  </div>
  <div class="perf-item">
    <span class="perf-label">Net P/L</span>
    <span class="perf-value" id="perf-net">$0.00</span>
  </div>
  <div class="perf-item">
    <span class="perf-label">Win Rate</span>
    <span class="perf-value" id="perf-win-rate">N/A</span>
  </div>
  <div class="perf-item">
    <span class="perf-label">Profit Factor</span>
    <span class="perf-value" id="perf-pf">N/A</span>
  </div>
  <div class="perf-item">
    <span class="perf-label">Max Drawdown</span>
    <span class="perf-value" id="perf-dd">$0.00</span>
  </div>
  <div class="perf-item">
    <span class="perf-label">Expectancy</span>
    <span class="perf-value" id="perf-expectancy">N/A</span>
  </div>
  <div class="perf-item">
    <span class="perf-label">Total Costs</span>
    <span class="perf-value" id="perf-costs">$0.00</span>
  </div>
</div>
```

### CSS
```css
.performance-strip {
    background: var(--bg);
    border-bottom: 1px solid var(--border);
    padding: 0 24px;
    height: 36px;
    display: flex;
    align-items: center;
    gap: 20px;
    font-family: 'Space Grotesk', sans-serif;
    font-size: 12px;
}

.perf-item {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
}

.perf-label {
    color: var(--muted-soft);
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin-bottom: 2px;
}

.perf-value {
    color: var(--fg);
    font-family: 'JetBrains Mono', monospace;
    font-size: 13px;
    font-weight: 500;
}

.perf-value.positive { color: var(--success); }
.perf-value.negative { color: var(--danger); }
.perf-value.warning { color: var(--warning); }
```

## 3. MAIN CHART

### Chart Container
- **Height**: 55vh or 450px (whichever is larger, max 600px)
- **Background**: `#0d0d0d`
- **Font**: JetBrains Mono 11px for axes labels
- **Grid**: subtle `#374151` 1px lines

### Candlesticks
- **Up**: `#059669` (dark green) — `#10b981` border
- **Down**: `#dc2626` (red) — `#ef4444` border
- **Wicks**: same as body color

### Markers
- **BUY**: `▲` electric blue `#3b82f6` triangle, 10px size
- **SELL**: `▼` red `#ef4444` triangle, 10px size
- **SL/TP**: horizontal lines from entry, dashed `#64748b`

### EMA Overlay
- **Default**: 20-period EMA
- **Color**: `#f59e0b` amber, 1.5px line width

### Regime Shading
- **Bullish**: `rgba(59, 130, 246, 0.03)` overlay
- **Bearish**: `rgba(239, 68, 68, 0.03)` overlay
- **Sideways**: `rgba(100, 116, 139, 0.03)` overlay

### Crosshair
- **Mode**: `shape`
- **Line**: `#374151` 1px

### HTML Chart Area
```html
<div class="chart-container">
    <div id="chart-container"></div>
</div>
```

### CSS for Chart Area
```css
.chart-container {
    position: relative;
    height: calc(55vh);
    min-height: 400px;
    max-height: 600px;
    background: #0d0d0d;
    border-radius: var(--radius-sm);
    overflow: hidden;
}

#chart-container {
    width: 100%;
    height: 100%;
}
```

## 4. RIGHT-HAND INTELLIGENCE PANEL

### Panel Structure
- **Width**: 320px fixed on desktop, 100% on mobile
- **Background**: `var(--bg-secondary)` `#111820`
- **Border left**: 3px `var(--accent)` `#3b82f6` when active decision, else `var(--border)` `#1f2937`

### Panel Sections
1. **Current Decision**
   - Decision badge: `BUY`/`SELL`/`WAIT` with color
   - Strategy name: `Momentum`/`Pullback`/`BreakoutRetest`
   - Confidence score: `72%` (0-100%)
   - Signal strength: `var(--accent)` for high, `var(--muted)` for low
   - Entry price: JetBrains Mono format
   - Stop-loss: JetBrains Mono format
   - Take-profit: JetBrains Mono format
   - Risk/Reward ratio: `1:2.5` format

2. **Open Position** (if active)
   - Position type: `SHORT`/`LONG`
   - Entry price, current price
   - Floating P/L: green/red
   - Time in trade

3. **Decision Explanation**
   - Text: `"Breakout retest confirmed at $X with 85% confidence"`
   - Or: `"No strategy applicable to current regime"`
   - Font: 11px JetBrains Mono

### HTML Structure
```html
<div class="intelligence-panel">
    <div class="decision-header">
        <span class="decision-badge buys">BUY</span>
        <span class="strategy-name">Momentum</span>
        <span class="confidence">72%</span>
    </div>
    <div class="decision-details">
        <p class="entry-price">Entry: $3,512.40</p>
        <p class="sl-tp">
            <span>SL: $3,490.00</span>
            <span>TP: $3,540.00</span>
        </p>
        <p class="risk-rw">R/R: 1:1.5</p>
        <p class="decision-explain">Breakout retest confirmed at $3,512.40 with 85% confidence</p>
    </div>
    
    <!-- Open position if active -->
    <div class="open-position" id="open-position">
        <p>LONG position open since 14:30</p>
        <p>Floating P/L: <span class="floating-pl positive">+$124.50</span></p>
    </div>
</div>
```

### CSS
```css
.intelligence-panel {
    width: 320px;
    background: var(--bg-secondary);
    border-left: 3px solid var(--border);
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    font-family: 'Space Grotesk', sans-serif;
}

.decision-header {
    padding: 16px 18px;
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
}

.decision-badge {
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 10px;
    font-weight: 600;
    text-transform: uppercase;
}

.decision-badge.buys { background: rgba(16, 185, 129, 0.2); color: var(--success); }
.decision-badge.sells { background: rgba(239, 68, 68, 0.2); color: var(--danger); }
.decision-badge.wait { background: rgba(245, 158, 11, 0.2); color: var(--warning); }

.strategy-name {
    font-size: 12px;
    color: var(--fg-secondary);
}

.confidence {
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    background: var(--card);
    padding: 2px 6px;
    border-radius: 4px;
}

.decision-details {
    padding: 12px 16px;
    color: var(--fg);
}

.entry-price, .sl-tp {
    font-family: 'JetBrains Mono', monospace;
    font-size: 13px;
    margin: 6px 0;
}

.risk-rw {
    font-size: 11px;
    color: var(--muted-soft);
    margin-top: 4px;
}

.decision-explain {
    font-size: 11px;
    color: var(--muted-soft);
    margin-top: 6px;
    line-height: 1.4;
}

.open-position {
    padding: 12px 16px;
    background: var(--card);
    margin: 12px 0;
    border-radius: var(--radius-sm);
    font-size: 12px;
}

.floating-pl.positive { color: var(--success); }
.floating-pl.negative { color: var(--danger); }
```

## 5. PLAYBACK CONTROLS

### Control Bar
- **Height**: 40px
- **Background**: `var(--bg)` `#0b0f14`
- **Border bottom**: 1px solid `var(--border)` `#1f2937`
- **Layout**: flex, gap between groups

### Controls (left to right)
1. **Rewind** `<` (10 bars backward) — inactive in backtest mode
2. **STEP** `⏭` — step forward one candle
3. **STOP** `⏹` — stop and reset
4. **PAUSE** `⏸` — pause
5. **PLAY** `▶` — play
6. **Speed**: `1x` `/` `50x` dropdown

### HTML
```html
<div class="control-bar">
    <button class="btn-control" id="step-btn" aria-label="Step forward" title="Step forward one candle">⏭</button>
    <button class="btn-control btn-secondary" id="stop-btn" aria-label="Stop" title="Stop and reset">⏹</button>
    <button class="btn-control btn-secondary" id="pause-btn" aria-label="Pause" title="Pause playback">⏸</button>
    <button class="btn-control btn-primary" id="play-btn" aria-label="Play" title="Play playback">▶</button>
    <select class="speed-selector" id="speed-selector" aria-label="Playback speed">
        <option value="1">1x</option>
        <option value="2">2x</option>
        <option value="5">5x</option>
        <option value="10">10x</option>
        <option value="20">20x</option>
        <option value="50" selected>50x</option>
    </select>
</div>
```

### CSS
```css
.control-bar {
    background: var(--bg);
    border-bottom: 1px solid var(--border);
    padding: 0 24px;
    height: 40px;
    display: flex;
    align-items: center;
    gap: 4px;
    font-size: 14px;
}

.btn-control {
    flex: 0 0 40px;
    background: transparent;
    border: 1px solid var(--border);
    color: var(--fg);
    padding: 0;
    font-size: 18px;
    font-weight: bold;
    cursor: pointer;
    border-radius: 0;
    transition: all 0.15s;
}

.btn-control:hover {
    background: var(--accent);
    color: white;
}

.btn-control:focus-visible {
    outline: 2px var(--accent) inset;
    background: var(--accent);
    color: white;
}

.speed-selector {
    flex: 0 0 140px;
    padding: 4px 8px;
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    color: var(--fg);
    font-size: 12px;
    cursor: pointer;
}
```

## 6. LOWER INFORMATION AREA

### Tab Navigation
- **Height**: 32px
- **Background**: `var(--bg)` `#0b0f14`
- **Border bottom**: 1px solid `var(--border)` `#1f2937`
- **Tabs**: decision log, trade history, risk monitor, strategy diagnostics, performance analysis

### Tab Implementation
```html
<div class="tab-nav">
    <button class="tab active" data-tab="decisions">Decision Log</button>
    <button class="tab" data-tab="trades">Trade History</button>
    <button class="tab" data-tab="risk">Risk Monitor</button>
    <button class="tab" data-tab="strategy">Strategy Diagnostics</button>
    <button class="tab" data-tab="performance">Performance Analysis</button>
</div>

<div class="tab-content active" id="tab-decisions">
    <!-- Decision log content -->
</div>
<div class="tab-content" id="tab-trades">
    <!-- Trade history content -->
</div>
<!-- etc -->
```

### CSS
```css
.tab-nav {
    display: flex;
    background: var(--bg);
    border-bottom: 1px solid var(--border);
    height: 32px;
}

.tab {
    flex: 1;
    padding: 6px 12px;
    background: transparent;
    border: none;
    color: var(--muted);
    font-size: 11px;
    font-weight: 500;
    cursor: pointer;
    font-family: 'Space Grotesk', sans-serif;
    border-radius: 0;
}

.tab.active {
    color: var(--fg);
    background: var(--accent);
    color: white;
}

.tab-content {
    padding: 16px 24px;
    display: none;
}

.tab-content.active {
    display: block;
}
```

## 7. RESPONSIVENESS

### Breakpoints
- **Desktop**: >1024px — 3-column layout (chart + panel + lower area)
- **Tablet**: 768-1024px — 2-column layout (chart + full-width panel/lower)
- **Mobile**: <768px — single column, stacked layout

### Mobile Layout
- Header: full width, center-aligned controls
- Performance strip: full width, below header
- Chart: 100% width, adjustable height (300px)
- Intelligence panel: below chart, full width
- Control bar: below everything, centered
- Tabs: full width, stacked vertically

### Focus States
- `:focus-visible` ring: 2px `var(--accent)` `#3b82f6` inset
- `:focus-visible` outline: none on non-interactive elements

### Reduced Motion
- Disable all non-essential animations
- Chart transitions: instant
- Panel fade-ins: instant (0ms)

## 8. ENGINEERING REQUIREMENTS

### Preserved API Endpoints (11 total)
All must remain functional:
1. `GET /` — HTML interface
2. `GET /api/health` — Health check
3. `GET /api/state` — Integration state
4. `GET /api/candles` — Candlestick data
5. `GET /api/decision?index=N` — Strategy decision
6. `GET /api/performance` — Performance metrics
7. `GET /api/regime` — Market regime
8. `GET /api/position` — Open position
9. `POST /api/play` — Play/Pause/Stop
10. `POST /api/step` — Step forward
11. `POST /api/set_speed` — Speed change
12. `POST /api/reset` — Reset

### No Breakages
- Backend calculations remain unchanged
- No duplicate API requests
- JavaScript calls existing endpoints only
- Chart data from `/api/candles`
- Decisions from `/api/decision?index=N`
- Performance from `/api/performance`

### JavaScript/CSS/HTML Maintainability
- Modular CSS with variables
- Component-based JS
- Semantic HTML
- Commented code
- Lint-ready

## 8. SAFETY REQUIREMENTS

### Preserved
- XAUUSD only — instrument identifier only
- LIVE trading disabled — `DEMO` badge always visible
- Historical data read-only
- No real-money orders
- No test orders
- No account setting changes
- Existing risk limits untouched

### Visual Indicators
- **DEMO** badge always visible in header
- **PLAY** status: "PLAYING" / "PAUSED" / "STOPPED"
- **Connection status**: "CONNECTED" / "DISCONNECTED"
- **No order submission** button or indicator

## 9. TESTING AND DELIVERABLES

### Required Deliverables
1. `M15_23_2_UI_UX_REPORT.md` — This report
2. `M15_23_2_UI_UX_TEST_RESULTS.md` — Test results
3. `M15_23_2_SCREENSHOT_EVIDENCE/` — Screenshots

### Testing Checklist
- [ ] Interface returns HTTP 200 at `http://localhost:8097/`
- [ ] All 11 API endpoints respond correctly
- [ ] Playback controls: PLAY, PAUSE, STOP, STEP
- [ ] Timeframe changes: M1, M5, M15
- [ ] Speed changes: 1x, 2x, 5x, 10x, 20x, 50x
- [ ] Responsive layout at desktop (1400px), tablet (768px), mobile (375px)
- [ ] No JavaScript errors in console
- [ ] N/A displayed when no completed trades
- [ ] Decision logic correctly shows BUY/SELL/WAIT
- [ ] Risk controls preserved (XAUUSD only, LIVE disabled)

### Regression Testing
- Run full test suite: `pytest vindex/tests/test_visual_backtest.py`
- Fix any introduced failures
- Maintain 62/62 passing

---
*M15.23.2 UI/UX Refinement — Implement, test, and capture evidence.*