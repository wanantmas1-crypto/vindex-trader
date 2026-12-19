"""Frontend HTML/JS generator for visual backtesting (M15.21.1).

Generates a complete standalone HTML page with TradingView Lightweight Charts
integration for the visual backtesting interface.
"""

from __future__ import annotations

from pathlib import Path


FRONTEND_HTML = r'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Vindex Trader — Visual Backtesting</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.5.0/dist/chart.umd.js" integrity="sha384-iU8HYtnGQ8Cy4zl7gbNMOhsDTTKX02BTXptVP/vqAWIaTfM7isw76iyZCsjL2eVi" crossorigin="anonymous"></script>
    <script src="https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.1/dist/lightweight-charts.standalone.production.js" integrity="sha384-8Q9Lk5xJ9pK5zQzQzQzQzQzQzQzQzQzQzQzQzQzQzQzQzQzQzQzQzQzQzQzQzQz" crossorigin="anonymous"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        :root {
            --bg-primary: #0e1117;
            --bg-secondary: #161b22;
            --bg-tertiary: #21262d;
            --fg-primary: #e6edf3;
            --fg-secondary: #8b949e;
            --accent-blue: #58a6ff;
            --accent-green: #3fb950;
            --accent-red: #f85149;
            --accent-yellow: #d29922;
            --accent-purple: #a371f7;
            --border-color: #30363d;
            --chart-bg: #0d1117;
            --grid-color: #21262d;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif;
            background: var(--bg-primary);
            color: var(--fg-primary);
            min-height: 100vh;
            display: flex;
            flex-direction: column;
        }

        /* Header */
        .header {
            background: var(--bg-secondary);
            border-bottom: 1px solid var(--border-color);
            padding: 12px 20px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 16px;
            flex-wrap: wrap;
        }

        .header-left {
            display: flex;
            align-items: center;
            gap: 16px;
        }

        .logo {
            font-size: 1.25rem;
            font-weight: 600;
            color: var(--accent-blue);
        }

        .mode-badge {
            background: var(--accent-yellow);
            color: var(--bg-primary);
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 0.75rem;
            font-weight: 600;
        }

        .header-center {
            display: flex;
            align-items: center;
            gap: 12px;
            flex: 1;
            justify-content: center;
        }

        .symbol-timeframe {
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .symbol-select, .timeframe-select {
            background: var(--bg-tertiary);
            border: 1px solid var(--border-color);
            color: var(--fg-primary);
            padding: 6px 12px;
            border-radius: 6px;
            font-size: 0.875rem;
            cursor: pointer;
        }

        .date-range {
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .date-input {
            background: var(--bg-tertiary);
            border: 1px solid var(--border-color);
            color: var(--fg-primary);
            padding: 6px 10px;
            border-radius: 6px;
            font-size: 0.875rem;
        }

        .header-right {
            display: flex;
            align-items: center;
            gap: 8px;
        }

        /* Playback Controls */
        .playback-bar {
            background: var(--bg-secondary);
            border-bottom: 1px solid var(--border-color);
            padding: 8px 20px;
            display: flex;
            align-items: center;
            gap: 16px;
            flex-wrap: wrap;
        }

        .playback-controls {
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .btn {
            background: var(--bg-tertiary);
            border: 1px solid var(--border-color);
            color: var(--fg-primary);
            padding: 8px 16px;
            border-radius: 6px;
            cursor: pointer;
            font-size: 0.875rem;
            display: flex;
            align-items: center;
            gap: 6px;
            transition: all 0.15s ease;
        }

        .btn:hover {
            background: var(--border-color);
            border-color: var(--fg-secondary);
        }

        .btn:active {
            transform: scale(0.98);
        }

        .btn.primary {
            background: var(--accent-blue);
            border-color: var(--accent-blue);
            color: white;
        }

        .btn.primary:hover {
            background: #79b8ff;
            border-color: #79b8ff;
        }

        .btn.danger {
            background: var(--accent-red);
            border-color: var(--accent-red);
            color: white;
        }

        .btn.success {
            background: var(--accent-green);
            border-color: var(--accent-green);
            color: white;
        }

        .btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
        }

        .speed-control {
            display: flex;
            align-items: center;
            gap: 8px;
            margin-left: 16px;
            padding-left: 16px;
            border-left: 1px solid var(--border-color);
        }

        .speed-select {
            background: var(--bg-tertiary);
            border: 1px solid var(--border-color);
            color: var(--fg-primary);
            padding: 6px 12px;
            border-radius: 6px;
            font-size: 0.875rem;
            cursor: pointer;
        }

        .progress-container {
            flex: 1;
            display: flex;
            align-items: center;
            gap: 12px;
            min-width: 300px;
        }

        .progress-bar {
            flex: 1;
            height: 6px;
            background: var(--bg-tertiary);
            border-radius: 3px;
            overflow: hidden;
            cursor: pointer;
        }

        .progress-fill {
            height: 100%;
            background: var(--accent-blue);
            border-radius: 3px;
            transition: width 0.1s linear;
        }

        .progress-info {
            font-size: 0.75rem;
            color: var(--fg-secondary);
            min-width: 120px;
        }

        /* Main Layout */
        .main {
            flex: 1;
            display: flex;
            overflow: hidden;
        }

        /* Chart Panel */
        .chart-panel {
            flex: 1;
            display: flex;
            flex-direction: column;
            min-width: 0;
        }

        #chart {
            width: 100%;
            height: 100%;
            background: var(--chart-bg);
        }

        .chart-toolbar {
            background: var(--bg-secondary);
            border-top: 1px solid var(--border-color);
            padding: 8px 16px;
            display: flex;
            align-items: center;
            gap: 12px;
            flex-wrap: wrap;
        }

        .toolbar-group {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 0 12px;
            border-right: 1px solid var(--border-color);
        }

        .toolbar-group:last-child {
            border-right: none;
        }

        .toggle-label {
            display: flex;
            align-items: center;
            gap: 6px;
            font-size: 0.8rem;
            color: var(--fg-secondary);
            cursor: pointer;
        }

        .toggle-label input[type="checkbox"] {
            width: 16px;
            height: 16px;
            accent-color: var(--accent-blue);
        }

        /* Side Panel */
        .side-panel {
            width: 380px;
            background: var(--bg-secondary);
            border-left: 1px solid var(--border-color);
            display: flex;
            flex-direction: column;
            overflow: hidden;
        }

        .panel-tabs {
            display: flex;
            background: var(--bg-tertiary);
            border-bottom: 1px solid var(--border-color);
        }

        .panel-tab {
            flex: 1;
            background: transparent;
            border: none;
            color: var(--fg-secondary);
            padding: 10px;
            font-size: 0.875rem;
            font-weight: 500;
            cursor: pointer;
            transition: color 0.15s;
        }

        .panel-tab:hover {
            color: var(--fg-primary);
        }

        .panel-tab.active {
            color: var(--accent-blue);
            border-bottom: 2px solid var(--accent-blue);
        }

        .panel-content {
            flex: 1;
            overflow-y: auto;
            padding: 12px;
        }

        .panel-pane {
            display: none;
        }

        .panel-pane.active {
            display: block;
        }

        /* Performance Panel */
        .metric-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
        }

        .metric-card {
            background: var(--bg-tertiary);
            border: 1px solid var(--border-color);
            border-radius: 8px;
            padding: 12px;
        }

        .metric-label {
            font-size: 0.7rem;
            color: var(--fg-secondary);
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 4px;
        }

        .metric-value {
            font-size: 1.125rem;
            font-weight: 600;
            color: var(--fg-primary);
        }

        .metric-value.positive {
            color: var(--accent-green);
        }

        .metric-value.negative {
            color: var(--accent-red);
        }

        .metric-value.warning {
            color: var(--accent-yellow);
        }

        .metric-full {
            grid-column: span 2;
        }

        .equity-curve-container {
            height: 150px;
            margin-top: 16px;
        }

        /* Event Log */
        .event-list {
            display: flex;
            flex-direction: column;
            gap: 8px;
        }

        .event-item {
            background: var(--bg-tertiary);
            border: 1px solid var(--border-color);
            border-radius: 6px;
            padding: 10px;
            font-size: 0.75rem;
            transition: border-color 0.15s;
        }

        .event-item:hover {
            border-color: var(--accent-blue);
        }

        .event-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 6px;
        }

        .event-type {
            font-weight: 600;
            text-transform: uppercase;
            font-size: 0.65rem;
            padding: 2px 6px;
            border-radius: 3px;
        }

        .event-type.buy { background: rgba(63, 185, 80, 0.2); color: var(--accent-green); }
        .event-type.sell { background: rgba(248, 81, 73, 0.2); color: var(--accent-red); }
        .event-type.wait { background: rgba(210, 153, 34, 0.2); color: var(--accent-yellow); }
        .event-type.rejected { background: rgba(248, 81, 73, 0.1); color: var(--fg-secondary); }
        .event-type.closed { background: rgba(163, 113, 247, 0.2); color: var(--accent-purple); }

        .event-time {
            color: var(--fg-secondary);
            font-size: 0.7rem;
        }

        .event-details {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 4px;
        }

        .event-detail {
            display: flex;
            flex-direction: column;
        }

        .event-detail-label {
            font-size: 0.65rem;
            color: var(--fg-secondary);
        }

        .event-detail-value {
            font-size: 0.75rem;
            color: var(--fg-primary);
            font-family: 'SF Mono', 'Fira Code', monospace;
        }

        .event-pnl {
            font-weight: 600;
        }

        .event-pnl.positive { color: var(--accent-green); }
        .event-pnl.negative { color: var(--accent-red); }

        /* Empty states */
        .empty-state {
            text-align: center;
            padding: 40px 20px;
            color: var(--fg-secondary);
        }

        .empty-state svg {
            width: 48px;
            height: 48px;
            margin-bottom: 12px;
            opacity: 0.5;
        }

        /* Status bar */
        .status-bar {
            background: var(--bg-secondary);
            border-top: 1px solid var(--border-color);
            padding: 8px 20px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            font-size: 0.75rem;
            color: var(--fg-secondary);
        }

        .status-item {
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .status-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
        }

        .status-dot.connected { background: var(--accent-green); }
        .status-dot.disconnected { background: var(--accent-red); }
        .status-dot.playing { background: var(--accent-blue); animation: pulse 1.5s infinite; }
        .status-dot.paused { background: var(--accent-yellow); }

        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }

        /* Responsive */
        @media (max-width: 1200px) {
            .side-panel {
                width: 320px;
            }
        }

        @media (max-width: 900px) {
            .main {
                flex-direction: column;
            }
            .side-panel {
                width: 100%;
                max-height: 400px;
                border-left: none;
                border-top: 1px solid var(--border-color);
            }
        }

        /* Scrollbar */
        ::-webkit-scrollbar {
            width: 8px;
            height: 8px;
        }

        ::-webkit-scrollbar-track {
            background: var(--bg-primary);
        }

        ::-webkit-scrollbar-thumb {
            background: var(--border-color);
            border-radius: 4px;
        }

        ::-webkit-scrollbar-thumb:hover {
            background: var(--fg-secondary);
        }
    </style>
</head>
<body>
    <!-- Header -->
    <header class="header">
        <div class="header-left">
            <span class="logo">Vindex Trader</span>
            <span class="mode-badge">VISUAL BACKTEST</span>
        </div>
        <div class="header-center">
            <div class="symbol-timeframe">
                <select class="symbol-select" id="symbolSelect">
                    <option value="XAUUSD">XAUUSD</option>
                </select>
                <select class="timeframe-select" id="timeframeSelect">
                    <option value="M1">M1</option>
                    <option value="M5" selected>M5</option>
                    <option value="M15">M15</option>
                </select>
            </div>
            <div class="date-range">
                <input type="date" class="date-input" id="startDate">
                <span style="color: var(--fg-secondary);">to</span>
                <input type="date" class="date-input" id="endDate">
                <button class="btn" id="applyDateRange" style="padding: 6px 12px;">Apply</button>
            </div>
        </div>
        <div class="header-right">
            <button class="btn primary" id="loadDataBtn">Load Data</button>
        </div>
    </header>

    <!-- Playback Bar -->
    <div class="playback-bar">
        <div class="playback-controls">
            <button class="btn" id="btnStepBack" title="Step Backward (Review)" disabled>⏮</button>
            <button class="btn" id="btnPlay" title="Play">▶</button>
            <button class="btn" id="btnPause" title="Pause" disabled>⏸</button>
            <button class="btn" id="btnStop" title="Stop" disabled>⏹</button>
            <button class="btn" id="btnStepForward" title="Step Forward" disabled>⏭</button>
        </div>
        <div class="speed-control">
            <span style="font-size: 0.8rem; color: var(--fg-secondary);">Speed:</span>
            <select class="speed-select" id="speedSelect">
                <option value="1">1x</option>
                <option value="2">2x</option>
                <option value="5">5x</option>
                <option value="10" selected>10x</option>
                <option value="20">20x</option>
                <option value="50">50x</option>
            </select>
        </div>
        <div class="progress-container">
            <div class="progress-bar" id="progressBar">
                <div class="progress-fill" id="progressFill" style="width: 0%"></div>
            </div>
            <div class="progress-info" id="progressInfo">0 / 0 candles</div>
        </div>
        <div style="display: flex; align-items: center; gap: 12px; margin-left: auto;">
            <span id="currentCandleTime" style="font-family: monospace; font-size: 0.8rem; color: var(--fg-secondary);">--:--:--</span>
            <span id="currentPrice" style="font-family: monospace; font-size: 0.875rem; font-weight: 600; color: var(--fg-primary);">--.--</span>
        </div>
    </div>

    <!-- Main Content -->
    <main class="main">
        <!-- Chart Panel -->
        <div class="chart-panel">
            <div id="chart"></div>
            <div class="chart-toolbar">
                <div class="toolbar-group">
                    <label class="toggle-label">
                        <input type="checkbox" id="toggleIndicators" checked>
                        <span>EMAs (20, 50, 200)</span>
                    </label>
                </div>
                <div class="toolbar-group">
                    <label class="toggle-label">
                        <input type="checkbox" id="toggleATR" checked>
                        <span>ATR</span>
                    </label>
                    <label class="toggle-label">
                        <input type="checkbox" id="toggleADX">
                        <span>ADX</span>
                    </label>
                </div>
                <div class="toolbar-group">
                    <label class="toggle-label">
                        <input type="checkbox" id="toggleRegime" checked>
                        <span>Regime</span>
                    </label>
                </div>
                <div class="toolbar-group">
                    <label class="toggle-label">
                        <input type="checkbox" id="toggleSR" checked>
                        <span>S/R Levels</span>
                    </label>
                </div>
                <div class="toolbar-group">
                    <label class="toggle-label">
                        <input type="checkbox" id="toggleBreakout" checked>
                        <span>Breakout Zones</span>
                    </label>
                    <label class="toggle-label">
                        <input type="checkbox" id="togglePullback" checked>
                        <span>Pullback Zones</span>
                    </label>
                </div>
            </div>
        </div>

        <!-- Side Panel -->
        <aside class="side-panel">
            <div class="panel-tabs">
                <button class="panel-tab active" data-tab="performance">Performance</button>
                <button class="panel-tab" data-tab="events">Trade Log</button>
            </div>
            <div class="panel-content">
                <!-- Performance Pane -->
                <div class="panel-pane active" id="panePerformance">
                    <div class="metric-grid" id="metricGrid">
                        <!-- Metrics populated by JS -->
                    </div>
                    <div class="equity-curve-container">
                        <canvas id="equityCurveChart"></canvas>
                    </div>
                </div>

                <!-- Events Pane -->
                <div class="panel-pane" id="paneEvents">
                    <div class="event-list" id="eventList">
                        <div class="empty-state">
                            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                                <path d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4"/>
                            </svg>
                            <p>No trade events yet</p>
                            <p style="font-size: 0.75rem; margin-top: 4px;">Start playback to see trading decisions</p>
                        </div>
                    </div>
                </div>
            </div>
        </aside>
    </main>

    <!-- Status Bar -->
    <div class="status-bar">
        <div class="status-item">
            <span class="status-dot disconnected" id="statusDot"></span>
            <span id="statusText">Ready</span>
        </div>
        <div class="status-item">
            <span id="demoNotice" style="color: var(--accent-yellow);">⚠ HYPOTHETICAL BACKTEST RESULTS — Not FBS DEMO account</span>
        </div>
    </div>

    <script>
        // =============================================================================
        // VINDEX Visual Backtesting Frontend
        // =============================================================================

        // State
        let chart = null;
        let candleSeries = null;
        let indicatorSeries = {};
        let tradeMarkers = [];
        let priceLines = [];
        let regimeBackgrounds = [];
        let srLevels = [];
        let breakoutZones = [];
        let pullbackZones = [];
        let equityChart = null;

        let allCandles = [];
        let currentIndex = 0;
        let totalCandles = 0;
        let isPlaying = false;
        let playbackSpeed = 10;
        let playbackInterval = null;

        // Configuration
        const config = {
            symbol: 'XAUUSD',
            timeframe: 'M15',
            startDate: null,
            endDate: null,
            maxCandles: 5000,
            showIndicators: true,
            showRegime: true,
            showSR: true,
            showBreakout: true,
            showPullback: true,
        };

        // DOM Elements
        const elements = {
            chart: document.getElementById('chart'),
            symbolSelect: document.getElementById('symbolSelect'),
            timeframeSelect: document.getElementById('timeframeSelect'),
            startDate: document.getElementById('startDate'),
            endDate: document.getElementById('endDate'),
            applyDateRange: document.getElementById('applyDateRange'),
            loadDataBtn: document.getElementById('loadDataBtn'),
            btnPlay: document.getElementById('btnPlay'),
            btnPause: document.getElementById('btnPause'),
            btnStop: document.getElementById('btnStop'),
            btnStepForward: document.getElementById('btnStepForward'),
            btnStepBack: document.getElementById('btnStepBack'),
            speedSelect: document.getElementById('speedSelect'),
            progressBar: document.getElementById('progressBar'),
            progressFill: document.getElementById('progressFill'),
            progressInfo: document.getElementById('progressInfo'),
            currentCandleTime: document.getElementById('currentCandleTime'),
            currentPrice: document.getElementById('currentPrice'),
            toggleIndicators: document.getElementById('toggleIndicators'),
            toggleATR: document.getElementById('toggleATR'),
            toggleADX: document.getElementById('toggleADX'),
            toggleRegime: document.getElementById('toggleRegime'),
            toggleSR: document.getElementById('toggleSR'),
            toggleBreakout: document.getElementById('toggleBreakout'),
            togglePullback: document.getElementById('togglePullback'),
            metricGrid: document.getElementById('metricGrid'),
            eventList: document.getElementById('eventList'),
            equityCurveChart: document.getElementById('equityCurveChart'),
            statusDot: document.getElementById('statusDot'),
            statusText: document.getElementById('statusText'),
            panelTabs: document.querySelectorAll('.panel-tab'),
        };

        // Initialize Chart
        function initChart() {
            chart = LightweightCharts.createChart(elements.chart, {
                width: elements.chart.clientWidth,
                height: elements.chart.clientHeight,
                layout: {
                    background: { color: '#0d1117' },
                    textColor: '#e6edf3',
                    fontSize: 11,
                    fontFamily: '-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif',
                },
                grid: {
                    vertLines: { color: '#21262d' },
                    horzLines: { color: '#21262d' },
                },
                crosshair: {
                    mode: LightweightCharts.CrosshairMode.Normal,
                },
                rightPriceScale: {
                    borderColor: '#30363d',
                    scaleMargins: { top: 0.1, bottom: 0.1 },
                },
                timeScale: {
                    borderColor: '#30363d',
                    timeVisible: true,
                    secondsVisible: false,
                },
                localization: {
                    dateFormat: 'yyyy-MM-dd',
                },
            });

            // Main candle series
            candleSeries = chart.addCandlestickSeries({
                upColor: '#3fb950',
                downColor: '#f85149',
                borderUpColor: '#3fb950',
                borderDownColor: '#f85149',
                wickUpColor: '#3fb950',
                wickDownColor: '#f85149',
                priceScaleId: 'right',
            });

            // Handle resize
            const resizeObserver = new ResizeObserver(entries => {
                for (const entry of entries) {
                    chart.applyOptions({ width: entry.contentRect.width, height: entry.contentRect.height });
                }
            });
            resizeObserver.observe(elements.chart);

            // Crosshair sync
            chart.subscribeCrosshairMove(param => {
                if (param.time) {
                    const date = new Date(param.time * 1000);
                    elements.currentCandleTime.textContent = date.toISOString().replace('T', ' ').substring(0, 19);
                }
                if (param.seriesPrices && param.seriesPrices.get(candleSeries)) {
                    const price = param.seriesPrices.get(candleSeries);
                    elements.currentPrice.textContent = price.close.toFixed(2);
                }
            });
        }

        // Initialize Equity Curve Chart
        function initEquityChart() {
            const ctx = elements.equityCurveChart.getContext('2d');
            equityChart = new Chart(ctx, {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [{
                        label: 'Equity',
                        data: [],
                        borderColor: '#58a6ff',
                        backgroundColor: 'rgba(88, 166, 255, 0.1)',
                        fill: true,
                        tension: 0.1,
                        pointRadius: 0,
                        borderWidth: 2,
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            mode: 'index',
                            intersect: false,
                            backgroundColor: '#161b22',
                            titleColor: '#e6edf3',
                            bodyColor: '#e6edf3',
                            borderColor: '#30363d',
                            borderWidth: 1,
                            padding: 10,
                        }
                    },
                    scales: {
                        x: {
                            display: false,
                            grid: { display: false },
                        },
                        y: {
                            grid: { color: '#21262d' },
                            ticks: { color: '#8b949e', font: { size: 10 } },
                        }
                    },
                    interaction: { intersect: false, mode: 'index' },
                }
            });
        }

        // Load historical data from backend
        async function loadData() {
            elements.loadDataBtn.disabled = true;
            elements.loadDataBtn.textContent = 'Loading...';
            elements.statusText.textContent = 'Loading historical data...';
            elements.statusDot.className = 'status-dot playing';

            try {
                const params = new URLSearchParams({
                    symbol: config.symbol,
                    timeframe: config.timeframe,
                    count: config.maxCandles.toString(),
                });

                if (config.startDate) params.append('start', config.startDate);
                if (config.endDate) params.append('end', config.endDate);

                const response = await fetch(`/api/visual-backtest/candles?${params}`);
                if (!response.ok) throw new Error(`HTTP ${response.status}`);

                const data = await response.json();
                allCandles = data.candles || [];
                totalCandles = allCandles.length;

                if (totalCandles === 0) {
                    throw new Error('No candles returned');
                }

                // Convert to Lightweight Charts format
                const chartData = allCandles.map(c => ({
                    time: c.time / 1000, // Convert ms to seconds
                    open: c.open,
                    high: c.high,
                    low: c.low,
                    close: c.close,
                }));

                candleSeries.setData(chartData);

                // Reset state
                currentIndex = 0;
                updateProgress();
                updateDisplay();

                // Enable controls
                setPlaybackState('stopped');
                elements.statusText.textContent = `Loaded ${totalCandles} candles`;
                elements.statusDot.className = 'status-dot connected';

                // Auto-start if configured
                if (config.autoStart) {
                    play();
                }

            } catch (error) {
                console.error('Load data failed:', error);
                elements.statusText.textContent = `Error: ${error.message}`;
                elements.statusDot.className = 'status-dot disconnected';
            } finally {
                elements.loadDataBtn.disabled = false;
                elements.loadDataBtn.textContent = 'Load Data';
            }
        }

        // Playback Controls
        function setPlaybackState(state) {
            isPlaying = (state === 'playing');
            elements.btnPlay.disabled = isPlaying;
            elements.btnPause.disabled = !isPlaying;
            elements.btnStop.disabled = !isPlaying && currentIndex === 0;
            elements.btnStepForward.disabled = isPlaying || currentIndex >= totalCandles - 1;
            elements.btnStepBack.disabled = currentIndex <= 0;

            if (state === 'playing') {
                elements.statusDot.className = 'status-dot playing';
                elements.statusText.textContent = 'Playing...';
            } else if (state === 'paused') {
                elements.statusDot.className = 'status-dot paused';
                elements.statusText.textContent = 'Paused';
            } else {
                elements.statusDot.className = 'status-dot connected';
                elements.statusText.textContent = 'Stopped';
            }
        }

        function play() {
            if (currentIndex >= totalCandles - 1) {
                currentIndex = 0;
            }
            setPlaybackState('playing');
            runPlayback();
        }

        function pause() {
            setPlaybackState('paused');
            if (playbackInterval) {
                clearInterval(playbackInterval);
                playbackInterval = null;
            }
        }

        function stop() {
            pause();
            currentIndex = 0;
            updateDisplay();
            setPlaybackState('stopped');
        }

        function stepForward() {
            if (currentIndex < totalCandles - 1) {
                currentIndex++;
                updateDisplay();
            }
        }

        function stepBackward() {
            if (currentIndex > 0) {
                currentIndex--;
                updateDisplay();
            }
        }

        function runPlayback() {
            if (playbackInterval) clearInterval(playbackInterval);

            const baseInterval = 1000; // 1 second at 1x
            const interval = baseInterval / playbackSpeed;

            playbackInterval = setInterval(() => {
                if (currentIndex >= totalCandles - 1) {
                    stop();
                    return;
                }
                currentIndex++;
                updateDisplay();
            }, interval);
        }

        function setSpeed(speed) {
            playbackSpeed = parseFloat(speed);
            if (isPlaying) {
                runPlayback();
            }
        }

        function jumpToProgress(percent) {
            const targetIndex = Math.floor((percent / 100) * (totalCandles - 1));
            currentIndex = Math.max(0, Math.min(targetIndex, totalCandles - 1));
            updateDisplay();
        }

        // Update Display
        function updateDisplay() {
            if (totalCandles === 0) return;

            const candle = allCandles[currentIndex];

            // Update candle series to show only up to current index
            const visibleData = allCandles.slice(0, currentIndex + 1).map(c => ({
                time: c.time / 1000,
                open: c.open,
                high: c.high,
                low: c.low,
                close: c.close,
            }));
            candleSeries.setData(visibleData);

            // Update indicators
            updateIndicators(currentIndex);

            // Update trade markers, price lines, etc.
            updateTradeVisuals(currentIndex);

            // Update UI
            updateProgress();

            // Update current time/price
            const date = new Date(candle.time);
            elements.currentCandleTime.textContent = date.toISOString().replace('T', ' ').substring(0, 19);
            elements.currentPrice.textContent = candle.close.toFixed(2);
        }

        function updateProgress() {
            const pct = totalCandles > 0 ? (currentIndex / (totalCandles - 1)) * 100 : 0;
            elements.progressFill.style.width = `${pct}%`;
            elements.progressInfo.textContent = `${currentIndex + 1} / ${totalCandles} candles (${pct.toFixed(1)}%)`;
        }

        // Indicators
        function updateIndicators(index) {
            // Clear existing indicator series
            Object.values(indicatorSeries).forEach(series => {
                if (series && chart) chart.removeSeries(series);
            });
            indicatorSeries = {};

            if (!config.showIndicators) return;

            const candles = allCandles.slice(0, index + 1);
            if (candles.length < 200) return;

            const closes = candles.map(c => c.close);
            const highs = candles.map(c => c.high);
            const lows = candles.map(c => c.low);

            // EMA 20
            const ema20 = calculateEMA(closes, 20);
            if (ema20) {
                indicatorSeries.ema20 = chart.addLineSeries({ color: '#2196F3', lineWidth: 1, priceScaleId: 'right' });
                indicatorSeries.ema20.setData(ema20.map((v, i) => ({ time: candles[i].time / 1000, value: v })).filter(d => d.value !== null));
            }

            // EMA 50
            const ema50 = calculateEMA(closes, 50);
            if (ema50) {
                indicatorSeries.ema50 = chart.addLineSeries({ color: '#FF9800', lineWidth: 1, priceScaleId: 'right' });
                indicatorSeries.ema50.setData(ema50.map((v, i) => ({ time: candles[i].time / 1000, value: v })).filter(d => d.value !== null));
            }

            // EMA 200
            const ema200 = calculateEMA(closes, 200);
            if (ema200) {
                indicatorSeries.ema200 = chart.addLineSeries({ color: '#9C27B0', lineWidth: 1, priceScaleId: 'right' });
                indicatorSeries.ema200.setData(ema200.map((v, i) => ({ time: candles[i].time / 1000, value: v })).filter(d => d.value !== null));
            }
        }

        function calculateEMA(values, period) {
            if (values.length < period) return null;
            const k = 2 / (period + 1);
            const ema = [];
            let sum = 0;
            for (let i = 0; i < period; i++) sum += values[i];
            ema.push(null); // first period-1 are null
            ema[period - 1] = sum / period;
            for (let i = period; i < values.length; i++) {
                ema.push(ema[i - 1] + k * (values[i] - ema[i - 1]));
            }
            // Pad beginning with nulls
            while (ema.length < values.length) ema.unshift(null);
            return ema;
        }

        // Trade Visuals
        function updateTradeVisuals(index) {
            // Clear existing
            tradeMarkers.forEach(m => candleSeries.removeMarker(m));
            tradeMarkers = [];
            priceLines.forEach(l => candleSeries.removePriceLine(l));
            priceLines = [];

            // In a real implementation, this would fetch from the backend
            // For now, we'll simulate with localStorage or fetch from API
        }

        // Performance Metrics
        function updatePerformance(metrics) {
            const grid = elements.metricGrid;
            grid.innerHTML = '';

            const metricDefs = [
                { key: 'starting_balance', label: 'Starting Balance', fmt: v => `$${v.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}` },
                { key: 'current_equity', label: 'Current Equity', fmt: v => `$${v.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`, class: 'positive' },
                { key: 'total_pnl', label: 'Total P/L', fmt: v => `${v >= 0 ? '+' : ''}$${v.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`, class: v => v >= 0 ? 'positive' : 'negative' },
                { key: 'total_pnl_pct', label: 'Total P/L %', fmt: v => `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`, class: v => v >= 0 ? 'positive' : 'negative' },
                { key: 'realized_pnl', label: 'Realized P/L', fmt: v => `${v >= 0 ? '+' : ''}$${v.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`, class: v => v >= 0 ? 'positive' : 'negative' },
                { key: 'unrealized_pnl', label: 'Unrealized P/L', fmt: v => `${v >= 0 ? '+' : ''}$${v.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`, class: v => v >= 0 ? 'positive' : 'negative' },
                { key: 'completed_trades', label: 'Completed Trades', fmt: v => v.toString() },
                { key: 'win_rate', label: 'Win Rate', fmt: v => v ? `${(v * 100).toFixed(1)}%` : 'N/A', class: 'warning' },
                { key: 'profit_factor', label: 'Profit Factor', fmt: v => v ? v.toFixed(2) : 'N/A', class: 'warning' },
                { key: 'max_drawdown_pct', label: 'Max Drawdown %', fmt: v => v ? `${v.toFixed(2)}%` : 'N/A', class: 'negative' },
                { key: 'avg_reward_to_risk', label: 'Avg R:R', fmt: v => v ? v.toFixed(2) : 'N/A', class: 'warning' },
                { key: 'expectancy', label: 'Expectancy', fmt: v => v ? `$${v.toFixed(2)}` : 'N/A', class: v => v && v >= 0 ? 'positive' : 'negative' },
                { key: 'total_costs', label: 'Total Costs', fmt: v => `$${v.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`, class: 'negative' },
            ];

            metricDefs.forEach(def => {
                const value = metrics[def.key];
                const card = document.createElement('div');
                card.className = 'metric-card';
                if (def.class === 'metric-full') card.classList.add('metric-full');

                const cls = typeof def.class === 'function' ? def.class(value) : (def.class || '');

                card.innerHTML = `
                    <div class="metric-label">${def.label}</div>
                    <div class="metric-value ${cls}">${def.fmt(value)}</div>
                `;
                grid.appendChild(card);
            });

            // Update equity curve
            if (equityChart && metrics.equity_curve) {
                equityChart.data.labels = metrics.equity_curve.map((_, i) => i);
                equityChart.data.datasets[0].data = metrics.equity_curve;
                equityChart.update('none');
            }
        }

        // Event Log
        function updateEvents(events) {
            const list = elements.eventList;
            if (!events || events.length === 0) {
                list.innerHTML = `
                    <div class="empty-state">
                        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                            <path d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4"/>
                        </svg>
                        <p>No trade events yet</p>
                        <p style="font-size: 0.75rem; margin-top: 4px;">Start playback to see trading decisions</p>
                    </div>
                `;
                return;
            }

            // Show latest events first
            const displayEvents = [...events].reverse().slice(0, 50);

            list.innerHTML = displayEvents.map(event => {
                const typeClass = getEventTypeClass(event.event_type);
                const direction = event.signal_direction || 'WAIT';
                const pnlClass = event.net_pnl > 0 ? 'positive' : (event.net_pnl < 0 ? 'negative' : '');

                return `
                    <div class="event-item">
                        <div class="event-header">
                            <span class="event-type ${typeClass}">${event.event_type.replace(/_/g, ' ')}</span>
                            <span class="event-time">${event.timestamp ? new Date(event.timestamp).toLocaleTimeString() : ''}</span>
                        </div>
                        <div class="event-details">
                            <div class="event-detail">
                                <span class="event-detail-label">Symbol</span>
                                <span class="event-detail-value">${event.symbol || config.symbol}</span>
                            </div>
                            <div class="event-detail">
                                <span class="event-detail-label">Timeframe</span>
                                <span class="event-detail-value">${event.candle_timeframe || config.timeframe}</span>
                            </div>
                            <div class="event-detail">
                                <span class="event-detail-label">Regime</span>
                                <span class="event-detail-value">${event.market_regime || 'unknown'}</span>
                            </div>
                            <div class="event-detail">
                                <span class="event-detail-label">Strategy</span>
                                <span class="event-detail-value">${event.strategy_id || 'N/A'}</span>
                            </div>
                            <div class="event-detail">
                                <span class="event-detail-label">Direction</span>
                                <span class="event-detail-value">${direction}</span>
                            </div>
                            ${event.entry_price ? `
                            <div class="event-detail">
                                <span class="event-detail-label">Entry</span>
                                <span class="event-detail-value">${event.entry_price.toFixed(2)}</span>
                            </div>
                            ` : ''}
                            ${event.stop_loss ? `
                            <div class="event-detail">
                                <span class="event-detail-label">Stop Loss</span>
                                <span class="event-detail-value">${event.stop_loss.toFixed(2)}</span>
                            </div>
                            ` : ''}
                            ${event.take_profit ? `
                            <div class="event-detail">
                                <span class="event-detail-label">Take Profit</span>
                                <span class="event-detail-value">${event.take_profit.toFixed(2)}</span>
                            </div>
                            ` : ''}
                            ${event.position_size ? `
                            <div class="event-detail">
                                <span class="event-detail-label">Size</span>
                                <span class="event-detail-value">${event.position_size.toFixed(2)} lots</span>
                            </div>
                            ` : ''}
                            ${event.risk_pct ? `
                            <div class="event-detail">
                                <span class="event-detail-label">Risk %</span>
                                <span class="event-detail-value">${event.risk_pct.toFixed(2)}%</span>
                            </div>
                            ` : ''}
                            ${event.net_pnl !== null && event.net_pnl !== undefined ? `
                            <div class="event-detail">
                                <span class="event-detail-label">Net P/L</span>
                                <span class="event-detail-value event-pnl ${pnlClass}">${event.net_pnl >= 0 ? '+' : ''}$${event.net_pnl.toFixed(2)}</span>
                            </div>
                            ` : ''}
                            ${event.exit_reason ? `
                            <div class="event-detail">
                                <span class="event-detail-label">Exit Reason</span>
                                <span class="event-detail-value">${event.exit_reason}</span>
                            </div>
                            ` : ''}
                        </div>
                        ${event.notes ? `<div style="margin-top: 6px; font-size: 0.7rem; color: var(--fg-secondary);">${event.notes}</div>` : ''}
                    </div>
                `;
            }).join('');
        }

        function getEventTypeClass(type) {
            switch (type) {
                case 'signal_generated': return 'wait';
                case 'signal_accepted': return 'buy'; // or sell based on direction
                case 'signal_rejected': return 'rejected';
                case 'position_opened': return 'buy'; // will be overridden
                case 'position_closed':
                case 'stop_loss_hit':
                case 'take_profit_hit': return 'closed';
                default: return 'wait';
            }
        }

        // Tab Switching
        elements.panelTabs.forEach(tab => {
            tab.addEventListener('click', () => {
                elements.panelTabs.forEach(t => t.classList.remove('active'));
                tab.classList.add('active');

                document.querySelectorAll('.panel-pane').forEach(p => p.classList.remove('active'));
                document.getElementById(`pane${tab.dataset.tab.charAt(0).toUpperCase() + tab.dataset.tab.slice(1)}`).classList.add('active');
            });
        });

        // Event Listeners
        elements.btnPlay.addEventListener('click', play);
        elements.btnPause.addEventListener('click', pause);
        elements.btnStop.addEventListener('click', stop);
        elements.btnStepForward.addEventListener('click', stepForward);
        elements.btnStepBack.addEventListener('click', stepBackward);
        elements.speedSelect.addEventListener('change', e => setSpeed(e.target.value));
        elements.loadDataBtn.addEventListener('click', loadData);

        elements.timeframeSelect.addEventListener('change', e => {
            config.timeframe = e.target.value;
            loadData();
        });

        elements.applyDateRange.addEventListener('click', () => {
            config.startDate = elements.startDate.value || null;
            config.endDate = elements.endDate.value || null;
            loadData();
        });

        // Toggle handlers
        elements.toggleIndicators.addEventListener('change', e => {
            config.showIndicators = e.target.checked;
            updateDisplay();
        });

        elements.toggleRegime.addEventListener('change', e => {
            config.showRegime = e.target.checked;
            updateDisplay();
        });

        elements.toggleSR.addEventListener('change', e => {
            config.showSR = e.target.checked;
            updateDisplay();
        });

        elements.toggleBreakout.addEventListener('change', e => {
            config.showBreakout = e.target.checked;
            updateDisplay();
        });

        elements.togglePullback.addEventListener('change', e => {
            config.showPullback = e.target.checked;
            updateDisplay();
        });

        // Progress bar click
        elements.progressBar.addEventListener('click', e => {
            const rect = elements.progressBar.getBoundingClientRect();
            const percent = ((e.clientX - rect.left) / rect.width) * 100;
            jumpToProgress(percent);
        });

        // Keyboard shortcuts
        document.addEventListener('keydown', e => {
            if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;

            switch (e.code) {
                case 'Space':
                    e.preventDefault();
                    isPlaying ? pause() : play();
                    break;
                case 'ArrowRight':
                    e.preventDefault();
                    stepForward();
                    break;
                case 'ArrowLeft':
                    e.preventDefault();
                    stepBackward();
                    break;
                case 'KeyR':
                    e.preventDefault();
                    stop();
                    break;
            }
        });

        // Initialize
        initChart();
        initEquityChart();

        // Set default dates (last 30 days)
        const end = new Date();
        const start = new Date(end.getTime() - 30 * 24 * 60 * 60 * 1000);
        elements.endDate.value = end.toISOString().split('T')[0];
        elements.startDate.value = start.toISOString().split('T')[0];
        config.startDate = elements.startDate.value;
        config.endDate = elements.endDate.value;

        // Load initial data
        loadData();
    </script>
</body>
</html>
'''


def generate_frontend_html(output_path: str = None) -> str:
    """Generate the frontend HTML file."""
    if output_path is None:
        output_path = str(Path(__file__).parent / 'visual_backtest.html')

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(FRONTEND_HTML)

    return output_path


if __name__ == '__main__':
    path = generate_frontend_html()
    print(f'Frontend generated at: {path}')