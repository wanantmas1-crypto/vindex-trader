// VINDEX AI TRADER — M15.23.2 Trading Terminal
// Chart rendering with TradingView Lightweight Charts connected to existing API

// --- Configuration ---
const CONFIG = {
    initialBalance: 100000.00,
    spread: 0.23,
    commission: 0.0,
    slippage: 0.05,
    totalCost: 0.28,
};

// --- State ---
let currentCandles = [];
let currentIndex = 0;
let playbackInterval = null;
let playbackSpeed = 50; // Default to 50x
let isPlaying = false;
let isPaused = true;
let candleDataLoaded = false;

// --- DOM Elements ---
const chartContainer = document.getElementById('chart-container');
const playBtn = document.getElementById('play-btn');
const pauseBtn = document.getElementById('pause-btn');
const stopBtn = document.getElementById('stop-btn');
const stepBtn = document.getElementById('step-btn');
const timeframeSelector = document.getElementById('timeframe-selector');
const speedSelector = document.getElementById('speed-selector');

// Performance elements
const perfStarting = document.getElementById('perf-starting');
const perfEquity = document.getElementById('perf-equity');
const perfNet = document.getElementById('perf-net');
const perfWinRate = document.getElementById('perf-win-rate');
const perfPf = document.getElementById('perf-pf');
const perfDD = document.getElementById('perf-dd');
const perfExpectancy = document.getElementById('perf-expectancy');
const perfCosts = document.getElementById('perf-costs');

// Decision elements
const decisionBadge = document.getElementById('decision-badge');
const strategyName = document.getElementById('strategy-name');
const confidenceScore = document.getElementById('confidence-score');
const entryPrice = document.getElementById('entry-price');
const slTp = document.getElementById('sl-tp');
const riskRw = document.getElementById('risk-rw');
const decisionExplain = document.getElementById('decision-explain');
const openPosition = document.getElementById('open-position');
const openPositionText = document.getElementById('open-position-text');
const floatingPl = document.getElementById('floating-pl');

// Decision log
const decisionLog = document.getElementById('decision-log');

// Chart
let chart = null;
let candlesSeries = null;
let emaSeries = null;
let regimeHighlight = null;

// --- API Helpers ---
async function apiFetch(path, init) {
    const response = await fetch(path, init);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

// --- Load Historical Data ---
async function loadHistoricalData(timeframe) {
    try {
        const data = await apiFetch(`/api/candles`);
        if (data.candles && data.candles.length > 0) {
            currentCandles = data.candles;
            renderChart(currentCandles);
        } else {
            // Empty state
            const emptyState = document.createElement('div');
            emptyState.className = 'empty-state';
            emptyState.innerHTML = '<h3>No historical data loaded</h3><p>Historical XAUUSD data has not been loaded yet. The visual backtester is in development mode.</p>';
            if (chartContainer) chartContainer.appendChild(emptyState);
        }
    } catch (error) {
        console.error('Error loading historical data:', error);
    }
}

function getChartThemeTokens() {
    const dark = (document.documentElement.getAttribute('data-theme') || 'dark') !== 'light';
    if (dark) {
        return {
            bg: '#0B0E11', text: '#848E9C', grid: '#1E2329', border: '#2B3139', cross: '#474D57',
            candle: { upColor: '#0ECB81', downColor: '#F6465D', wickUpColor: '#0ECB81', wickDownColor: '#F6465D', borderVisible: false },
            ema: { color: '#F0B90B', topColor: 'rgba(240,185,11,0.18)', bottomColor: 'rgba(240,185,11,0.0)' }
        };
    }
    return {
        bg: '#FFFFFF', text: '#707A8A', grid: '#EAECEF', border: '#EAECEF', cross: '#B7BDC6',
        candle: { upColor: '#03A66D', downColor: '#CF304A', wickUpColor: '#03A66D', wickDownColor: '#CF304A', borderVisible: false },
        ema: { color: '#C99400', topColor: 'rgba(201,148,0,0.12)', bottomColor: 'rgba(201,148,0,0.0)' }
    };
}

function applyChartTheme() {
    if (!chart) return;
    const t = getChartThemeTokens();
    try {
        chart.applyOptions({
            layout: { background: { type: 'solid', color: t.bg }, backgroundColor: t.bg, textColor: t.text },
            grid: { vertLines: { color: t.grid }, horzLines: { color: t.grid }, vertLine: { color: t.grid }, horzLine: { color: t.grid } },
            rightPriceScale: { borderColor: t.border },
            timeScale: { borderColor: t.border },
            crosshair: { vertLine: { color: t.cross }, horzLine: { color: t.cross } },
        });
        if (candlesSeries && candlesSeries.applyOptions) candlesSeries.applyOptions(t.candle);
        if (emaSeries && emaSeries.applyOptions) emaSeries.applyOptions(t.ema);
    } catch (e) { console.warn('applyChartTheme failed', e); }
}
window.applyChartTheme = applyChartTheme;
window.addEventListener('vindex-theme-changed', applyChartTheme);

// --- Initialize Chart ---
function initChart() {
    if (!window.LightweightCharts) {
        console.error('LightweightCharts not loaded');
        return;
    }
    if (!chartContainer) chartContainer = document.getElementById('chart-container');
    if (!chartContainer) { console.error('Chart container not found'); return; }
    if (chart && typeof chart.remove === 'function') {
        try { chart.remove(); } catch(e) { /* ignore */ }
        chart = null; candlesSeries = null; emaSeries = null;
    }
    chartContainer.innerHTML = '';
    const t = getChartThemeTokens();
    const width = Math.max(300, chartContainer.clientWidth || chartContainer.getBoundingClientRect().width || 300);
    const height = Math.max(300, chartContainer.clientHeight || 420);

    const create = window.LightweightCharts.createChart || (window.LightweightCharts.Chart ? (el, opts) => new window.LightweightCharts.Chart(el, opts) : null);
    if (!create) { console.error('LightweightCharts.createChart unavailable'); return; }
    chart = create(chartContainer, {
        width,
        height,
        layout: { background: { type: 'solid', color: t.bg }, textColor: t.text },
        grid: { vertLines: { color: t.grid }, horzLines: { color: t.grid } },
        timeScale: { timeVisible: true, secondsVisible: false, borderColor: t.border },
        rightPriceScale: { borderColor: t.border },
        crosshair: { vertLine: { color: t.cross }, horzLine: { color: t.cross } },
    });

    const addCandle = chart.addCandlestickSeries ? chart.addCandlestickSeries.bind(chart) : (chart.addCandleSeries ? chart.addCandleSeries.bind(chart) : null);
    if (addCandle) {
        candlesSeries = addCandle({
            upColor: t.candle.upColor,
            downColor: t.candle.downColor,
            wickUpColor: t.candle.wickUpColor,
            wickDownColor: t.candle.wickDownColor,
            borderVisible: false,
            priceFormat: { type: 'price', precision: 2, minMove: 0.01 },
        });
    } else {
        console.error('No candlestick series API found');
    }

    if (chart.addAreaSeries) {
        emaSeries = chart.addAreaSeries({
            lineColor: t.ema.color,
            topColor: t.ema.topColor,
            bottomColor: t.ema.bottomColor,
            lineWidth: 2,
            priceFormat: { type: 'price', precision: 2, minMove: 0.01 },
        });
    }
    window.chart = chart;
    window.candlesSeries = candlesSeries;
    applyChartTheme();

    if (typeof ResizeObserver !== 'undefined') {
        try {
            const ro = new ResizeObserver(() => {
                if (!chart || !chartContainer) return;
                const w = Math.max(200, chartContainer.clientWidth || 0);
                const h = Math.max(260, chartContainer.clientHeight || 420);
                if (w && h && chart.applyOptions) chart.applyOptions({ width: w, height: h });
                if (chart.timeScale && chart.timeScale().fitContent) { /* keep view */ }
            });
            ro.observe(chartContainer);
            window.__chartResizeObserver = ro;
        } catch(e) { console.warn('ResizeObserver failed', e); }
    }
}

// --- Render Chart ---
function renderChart(candles) {
    if (!chart || !candlesSeries) return;

    currentCandles = candles;
    currentIndex = Math.min(currentIndex, candles.length - 1);

    const visibleCandles = candles.slice(0, currentIndex + 1);

    if (visibleCandles.length < 2) {
        candleSeries.setData(visibleCandles);
        emaSeries.setData([]);
        return;
    }

    // Set candle data
    candlesSeries.setData(visibleCandles);

    // EMA overlay removed per UI cleanup request.
}

// --- Calculate EMA ---
function calculateEMA(prices, period) {
    const ema = [];
    let sum = 0;
    for (let i = 0; i < prices.length; i++) {
        if (i < period - 1) {
            ema.push(null);
        } else if (i === period - 1) {
            sum = prices.slice(0, i + 1).reduce((a, b) => a + b, 0);
            ema.push(sum / period);
        } else {
            const k = 2 / (period + 1);
            ema[i] = prices[i] * k + ema[i-1] * (1 - k);
        }
    }
    return ema;
}

// --- Playback Controls ---
async function togglePlay() {
    if (isPlaying) {
        pausePlay();
    } else {
        playPlay();
    }
}

async function playPlay() {
    if (currentCandles.length < 2) return;
    
    isPlaying = true;
    isPaused = false;
    updatePlaybackState();

    // Fetch next decision
    await fetchDecision(currentIndex);
    await fetchPerformance();

    const delay = 1000 / playbackSpeed * 0.5; // Half-second at 1x for reasonable speed

    playbackInterval = setInterval(async () => {
        if (currentIndex < currentCandles.length - 1) {
            currentIndex++;
            renderChart(currentCandles);
            await fetchDecision(currentIndex);
            await fetchPerformance();
        } else {
            pausePlay();
        }
    }, delay);
}

function pausePlay() {
    isPlaying = false;
    isPaused = true;
    updatePlaybackState();

    if (playbackInterval) {
        clearInterval(playbackInterval);
        playbackInterval = null;
    }
}

async function stopPlay() {
    pausePlay();
    currentIndex = 0;
    if (chart && candlesSeries) {
        renderChart(currentCandles);
    }
    await fetchDecision(0);
    await fetchPerformance();
    setStatus('stopped');
}

async function stepForward() {
    if (isPlaying) {
        pausePlay();
    }
    if (currentIndex < currentCandles.length - 1) {
        currentIndex++;
        renderChart(currentCandles);
        await fetchDecision(currentIndex);
        await fetchPerformance();
    }
}

function setStatus(status) {
    const pill = document.getElementById('status-pill');
    if (!pill) return;
    pill.textContent = status.toUpperCase();
    pill.className = `status-pill ${status}`;
}

function updatePlaybackState() {
    const playBtn = document.getElementById('play-btn');
    const pauseBtn = document.getElementById('pause-btn');
    const stopBtn = document.getElementById('stop-btn');
    const stepBtn = document.getElementById('step-btn');

    playBtn.disabled = isPlaying;
    pauseBtn.disabled = !isPlaying;
    stopBtn.disabled = isPlaying;
    stepBtn.disabled = isPlaying;
}

// --- API: Fetch Decision ---
async function fetchDecision(index) {
    try {
        const data = await apiFetch(`/api/decision?index=${index}`);
        updateDecisionUI(data);
    } catch (error) {
        console.error('Error fetching decision:', error);
        showError('Failed to fetch decision: ' + error.message);
    }
}

// --- Update Decision UI ---
function updateDecisionUI(data) {
    if (!data) return;

    const decision = data.decision || 'WAIT';
    const hypothesis = data.hypothesis || {};
    const rationale = data.rationale || 'No rationale available';

    // Decision badge
    decisionBadge.textContent = decision;
    decisionBadge.className = `decision-badge ${decision.toLowerCase()}`;

    // Strategy name
    strategyName.textContent = hypothesis.strategy_name || '—';

    // Confidence
    const confidence = hypothesis.confidence !== undefined ? hypothesis.confidence : 0;
    confidenceScore.textContent = confidence > 0 ? `${confidence.toFixed(0)}%` : '—';

    // Entry price
    const entry = hypothesis.entry_price !== undefined ? hypothesis.entry_price : null;
    entryPrice.textContent = entry ? `$${entry.toFixed(2)}` : '—';

    // SL and TP
    const sl = hypothesis.stop_loss;
    const tp = hypothesis.target_price;
    if (sl && tp) {
        slTp.innerHTML = `<span>SL: $${sl.toFixed(2)}</span><span>TP: $${tp.toFixed(2)}</span>`;
    } else {
        slTp.innerHTML = '<span>SL: —</span><span>TP: —</span>';
    }

    // Risk/Reward ratio
    if (entry && sl && tp) {
        const risk = Math.abs(entry - sl);
        const reward = Math.abs(tp - entry);
        if (risk > 0 && reward > 0) {
            riskRw.textContent = `R/R: ${(reward / risk).toFixed(1)}`;
        } else {
            riskRw.textContent = 'R/R: —';
        }
    } else {
        riskRw.textContent = 'R/R: —';
    }

    // Decision explanation
    decisionExplain.textContent = rationale;

    // Open position
    updateOpenPositionUI(data);
}

// --- API: Fetch Performance ---
async function fetchPerformance() {
    try {
        const data = await apiFetch(`/api/performance`);
        updatePerformanceUI(data);
    } catch (error) {
        console.error('Error fetching performance:', error);
    }
}

// --- Update Performance UI ---
function updatePerformanceUI(data) {
    const startingBalance = data.starting_balance !== undefined ? data.starting_balance : 100000;
    const equity = data.current_equity !== undefined ? data.current_equity : startingBalance;
    const netPnl = data.total_pnl !== undefined ? data.total_pnl : 0;
    const winRate = data.win_rate !== undefined ? data.win_rate : null;
    const profitFactor = data.profit_factor !== undefined ? data.profit_factor : null;
    const maxDD = data.max_drawdown_pct !== undefined ? data.max_drawdown_pct : 0;
    const costs = data.total_costs !== undefined ? data.total_costs : 0;
    const expectancy = data.expectancy !== undefined ? data.expectancy : null;
    const completedTrades = data.completed_trades !== undefined ? data.completed_trades : 0;

    // Starting balance
    perfStarting.textContent = `$${startingBalance.toFixed(2)}`;

    // Current equity
    perfEquity.textContent = `$${equity.toFixed(2)}`;
    perfEquity.className = 'perf-value ' + (equity >= startingBalance ? 'positive' : 'negative');

    // Net P/L
    perfNet.textContent = `$${netPnl.toFixed(2)}`;
    perfNet.className = 'perf-value ' + (netPnl >= 0 ? 'positive' : 'negative');

    // Win rate - display N/A when 0 trades
    perfWinRate.textContent = completedTrades > 0 ? `${(winRate * 100).toFixed(1)}%` : 'N/A';

    // Profit factor - N/A when 0 trades
    perfPf.textContent = completedTrades > 0 ? (profitFactor !== null ? profitFactor.toFixed(2) : 'N/A') : 'N/A';

    // Max drawdown
    perfDD.textContent = `$${(maxDD * startingBalance / 100).toFixed(2)}`;
    perfDD.className = maxDD > 0 ? 'perf-value warning' : 'perf-value';

    // Expectancy - N/A when 0 trades
    perfExpectancy.textContent = completedTrades > 0 ? (expectancy !== null ? `$${expectancy.toFixed(2)}` : 'N/A') : 'N/A';

    // Total costs
    perfCosts.textContent = `$${costs.toFixed(2)}`;
}

// --- Update Open Position UI ---
function updateOpenPositionUI(data) {
    if (!data.open || !data.position) {
        openPosition.style.display = 'none';
        return;
    }

    openPosition.style.display = 'block';
    openPositionText.textContent = `Open ${data.position.direction} position`;

    const floatingPnl = data.position.unrealized_pnl || 0;
    floatingPl.textContent = `Floating P/L: $${floatingPnl.toFixed(2)}`;
    floatingPl.className = `floating-pl ${floatingPnl >= 0 ? 'positive' : 'negative'}`;
}

// --- Show Error ---
function showError(message) {
    const explain = document.getElementById('decision-explain');
    if (explain) {
        explain.textContent = message;
    }
}

// --- Event Handlers ---
if (playBtn) playBtn.addEventListener('click', togglePlay);
if (pauseBtn) pauseBtn.addEventListener('click', pausePlay);
if (stopBtn) stopBtn.addEventListener('click', stopPlay);
if (stepBtn) stepBtn.addEventListener('click', stepForward);

if (timeframeSelector) timeframeSelector.addEventListener('change', async () => {
    const newTimeframe = timeframeSelector.value;
    // Re-fetch candles for new timeframe
    await loadHistoricalData(newTimeframe);
    await fetchDecision(currentIndex);
    await fetchPerformance();
    setStatus('idle');
});

if (speedSelector) speedSelector.addEventListener('change', () => {
    playbackSpeed = parseInt(speedSelector.value);
    setStatus('idle');
});

// --- Initialize on load (visual backtest page only; main dashboard is owned by dashboard.js) ---
window.addEventListener('load', async () => {
    if (document.getElementById('summary-grid') || window.__VINDEX_DASHBOARD_PAGE__) {
        console.log('chart.js: main dashboard detected, skipping backtest auto-init');
        return;
    }
    console.log('Initializing Vindex Trader Visual Backtester...');
    initChart();
    await loadHistoricalData('M15');
    await fetchDecision(0);
    await fetchPerformance();
    setStatus('idle');
});

console.log('Vindex Trader chart.js loaded');
