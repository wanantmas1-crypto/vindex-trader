// VINDEX AI TRADER — M15.25.4 — LIVE DATA AND CHART RECOVERY
// Dashboard with real MT5 data and visible charts

console.log('dashboard.js loaded - v4');

// --- Global State ---
let accountInterval = null;
let positionsInterval = null;
let chartPollInterval = null;
let healthPollInterval = null;
let performancePollInterval = null;
let journalsPollInterval = null;
let lastAccountEquity = null;
let lastAccountBalance = null;
let currentTimeframe = localStorage.getItem('vindex_timeframe') || 'M15';

// --- DOM Elements ---
const accountBalance = document.getElementById('account-balance');
const accountEquity = document.getElementById('account-equity');
const accountFloatingPl = document.getElementById('account-floating-pl');
const accountUsedMargin = document.getElementById('account-used-margin');
const accountFreeMargin = document.getElementById('account-free-margin');
const accountMarginLevel = document.getElementById('account-margin-level');
const accountNumber = document.getElementById('account-number');
const accountCurrency = document.getElementById('account-currency');
const accountEquityDelta = document.getElementById('account-equity-delta');
const accountLeverage = document.getElementById('account-leverage');
const mt5SymbolsList = document.getElementById('mt5-symbols-list');
const mt5SymbolsCount = document.getElementById('mt5-symbols-count');

const candleOpen = document.getElementById('candle-open');
const candleHigh = document.getElementById('candle-high');
const candleLow = document.getElementById('candle-low');
const candleClose = document.getElementById('candle-close');
const candleTime = document.getElementById('candle-time') || document.getElementById('candle-timestamp');

const chartContainer = document.getElementById('chart-container');
const chartSymbolTitle = document.getElementById('chart-symbol-title');
const openPositionsList = document.getElementById('open-positions-list');
const openPositionsCount = document.getElementById('open-positions-count');
const regimeText = document.getElementById('regime-text');
const decisionBadge = document.getElementById('decision-badge');

const perfTotalTrades = document.getElementById('perf-total-trades');
const perfWinningTrades = document.getElementById('perf-winning-trades');
const perfLosingTrades = document.getElementById('perf-losing-trades');
const perfBreakEven = document.getElementById('perf-break-even');
const perfOpenTrades = document.getElementById('perf-open-trades');
const perfTotalVolume = document.getElementById('perf-total-volume');
const perfWinRate = document.getElementById('perf-win-rate');
const perfGrossProfit = document.getElementById('perf-gross-profit');
const perfGrossLoss = document.getElementById('perf-gross-loss');
const perfNetProfit = document.getElementById('perf-net-profit');
const perfProfitFactor = document.getElementById('perf-profit-factor');
const perfMaxDrawdown = document.getElementById('perf-max-drawdown');

const healthGrid = document.getElementById('health-grid');
const tradeHistoryBody = document.getElementById('trade-history-body');
const decisionJournalBody = document.getElementById('decision-journal-body');
const tradeTrialsBody = document.getElementById('trade-trials-body');
const tradeTrialsCount = document.getElementById('trade-trials-count');
const executionJournalBody = document.getElementById('execution-journal-body');
const systemLog = document.getElementById('system-log');

const statusDot = document.getElementById('status-dot');
const statusText = document.getElementById('status-text');
const tradingMode = document.getElementById('trading-mode');
const apiStatus = document.getElementById('api-status');

// --- Chart Variables ---
let lwcChart = null;
let candlesSeries = null;
let emaSeries = null;
let volumeSeries = null;
let chartUserZoomed = false;
let analysisLines = [];
let analysisMarkers = [];
let analysisSeries = [];
let analysisActive = false;
let chartInitialFitDone = false;

// --- Runtime config / remote engine connection ---
function vindexRuntimeConfig() {
    const apiBase = String(window.VINDEX_API_BASE_URL || '').trim().replace(/\/$/, '');
    const wsUrl = String(window.VINDEX_WS_URL || '').trim();
    const environment = String(window.VINDEX_ENVIRONMENT || '').trim().toLowerCase();
    const host = (location.hostname || '').toLowerCase();
    const isLocalHost = host === 'localhost' || host === '127.0.0.1' || host === '::1' || host === '';
    const explicitRemote = !!(apiBase || wsUrl);
    const isRemoteDeployment = !isLocalHost && (environment === 'production' || environment === 'preview' || environment === 'staging' || !isLocalHost);
    const readOnlyRemote = String(window.VINDEX_READ_ONLY_REMOTE || '').toLowerCase() === 'true' || explicitRemote || (!isLocalHost);
    return { apiBase, wsUrl, environment, isLocalHost, explicitRemote, isRemoteDeployment, readOnlyRemote };
}

function vindexApiUrl(endpoint) {
    const ep = String(endpoint || '');
    if (/^https?:\/\//i.test(ep)) return ep;
    const { apiBase } = vindexRuntimeConfig();
    if (!apiBase) return ep;
    if (!ep.startsWith('/')) return apiBase + '/' + ep;
    return apiBase + ep;
}

window.vindexApiUrl = vindexApiUrl;
window.vindexRuntimeConfig = vindexRuntimeConfig;

// --- Remote connect UI (no DevTools/manual sessionStorage required) ---
function showRemoteConnectPrompt() {
  const cfg = (typeof vindexRuntimeConfig === 'function') ? vindexRuntimeConfig() : {};
  if (cfg.isLocalHost) return;
  if (document.getElementById('remote-connect-panel')) return;
  const panel = document.createElement('div');
  panel.id = 'remote-connect-panel';
  panel.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:99999;background:#111827;color:#e5e7eb;padding:14px 16px;border:1px solid #374151;border-radius:10px;max-width:360px;box-shadow:0 8px 24px rgba(0,0,0,.35);font:13px/1.4 system-ui';
  panel.innerHTML = '<div style="font-weight:700;margin-bottom:6px">Connect to Vindex Engine</div><div style="font-size:12px;color:#9ca3af;margin-bottom:8px">Enter the remote access token stored on your Windows PC.</div><input id="remote-connect-token" type="password" placeholder="Remote access token" style="width:100%;padding:8px;border-radius:6px;border:1px solid #4b5563;background:#0b1220;color:#fff;margin-bottom:8px"/><div style="display:flex;gap:8px"><button id="remote-connect-btn" style="padding:8px 10px;border-radius:6px;border:0;background:#10b981;color:#062016;font-weight:700;cursor:pointer">Connect</button><button id="remote-connect-cancel" style="padding:8px 10px;border-radius:6px;border:1px solid #4b5563;background:transparent;color:#e5e7eb;cursor:pointer">Close</button></div><div id="remote-connect-msg" style="margin-top:8px;font-size:12px;color:#9ca3af"></div>';
  document.body.appendChild(panel);
  panel.querySelector('#remote-connect-cancel').onclick = () => panel.remove();
  panel.querySelector('#remote-connect-btn').onclick = async () => {
    const token = (panel.querySelector('#remote-connect-token').value || '').trim();
    const msg = panel.querySelector('#remote-connect-msg');
    if (!token) { msg.textContent = 'Token required.'; return; }
    msg.textContent = 'Connecting...';
    try {
      const res = await fetch(vindexApiUrl('/api/remote/session'), { method: 'GET', headers: { 'Authorization': 'Bearer ' + token, 'ngrok-skip-browser-warning': '1' }, credentials: 'include' });
      if (!res.ok) { msg.textContent = 'Authentication failed.'; return; }
      let data = {};
      try { data = await res.json(); } catch(e) {}
      try {
        // Store short-lived session token only (never the permanent token).
        if (data && data.session_token) sessionStorage.setItem('vindex_remote_session', String(data.session_token));
        sessionStorage.removeItem('vindex_remote_token');
      } catch(e) {}
      msg.textContent = 'Connected. Reloading...';
      setTimeout(() => location.reload(), 400);
    } catch (e) {
      msg.textContent = 'Connection failed. Check engine/tunnel.';
    }
  };
}
window.showRemoteConnectPrompt = showRemoteConnectPrompt;

async function remoteLogout() {
  try { await fetch(vindexApiUrl('/api/remote/logout'), { method: 'GET', credentials: 'include', headers: { 'ngrok-skip-browser-warning': '1' } }); } catch(e) {}
  try { sessionStorage.removeItem('vindex_remote_token'); sessionStorage.removeItem('vindex_remote_session'); } catch(e) {}
  location.reload();
}
window.remoteLogout = remoteLogout;

// --- API Helper ---
async function apiFetch(endpoint, options = {}) {
    const method = (options.method || 'GET').toUpperCase();
    const maxAttempts = method === 'GET' ? 2 : 1;
    let lastErr = null;
    for (let attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            const opts = Object.assign({}, options);
            const headers = new Headers(opts.headers || {});
            try {
                const remoteSession = sessionStorage.getItem('vindex_remote_session') || sessionStorage.getItem('vindex_remote_token') || '';
                if (remoteSession && !headers.has('Authorization')) headers.set('Authorization', 'Bearer ' + remoteSession);
            } catch (e) {}
            // ngrok free tier browser warning bypass for API calls
            if (!headers.has('ngrok-skip-browser-warning')) headers.set('ngrok-skip-browser-warning', '1');
            opts.headers = headers;
            opts.credentials = opts.credentials || 'include';
            const response = await fetch(vindexApiUrl(endpoint), opts);
            if (!response.ok) {
                let msg = `API error: ${response.status}`;
                try { const e = await response.json(); if (e && e.error) msg = e.error; } catch {}
                const err = new Error(msg);
                err.status = response.status;
                if (response.status === 401) showRemoteConnectPrompt();
                throw err;
            }
            return response.json();
        } catch (e) {
            lastErr = e;
            const transient = !e.status && attempt < maxAttempts; // network/connection error, not HTTP status
            if (transient) {
                await new Promise(r => setTimeout(r, 400 * attempt));
                continue;
            }
            throw e;
        }
    }
    throw lastErr || new Error('API error');
}
window.apiFetch = apiFetch;

// --- Format Helpers ---
function formatCurrency(value, currency = 'USD') {
    if (value === null || value === undefined || value === '') return '—';
    if (typeof value !== 'number') return value;
    return value.toLocaleString('en-US', { style: 'currency', currency });
}

function formatNumber(value, decimals = 2) {
    if (value === null || value === undefined || value === '') return '—';
    if (typeof value !== 'number') return value;
    return value.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}

function formatPercent(value, decimals = 1) {
    if (value === null || value === undefined || value === '') return '—';
    if (typeof value !== 'number') return value;
    if (value > 0) return `+${value.toFixed(decimals)}%`;
    return `${value.toFixed(decimals)}%`;
}

function formatTime(isoString) {
    if (!isoString) return '—';
    try {
        const dt = new Date(isoString);
        return dt.toLocaleString('en-US', { year: 'numeric', month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit' });
    } catch {
        return isoString;
    }
}

// --- Init on DOM Ready ---
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initDashboard);
} else {
    initDashboard();
}

function initDashboard() {
    console.log('Initializing dashboard...');
    const tfSel = document.getElementById('timeframe-selector');
    if (tfSel) { tfSel.value = currentTimeframe; tfSel.addEventListener('change', ()=>{ 
        const prevMode = _analysisMode || localStorage.getItem('vindex_chart_analysis_mode');
        currentTimeframe = tfSel.value; 
        try{localStorage.setItem('vindex_timeframe', currentTimeframe);}catch(e){} 
        chartInitialFitDone = false; chartUserZoomed = false; 
        clearChartAnalysis(); analysisActive=false; _analysisMode=null; _lastAnalysis=null; 
        const ab=document.getElementById('chart-analyze-btn'); if(ab) ab.textContent='Analyze'; 
        const eb=document.getElementById('chart-entries-btn'); if(eb) eb.textContent='Entries'; 
        fetchMarketData(); 
        if (prevMode === 'full' || prevMode === 'entries') { setTimeout(()=>runChartAnalysis(prevMode), 1200); }
    }); }
    
    // Set up polling
    startAccountPolling();
    startChartPolling();
    startHealthPolling();
    startPerformancePolling();
    startJournalPolling();
    
    // Initial data fetch
    fetchAccount();
    fetchPositions();
    initChart();
    fetchMarketData();
    fetchSystemHealth();
    fetchPerformance();
    fetchTrades();
    fetchDecisions();
    fetchTradeTrials();
    fetchExecutions();
    fetchSystemLog();
    fetchMt5Symbols();
    fetchSessionIntelligence();
    fetchProvenance();
    setInterval(fetchSessionIntelligence, 30000);
    setInterval(fetchProvenance, 10000);

    // Restore analysis mode after refresh
    setTimeout(async () => {
        try {
            const mode = localStorage.getItem('vindex_chart_analysis_mode');
            if (mode && (mode === 'full' || mode === 'entries') && !analysisActive) {
                await runChartAnalysis(mode);
            }
        } catch(e) { console.error('restore analysis failed', e); }
    }, 2500);
    
    console.log('Dashboard initialized');
}

// --- Account Data ---
async function fetchAccount() {
    try {
        const data = await apiFetch('/api/account');
        if (!data.success || !data.data) {
            showError('Account data unavailable');
            return;
        }
        const acc = data.data;
        const currency = acc.account_currency || acc.currency || 'USD';
        
        // Update all display elements
        updateAccountDisplay(acc, currency);
        
        // Update status
        const connected = (data.status !== 'DISCONNECTED' && data.status !== 'ERROR' && data.success !== false);
        updateStatus(connected, acc.account_type || acc.account_type, data.last_update || data.timestamp);
        
        // Log
        console.log(`Account: Balance=$${acc.balance}, Equity=$${acc.equity}, Connected=${acc.is_connected}`);
        
    } catch (error) {
        console.error('fetchAccount error:', error);
        showError('Account: ' + error.message);
        updateStatus(false, 'ERROR', null);
    }
}

function updateAccountDisplay(acc, currency) {
    try {
        console.log('Updating account display:', {
            balance: acc.balance,
            equity: acc.equity,
            account_number: acc.account_number,
            account_type: acc.account_type,
            currency: currency,
        });
        
        function setText(el, value) {
            if (!el) return;
            const v = value == null ? '' : String(value);
            if (el.textContent !== v) el.textContent = v;
        }
        function setCls(el, cls) { if (el && el.className !== cls) el.className = cls; }
        
        // Update balance
        setText(accountBalance, formatCurrency(acc.balance, currency));
        setText(accountEquity, formatCurrency(acc.equity, currency));
        setText(accountCurrency, currency);
        
        // Update floating P/L
        const float = acc.floating_pl || 0;
        setText(accountFloatingPl, formatCurrency(float, currency));
        setCls(accountFloatingPl, float > 0 ? 'positive' : float < 0 ? 'negative' : '');
        
        // Update margin
        setText(accountUsedMargin, formatCurrency(acc.used_margin || 0, currency));
        setText(accountFreeMargin, formatCurrency(acc.free_margin || 0, currency));
        setCls(accountFreeMargin, acc.free_margin > 1000 ? 'positive' : '');
        
        // Update margin level
        setText(accountMarginLevel, formatNumber(acc.margin_level_pct || 0, 1) + '%');
        
                // Stage 3 cache
        _lastAccount = Object.assign({}, _lastAccount||{}, acc, {currency});
        _advMarkUpdated();
        renderTradeStateCards(_lastPositions||[]);

        // Update account number and leverage
        setText(accountNumber, acc.account_number || acc.login || '—');
        if (accountLeverage) {
            const lev = acc.leverage || acc.margin_leverage || 0;
            setText(accountLeverage, lev ? `1:${lev}` : '—');
        }
        
        // Update equity delta if changed
        if (lastAccountEquity !== null && lastAccountEquity !== acc.equity) {
            const delta = acc.equity - lastAccountEquity;
            setText(accountEquityDelta, formatCurrency(delta, currency));
            setCls(accountEquityDelta, delta > 0 ? 'positive' : delta < 0 ? 'negative' : '');
        }
        lastAccountEquity = acc.equity;
        lastAccountBalance = acc.balance;
        
    } catch(e) {
        console.error('updateAccountDisplay error:', e);
    }
}

function updateStatus(isConnected, accountType, timestamp) {
    if (statusDot) statusDot.classList.toggle('online', isConnected);
    const st = isConnected ? 'Live' : 'Disconnected';
    if (statusText && statusText.textContent !== st) statusText.textContent = st;
    if (tradingMode) {
        const at = accountType || 'UNKNOWN';
        if (tradingMode.textContent !== at) tradingMode.textContent = at;
        tradingMode.classList.toggle('demo', accountType === 'DEMO');
    }
    // API responded with real account data
    lastApiOkAt = Date.now();
    // Do not override WS connection state label here; WS state machine owns statusText/apiStatus.
    const errorEl = document.getElementById('header-ws-error');
    if (errorEl && connectionState === 'CONNECTED') { errorEl.style.display = 'none'; errorEl.textContent = ''; }
}

function showError(msg) {
    console.error('Dashboard error:', msg);
    const m = String(msg || '');
    if (m.includes('unauthorized') || m.includes('401')) {
        setConnectionUiState('AUTHENTICATION_FAILED', 'Remote authentication required');
        return;
    }
    if (m.includes('rate_limited') || m.includes('429')) {
        const errorEl = document.getElementById('header-ws-error');
        if (errorEl) { errorEl.style.display = 'inline-block'; errorEl.textContent = 'Rate limited - retrying'; }
        return;
    }
    // Keep WS state machine as primary indicator; only show error when not connected.
    if (connectionState !== 'CONNECTED' && statusText) statusText.textContent = m;
}

// --- Positions Data ---
async function fetchPositions() {
    try {
        const data = await apiFetch('/api/positions');
        if (!data.success) throw new Error(data.error || 'No data');
        updatePositionsDisplay(data.positions || []);
    } catch (error) {
        console.error('fetchPositions error:', error);
        if (openPositionsList && _lastPositionsKey !== '__err__') {
            _lastPositionsKey = '__err__';
            openPositionsList.innerHTML = '<div class="empty-state"><p>Positions unavailable</p></div>';
        }
    }
}

// --- Chart Initialization and Rendering ---
function initChart() {
    try {
        if (!window.LightweightCharts) {
            console.error('LightweightCharts not available');
            if (chartContainer) {
                chartContainer.innerHTML = '<div class="empty-state"><h3>Chart Library Loading...</h3><p>Please wait a moment</p></div>';
            }
            return;
        }
        
        console.log('Initializing LightweightCharts...');
        
        // Clear existing chart container
        if (chartContainer) chartContainer.innerHTML = '';
        
        const _isDark = (document.documentElement.getAttribute('data-theme') || 'dark') !== 'light';
        const _ct = _isDark
          ? {bg:'#0B0E11',text:'#848E9C',grid:'#1E2329',border:'#2B3139',cross:'#474D57',crossLbl:'#2B3139'}
          : {bg:'#FFFFFF',text:'#707A8A',grid:'#EAECEF',border:'#EAECEF',cross:'#B7BDC6',crossLbl:'#F5F5F5'};
        lwcChart = LightweightCharts.createChart(chartContainer, {
            width: Math.max(300, chartContainer.clientWidth || 300),
            height: Math.max(320, chartContainer.clientHeight || 420),
            layout: {
                background: { type: 'solid', color: _ct.bg },
                textColor: _ct.text,
                fontSize: 12,
            },
            grid: {
                vertLines: { color: _ct.grid },
                horzLines: { color: _ct.grid },
            },
            crosshair: {
                mode: 0,
                vertLine: { color: _ct.cross, width: 1, style: 2, labelBackgroundColor: _ct.crossLbl },
                horzLine: { color: _ct.cross, width: 1, style: 2, labelBackgroundColor: _ct.crossLbl },
            },
            rightPriceScale: {
                borderColor: _ct.border,
                scaleMargins: { top: 0.08, bottom: 0.22 },
            },
            timeScale: {
                borderColor: _ct.border,
                timeVisible: true,
                secondsVisible: true,
                rightOffset: 5,
                barSpacing: 6,
                minBarSpacing: 1,
                fixLeftEdge: false,
                fixRightEdge: false,
                tickMarkFormatter: (time, tickMarkType) => {
                    const d = new Date((typeof time === 'number' ? time : (time?.timestamp ?? 0)) * 1000);
                    if (isNaN(d.getTime())) return String(time);
                    const hh = String(d.getHours()).padStart(2,'0');
                    const mm = String(d.getMinutes()).padStart(2,'0');
                    const ss = String(d.getSeconds()).padStart(2,'0');
                    const dd = String(d.getDate()).padStart(2,'0');
                    const mo = String(d.getMonth()+1).padStart(2,'0');
                    // 0=Year,1=Month,2=DayOfMonth,3=Time (v4 TickMarkType)
                    if (tickMarkType === 3) return `${hh}:${mm}:${ss}`;
                    if (tickMarkType === 2) return `${dd}/${mo}`;
                    if (tickMarkType === 1) return `${mo}/${d.getFullYear()}`;
                    return String(d.getFullYear());
                },
            },
            handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: true },
            handleScale: { axisPressedMouseMove: true, mouseWheel: true, pinch: true },
        });

        candlesSeries = lwcChart.addCandlestickSeries({
            upColor: '#0ECB81',
            downColor: '#F6465D',
            borderUpColor: '#0ECB81',
            borderDownColor: '#F6465D',
            wickUpColor: '#0ECB81',
            wickDownColor: '#F6465D',
            borderVisible: true,
            priceFormat: { type: 'price', precision: 2, minMove: 0.01 },
        });

        volumeSeries = lwcChart.addHistogramSeries({
            priceFormat: { type: 'volume' },
            priceScaleId: '',
        });
        volumeSeries.priceScale().applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });

        emaSeries = null;
        console.log('LightweightCharts initialized successfully');
        console.log(`lwcChart: ${!!lwcChart}, candlesSeries: ${!!candlesSeries}`);
        window.lwcChart = lwcChart;
        window.candlesSeries = candlesSeries;
        window.applyChartTheme = function() {
            if (!lwcChart) return;
            const dark = (document.documentElement.getAttribute('data-theme') || 'dark') !== 'light';
            const ct = dark
              ? {bg:'#0B0E11',text:'#848E9C',grid:'#1E2329',border:'#2B3139',cross:'#474D57',crossLbl:'#2B3139'}
              : {bg:'#FFFFFF',text:'#707A8A',grid:'#EAECEF',border:'#EAECEF',cross:'#B7BDC6',crossLbl:'#F5F5F5'};
            try {
                lwcChart.applyOptions({
                    layout:{background:{type:'solid',color:ct.bg}, textColor:ct.text},
                    grid:{vertLines:{color:ct.grid},horzLines:{color:ct.grid}},
                    rightPriceScale:{borderColor:ct.border},
                    timeScale:{borderColor:ct.border},
                    crosshair:{vertLine:{color:ct.cross,labelBackgroundColor:ct.crossLbl}, horzLine:{color:ct.cross,labelBackgroundColor:ct.crossLbl}}
                });
            } catch(e) { console.warn('applyChartTheme failed', e); }
        };
        window.addEventListener('vindex-theme-changed', () => { try { window.applyChartTheme(); } catch(e){} });
        chartUserZoomed = false; chartInitialFitDone = false;
        analysisLines = []; analysisMarkers = []; analysisActive = false; _analysisMode=null; _lastAnalysis=null;
        const ab=document.getElementById('chart-analyze-btn'); if(ab) ab.textContent='Analyze';
        const eb=document.getElementById('chart-entries-btn'); if(eb) eb.textContent='Entries';
        const zoomInBtn=document.getElementById('chart-zoom-in');
        const zoomOutBtn=document.getElementById('chart-zoom-out');
        const fsBtn=document.getElementById('chart-fullscreen');
        const applyZoom=(factor)=>{ if(!lwcChart) return; const ts=lwcChart.timeScale(); const r=ts.getVisibleLogicalRange(); if(!r) return; const span=r.to-r.from; const mid=(r.from+r.to)/2; const newSpan=Math.max(10, span*factor); ts.setVisibleLogicalRange({from:mid-newSpan/2,to:mid+newSpan/2}); chartUserZoomed=true; };
        if(zoomInBtn) zoomInBtn.onclick=()=>applyZoom(0.8);
        if(zoomOutBtn) zoomOutBtn.onclick=()=>applyZoom(1.25);
        if(fsBtn) fsBtn.onclick=()=>{ const el=document.querySelector('.chart-panel'); if(!el) return; if(!document.fullscreenElement) el.requestFullscreen?.(); else document.exitFullscreen?.(); };
        const analyzeBtn=document.getElementById('chart-analyze-btn');
        if(analyzeBtn) analyzeBtn.onclick=()=>runChartAnalysis('full');
        const entriesBtn=document.getElementById('chart-entries-btn');
        if(entriesBtn) entriesBtn.onclick=()=>runChartAnalysis('entries');
        const validateBtn=document.getElementById('chart-validate-btn');
        if(validateBtn) validateBtn.onclick=()=>validateChartEntry();
        // Manual risk checker removed from UI.
        if(chartContainer){ chartContainer.addEventListener('wheel',()=>{chartUserZoomed=true;},{passive:true}); chartContainer.addEventListener('mousedown',()=>{chartUserZoomed=true;}); chartContainer.addEventListener('touchstart',()=>{chartUserZoomed=true;},{passive:true}); chartContainer.addEventListener('dblclick',()=>{chartUserZoomed=false; chartInitialFitDone=false; try{lwcChart.timeScale().fitContent(); chartInitialFitDone=true;}catch(e){} try{localStorage.removeItem('vindex_chart_range_'+(currentTimeframe||'M15')); localStorage.removeItem('vindex_chart_range_global');}catch(e){} }); }
        const _resizeChart = ()=>{ try{ if(lwcChart && chartContainer) { const w=Math.max(200, chartContainer.clientWidth||0); const h=Math.max(260, chartContainer.clientHeight||420); if(w>0) lwcChart.applyOptions({width:w,height:h}); } }catch(e){} };
        window.addEventListener('resize', _resizeChart);
        if (typeof ResizeObserver !== 'undefined' && chartContainer) {
          try { const _ro = new ResizeObserver(()=>_resizeChart()); _ro.observe(chartContainer); window.__chartResizeObserver = _ro; } catch(e) {}
        }
        document.addEventListener('fullscreenchange', ()=>{ setTimeout(()=>{ try{ if(lwcChart && chartContainer) lwcChart.applyOptions({width: chartContainer.clientWidth, height: chartContainer.clientHeight}); }catch(e){} }, 50); });
        try { lwcChart.timeScale().subscribeVisibleLogicalRangeChange((range)=>{ if(!range||!chartInitialFitDone) return; try{
            const tr = lwcChart.timeScale().getVisibleRange();
            const payload = JSON.stringify({logical: range, time: tr});
            localStorage.setItem('vindex_chart_range_'+(currentTimeframe||'M15'), payload);
            localStorage.setItem('vindex_chart_range_global', payload);
          }catch(e){} }); } catch(e) {}
    } catch (error) {
        console.error('initChart error:', error);
        if (chartContainer) {
            chartContainer.innerHTML = '<div class="empty-state"><p>Chart initialization error: ' + error.message + '</p></div>';
        }
    }
}

function clearChartAnalysis() {
    if (candlesSeries) {
        analysisLines.forEach(l => { try { candlesSeries.removePriceLine(l); } catch(e) {} });
    }
    analysisLines = [];
    if (candlesSeries && candlesSeries.setMarkers) { try { candlesSeries.setMarkers([]); } catch(e) {} }
    analysisMarkers = [];
    if (lwcChart) {
        analysisSeries.forEach(s => { try { lwcChart.removeSeries(s); } catch(e) {} });
    }
    analysisSeries = [];
}

let _lastAnalysis = null;
let _analysisMode = null; // 'full' | 'entries'
let _lastTickMs = null;
let _lastPositions = [];
let _lastAccount = null;
let _lastSpec = null;
let _advisoryUpdatedMs = null;
let _latencySamples = []; // tick->pixel ms
let _lastLatencyReportMs = 0;

function _drawAnalysis(mode, data) {
    clearChartAnalysis();
    const addLine = (price, color, title, style=0, width=1) => {
        if (price == null || !isFinite(price)) return;
        try { analysisLines.push(candlesSeries.createPriceLine({ price:+price, color, lineWidth:width, lineStyle:style, axisLabelVisible:true, title })); } catch(e) {}
    };
    const addSeriesLine = (dataArr, color, width=1) => {
        try {
            const srs = lwcChart.addLineSeries({ color, lineWidth: width, priceLineVisible:false, lastValueVisible:false, crosshairMarkerVisible:false });
            srs.setData(dataArr);
            analysisSeries.push(srs);
        } catch(e) {}
    };

    const plan = data.entry_plan || {};
    const bias = (plan.bias || data.bias || 'BUY').toUpperCase();
    const isBuy = bias === 'BUY';
    const conf = plan.confluence_score ?? data.confluence_score ?? '-';
    const best = plan.best_timeframe || data.best_timeframe || '-';
    const confs = (data.confirmations||plan.confirmations||[]);

    if (mode === 'entries') {
        addLine(plan.entry1, isBuy ? '#22C55E' : '#EF4444', `${isBuy?'BUY':'SELL'} ENTRY`, 0, 2);
        addLine(plan.sl1, '#F97316', `SL ${plan.sl1 ?? ''}`.trim(), 0, 2);
        addLine(plan.tp1, '#06B6D4', `TP1 ${plan.rr1 ?? '-'}R`, 2, 1);
        addLine(plan.tp2, '#0EA5E9', `TP2 ${plan.rr2 ?? '-'}R`, 2, 1);
        addLine(plan.tp3, '#38BDF8', `TP3 ${plan.rr3 ?? '-'}R`, 2, 1);
        const mp = data.market_pressure||{}; const va = data.volume_analysis||{}; const fib = data.fibonacci||{};
        const st = document.getElementById('chart-status');
        if (st) st.textContent = [`${bias}`, `Entry ${plan.entry1} SL ${plan.sl1}`, `TP1 ${plan.rr1}R TP2 ${plan.rr2}R TP3 ${plan.rr3}R`, mp.label?`Pressure ${mp.label} (${mp.score})`:null, va.relative!=null?`Vol x${va.relative} ${va.trend||''}`:null, fib.direction?`Fib ${fib.direction}`:null, `Best TF ${best}`, `Conf ${conf}`].filter(Boolean).join(' | ');
        const ce=document.getElementById('analysis-confidence'); if(ce){ const dirStr=plan.market_bias||(data.market_bias)||(isBuy?'BULLISH':'BEARISH'); const dirN=Number(plan.directional_strength??data.directional_strength??conf); const timing=plan.entry_timing_quality??data.entry_timing_quality; const setupQ=plan.setup_quality??data.setup_quality; const evQ=plan.market_evidence_quality??data.market_evidence_quality; ce.textContent=`${dirStr} confluence ${dirN}/100 | Timing ${timing??'-'}/100 | Setup ${setupQ??'-'}/100 | Evidence ${evQ??'-'}/100 | ${best}`; ce.className='status-pill '+(dirN>=65?'status-ok':dirN>=35?'status-warn':'status-pending'); }
        return;
    }

    const candles = (_lastCandles||[]).map(c=>({time:c.time, close:+c.close}));
    const closes = candles.map(c=>c.close);
    const emaN = (period) => {
        if (closes.length < period) return [];
        const k=2/(period+1); let e=closes.slice(0,period).reduce((a,b)=>a+b,0)/period;
        const out=[];
        for(let i=period-1;i<closes.length;i++){ if(i!==period-1) e=closes[i]*k+e*(1-k); out.push({time:candles[i].time, value:+e.toFixed(2)}); }
        return out;
    };
    const smaN = (period) => {
        const out=[];
        for(let i=period-1;i<closes.length;i++){ const m=closes.slice(i-period+1,i+1).reduce((a,b)=>a+b,0)/period; out.push({time:candles[i].time,value:+m.toFixed(2)}); }
        return out;
    };

    const ema200=emaN(200);
    const sma20=smaN(20), sma50=smaN(50), sma200=smaN(200);
    if (ema200.length) addSeriesLine(ema200,'#A855F7',2);
    if (sma20.length) addSeriesLine(sma20,'rgba(245,158,11,.45)',1);
    if (sma50.length) addSeriesLine(sma50,'rgba(59,130,246,.45)',1);
    if (sma200.length) addSeriesLine(sma200,'rgba(168,85,247,.45)',1);

    // S/R and FVG
    (data.supports||[]).slice(-3).forEach((p,i)=>addLine(p,'rgba(34,197,94,.75)',`S${i+1}`,2,1));
    (data.resistances||[]).slice(-3).forEach((p,i)=>addLine(p,'rgba(239,68,68,.75)',`R${i+1}`,2,1));
    (data.fvgs||[]).slice(-4).forEach((g,i)=>{ const mid=(+g.top + +g.bottom)/2; addLine(mid, g.type==='bull'?'rgba(34,197,94,.35)':'rgba(239,68,68,.35)', `FVG${i+1}`, 1, 1); });

    // Fibonacci
    const fib = data.fibonacci || {};
    (fib.levels||[]).forEach(lv=>{
      const p = +lv.price; if(!isFinite(p)) return;
      const isExt = lv.type==='extension';
      const color = isExt ? 'rgba(251,191,36,.55)' : 'rgba(250,204,21,.45)';
      addLine(p, color, `Fib ${lv.level}`, 2, 1);
    });

    // Entry plan
    addLine(plan.entry1, isBuy ? '#22C55E' : '#EF4444', `${isBuy?'BUY':'SELL'} ENTRY`, 0, 2);
    addLine(plan.sl1, '#F97316', 'SL1', 0, 2);
    addLine(plan.tp1, '#06B6D4', `TP1 ${plan.rr1 ?? '-'}R`, 2, 1);
    addLine(plan.tp2, '#0EA5E9', `TP2 ${plan.rr2 ?? '-'}R`, 2, 1);
    addLine(plan.tp3, '#38BDF8', `TP3 ${plan.rr3 ?? '-'}R`, 2, 1);

    const td = (data.top_down||[]).filter(x=>x.ok).map(x=>`${x.timeframe}:${x.trend}`).join(' ');
    const pa = data.price_action||{};
    const paTxt = [pa.bullish_engulfing?'BullEngulf':null,pa.bearish_engulfing?'BearEngulf':null,pa.bullish_rejection?'BullReject':null,pa.bearish_rejection?'BearReject':null].filter(Boolean).join('/') || 'PA none';
    const of = data.order_flow||{}; const ofTxt = (of.buy_pct!=null)?`Flow B${of.buy_pct}%/S${of.sell_pct}%`:'';
    const mp = data.market_pressure||{}; const mpTxt = mp.label ? `Pressure ${mp.label} (${mp.score})` : '';
    const va = data.volume_analysis||{}; const volTxt = (va.relative!=null) ? `Vol x${va.relative} ${va.trend||''}` : (va.trend?`Vol ${va.trend}`:'');
    const fibTxt = fib.direction ? `Fib ${fib.direction}` : '';
    const st = document.getElementById('chart-status');
    if (st) st.textContent = [`Bias ${bias}`, td, paTxt, ofTxt, mpTxt, volTxt, fibTxt, `Best TF ${best}`, `Conf ${conf}`].filter(Boolean).join(' | ');
    const ce=document.getElementById('analysis-confidence'); if(ce){ const dirStr=plan.market_bias||(data.market_bias)||(isBuy?'BULLISH':'BEARISH'); const dirN=Number(plan.directional_strength??data.directional_strength??conf); const timing=plan.entry_timing_quality??data.entry_timing_quality; const setupQ=plan.setup_quality??data.setup_quality; const evQ=plan.market_evidence_quality??data.market_evidence_quality; ce.textContent=`${dirStr} confluence ${dirN}/100 | Timing ${timing??'-'}/100 | Setup ${setupQ??'-'}/100 | Evidence ${evQ??'-'}/100 | ${best}`; ce.className='status-pill '+(dirN>=65?'status-ok':dirN>=35?'status-warn':'status-pending'); }
}



async function validateChartEntry(){
  const btn=document.getElementById('chart-validate-btn');
  if(btn){ btn.disabled=true; btn.textContent='Validating...'; }
  try{
    if(!_lastAnalysis || !_lastAnalysis.entry_plan){ throw new Error('Run Analyze first'); }
    const plan=_lastAnalysis.entry_plan;
    const payload={symbol:_lastAnalysis.symbol||'XAUUSD', bias:plan.bias, entry1:plan.entry1, sl1:plan.sl1, tp1:plan.tp1, tp2:plan.tp2, tp3:plan.tp3, volume:0.01};
    const d=await apiFetch('/api/analysis/validate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    if(!d.success) throw new Error(d.reasons?.join('; ')||d.error||'Validation failed');
    if(d.approved){
      _showToast(`Validated: PASS ${d.rr?`RR ${d.rr}R`:''}. ${d.warnings?.[0]||''}`,'ok');
    } else {
      _showToast(`Validated: FAIL - ${(d.reasons||[]).join('; ')}`,'err');
    }
    const st=document.getElementById('chart-status');
    if(st) st.textContent = (d.approved?'VALID PASS':'VALID FAIL') + ` | ${plan.bias} Entry ${plan.entry1} SL ${plan.sl1} TP1 ${plan.tp1} RR ${d.rr??'-'}R`;
  }catch(e){
    _showToast('Validate failed: '+e.message,'err');
  }finally{
    if(btn){ btn.disabled=false; btn.textContent='Validate'; }
  }
}
async function runChartAnalysis(mode='full') {
    const aBtn = document.getElementById('chart-analyze-btn');
    const eBtn = document.getElementById('chart-entries-btn');
    if (!lwcChart || !candlesSeries) return;

    // toggle off if same mode active
    if (analysisActive && _analysisMode === mode) {
        analysisActive = false; _analysisMode = null; clearChartAnalysis();
        try{localStorage.removeItem('vindex_chart_analysis_mode');}catch(e){}
        if (aBtn) aBtn.textContent = 'Analyze';
        if (eBtn) eBtn.textContent = 'Entries';
        const st = document.getElementById('chart-status'); if (st) st.textContent = 'Analysis off';
        return;
    }

    const btn = mode === 'entries' ? eBtn : aBtn;
    if (btn) { btn.disabled = true; btn.textContent = 'Loading...'; }
    try {
        if (!_lastAnalysis) {
            const tf = encodeURIComponent(currentTimeframe || 'M15');
            const data = await apiFetch(`/api/analysis/xauusd?timeframe=${tf}&count=300`);
            if (!data.success) throw new Error(data.error || 'Analysis failed');
            _lastAnalysis = data;
        }
        _drawAnalysis(mode, _lastAnalysis);
        if (_lastAnalysis.risk_spec) _lastSpec = _lastAnalysis.risk_spec;
        if (_lastAnalysis.account_snapshot) _lastAccount = Object.assign({}, _lastAccount||{}, _lastAnalysis.account_snapshot);
        renderEarlyCloseAdvice(_lastAnalysis.early_close_advice || {text:'No evidence-based reason to close early', note:'Tested on 2,713 replay trades: closing early did not beat the bot\'s exit plan.'});
        renderBaseRatesPanel(_lastAnalysis.base_rates_panel || null);
        renderTradeStateCards(_lastPositions||[]);
        _advMarkUpdated();
        analysisActive = true; _analysisMode = mode;
        try{localStorage.setItem('vindex_chart_analysis_mode', mode);}catch(e){}
        if (aBtn) aBtn.textContent = mode === 'full' ? 'Stop Analysis' : 'Analyze';
        if (eBtn) eBtn.textContent = mode === 'entries' ? 'Hide Entries' : 'Entries';
        _showToast(mode==='entries' ? 'Clean entries shown (not trading signals).' : 'Top-down analysis shown (not trading signals).', 'ok');
    } catch(e) {
        console.error('runChartAnalysis error', e);
        _showToast('Analysis failed: '+e.message, 'err');
    } finally {
        if (aBtn) aBtn.disabled = false;
        if (eBtn) eBtn.disabled = false;
        if (!analysisActive) { if (aBtn) aBtn.textContent='Analyze'; if (eBtn) eBtn.textContent='Entries'; }
    }
}

function renderCandles(candles) {
    try {
        if (!candles || candles.length === 0) {
            console.log('renderCandles: No candles provided');
            return;
        }
        
        if (!lwcChart || !candlesSeries) {
            console.error('renderCandles: Chart or series not initialized!');
            console.log(`  lwcChart: ${!!lwcChart}, candlesSeries: ${!!candlesSeries}`);
            return;
        }
        
        console.log(`renderCandles: Received ${candles.length} candles`);
        
        const chartData = candles.map(c => ({
            time: c.time,
            open: c.open,
            high: c.high,
            low: c.low,
            close: c.close,
            volume: Number(c.volume ?? c.tick_volume ?? 0),
        })).sort((a, b) => a.time - b.time);

        const uniqueTimes = new Map();
        chartData.forEach(c => uniqueTimes.set(c.time, c));
        const uniqueData = Array.from(uniqueTimes.values());
        if (uniqueData.length === 0) return;

        let savedRange = null;
        if (lwcChart && chartInitialFitDone) {
            try { savedRange = lwcChart.timeScale().getVisibleLogicalRange(); } catch(e) {}
        }

        const last = uniqueData[uniqueData.length-1];
        const rk = `${uniqueData.length}|${uniqueData[0]?.time}|${last?.time}|${last?.close}|${last?.high}|${last?.low}|${last?.volume}`;
        const sameData = (window._lastRenderKey === rk);
        _lastCandles = uniqueData;
        window._lastRenderKey = rk;
        if (!sameData) {
            candlesSeries.setData(uniqueData.map(({volume, ...c}) => c));
            if (volumeSeries) {
                volumeSeries.setData(uniqueData.map(c => ({
                    time: c.time,
                    value: c.volume,
                    color: c.close >= c.open ? 'rgba(34,197,94,0.35)' : 'rgba(239,68,68,0.35)',
                })));
            }
        }

        if (lwcChart && chartContainer) {
            const w = chartContainer.clientWidth || 0;
            const h = chartContainer.clientHeight || 0;
            if (w > 0 && h > 0) lwcChart.applyOptions({ width: w, height: h });
            if (!chartInitialFitDone) {
                let restored = false;
                try {
                    const raw = localStorage.getItem('vindex_chart_range_global') || localStorage.getItem('vindex_chart_range_' + (currentTimeframe||'M15'));
                    if (raw) {
                        const r = JSON.parse(raw);
                        const tr = r && r.time;
                        if (tr && tr.from != null && tr.to != null) {
                            lwcChart.timeScale().setVisibleRange({from: tr.from, to: tr.to});
                            restored = true;
                        } else if (r && r.logical && Number.isFinite(r.logical.from) && Number.isFinite(r.logical.to)) {
                            lwcChart.timeScale().setVisibleLogicalRange(r.logical);
                            restored = true;
                        } else if (r && Number.isFinite(r.from) && Number.isFinite(r.to)) {
                            lwcChart.timeScale().setVisibleLogicalRange(r);
                            restored = true;
                        }
                    }
                } catch(e) {}
                if (!restored) { try { lwcChart.timeScale().fitContent(); } catch(e) {} }
                chartInitialFitDone = true;
            } else if (savedRange) {
                try { lwcChart.timeScale().setVisibleLogicalRange(savedRange); } catch(e) {}
            }
        }
    } catch (error) {
        console.error('renderCandles error:', error);
    }
}

// --- Market Data ---
async function fetchSessionIntelligence() {
    try {
        const data = await apiFetch('/api/session/current');
        const s = data.session || {};
        const set = (id, val) => { const el=document.getElementById(id); if(el) el.textContent = val; };
        set('session-badge', s.session || '—');
        set('session-name', s.session || '—');
        set('session-london', s.london_local ? new Date(s.london_local).toISOString().slice(11,16) : '—');
        set('session-ny', s.ny_local ? new Date(s.ny_local).toISOString().slice(11,16) : '—');
        set('session-overlap', String(!!s.is_overlap));
        set('session-next', s.next_transition_utc || '—');
        set('session-source', data.data_source || 'runtime_clock');
    } catch (e) {
        console.error('fetchSessionIntelligence error:', e);
    }
}


async function fetchProvenance() {
    try {
        const s = await apiFetch('/api/runtime/snapshot');
        const c = s.components || {};
        const fmt = (comp, extra='') => {
            if (!comp) return 'UNAVAILABLE';
            const st = comp.status || 'UNKNOWN';
            const src = comp.source || 'MT5';
            const age = comp.data_age_seconds!=null ? `${Math.round(comp.data_age_seconds)}s` : '—';
            const lu = comp.last_update || comp.timestamp || '—';
            return `${st} | src=${src} | age=${age} | upd=${lu}${extra}`;
        };
        const set = (id,val)=>{ const el=document.getElementById(id); if(el) el.textContent=val; };
        set('prov-account', fmt(c.account));
        const tick = c.tick || {}; const td=tick.data||{};
        set('prov-tick', fmt(tick, td.bid!=null?` | bid=${td.bid} ask=${td.ask} spread=${td.spread}`:''));
        const chartStatus=document.getElementById('chart-status')?.textContent||'—';
        const chartAge=document.getElementById('chart-age')?.textContent||'—';
        const chartSrc=document.getElementById('chart-source')?.textContent||'MT5';
        set('prov-chart', `${chartStatus} | src=${chartSrc} | age=${chartAge} | tf=${currentTimeframe}`);
        set('prov-positions', fmt(c.positions, ` | count=${c.positions?.count ?? 0}`));
        const ws = document.getElementById('api-status')?.textContent || '—';
        set('prov-system', `MT5=${c.mt5?.status||'—'} | workers=${c.workers?.status||'—'} | ${ws}`);
        const badge=document.getElementById('provenance-badge'); if(badge) badge.textContent=s.connection_state||'—';
    } catch(e) {
        console.error('fetchProvenance error', e);
    }
}
async function fetchMt5Symbols() {
    try {
        const data = await apiFetch('/api/market/symbols');
        const symbols = data.symbols || [];
        if (mt5SymbolsCount) mt5SymbolsCount.textContent = String(data.count || symbols.length || 0);
        if (mt5SymbolsList) {
            if (!symbols.length) {
                mt5SymbolsList.innerHTML = '<div style="opacity:.7">No symbols available</div>';
                return;
            }
            const activeSymbol = data.active_symbol || 'XAUUSD';
            if (chartSymbolTitle) chartSymbolTitle.textContent = activeSymbol;
            mt5SymbolsList.innerHTML = symbols.map(s => {
                const name = s.name || '';
                const active = name === activeSymbol;
                return `<div style="padding:2px 0;${active ? 'color:#22C55E;font-weight:600;' : ''}">${name}${active ? ' (active chart)' : ''}</div>`;
            }).join('');
        }
    } catch (e) {
        console.error('fetchMt5Symbols error:', e);
        if (mt5SymbolsList) mt5SymbolsList.innerHTML = '<div style="opacity:.7">Symbols unavailable</div>';
    }
}

async function fetchMarketData() {
    try {
        const tf = encodeURIComponent(currentTimeframe || 'M15');
        const data = await apiFetch(`/api/market/xauusd/candles?timeframe=${tf}&count=500`);
        if (!data.success) throw new Error(data.error || 'No data');

        const candles = data.candles || [];
        const st=(el,v)=>{if(!el)return;const s=String(v??'');if(el.textContent!==s)el.textContent=s;};
        st(chartSymbolTitle, data.symbol || (chartSymbolTitle?chartSymbolTitle.textContent:''));
        const chartStatus = document.getElementById('chart-status');
        const chartAge = document.getElementById('chart-age');
        const chartLastUpdate = document.getElementById('chart-last-update');
        const chartSource = document.getElementById('chart-source');
        const chartTime = document.getElementById('chart-time');
        st(chartSource, data.source || 'MT5');
        st(chartStatus, data.status || (data.success ? 'CONNECTED' : 'ERROR'));
        st(chartAge, (data.data_age_seconds !== undefined && data.data_age_seconds !== null) ? `${Math.round(data.data_age_seconds)}s` : '—');
        st(chartLastUpdate, data.timestamp ? formatTime(data.timestamp) : '—');

        if (candles.length === 0) {
            st(document.getElementById('chart-status'), data.status || 'NO_DATA');
            return;
        }

        const latest = candles[candles.length - 1];
        st(candleOpen, formatNumber(latest.open, 2));
        st(candleHigh, formatNumber(latest.high, 2));
        st(candleLow, formatNumber(latest.low, 2));
        st(candleClose, formatNumber(latest.close, 2));
        st(candleTime, formatTime(latest.time * 1000));
        st(chartTime, formatTime(latest.time * 1000));

        if (!lwcChart || !candlesSeries || !document.querySelector('#chart-container canvas')) {
            initChart();
        }
        renderCandles(candles);
        if (lwcChart && lwcChart.timeScale && !chartInitialFitDone) { try { lwcChart.timeScale().fitContent(); chartInitialFitDone=true; } catch(e) {} }
    } catch (error) {
        console.error('fetchMarketData error:', error);
        const chartStatus = document.getElementById('chart-status');
        if (chartStatus && chartStatus.textContent !== 'ERROR') chartStatus.textContent = 'ERROR';
    }
}


// --- System Health ---
async function fetchSystemHealth() {
    try {
        const data = await apiFetch('/api/system/health');
        if (!healthGrid) return;
        const components = data.components || [];
        const overall = data.overall || 'UNKNOWN';
        const alert = data.alert_level || '';
        const hc = data.healthy_count ?? '';
        const tc = data.total_count ?? '';
        const esc = (s)=>String(s??'').replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
        const mkId = (name)=>'health-'+String(name||'unknown').toLowerCase().replace(/[^a-z0-9]+/g,'-');

        let summary = document.getElementById('health-summary-card');
        if (!summary) {
            healthGrid.insertAdjacentHTML('afterbegin', `<div class="health-card" id="health-summary-card" style="grid-column:1/-1"><div class="health-card-header"><span class="health-card-name">System Health Summary</span><span id="health-overall" class="health-status"></span></div><div class="health-card-message" id="health-summary-msg"></div></div>`);
            summary = document.getElementById('health-summary-card');
        }
        const overallEl=document.getElementById('health-overall');
        if(overallEl){ overallEl.textContent=overall; overallEl.className='health-status status-'+String(overall).toLowerCase(); }
        const sumMsg=document.getElementById('health-summary-msg');
        if(sumMsg) sumMsg.textContent=`Alert: ${alert || '—'} | Healthy: ${hc}/${tc}`;

        const seen = new Set();
        for (const c of components) {
            const id = mkId(c.name);
            seen.add(id);
            let card = document.getElementById(id);
            const status = String(c.status||'UNKNOWN');
            const msg = c.message||'';
            const last = c.last_check ? new Date(c.last_check).toLocaleTimeString() : '—';
            if (!card) {
                healthGrid.insertAdjacentHTML('beforeend', `<div class="health-card" id="${id}"><div class="health-card-header"><span class="health-card-name"></span><span class="health-status"></span></div><div class="health-card-message health-msg"></div><div class="health-card-message health-last" style="opacity:.75;font-size:11px"></div></div>`);
                card = document.getElementById(id);
            }
            if (!card) continue;
            const nameEl=card.querySelector('.health-card-name'); if(nameEl && nameEl.textContent!== (c.name||'Component')) nameEl.textContent=c.name||'Component';
            const stEl=card.querySelector('.health-status'); if(stEl){ if(stEl.textContent!==status) stEl.textContent=status; const cls='health-status status-'+status.toLowerCase(); if(stEl.className!==cls) stEl.className=cls; }
            const msgEl=card.querySelector('.health-msg'); if(msgEl && msgEl.textContent!==msg) msgEl.textContent=msg;
            const lastEl=card.querySelector('.health-last'); const lt=`Last check: ${last}`; if(lastEl && lastEl.textContent!==lt) lastEl.textContent=lt;
        }
        // remove stale cards except summary
        [...healthGrid.querySelectorAll('.health-card')].forEach(el=>{ if(el.id!=='health-summary-card' && !seen.has(el.id)) el.remove(); });
        // homepage alert when not 10/10
        const alertBanner=document.getElementById('health-alert-banner');
        if(alertBanner){
            const ok = String(overall).toUpperCase()==='HEALTHY' && hc===tc && tc>0;
            if(!ok){
                const bad=components.filter(c=>String(c.status).toUpperCase()!=='HEALTHY').map(c=>`${c.name}: ${c.status} (${c.message||''})`).join(' | ');
                alertBanner.textContent=`System Health ${hc}/${tc} ${overall}. ${bad}`;
                alertBanner.classList.remove('hidden');
            } else {
                alertBanner.textContent='';
                alertBanner.classList.add('hidden');
            }
        }
    } catch (error) {
        console.error('fetchSystemHealth error:', error);
        const alertBanner=document.getElementById('health-alert-banner');
        if(alertBanner){ alertBanner.textContent='System health unavailable - check /api/system/health'; alertBanner.classList.remove('hidden'); }
    }
}

// --- Performance ---
async function fetchPerformance() {
    try {
        const data = await apiFetch('/api/trading/statistics');
        if (!data.success) throw new Error(data.error);
        
        const stats = data.stats?.all_time || {};
        const currency = 'USD';
        
        const total = stats.total_completed || 0;
        
        const st=(el,v)=>{if(!el)return;const s=String(v??'');if(el.textContent!==s)el.textContent=s;};
        // Trading Activity
        st(perfTotalTrades, total);
        st(perfWinningTrades, stats.winning_trades || 0);
        st(perfLosingTrades, stats.losing_trades || 0);
        st(perfBreakEven, stats.break_even_trades || 0);
        st(perfOpenTrades, stats.open_trades || 0);
        st(perfTotalVolume, Number(stats.total_volume||0).toFixed(2));
        
        // Performance Rates
        st(perfWinRate, total > 0 ? `${(stats.win_rate * 100).toFixed(1)}%` : '0.0%');
        const perfLossRate = document.getElementById('perf-loss-rate');
        const perfBreakEvenRate = document.getElementById('perf-break-even-rate');
        const perfProfitability = document.getElementById('perf-profitability');
        const perfExpectancy = document.getElementById('perf-expectancy');
        st(perfLossRate, `${((stats.loss_rate||0)*100).toFixed(1)}%`);
        st(perfBreakEvenRate, `${((stats.break_even_rate||0)*100).toFixed(1)}%`);
        st(perfProfitability, (stats.net_profit||0) > 0 ? 'Profitable' : (stats.net_profit||0) < 0 ? 'Losing' : 'Flat');
        st(perfGrossProfit, formatCurrency(stats.gross_profit || 0, currency));
        st(perfGrossLoss, formatCurrency(stats.gross_loss || 0, currency));
        st(perfNetProfit, formatCurrency(stats.net_profit || 0, currency));
        st(perfProfitFactor, stats.profit_factor ? Number(stats.profit_factor).toFixed(2) : 'N/A');
        st(perfExpectancy, formatCurrency(stats.avg_trade_expectancy || 0, currency));
        st(perfMaxDrawdown, formatCurrency(stats.max_drawdown || 0, currency));
        
        console.log('Performance stats loaded');
        
    } catch (error) {
        console.error('fetchPerformance error:', error);
    }
}

// --- Trade History ---
let _allTrades = [];
let _tradeFilter = 'all';
function _fmtDur(sec){
  const s = Number(sec||0);
  if(!s) return '—';
  const h=Math.floor(s/3600), m=Math.floor((s%3600)/60), ss=Math.floor(s%60);
  if(h>0) return `${h}h ${m}m`;
  if(m>0) return `${m}m ${ss}s`;
  return `${ss}s`;
}
function _renderTradeHistory(){
  if(!tradeHistoryBody) return;
  const q = (document.getElementById('trade-search')?.value || '').toLowerCase().trim();
  let trades = [..._allTrades];
  if(_tradeFilter === 'profit') trades = trades.filter(t => Number(t.net_profit||0) > 0);
  if(_tradeFilter === 'loss') trades = trades.filter(t => Number(t.net_profit||0) < 0);
  if(q) trades = trades.filter(t => JSON.stringify(t).toLowerCase().includes(q));

  const total = trades.length;
  const wins = trades.filter(t=>Number(t.net_profit||0)>0);
  const losses = trades.filter(t=>Number(t.net_profit||0)<0);
  const be = trades.filter(t=>Number(t.net_profit||0)===0);
  const grossProfit = wins.reduce((a,t)=>a+Number(t.net_profit||0),0);
  const grossLoss = losses.reduce((a,t)=>a+Math.abs(Number(t.net_profit||0)),0);
  const net = trades.reduce((a,t)=>a+Number(t.net_profit||0),0);
  const winRate = total ? (wins.length/total*100) : 0;
  const avgWin = wins.length ? grossProfit/wins.length : 0;
  const avgLoss = losses.length ? grossLoss/losses.length : 0;
  const pf = grossLoss>0 ? (grossProfit/grossLoss) : (grossProfit>0 ? Infinity : 0);

  const sumEl = document.getElementById('trade-history-summary');
  if(sumEl){
    const chip=(label,val,cls='')=>`<div style="padding:6px 10px;border:1px solid rgba(255,255,255,.08);border-radius:8px;background:rgba(255,255,255,.02)"><div style="opacity:.7;font-size:11px">${label}</div><div class="${cls}" style="font-weight:600">${val}</div></div>`;
    const sumHtml = [
      chip('Trades', total),
      chip('Wins', wins.length, 'positive'),
      chip('Losses', losses.length, 'negative'),
      chip('Break-even', be.length),
      chip('Win rate', total?winRate.toFixed(1)+'%':'—'),
      chip('Gross profit', formatCurrency(grossProfit), 'positive'),
      chip('Gross loss', formatCurrency(grossLoss), 'negative'),
      chip('Net P/L', (net>0?'+':'')+formatCurrency(net), net>0?'positive':net<0?'negative':''),
      chip('Avg win', formatCurrency(avgWin)),
      chip('Avg loss', formatCurrency(avgLoss)),
      chip('Profit factor', pf===Infinity?'∞':pf.toFixed(2)),
    ].join('');
    if (sumEl._lastHtml !== sumHtml) { sumEl._lastHtml = sumHtml; sumEl.innerHTML = sumHtml; }
  }

  const html = trades.map(t => {
    const np = Number(t.net_profit||0);
    const cls = np>0?'positive':np<0?'negative':'';
    const dur = t.duration || _fmtDur(t.duration_seconds);
    return `<tr>
      <td>${_esc(t.ticket)}</td>
      <td class="${_esc(String(t.direction||'').toLowerCase())}">${_esc(t.direction)}</td>
      <td>${_esc(t.timeframe || t.tf || t.strategy_timeframe || '—')}</td>
      <td>${_esc(t.volume ?? 0)}</td>
      <td>${t.entry_price!=null?('$'+Number(t.entry_price).toFixed(2)):'—'}</td>
      <td>${t.exit_price!=null?('$'+Number(t.exit_price).toFixed(2)):'—'}</td>
      <td>${t.entry_time ? new Date(t.entry_time).toLocaleString() : '—'}</td>
      <td>${_esc(dur)}</td>
      <td class="${cls}">${np>0?'+':''}${formatCurrency(np)}</td>
    </tr>`;
  }).join('') || '<tr><td colspan="9">No trades recorded</td></tr>';
  if (tradeHistoryBody._lastHtml !== html) { tradeHistoryBody._lastHtml = html; tradeHistoryBody.innerHTML = html; }
}
let _knownTradeTickets = new Set();
let _tradesSeeded = false;
let _audioCtx = null;
function _playTradeSound(kind){
  try{
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if(!Ctx) return;
    if(!_audioCtx) _audioCtx = new Ctx();
    if(_audioCtx.state === 'suspended') _audioCtx.resume().catch(()=>{});
    const o=_audioCtx.createOscillator();
    const g=_audioCtx.createGain();
    o.connect(g); g.connect(_audioCtx.destination);
    const now=_audioCtx.currentTime;
    if(kind==='tp'){
      o.type='sine'; o.frequency.setValueAtTime(880,now); o.frequency.exponentialRampToValueAtTime(1320,now+0.12);
      g.gain.setValueAtTime(0.0001,now); g.gain.exponentialRampToValueAtTime(0.08,now+0.02); g.gain.exponentialRampToValueAtTime(0.0001,now+0.35);
      o.start(now); o.stop(now+0.36);
    } else {
      o.type='square'; o.frequency.setValueAtTime(220,now); o.frequency.exponentialRampToValueAtTime(140,now+0.18);
      g.gain.setValueAtTime(0.0001,now); g.gain.exponentialRampToValueAtTime(0.06,now+0.02); g.gain.exponentialRampToValueAtTime(0.0001,now+0.35);
      o.start(now); o.stop(now+0.36);
    }
  }catch(e){}
}
async function fetchTrades() {
    try {
        const data = await apiFetch('/api/trading/history');
        if (!data.success) throw new Error(data.error);
        _allTrades = data.trades || [];
        // Sound on new closed trades (TP/profit vs SL/loss)
        try {
          const tickets = _allTrades.map(t => String(t.ticket));
          if (!_tradesSeeded) {
            _knownTradeTickets = new Set(tickets);
            _tradesSeeded = true;
          } else {
            for (const t of _allTrades) {
              const k = String(t.ticket);
              if (!_knownTradeTickets.has(k)) {
                _knownTradeTickets.add(k);
                const pnl = Number(t.net_profit ?? t.profit ?? 0);
                if (pnl > 0) { _playTradeSound('tp'); _showToast(`TP/Profit hit: #${k} +${formatCurrency(pnl)}`, 'ok'); }
                else if (pnl < 0) { _playTradeSound('sl'); _showToast(`SL/Loss: #${k} ${formatCurrency(pnl)}`, 'err'); }
              }
            }
          }
        } catch(e) {}
        _renderTradeHistory();
    } catch (error) {
        console.error('fetchTrades error:', error);
    }
}
function _wireTradeHistory(){
  document.querySelectorAll('[data-trade-filter]').forEach(btn=>btn.addEventListener('click',()=>{
    document.querySelectorAll('[data-trade-filter]').forEach(b=>b.classList.remove('active'));
    btn.classList.add('active');
    _tradeFilter = btn.dataset.tradeFilter || 'all';
    _renderTradeHistory();
  }));
  const ts=document.getElementById('trade-search'); if(ts) ts.addEventListener('input',()=>_renderTradeHistory());
  const ex=document.getElementById('trade-export'); if(ex) ex.addEventListener('click',()=>{
    const rows=[['Ticket','Direction','TF','Volume','Entry','Exit','Entry Time','Exit Time','Duration(s)','Gross','Commission','Swap','Net']];
    _allTrades.forEach(t=>rows.push([t.ticket,t.direction,t.timeframe||'',t.volume,t.entry_price,t.exit_price,t.entry_time,t.exit_time,t.duration_seconds,t.gross_profit,t.commission,t.swap,t.net_profit]));
    const csv=rows.map(r=>r.map(v=>`"${String(v??'').replace(/"/g,'""')}"`).join(',')).join('\n');
    const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'})); a.download='trade_history.csv'; a.click();
  });
}
if(document.readyState==='loading') document.addEventListener('DOMContentLoaded', _wireTradeHistory); else _wireTradeHistory();

// --- Decision Journal ---
async function fetchDecisions() {
    try {
        const data = await apiFetch('/api/journal/decisions');
        if (!data.success) throw new Error(data.error);
        
        const decisions = data.decisions || [];
        if (decisionJournalBody) {
            const html = decisions.map(d => `
                <tr>
                    <td>${new Date(d.timestamp).toLocaleTimeString()}</td>
                    <td>${d.strategy || '—'}</td>
                    <td>${d.decision}</td>
                    <td>${d.rationale?.substring(0, 50) || '—'}</td>
                </tr>
            `).join('') || '<tr><td colspan="4">No decisions recorded</td></tr>';
            if (decisionJournalBody._lastHtml !== html) { decisionJournalBody._lastHtml = html; decisionJournalBody.innerHTML = html; }
        }
        
    } catch (error) {
        console.error('fetchDecisions error:', error);
    }
}

// --- Trade Trials / Opportunity History ---
let _trialFilter = 'all';
let _lastTrialToastId = null;
function _esc(s){return String(s??'').replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));}
function _badge(text, kind){const cls=kind==='ok'?'badge-executed':kind==='err'?'badge-rejected':kind==='warn'?'badge-warn':'status-pending';return `<span class="trial-badge ${cls}">${_esc(text||'—')}</span>`;}
function _trialKind(o){const s=String(o.stage||o.decision||'').toUpperCase(); const r=String(o.rejection_reason||o.execution_result||'').toLowerCase(); if(s.includes('EXECUTED')||o.executed==1) return 'ok'; if(r.includes('market closed')) return 'warn'; if(r.includes('invalid stops')||s.includes('REJECTED')||s.includes('ERROR')) return 'err'; if(s.includes('APPROVED')||s.includes('CONFIRMED')) return 'warn'; return 'pending';}
function _trialMatchesFilter(o){const r=String(o.rejection_reason||o.execution_result||'').toLowerCase(); const s=String(o.stage||o.decision||'').toUpperCase(); if(_trialFilter==='executed') return s.includes('EXECUTED')||o.executed==1; if(_trialFilter==='rejected-risk') return r.includes('risk')||r.includes('min_volume_exceeds_risk_budget'); if(_trialFilter==='invalid-stops') return r.includes('invalid stops'); if(_trialFilter==='market-closed') return r.includes('market closed'); return true;}
function _showToast(msg, kind='warn'){const c=document.getElementById('toast-container'); if(!c) return; const d=document.createElement('div'); d.className=`toast ${kind==='ok'?'ok':kind==='err'?'err':'warn'}`; d.textContent=msg; c.appendChild(d); setTimeout(()=>d.remove(), 6000); while(c.children.length>4) c.firstChild.remove();}
function _updateBotBanner(rows){const set=(id,val)=>{const el=document.getElementById(id); const v=val||'—'; if(el && el.textContent!==v) el.textContent=v;}; const setPill=(id,val,kind)=>{const el=document.getElementById(id); if(!el) return; const v=val||'—'; if(el.textContent!==v) el.textContent=v; const cls=`status-pill ${kind==='ok'?'status-ok':kind==='err'?'status-err':kind==='warn'?'status-warn':'status-pending'}`; if(el.className!==cls) el.className=cls;};
  // bot-state-text is controlled by fetchBotStatus() to reflect actual autonomous process
  const last=rows[rows.length-1]; if(!last) return;
  set('bot-last-decision', `${last.decision||last.stage||'—'} ${last.direction||''} ${last.timeframe||''}`.trim());
  const lastExec=[...rows].reverse().find(r=>String(r.stage||'').toUpperCase().includes('EXECUTED')||r.executed==1);
  const lastErr=[...rows].reverse().find(r=>String(r.rejection_reason||'').toLowerCase().includes('invalid stops')||String(r.rejection_reason||'').toLowerCase().includes('market closed'));
  set('bot-last-execution', lastExec?`${new Date(lastExec.timestamp).toLocaleTimeString()} ${lastExec.direction||''} ${lastExec.strategy||''}`:'—');
  set('bot-last-error', lastErr?String(lastErr.rejection_reason||'').slice(0,60):'—');
  const _rejVal = last ? (last.rejection_reason ?? last.decision_reason ?? '') : '';
  const rejRaw = Array.isArray(_rejVal) ? _rejVal.filter(v=>v!=null && String(v).trim()).map(v=>typeof v==='object'? (v.message||v.reason||JSON.stringify(v)) : String(v)).join('; ')
    : (typeof _rejVal === 'object' && _rejVal !== null ? String(_rejVal.message || _rejVal.reason || JSON.stringify(_rejVal)) : String(_rejVal ?? ''));
  const rej = (typeof rejRaw === 'string' ? rejRaw : String(rejRaw ?? '')).toLowerCase();
  let why = 'Checking...';
  if (!last) why = 'No data yet';
  else if (String(last.stage||'').toUpperCase().includes('EXECUTED') || last.executed==1) {
    const reason = String(last.execution_result||last.decision_reason||last.rejection_reason||'').trim();
    const det = last.details_json?(()=>{try{return JSON.parse(last.details_json)}catch{return {}}})():{};
    const rationale = String(det.rationale||det.reason||reason||'criteria met').slice(0,80);
    why = ('Trade taken: ' + (last.direction||'') + ' ' + (last.timeframe||'') + ' ' + (last.strategy||'') + ' - ' + rationale).replace(/\s+/g,' ').trim();
  }
  else if (rej) why = `No trade: ${rejRaw.slice(0,80)}`;
  else why = `No trade: ${String(last.stage||last.decision||'waiting')}`;
  const mkt=rej.includes('market closed')?'Closed':(rej.includes('session')||rej.includes('rollover')?'Session blocked':'Open/Unknown');
  const pill=document.getElementById('bot-market-state');
  if(pill){ if(pill.textContent!==why) pill.textContent=why; const cls='status-pill ' + (why.startsWith('Trade taken')?'status-ok':mkt==='Closed'||mkt==='Session blocked'?'status-warn':'status-err'); if(pill.className!==cls) pill.className=cls; const ttl=rejRaw||why; if(pill.title!==ttl) pill.title=ttl; }
  const intel=document.getElementById('bot-market-intel');
  const det=last.details_json?(()=>{try{return JSON.parse(last.details_json)}catch{return {}}})():{};
  const lastSignal=[...rows].reverse().find(r=>String(r.direction||'').trim()||String(r.market_regime||'').trim());
  const reg=last.market_regime||det.regime||lastSignal?.market_regime||'';
  const tick=window._lastTick||{};
  if(intel){ const spread=det.spread??det.spread_now??tick.spread??''; const atr=det.atr??''; const v=[reg&&`regime=${reg}`, spread!==''&&`spread=${spread}`, atr!==''&&`atr=${atr}`].filter(Boolean).join(' | ')||'-'; if(intel.textContent!==v) intel.textContent=v; }
  const trendEl=document.getElementById('bot-market-trend');
  if(trendEl){
    const dir=String(last.direction||lastSignal?.direction||'').toUpperCase();
    const tf=String(last.timeframe||lastSignal?.timeframe||'').toUpperCase();
    const trend = reg ? `${reg}${dir?` / ${dir}`:''}${tf?` (${tf})`:''}` : (dir?`${dir}${tf?` (${tf})`:''}`:'-');
    if(trendEl.textContent!==trend) trendEl.textContent = trend;
    const up=/bull|buy|up/i.test(trend), down=/bear|sell|down/i.test(trend);
    const cls='status-pill ' + (up?'status-ok':down?'status-err':'status-pending');
    if(trendEl.className!==cls) trendEl.className = cls;
    const ttl=String(last.decision_reason||last.rejection_reason||trend); if(trendEl.title!==ttl) trendEl.title = ttl;
  }
}
async function fetchDecisionLedger(){
  try{
    const d=await apiFetch('/api/decision-ledger');
    const body=document.getElementById('decision-ledger-body');
    if(!body) return;
    const rows=(d.ledger||[]).slice(-200).reverse();
    const html=rows.map(r=>`<tr><td>${_esc(r.timestamp||'')}</td><td>${_esc(r.bias||'')}</td><td>${_esc(r.trigger||0)}</td><td>${_esc(r.grade||0)}</td><td>${_esc(r.size_multiplier||1)}</td><td>${_esc(r.lots||'')}</td><td>${_esc(r.sl||'')}</td><td>${_esc(r.tp||'')}</td><td>${_esc((r.gateway_result||'').slice(0,30))}</td><td title="${_esc(r.reason_code||'')}">${_esc((r.reason_code||'').slice(0,40))}</td></tr>`).join('') || '<tr><td colspan="10">No ledger entries</td></tr>';
    if(body._lastHtml!==html){body._lastHtml=html; body.innerHTML=html;}
  }catch(e){console.error('fetchDecisionLedger',e);}
}
async function fetchTradeTrials() {
    try {
        const data = await apiFetch('/api/opportunities');
        if (!data.success) throw new Error(data.error);
        const rows = data.opportunities || [];
        _updateBotBanner(rows);
        fetchDecisionLedger();
        const lastExec=[...rows].reverse().find(r=>String(r.stage||'').toUpperCase().includes('EXECUTED')||r.executed==1);
        const lastRej=[...rows].reverse().find(r=>/invalid stops|market closed/i.test(String(r.rejection_reason||'')));
        const toastId=lastExec?`e-${lastExec.id}`:lastRej?`r-${lastRej.id}`:null;
        if (toastId && _lastTrialToastId && toastId!==_lastTrialToastId) {
            if(toastId.startsWith('e-')) _showToast(`Executed: ${lastExec.direction||''} ${lastExec.timeframe||''} ticket ${lastExec.ticket||''}`,'ok');
            else _showToast(`Rejected: ${String(lastRej.rejection_reason||'').slice(0,80)}`,'warn');
        }
        if(toastId) _lastTrialToastId=toastId;
        const q=(document.getElementById('trials-search')?.value||'').toLowerCase().trim();
        const filtered=rows.filter(o=>_trialMatchesFilter(o)).filter(o=>!q||JSON.stringify(o).toLowerCase().includes(q));
        if (tradeTrialsCount) { const v=`${filtered.length}/${rows.length} trials`; if(tradeTrialsCount.textContent!==v) tradeTrialsCount.textContent=v; }
        if (tradeTrialsBody) {
            const show = filtered.slice().reverse().slice(0, 200);
            const html = show.map(o => {
                const t = o.timestamp ? new Date(o.timestamp).toLocaleTimeString() : '—';
                const stage = o.stage || o.decision || '—';
                const dec = o.decision || '—';
                const dir = o.direction || '—';
                const reason = (o.rejection_reason || o.execution_result || '').toString();
                const kind=_trialKind(o);
                return `<tr>
                    <td data-label="Time">${_esc(t)}</td>
                    <td data-label="Stage">${_badge(stage, kind)}</td>
                    <td data-label="Decision">${_badge(dec, kind)}</td>
                    <td data-label="Dir">${_esc(dir)}</td>
                    <td data-label="TF">${_esc(o.timeframe||'—')}</td>
                    <td data-label="Strategy">${_esc(o.strategy||'—')}</td>
                    <td data-label="Entry">${o.expected_entry!=null?Number(o.expected_entry).toFixed(2):'—'}</td>
                    <td data-label="SL">${o.stop_loss!=null?Number(o.stop_loss).toFixed(2):'—'}</td>
                    <td data-label="TP">${o.take_profit!=null?Number(o.take_profit).toFixed(2):'—'}</td>
                    <td data-label="Score">${o.vidollar_score!=null?Number(o.vidollar_score).toFixed(2):'—'}</td>
                    <td data-label="Reason" title="${_esc(reason)}">${_esc(reason.slice(0,70)||'—')}</td>
                </tr>`;
            }).join('') || '<tr><td colspan="11" style="text-align:center;color:#6b7280;">No trade trials match filter</td></tr>';
            if (tradeTrialsBody._lastHtml !== html) { tradeTrialsBody._lastHtml = html; tradeTrialsBody.innerHTML = html; }
        }
    } catch (error) {
        console.error('fetchTradeTrials error:', error);
        if (tradeTrialsBody) tradeTrialsBody.innerHTML = '<tr><td colspan="11" style="text-align:center;color:#6b7280;">Error loading trade trials</td></tr>';
    }
}

// --- Execution Journal ---// --- Execution Journal ---
async function fetchExecutions() {
    try {
        const data = await apiFetch('/api/journal/executions');
        if (!data.success) throw new Error(data.error);
        
        const executions = data.executions || [];
        if (executionJournalBody) {
            const html = executions.map(e => `
                <tr>
                    <td>${new Date(e.timestamp).toLocaleTimeString()}</td>
                    <td>${e.event_type}</td>
                    <td>${e.ticket || '—'}</td>
                </tr>
            `).join('') || '<tr><td colspan="3">No executions recorded</td></tr>';
            if (executionJournalBody._lastHtml !== html) { executionJournalBody._lastHtml = html; executionJournalBody.innerHTML = html; }
        }
        
    } catch (error) {
        console.error('fetchExecutions error:', error);
    }
}

// --- System Journal ---
async function fetchSystemLog() {
    try {
        const data = await apiFetch('/api/journal/system');
        if (!data.success) throw new Error(data.error);
        
        const events = data.events || [];
        if (systemLog) {
            const html = events.map(e => `
                <div class="system-event severity-${e.severity || 'info'}">
                    <div class="event-header">
                        <span>${formatTime(e.timestamp)}</span>
                        <span class="event-severity">${e.severity || 'info'}</span>
                    </div>
                    <div>${e.message}</div>
                </div>
            `).join('') || '<div class="empty-state"><p>No system events</p></div>';
            if (systemLog._lastHtml !== html) { systemLog._lastHtml = html; systemLog.innerHTML = html; }
        }
        
    } catch (error) {
        console.error('fetchSystemLog error:', error);
    }
}

// --- Polling Functions ---
function startAccountPolling() {
    accountInterval = setInterval(fetchAccount, 2000);
}

function startPositionsPolling() {
    positionsInterval = setInterval(fetchPositions, 2000);
}

function startChartPolling() {
    chartPollInterval = setInterval(fetchMarketData, 15000);
}

function startHealthPolling() {
    healthPollInterval = setInterval(fetchSystemHealth, 10000);
}

function startPerformancePolling() {
    fetchPerformance();
    performancePollInterval = setInterval(fetchPerformance, 5000);
}

function startJournalPolling() {
    journalsPollInterval = setInterval(() => {
        fetchTrades();
        fetchDecisions();
        fetchTradeTrials();
        fetchExecutions();
        fetchSystemLog();
    }, 15000);
}

// --- Tab Switching ---
function setupTabs() {
    document.querySelectorAll('.tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            tab.classList.add('active');
            const tabName = tab.getAttribute('data-tab');
            const content = document.getElementById(`tab-${tabName}`);
            if (content) content.classList.add('active');
        });
    });
}

// --- Setup on page load ---
document.addEventListener('DOMContentLoaded', setupTabs);

console.log('dashboard.js: Version 4 loaded');


// --- WebSocket Live Streaming (M15.25.5) ---
let ws = null;
let wsReconnectTimer = null;
let wsLastEventTimestamp = 0;

function connectWebSocket() {
    if (!('WebSocket' in window)) {
        console.warn('WebSocket not supported');
        return;
    }

    const cfg = (typeof vindexRuntimeConfig === 'function') ? vindexRuntimeConfig() : { wsUrl: window.VINDEX_WS_URL || '', isLocalHost: ['localhost','127.0.0.1','::1',''].includes((location.hostname||'').toLowerCase()) };
    const wsPort = window.VINDEX_WS_PORT || (location.port === '18097' ? '18098' : (new URLSearchParams(location.search).get('wsPort') || '8098'));
    const wsProto = (location.protocol === 'https:') ? 'wss' : 'ws';
    const wsHost = location.hostname || '127.0.0.1';
    const derivedLocalWs = `${wsProto}://${wsHost}:${wsPort}/ws`;
    const wsUrl = cfg.wsUrl || (cfg.isLocalHost ? derivedLocalWs : '');

    if (!wsUrl) {
        console.warn('WebSocket URL not configured for remote deployment');
        updateConnectionStatus(false);
        const errorEl = document.getElementById('header-ws-error');
        if (errorEl) {
            errorEl.style.display = 'inline-block';
            errorEl.textContent = 'Engine disconnected (configure VINDEX_WS_URL)';
        }
        if (!wsReconnectTimer) {
            wsReconnectTimer = setTimeout(() => { wsReconnectTimer = null; connectWebSocket(); }, 15000);
        }
        return;
    }

    console.log('Connecting to WebSocket...');
    setConnectionUiState('CONNECTING');

    try {
        ws = new WebSocket(wsUrl);
    } catch (e) {
        console.error('WebSocket init failed:', e);
        setConnectionUiState('DISCONNECTED', 'WebSocket init failed');
        scheduleWsReconnect();
        return;
    }

    ws.onopen = () => {
        console.log('WebSocket socket opened (awaiting auth/data)');
        // Remote read-only proxy may require auth as first WS message (cookie auth may also be used).
        try {
            const remoteSession = sessionStorage.getItem('vindex_remote_session') || sessionStorage.getItem('vindex_remote_token') || '';
            if (remoteSession) {
                ws.send(JSON.stringify({ type: 'auth', token: remoteSession }));
            }
        } catch (e) {}
        setConnectionUiState('AUTHENTICATING');
        try { ws.send(JSON.stringify({ event: 'subscribe' })); } catch (e) {}
    };

    ws.onmessage = (event) => {
        let msg;
        try { msg = JSON.parse(event.data); } catch (e) { return; }
        if (!wsAuthed) {
            wsAuthed = true;
            wsBackoffMs = 2000;
            setConnectionUiState('CONNECTED');
        }
        handleWebSocketEvent(msg);
    };

    ws.onclose = (evt) => {
        const code = evt && typeof evt.code === 'number' ? evt.code : 0;
        const reason = (evt && evt.reason) ? String(evt.reason) : '';
        console.log('WebSocket disconnected', { code, reason });
        wsAuthed = false;
        if (code === 1008 || /unauthor/i.test(reason)) {
            setConnectionUiState('AUTHENTICATION_FAILED', 'Remote authentication required');
            showRemoteConnectPrompt();
            // don't tight-loop; retry slowly in case user logs in
            scheduleWsReconnect(15000);
            return;
        }
        setConnectionUiState('RECONNECTING', reason || 'WebSocket disconnected');
        scheduleWsReconnect();
    };

    ws.onerror = (error) => {
        console.error('WebSocket error:', error);
        // onclose will handle reconnect/state
    };
}

let wsAuthed = false;
let wsBackoffMs = 2000;
let wsMaxBackoffMs = 30000;
let connectionState = 'INITIALISING';
let lastApiOkAt = 0;
let lastWsMsgAt = 0;

function scheduleWsReconnect(delayMs) {
    if (wsReconnectTimer) clearTimeout(wsReconnectTimer);
    const wait = typeof delayMs === 'number' ? delayMs : wsBackoffMs;
    wsBackoffMs = Math.min(wsMaxBackoffMs, Math.max(2000, Math.round(wait * 1.7)));
    wsReconnectTimer = setTimeout(() => { wsReconnectTimer = null; connectWebSocket(); }, wait);
}

function setConnectionUiState(state, detail) {
    connectionState = state;
    if (statusDot) statusDot.classList.toggle('online', state === 'CONNECTED');
    const statusMap = {
        INITIALISING: 'Initialising...',
        CONNECTING: 'Connecting...',
        AUTHENTICATING: 'Authenticating...',
        CONNECTED: 'Live Streaming',
        RECONNECTING: 'Reconnecting...',
        DISCONNECTED: 'Disconnected',
        AUTHENTICATION_FAILED: 'Authentication required',
        ENGINE_UNAVAILABLE: 'Engine unavailable',
        STALE_DATA: 'Stale data'
    };
    const apiMap = {
        INITIALISING: 'API: --',
        CONNECTING: 'API: Connecting',
        AUTHENTICATING: 'API: Auth required',
        CONNECTED: 'WS: Connected',
        RECONNECTING: 'WS: Reconnecting',
        DISCONNECTED: 'WS: Disconnected',
        AUTHENTICATION_FAILED: 'API: Auth required',
        ENGINE_UNAVAILABLE: 'API: Engine unavailable',
        STALE_DATA: 'WS: Stale'
    };
    const st = statusMap[state] || state;
    const api = apiMap[state] || ('WS: ' + state);
    if (statusText && statusText.textContent !== st) statusText.textContent = st;
    if (apiStatus && apiStatus.textContent !== api) apiStatus.textContent = api;
    const errorEl = document.getElementById('header-ws-error');
    if (errorEl) {
        const show = state !== 'CONNECTED';
        errorEl.style.display = show ? 'inline-block' : 'none';
        errorEl.textContent = detail || statusMap[state] || state;
    }
}

// Backward-compatible name used by older code paths
function updateConnectionStatus(connected) {
    if (connected) { wsAuthed = true; setConnectionUiState('CONNECTED'); }
    else { wsAuthed = false; setConnectionUiState('RECONNECTING'); }
}

function handleWebSocketEvent(msg) {
    try {
        const eventType = msg.event || 'unknown';
        const data = msg.data || {};
        wsLastEventTimestamp = Date.now();
        
        // Track events received
        if (!window.dashboardDebug) window.dashboardDebug = { events: [] };
        window.dashboardDebug.events.push({
            event: eventType,
            data: data,
            timestamp: Date.now(),
            connected: ws ? ws.readyState : 'disconnected'
        });
        if (window.dashboardDebug.events.length > 20) {
            window.dashboardDebug.events.shift();
        }
        
        console.log(`WS Event: ${eventType}, Data keys: ${Object.keys(data).slice(0, 5).join(', ')}`);
        console.log(`  Account balance: ${data.balance}, Equity: ${data.equity}`);
        
        switch(eventType) {
            case 'initial_snapshot':
                console.log('Processing initial snapshot');
                if (data.account) {
                    console.log('Updating account from snapshot');
                    updateAccountDisplay(data.account, data.account.currency || 'USD');
                }
                if (data.tick) {
                    console.log('Updating tick from snapshot');
                    updateMarketTickDisplay(data.tick);
                }
                if (data.positions) updatePositionsDisplay(data.positions);
                if (data.health) updateHealthDisplay(data.health);
                break;
            
            case 'account_update':
                console.log('Account update:', data.balance, data.equity);
                updateAccountDisplay(data, data.currency || 'USD');
                
                // Account display already updated above via updateAccountDisplay (guarded)
                break;
            
            case 'market_tick': {
                const t0 = performance.now();
                console.log('Market tick:', data.bid, data.ask);
                window._lastTick = data;
                _lastTickMs = Date.now();
                window._lastChartPrice = Number(data.bid||data.ask||0);
                updateMarketTickDisplay(data);
                updateCurrentCandle(data);
                renderTradeStateCards(_lastPositions||[]);
                try{ window.PositionOverlay?.onTick(data); }catch(e){}
                _advMarkUpdated();
                requestAnimationFrame(()=>_recordLatency(performance.now()-t0));
                break;
            }
            
            case 'candle_update':
            case 'candle_closed':
                console.log('Candle update:', data.open, data.close);
                updateCurrentCandle(data);
                updateCandleChart(data);
                break;
            
            case 'positions_update':
                console.log('Positions update:', data.length);
                updatePositionsDisplay(data);
                renderTradeStateCards(Array.isArray(data)?data:[]);
                try{ window.PositionOverlay?.setPositions(Array.isArray(data)?data:[]); }catch(e){}
                _advMarkUpdated();
                break;
            
            case 'health_update':
                console.log('Health update');
                updateHealthDisplay(data);
                break;
            
            case 'connection_status':
                updateConnectionStatus(data.connected);
                break;
            case 'heartbeat':
                // authoritative WS heartbeat; no UI action needed
                break;
            
            default:
                console.log('Unknown event:', eventType);
        }
    } catch(e) {
        console.error('handleWebSocketEvent error:', e);
    }
}

function updateMarketTickDisplay(tick) {
    if (candleOpen && tick.bid) {
        candleOpen.textContent = formatNumber(tick.bid, 2);
    }
    if (candleHigh && tick.ask) {
        candleHigh.textContent = formatNumber(tick.ask, 2);
    }
}

function updateCurrentCandle(tick) {
    if (!tick || !candlesSeries) return;
    
    try {
        const data = candlesSeries.data();
        if (!data || data.length === 0) return;
        
        const lastCandle = data[data.length - 1];
        if (lastCandle && tick.bid) {
            candlesSeries.update({
                time: lastCandle.time,
                open: lastCandle.open,
                high: Math.max(lastCandle.high, tick.bid),
                low: Math.min(lastCandle.low, tick.bid),
                close: tick.bid,
            });
        }
    } catch(e) {
        console.error('updateCurrentCandle error:', e);
    }
}

function updateCandleChart(newCandle) {
    if (!lwcChart || !candlesSeries || !newCandle) return;
    try {
        const t = newCandle.time;
        const o = newCandle.open, h = newCandle.high, l = newCandle.low, c = newCandle.close;
        if (t != null && o != null && h != null && l != null && c != null) {
            candlesSeries.update({ time: t, open: +o, high: +h, low: +l, close: +c });
            if (volumeSeries) {
                const v = Number(newCandle.volume ?? newCandle.tick_volume ?? 0);
                volumeSeries.update({ time: t, value: v, color: (+c >= +o) ? 'rgba(34,197,94,0.35)' : 'rgba(239,68,68,0.35)' });
            }
            return;
        }
        // Fallback: full refresh (throttled by polling; avoid tight loops)
        const tf = encodeURIComponent(currentTimeframe || 'M15');
        apiFetch(`/api/market/xauusd/candles?timeframe=${tf}&count=300`).then(data => {
            const candles = data.candles || [];
            if (candles.length) renderCandles(candles);
        }).catch(e => console.error('updateCandleChart error:', e));
    } catch(e) {
        console.error('updateCandleChart outer error:', e);
    }
}

// ===== Stage 3 Advisory (read-only) =====
function _advMarkUpdated() {
    _advisoryUpdatedMs = Date.now();
    const el = document.getElementById('advisory-updated');
    if (el) el.textContent = 'updated 0s ago';
    const stale = document.getElementById('advisory-stale');
    if (stale) { stale.style.display = 'none'; }
    const panel = document.getElementById('advisory-panel');
    if (panel) panel.style.opacity = '1';
}
function _advTickStale() {
    const el = document.getElementById('advisory-updated');
    const stale = document.getElementById('advisory-stale');
    const panel = document.getElementById('advisory-panel');
    if (!_advisoryUpdatedMs) { if (el) el.textContent = '—'; return; }
    const age = (Date.now() - _advisoryUpdatedMs) / 1000;
    if (el) el.textContent = `updated ${age.toFixed(1)}s ago`;
    const isStale = age > 3;
    if (stale) stale.style.display = isStale ? 'block' : 'none';
    if (panel) panel.style.opacity = isStale ? '0.45' : '1';
}
setInterval(_advTickStale, 500);

function _fmtNum(v, d=2) {
    const n = Number(v);
    if (v === null || v === undefined || v === '' || !Number.isFinite(n)) return '—';
    return n.toFixed(d);
}
function _fmtMoney(v) {
    const n = Number(v);
    if (!Number.isFinite(n)) return '—';
    return `${n>=0?'+':''}${n.toFixed(2)}`;
}

function renderEarlyCloseAdvice(advice) {
    const el = document.getElementById('early-close-advice');
    if (!el) return;
    const a = advice || {};
    const text = _esc(a.text || 'No evidence-based reason to close early');
    const note = _esc(a.note || 'Tested on 2,713 replay trades: closing early did not beat the bot\'s exit plan.');
    el.innerHTML = `<div style="font-weight:600;color:#e2e8f0;">${text}</div><div style="color:#94a3b8;font-size:11px;margin-top:2px;">${note}</div>`;
}

function renderBaseRatesPanel(panel) {
    const el = document.getElementById('base-rate-panel');
    if (!el) return;
    const p = panel || {};
    const rows = Array.isArray(p.rows) ? p.rows : [];
    const fit = rows.filter(r=>r.segment==='fit');
    const val = rows.filter(r=>r.segment==='val');
    const rowHtml = (r) => `<tr><td>${_esc(r.label)}</td><td>${_fmtNum((r.rate||0)*100,1)}%</td><td>${r.n ?? '—'}</td></tr>`;
    el.innerHTML = `
      <div style="font-weight:600;color:#e2e8f0;margin-bottom:4px;">Base rates (not a forecast)</div>
      <div style="font-size:11px;color:#94a3b8;margin-bottom:4px;">${_esc(p.definition||'P(retrace >= 0.8*ATR(M1) within 10 M1 bars)')}</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <div><div style="color:#94a3b8;">Fit</div><table class="data-table" style="font-size:11px;"><thead><tr><th>Bucket</th><th>Rate</th><th>n</th></tr></thead><tbody>${fit.map(rowHtml).join('')}</tbody></table></div>
        <div><div style="color:#94a3b8;">Validation</div><table class="data-table" style="font-size:11px;"><thead><tr><th>Bucket</th><th>Rate</th><th>n</th></tr></thead><tbody>${val.map(rowHtml).join('')}</tbody></table></div>
      </div>`;
}

function _calcRisk({entry, stop, lot, equity, contractSize, volumeMin, volumeStep, spreadPrice, tickValue, tickSize, ask, bid}) {
    const eq = Number(equity);
    const cs = Number(contractSize);
    const vmin = Number(volumeMin);
    const vstep = Number(volumeStep);
    const ent = Number(entry);
    const stp = Number(stop);
    const spread = Number(spreadPrice);
    const out = {ok:false, errors:[]};
    if (!Number.isFinite(eq) || eq<=0) out.errors.push('Equity unavailable');
    if (!Number.isFinite(cs) || cs<=0) out.errors.push('Contract size unavailable');
    if (!Number.isFinite(ent)) out.errors.push('Entry required');
    if (!Number.isFinite(stp)) out.errors.push('No stop: stop price is empty');
    if (out.errors.length) return out;
    const stopDist = Math.abs(ent - stp);
    if (!(stopDist>0)) { out.errors.push('Stop distance must be > 0'); return out; }
    const riskPerLot = stopDist * cs;
    let lotUsed = Number(lot);
    let lotAuto = false;
    if (!Number.isFinite(lotUsed) || lotUsed<=0) {
        const maxRisk = eq * 0.02;
        lotUsed = Math.floor((maxRisk / riskPerLot) / vstep) * vstep;
        lotUsed = Math.max(0, lotUsed);
        lotAuto = true;
    }
    const riskMoney = stopDist * cs * lotUsed;
    const riskPct = eq>0 ? (riskMoney/eq*100) : NaN;
    const spreadCost = Number.isFinite(spread) ? spread * cs * lotUsed : NaN;
    const marginNeeded = NaN; // not reliably computable without margin rate; report N/A
    const minLotRiskMoney = stopDist * cs * (Number.isFinite(vmin)?vmin:0);
    const minLotRiskPct = eq>0 ? (minLotRiskMoney/eq*100) : NaN;
    let color = 'green';
    if (riskPct > 2) color = 'red';
    else if (riskPct > 1) color = 'amber';
    return {ok:true, entry:ent, stop:stp, stopDist, lot:lotUsed, lotAuto, equity:eq, contractSize:cs, volumeMin:vmin, volumeStep:vstep, riskMoney, riskPct, spreadCost, marginNeeded, color, minLotRiskMoney, minLotRiskPct, warn5:riskPct>5};
}

function renderRiskChecker() {
    const resEl = document.getElementById('rc-result');
    const warnEl = document.getElementById('rc-warn');
    const tableEl = document.getElementById('rc-table');
    if (!resEl) return;
    const entry = document.getElementById('rc-entry')?.value;
    const stop = document.getElementById('rc-stop')?.value;
    const lot = document.getElementById('rc-lot')?.value;
    const eq = _lastAccount?.equity ?? null;
    const spec = _lastSpec || {};
    const spreadPrice = (Number.isFinite(Number(spec.ask)) && Number.isFinite(Number(spec.bid))) ? (Number(spec.ask)-Number(spec.bid)) : (Number(spec.spread_points||0)*Number(spec.point||0));
    const r = _calcRisk({entry, stop, lot, equity:eq, contractSize:spec.contract_size, volumeMin:spec.volume_min, volumeStep:spec.volume_step, spreadPrice});
    if (!r.ok) {
        resEl.textContent = r.errors.join('\n');
        if (warnEl) warnEl.style.display='none';
        if (tableEl) tableEl.innerHTML='';
        return;
    }
    const color = r.color==='red'?'#ef4444':r.color==='amber'?'#f59e0b':'#22c55e';
    const autoNote = r.lotAuto ? ` (auto, max lot at <=2% equity, rounded down to step ${_fmtNum(r.volumeStep,2)})` : '';
    let lines = [];
    lines.push(`Equity: ${_fmtNum(r.equity,2)} USD`);
    lines.push(`Entry: ${_fmtNum(r.entry,2)}  Stop: ${_fmtNum(r.stop,2)}  Dist: ${_fmtNum(r.stopDist,2)}`);
    lines.push(`Lot: ${_fmtNum(r.lot,2)}${autoNote}`);
    lines.push(`Risk: ${_fmtNum(r.riskMoney,2)} USD (${_fmtNum(r.riskPct,2)}%)`);
    lines.push(`Spread cost (est): ${Number.isFinite(r.spreadCost)?_fmtNum(r.spreadCost,2)+' USD':'N/A'}`);
    lines.push(`Margin needed: N/A (margin rate not available in this panel)`);
    lines.push(`% free margin used: N/A`);
    lines.push(`cost_R (spread/slippage): N/A from live spec in browser`);
    if (Number.isFinite(r.minLotRiskPct) && r.minLotRiskPct > 2) {
        lines.push(`Even the smallest trade (${_fmtNum(r.volumeMin,2)} lot) would risk ${_fmtNum(r.minLotRiskPct,2)}% of your balance.`);
    }
    resEl.innerHTML = `<span style="color:${color};font-weight:700">Risk ${_fmtNum(r.riskPct,2)}% (${r.color.toUpperCase()})</span>\n` + _esc(lines.join('\n'));
    if (warnEl) {
        if (r.warn5) {
            warnEl.style.display='block';
            warnEl.style.background='#7f1d1d'; warnEl.style.color='#fecaca';
            warnEl.textContent = `This trade could lose ${_fmtNum(r.riskPct,1)}% of your account. Click again to dismiss.`;
            warnEl.onclick = () => { warnEl.style.display='none'; };
        } else {
            warnEl.style.display='none'; warnEl.onclick=null;
        }
    }
    if (tableEl) {
        const stops=[1,2,3,5,8,12];
        const rows = stops.map(sd => {
            const rMin = (sd*r.contractSize*(Number.isFinite(r.volumeMin)?r.volumeMin:0))/r.equity*100;
            const rUsr = (sd*r.contractSize*r.lot)/r.equity*100;
            return `<tr><td>${sd}</td><td>${_fmtNum(rMin,2)}%</td><td>${_fmtNum(rUsr,2)}%</td></tr>`;
        }).join('');
        tableEl.innerHTML = `<table class="data-table" style="font-size:11px;"><thead><tr><th>Stop dist</th><th>Risk% @ min lot</th><th>Risk% @ your lot</th></tr></thead><tbody>${rows}</tbody></table>`;
    }
}

function _posMagicLabel(magic) {
    const m = Number(magic||0);
    return m !== 0 ? {label:'Bot', cls:'positive'} : {label:'Manual (not managed by bot)', cls:'negative'};
}

function renderTradeStateCards(positions) {
    const el = document.getElementById('trade-state-cards');
    const count = document.getElementById('trade-state-count');
    if (!el) return;
    const eq = Number(_lastAccount?.equity);
    const tick = window._lastTick || {};
    const bid = Number(tick.bid); const ask = Number(tick.ask);
    if (count) count.textContent = String((positions||[]).length);
    if (!positions || positions.length === 0) { el.innerHTML = '<div class="empty-state"><p>No open positions</p></div>'; return; }
    const cards = positions.map(p => {
        const dir = String(p.direction||'').toUpperCase();
        const isBuy = dir === 'BUY';
        const entry = Number(p.entry_price ?? p.open_price);
        const sl = Number(p.stop_loss ?? p.sl);
        const tp = Number(p.take_profit ?? p.tp);
        const vol = Number(p.volume ?? 0);
        const cur = Number(p.current_price ?? (isBuy ? bid : ask));
        const magic = p.magic ?? 0;
        const ml = _posMagicLabel(magic);
        const floatingPnl = Number(p.floating_pl ?? p.floating_pnl ?? 0);
        const stopDist = (Number.isFinite(entry) && Number.isFinite(sl)) ? Math.abs(entry-sl) : NaN;
        const tpDist = (Number.isFinite(entry) && Number.isFinite(tp)) ? Math.abs(tp-entry) : NaN;
        const riskMoney = (Number.isFinite(stopDist) && Number.isFinite(vol)) ? stopDist * 100 * vol : NaN; // assume 100 contract; better if spec known
        const cs = Number(_lastSpec?.contract_size || 100);
        const riskMoney2 = (Number.isFinite(stopDist) && Number.isFinite(vol)) ? stopDist * cs * vol : NaN;
        const riskPct = (Number.isFinite(riskMoney2) && Number.isFinite(eq) && eq>0) ? (riskMoney2/eq*100) : NaN;
        const rNow = (Number.isFinite(stopDist) && stopDist>0 && Number.isFinite(entry) && Number.isFinite(cur)) ? (((isBuy?cur-entry:entry-cur))/stopDist) : NaN;
        const distToStop = (Number.isFinite(sl) && Number.isFinite(cur)) ? Math.abs(cur-sl) : NaN;
        const distToTp = (Number.isFinite(tp) && Number.isFinite(cur)) ? Math.abs(cur-tp) : NaN;
        const noStop = !Number.isFinite(sl) || sl===0;
        return `<div style="border:1px solid #334155;border-radius:6px;padding:8px;margin-bottom:6px;">
          <div><strong>#${_esc(p.ticket)}</strong> ${_esc(p.symbol||'XAUUSD')} <span class="${isBuy?'positive':'negative'}">${_esc(dir)}</span> ${_fmtNum(vol,2)} lot
          <span class="${ml.cls}" style="margin-left:6px;">${_esc(ml.label)}</span> <span style="color:#94a3b8">(magic ${_esc(magic)})</span></div>
          <div>Floating: ${_fmtNum(rNow,2)}R / ${_fmtMoney(floatingPnl)} USD</div>
          <div>MFE: N/A | Giveback: N/A (not tracked in browser)</div>
          <div>Dist to stop: ${_fmtNum(distToStop,2)} | Dist to TP: ${_fmtNum(distToTp,2)}</div>
          <div>Risk% equity: ${Number.isFinite(riskPct)?_fmtNum(riskPct,2)+'%':'N/A'}${noStop? ' <span style="color:#ef4444;font-weight:700">NO STOP</span>':''}</div>
        </div>`;
    }).join('');
    el.innerHTML = cards;
}

function _recordLatency(ms) {
    if (!Number.isFinite(ms) || ms<0) return;
    _latencySamples.push(ms);
    if (_latencySamples.length > 200) _latencySamples.shift();
    const now = Date.now();
    if (now - _lastLatencyReportMs > 5000) {
        _lastLatencyReportMs = now;
        const s=[..._latencySamples].sort((a,b)=>a-b);
        const p50=s[Math.floor(s.length*0.5)]||0;
        const p95=s[Math.floor(s.length*0.95)]||0;
        const el=document.getElementById('advisory-updated');
        if (el) el.title = `tick->pixel p50=${p50.toFixed(1)}ms p95=${p95.toFixed(1)}ms (n=${s.length})`;
    }
}

let _lastPositionsKey='';
function updatePositionsDisplay(positions) {
    _lastPositions = Array.isArray(positions) ? positions : [];
    try{ window.PositionOverlay?.setPositions(_lastPositions); }catch(e){}
    renderTradeStateCards(_lastPositions);
    if (!openPositionsList) return;
    const key = JSON.stringify(positions||[]);
    if (key === _lastPositionsKey) return;
    _lastPositionsKey = key;
    if (!positions || positions.length === 0) {
        if (openPositionsCount) openPositionsCount.textContent = '0';
        openPositionsList.innerHTML = '<div class="empty-state"><p>No open positions</p></div>';
        return;
    }
    if (openPositionsCount) openPositionsCount.textContent = positions.length;
    const fmt = (v,d=2)=> (v===null||v===undefined||v==='') ? '—' : Number(v).toFixed(d);
    const money = (v)=> {
        const n = Number(v||0);
        const cls = n>0?'positive':n<0?'negative':'';
        return `<span class="${cls}">${n>0?'+':''}${formatCurrency(n)}</span>`;
    };
    openPositionsList.innerHTML = `
      <div class="table-wrap"><table class="data-table" style="font-size:12px;">
        <thead><tr>
          <th>Ticket</th><th>Symbol</th><th>Dir</th><th>Vol</th><th>Entry</th><th>Current</th><th>SL</th><th>TP</th><th>Floating P/L</th>
        </tr></thead>
        <tbody>
          ${positions.map(pos=>{
            const dir = (pos.direction||pos.type||'').toString().toUpperCase();
            const sym = pos.symbol || 'XAUUSD';
            const vol = pos.volume ?? pos.lot ?? pos.lots;
            const entry = pos.open_price ?? pos.price_open ?? pos.entry_price;
            const cur = pos.current_price ?? pos.price_current ?? pos.bid ?? pos.ask;
            const sl = pos.sl ?? pos.stop_loss;
            const tp = pos.tp ?? pos.take_profit;
            const pnl = pos.floating_pnl ?? pos.profit ?? pos.floating_pl ?? 0;
            return `<tr>
              <td>#${pos.ticket ?? '—'}</td>
              <td>${_esc(sym)}</td>
              <td class="${dir.toLowerCase()==='buy'?'positive':dir.toLowerCase()==='sell'?'negative':''}">${_esc(dir)}</td>
              <td>${fmt(vol,2)}</td>
              <td>${fmt(entry,2)}</td>
              <td>${fmt(cur,2)}</td>
              <td>${fmt(sl,2)}</td>
              <td>${fmt(tp,2)}</td>
              <td>${money(pnl)}</td>
            </tr>`;
          }).join('')}
        </tbody>
      </table></div>`;
}

function updateHealthDisplay(health) {
    if (!healthGrid) return;
    // Full health is rendered by fetchSystemHealth(); avoid overwriting with partial view.
    fetchSystemHealth();
    return;
    
    const mt5Status = health.mt5_connected ? 'healthy' : 'disconnected';
    const accountStatus = health.account_info_available ? 'healthy' : 'degraded';
    const tickStatus = health.last_market_tick ? 'healthy' : 'degraded';
    
    healthGrid.innerHTML = `
        <div class="health-card ${mt5Status}">
            <div class="health-card-header">
                <span class="health-card-name">MT5 Connection</span>
                <span class="health-status status-${mt5Status}">
                    ${health.mt5_connected ? 'HEALTHY' : 'DISCONNECTED'}
                </span>
            </div>
            <div class="health-card-message">
                ${health.mt5_terminal || 'Unknown terminal'}
            </div>
        </div>
        <div class="health-card ${accountStatus}">
            <div class="health-card-header">
                <span class="health-card-name">Account Info</span>
                <span class="health-status status-${accountStatus}">
                    ${health.account_info_available ? 'AVAILABLE' : 'NOT AVAILABLE'}
                </span>
            </div>
        </div>
        <div class="health-card ${tickStatus}">
            <div class="health-card-header">
                <span class="health-card-name">Market Data</span>
                <span class="health-status status-${tickStatus}">
                    ${health.last_market_tick ? 'ACTIVE' : 'INACTIVE'}
                </span>
            </div>
            <div class="health-card-message">
                Last tick: ${health.last_market_tick ? new Date(parseInt(health.last_market_tick) * 1000).toLocaleTimeString() : 'N/A'}
            </div>
        </div>
    `;
}

// Connect WebSocket on page load
document.addEventListener('DOMContentLoaded', () => {
    connectWebSocket();
});

console.log('WebSocket support added to dashboard.js v5');

function _wireTrialFilters(){
  document.querySelectorAll('.trials-filter').forEach(btn=>btn.addEventListener('click',()=>{document.querySelectorAll('.trials-filter').forEach(b=>b.classList.remove('active')); btn.classList.add('active'); _trialFilter=btn.dataset.filter||'all'; fetchTradeTrials();}));
  const ts=document.getElementById('trials-search'); if(ts) ts.addEventListener('input',()=>fetchTradeTrials());
}
if(document.readyState==='loading') document.addEventListener('DOMContentLoaded', _wireTrialFilters); else _wireTrialFilters();


// --- Bot control & risk settings ---
function _fmtAge(sec){ if(sec==null||isNaN(sec)) return '-'; sec=Math.max(0,Math.floor(sec)); if(sec<60) return sec+'s'; if(sec<3600) return Math.floor(sec/60)+'m '+(sec%60)+'s'; return Math.floor(sec/3600)+'h '+Math.floor((sec%3600)/60)+'m'; }
function _renderPreflight(pf){
  const box=document.getElementById('bot-preflight-box'); if(!box) return;
  const checks=(pf&&pf.checks)||[];
  const lines = checks.map(c=>`${c.ok?'[OK]':'[FAIL]'} ${c.name}: ${c.detail||''}`);
  lines.push(`hard_fail=${!!(pf&&pf.hard_fail)} lock_action=${pf&&pf.lock_action||''}`);
  box.style.display='block'; box.textContent = lines.join('\n');
}
async function fetchBotStatus(){
  try{
    const d = await apiFetch('/api/bot/status');
    const st = document.getElementById('bot-state-text');
    const detail = document.getElementById('bot-status-detail');
    if(!d.success) return;
    // also get preflight-light info via heartbeat endpoint? use status fields
    let hbAge = null, hb = d.heartbeat || null;
    if (hb && hb.age_seconds!=null) hbAge = hb.age_seconds;
    const desired = String(d.desired_state||'UNKNOWN').toUpperCase();
    const runningProc = !!d.running;
    const hbFresh = hbAge!=null && hbAge < 15;
    let label='Stopped', cls='status-pill status-err';
    if (desired==='PAUSED') { label = runningProc ? 'Paused (process running)' : 'Paused'; cls='status-pill status-warn'; }
    if (desired==='RUNNING') {
      if (hbFresh) { label = `Running (PID ${hb.pid||'?'}, heartbeat ${_fmtAge(hbAge)})`; cls='status-pill status-ok'; }
      else if (runningProc) { label = `Blocked/Stale (heartbeat ${_fmtAge(hbAge)})`; cls='status-pill status-err'; }
      else { label = 'Blocked/Offline (desired RUNNING)'; cls='status-pill status-err'; }
    }
    if(st){ st.textContent=label; st.className=cls; }
    if(detail){
      const lr = hb ? (hb.last_ledger_reason||'') : '';
      const bt = hb ? (hb.last_bar_time||'') : '';
      detail.textContent = `desired=${desired} | process=${runningProc?'yes':'no'} | heartbeat=${_fmtAge(hbAge)} | last_reason=${lr||'-'} | last_bar=${bt||'-'}`;
    }
  }catch(e){ console.error('fetchBotStatus',e); }
}
async function runBot(){
  try{
    const pre = await apiFetch('/api/bot/preflight');
    _renderPreflight(pre.preflight||{});
    const pf = pre.preflight||{};
    const msg = (pf.checks||[]).map(c=>`${c.ok?'OK':'FAIL'} ${c.name}: ${c.detail||''}`).join('\n');
    if (pf.hard_fail){
      _showToast('Preflight failed. Fix hard checks before starting.', 'err');
      return;
    }
    if(!confirm('Preflight results:\n\n'+msg+'\n\nStart autonomous loop (DEMO XAUUSD)?')) return;
    _showToast('Starting bot...', 'ok');
    const d = await apiFetch('/api/bot/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({})});
    _renderPreflight(d.preflight||pf);
    if(d.success){
      _showToast(`Started PID ${d.pid||'?'} heartbeat ${_fmtAge(d.heartbeat_age_seconds)} reason ${d.first_ledger_reason||'-'}`, 'ok');
    } else if (d.already_running) {
      _showToast('Already running: '+JSON.stringify(d.processes||[]), 'warn');
    } else {
      const tail = d.log_tail ? ('\n\nLast log lines:\n'+d.log_tail) : '';
      _showToast('Start failed: '+(d.error||'no heartbeat')+tail, 'err');
      const box=document.getElementById('bot-preflight-box'); if(box){ box.style.display='block'; box.textContent += tail; }
    }
    await fetchBotStatus();
  }catch(e){ _showToast('Run failed: '+e.message,'err'); }
}
async function pauseBot(){
  if(!confirm('Pause bot? This sets desired state to PAUSED (no new entries). Open trades may still be managed by a running loop.')) return;
  try{
    const d = await apiFetch('/api/bot/pause',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({})});
    _showToast(d.message||'Paused','ok'); await fetchBotStatus();
  }catch(e){ _showToast('Pause failed: '+e.message,'err'); }
}
async function stopBotProcess(){
  if(!confirm('Stop bot PROCESS? This kills the autonomous process. If positions are open, they may become unmanaged.')) return;
  try{
    let d = await apiFetch('/api/bot/stop-process',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({force:false})});
    if(d.blocked){
      if(!confirm(`${d.warning}\n\nForce stop process anyway?`)) return;
      d = await apiFetch('/api/bot/stop-process',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({force:true})});
    }
    _showToast(d.message|| (d.success?'Stopped':'Failed'), d.success?'ok':'err');
    await fetchBotStatus();
  }catch(e){ _showToast('Stop process failed: '+e.message,'err'); }
}
async function toggleBot(){ return runBot(); }
async function openRiskSettings(){
  const modal=document.getElementById('risk-modal'); if(!modal) return;
  modal.classList.remove('hidden');
  const status=document.getElementById('risk-save-status'); if(status) status.textContent='Loading...';
  try{
    const d=await apiFetch('/api/settings/risk');
    if(!d.success) throw new Error(d.error||'load failed');
    const f=document.getElementById('risk-form');
    const all={...(d.risk||{}), ...(d.user||{})};
    Object.entries(all).forEach(([k,v])=>{ const inp=f?.querySelector(`[name="${k}"]`); if(inp){ inp.value=v; }});
    if(f && d.ceilings){
      for(const [k,v] of Object.entries(d.ceilings)){ const inp=f.querySelector(`[name="${k}"]`); if(inp){ inp.max=v; inp.removeAttribute('title'); } }
      const ptr=f.querySelector('[name="per_trade_risk_pct"]'); if(ptr && d.ceilings.max_initial_risk_pct!=null){ ptr.max=d.ceilings.max_initial_risk_pct; ptr.removeAttribute('title'); }
      const dd=f.querySelector('[name="max_daily_drawdown_pct"]'); if(dd && d.ceilings.max_daily_loss_pct!=null){ dd.max=d.ceilings.max_daily_loss_pct; dd.removeAttribute('title'); }
      const wd=f.querySelector('[name="max_weekly_drawdown_pct"]'); if(wd && d.ceilings.max_weekly_loss_pct!=null){ wd.max=d.ceilings.max_weekly_loss_pct; wd.removeAttribute('title'); }
    }
    if(status) status.textContent='Loaded';
  }catch(e){ if(status) status.textContent='Error: '+e.message; }
}
async function saveRiskSettings(ev){
  ev.preventDefault();
  const f=ev.target; const status=document.getElementById('risk-save-status');
  const payload={};
  new FormData(f).forEach((v,k)=>{ payload[k]= v.includes('.')?parseFloat(v): (k==='max_simultaneous_positions'?parseInt(v,10):parseFloat(v)); });
  if(status) status.textContent='Saving...';
  try{
    const d=await apiFetch('/api/settings/risk',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    if(!d.success) throw new Error(d.error||'save failed');
    if(status) status.textContent='Saved. Restart bot to apply.';
    _showToast('Risk settings saved. Restart autonomous bot to apply.','ok');
  }catch(e){ if(status) status.textContent='Error: '+e.message; _showToast('Risk save failed: '+e.message,'err'); }
}
async function fixHealth(){
  const btn=document.getElementById('fix-health-btn');
  if(btn){ btn.disabled=true; btn.textContent='Fixing...'; }
  try{
    const d=await apiFetch('/api/system/recover',{method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({})});
    const msg=(d && (d.message || d.status || (d.success?'Recovery attempted':'Recovery failed'))) || 'Recovery done';
    _showToast(msg, d && d.success ? 'ok':'err');
    fetchSystemHealth(); fetchBotStatus(); fetchAccount();
  }catch(e){
    _showToast('Fix Health failed: '+e.message,'err');
  }finally{
    if(btn){ btn.disabled=false; btn.textContent='Fix Health'; }
  }
}
function _wireBotAndRisk(){
  document.getElementById('bot-toggle-btn')?.addEventListener('click', toggleBot);
  document.getElementById('bot-run-btn')?.addEventListener('click', runBot);
  document.getElementById('bot-pause-btn')?.addEventListener('click', pauseBot);
  document.getElementById('bot-stop-process-btn')?.addEventListener('click', stopBotProcess);
  document.getElementById('risk-settings-btn')?.addEventListener('click', openRiskSettings);
  document.getElementById('risk-settings-btn-top')?.addEventListener('click', openRiskSettings);
  document.getElementById('risk-modal-close')?.addEventListener('click', ()=>document.getElementById('risk-modal')?.classList.add('hidden'));
  document.getElementById('risk-modal')?.addEventListener('click', (e)=>{ if(e.target.id==='risk-modal') e.target.classList.add('hidden'); });
  document.getElementById('risk-form')?.addEventListener('submit', saveRiskSettings);
  document.getElementById('fix-health-btn')?.addEventListener('click', fixHealth);
  fetchBotStatus(); setInterval(fetchBotStatus, 5000);
}
if(document.readyState==='loading') document.addEventListener('DOMContentLoaded', _wireBotAndRisk); else _wireBotAndRisk();

// make perf/positions refresh more instantly on visible changes
const _origFetchPositions = fetchPositions;
fetchPositions = async function(){ await _origFetchPositions(); fetchPerformance(); };


document.addEventListener('visibilitychange', ()=>{ if(!document.hidden){ fetchAccount(); fetchPositions(); fetchPerformance(); fetchTradeTrials(); fetchSystemHealth(); fetchTrades(); } });


// --- Bot Voice ---
let _narratorUnavailable = false;
let _narratorTimer = null;
async function fetchNarratorFeed(){
  if (_narratorUnavailable) return;
  try{
    const d=await apiFetch('/api/narrator/feed?limit=100');
    if (d && d.success === false && /not found|unavailable|404/i.test(String(d.error||''))) {
      _narratorUnavailable = true;
      if (_narratorTimer) { clearInterval(_narratorTimer); _narratorTimer = null; }
      const el=document.getElementById('narrator-feed');
      if(el) el.innerHTML = '<div style="color:#888;">Narrator feed unavailable.</div>';
      return;
    }
    const el=document.getElementById('narrator-feed');
    if(!el) return;
    const feed=(d.feed||[]).slice(-100);
    const html = feed.map(m=>`<div style="margin-bottom:6px;padding:6px;border-left:3px solid ${m.level==='DANGER'?'#f44':m.level==='WARNING'?'#fa0':m.level==='TRADE'?'#4af':'#4a4'};"><div style="font-size:11px;color:#aaa;">${_esc(m.time||'')} [${_esc(m.level||'')}]</div><div>${_esc(m.text||'')}</div></div>`).join('') || '<div style="color:#888;">No messages yet.</div>';
    if(el._lastHtml!==html){ el._lastHtml=html; el.innerHTML=html; el.scrollTop = el.scrollHeight; }
  }catch(e){
    const msg = String(e && e.message || e || '');
    if (/404|not found/i.test(msg)) {
      _narratorUnavailable = true;
      if (_narratorTimer) { clearInterval(_narratorTimer); _narratorTimer = null; }
      const el=document.getElementById('narrator-feed');
      if(el) el.innerHTML = '<div style="color:#888;">Narrator feed unavailable.</div>';
    }
  }
}
async function sendChat(msg){
  const log=document.getElementById('chat-log');
  if(!msg) return;
  if(log) log.innerHTML += `<div style="margin:4px 0;"><b>You:</b> ${_esc(msg)}</div>`;
  try{
    const d=await apiFetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:msg})});
    const reply=(d && d.reply) ? d.reply : (d && d.error ? d.error : 'No reply');
    if(log){ log.innerHTML += `<div style="margin:4px 0;"><b>Bot:</b> ${_esc(reply)}</div>`; log.scrollTop=log.scrollHeight; }
  }catch(e){ if(log) log.innerHTML += `<div style="margin:4px 0;color:#f88;"><b>Bot:</b> Error</div>`; }
}
document.addEventListener('click',(e)=>{
  if(e.target && e.target.id==='chat-send'){
    const inp=document.getElementById('chat-input'); const msg=inp?inp.value.trim():''; if(inp) inp.value=''; sendChat(msg);
  }
  if(e.target && e.target.classList && e.target.classList.contains('chat-quick')){
    sendChat(e.target.getAttribute('data-q')||'');
  }
});
document.addEventListener('keydown',(e)=>{ if(e.target && e.target.id==='chat-input' && e.key==='Enter'){ const msg=e.target.value.trim(); e.target.value=''; sendChat(msg); }});
_narratorTimer = setInterval(fetchNarratorFeed, 5000);
setTimeout(fetchNarratorFeed, 1500);


function _wirePositionOverlayControls(){
  const L=document.getElementById('po-whatif-long');
  const S=document.getElementById('po-whatif-short');
  const C=document.getElementById('po-whatif-clear');
  if(L) L.onclick=()=>{ try{ window.PositionOverlay?.toggleWhatIf('BUY'); }catch(e){} };
  if(S) S.onclick=()=>{ try{ window.PositionOverlay?.toggleWhatIf('SELL'); }catch(e){} };
  if(C) C.onclick=()=>{ try{ window.PositionOverlay?.clearWhatIf(); }catch(e){} };
  _wireThemeAndLayers();
  fetchPlannedOverlay();
  setInterval(fetchPlannedOverlay, 15000);
  try{ window.PositionOverlay?.fetchEvStats(); setInterval(()=>window.PositionOverlay?.fetchEvStats(), 60000);}catch(e){}
}
function _wireThemeAndLayers(){
  const root=document.documentElement;
  const themeBtn=document.getElementById('theme-toggle');
  const cbBtn=document.getElementById('colorblind-toggle');
  const readLS=(k,d)=>{ try{ const v=localStorage.getItem(k); return v==null?d:v; }catch(e){ return d; } };
  const writeLS=(k,v)=>{ try{ localStorage.setItem(k,v); }catch(e){} };
  const applyTheme=()=>{ const m=readLS('vindex.theme','system'); if(m==='system') root.removeAttribute('data-theme'); else root.setAttribute('data-theme',m); if(themeBtn) themeBtn.textContent='Theme: '+m; };
  const applyCB=()=>{ const on=readLS('vindex.cb','0')==='1'; root.setAttribute('data-colorblind', on?'true':'false'); if(cbBtn) cbBtn.textContent=on?'CB:on':'CB'; };
  if(themeBtn) themeBtn.onclick=()=>{ const cur=readLS('vindex.theme','system'); const next=cur==='system'?'dark':cur==='dark'?'light':'system'; writeLS('vindex.theme',next); applyTheme(); try{ window.PositionOverlay?.render(); }catch(e){} };
  if(cbBtn) cbBtn.onclick=()=>{ const on=readLS('vindex.cb','0')==='1'; writeLS('vindex.cb', on?'0':'1'); applyCB(); try{ window.PositionOverlay?.render(); }catch(e){} };
  applyTheme(); applyCB();
  const panel=document.getElementById('chart-layers-panel');
  if(panel){
    panel.querySelectorAll('input[data-layer]').forEach(inp=>{
      const k='vindex.layer.'+inp.dataset.layer;
      const saved=readLS(k, inp.checked?'1':'0');
      inp.checked = saved==='1';
      inp.addEventListener('change',()=>{ writeLS(k, inp.checked?'1':'0'); try{ window.PositionOverlay?.setLayer(inp.dataset.layer, inp.checked); }catch(e){} });
      try{ window.PositionOverlay?.setLayer(inp.dataset.layer, inp.checked); }catch(e){}
    });
  }
}
async function fetchPlannedOverlay(){
  const el=document.getElementById('po-planned-status');
  try{
    const d = await apiFetch('/api/analysis/planned_overlay');
    if(d && d.valid){
      window.PositionOverlay?.setPlanned(d);
      if(el) el.textContent = `Planned overlay: ${d.side} setup (advisory)`;
    } else {
      window.PositionOverlay?.setPlanned(null);
      if(el) el.textContent = `No setup now (${(d&&d.reason)||'NO_SETUP'})`;
    }
  }catch(e){ if(el) el.textContent='Planned overlay: unavailable'; }
}


// --- Professional Analyst (read-only/advisory) ---

// --- Market News & Economic Intelligence (read-only/advisory) ---
async function fetchNewsIntelligence() {
  const status = document.getElementById('news-intel-status');
  const out = document.getElementById('news-intel-content');
  if (!out) return;
  if (status) status.textContent = 'Loading news/calendar (advisory)...';
  try {
    const [cal, news, risk] = await Promise.all([
      apiFetch('/api/analysis/economic_calendar?limit=50'),
      apiFetch('/api/analysis/news?limit=30'),
      apiFetch('/api/analysis/event_risk?window_minutes=180')
    ]);
    const esc = (v) => _esc(v == null ? '' : String(v));
    const fmt = (v) => esc(v || '—');
    const evRows = (cal.events || []).slice(0, 15).map(e => `<tr>
      <td>${fmt(e.scheduled_time_utc)}</td><td>${fmt(e.currency || e.country)}</td><td>${fmt(e.importance)}</td>
      <td>${fmt(e.name)}</td><td>${fmt(e.forecast)}</td><td>${fmt(e.actual)}</td><td>${fmt(e.previous)}</td><td>${fmt(e.status)}</td><td>${fmt(e.source)}</td>
    </tr>`).join('') || '<tr><td colspan="9">No calendar data.</td></tr>';
    const newsRows = (news.headlines || []).slice(0, 10).map(h => `<tr>
      <td>${fmt(h.published_time_utc || h.retrieved_time_utc)}</td><td>${fmt(h.source)}</td><td>${fmt(h.headline)}</td><td>${fmt(h.impact_assessment)}</td><td>${fmt(h.verified ? 'verified' : 'unverified')}</td>
    </tr>`).join('') || '<tr><td colspan="5">No headlines.</td></tr>';
    const riskItems = (risk.active_events || []).slice(0, 8).map(e => `<li>${fmt(e.importance)} ${fmt(e.name)} (${fmt(e.minutes_to_event)} min, ${fmt(e.status)})</li>`).join('') || '<li>No active high-risk window.</li>';
    if (status) status.textContent = `Calendar: ${cal.data_status || '—'} | News: ${news.data_status || '—'} | Event risk: ${risk.state || '—'} | Updated ${fmt(cal.generated_at)}`;
    out.innerHTML = `
      <div style="font-size:12px;color:#cbd5e1;">
        <div style="margin-bottom:8px;"><strong>Event Risk State:</strong> ${fmt(risk.state)} (advisory, no execution changes)</div>
        <div style="margin-bottom:8px;"><strong>Provider:</strong> ${fmt((cal.provider||{}).provider)} | configured=${fmt(String((cal.provider||{}).configured))} | ${fmt((cal.provider||{}).note)}</div>
        <div style="margin-bottom:8px;"><strong>Forex Factory (official reference):</strong> <a href="${esc((cal.provider||{}).forex_factory_url || 'https://www.forexfactory.com/calendar')}" target="_blank" rel="noopener noreferrer">${esc((cal.provider||{}).forex_factory_url || 'https://www.forexfactory.com/calendar')}</a> <span style="color:#94a3b8;">(external reference; no unauthorized scraping/copying)</span></div>
        <div style="margin-bottom:8px;"><strong>Active/upcoming risk window</strong><ul style="margin:6px 0 0 18px;">${riskItems}</ul></div>
        <div style="margin-bottom:8px;"><strong>Economic Calendar</strong>
          <div style="overflow:auto;"><table class="data-table" style="font-size:11px;"><thead><tr><th>Time UTC</th><th>Cur</th><th>Imp</th><th>Event</th><th>Forecast</th><th>Actual</th><th>Prev</th><th>Status</th><th>Source</th></tr></thead><tbody>${evRows}</tbody></table></div>
        </div>
        <div><strong>Market Headlines</strong>
          <div style="overflow:auto;"><table class="data-table" style="font-size:11px;"><thead><tr><th>Time UTC</th><th>Source</th><th>Headline</th><th>Impact</th><th>Verification</th></tr></thead><tbody>${newsRows}</tbody></table></div>
        </div>
        <div style="margin-top:8px;color:#94a3b8;">Advisory only. No fabricated news/data. If provider is unavailable, no-news does NOT mean no risk.</div>
      </div>`;
  } catch (e) {
    if (status) status.textContent = 'News intelligence unavailable: ' + (e && e.message ? e.message : String(e));
    out.innerHTML = '<div class="empty-state"><p>NEWS DATA UNAVAILABLE</p></div>';
  }
}
document.addEventListener('click', (e) => {
  const t = e.target;
  if (t && t.id === 'news-intel-refresh') { fetchNewsIntelligence(); }
});

function _paEsc(s){ return String(s??'').replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c])); }
function _paNum(v,d=2){ const n=Number(v); return Number.isFinite(n)?n.toFixed(d):'—'; }
function _paColorBias(b){ b=String(b||'').toLowerCase(); if(b.includes('bull')) return '#22c55e'; if(b.includes('bear')) return '#ef4444'; if(b.includes('wait')||b.includes('caution')||b.includes('mixed')) return '#f59e0b'; return '#94a3b8'; }
function _paBadge(text){
  const t=String(text||'—'); const c=_paColorBias(t);
  return `<span style="padding:2px 8px;border-radius:999px;background:${c}22;color:${c};border:1px solid ${c}55;font-size:12px;font-weight:600;">${_paEsc(t)}</span>`;
}
async function fetchProAnalyst(){
  const st=document.getElementById('pro-analyst-status');
  const out=document.getElementById('pro-analyst-report');
  if(st) st.textContent='Loading read-only analysis...';
  try{
    const r=await apiFetch('/api/analysis/pro');
    renderProAnalyst(r);
    if(st) st.textContent=`Updated ${new Date().toLocaleTimeString()} | data_status=${_paEsc(r.data_status||'—')} | advisory only`;
  }catch(e){
    if(st) st.textContent='Analysis unavailable: '+_paEsc(e.message||e);
    if(out) out.innerHTML='';
  }
}
function renderProAnalyst(r){
  const out=document.getElementById('pro-analyst-report'); if(!out) return;
  if(!r || typeof r!=='object'){ out.innerHTML='<div>No data</div>'; return; }
  const mo=r.market_overview||{}; const tf=r.timeframes||{}; const plan=r.trade_plan||{}; const lv=r.levels||{};
  const signal=String(r.signal||'NO TRADE');
  const sigColor=_paColorBias(signal);
  const price=_paNum(mo.price,2), spread=_paNum(mo.spread,2), atr=_paNum(mo.volatility_atr_m15,2);
  const tfs=['H4','H1','M15','M5','M1'];
  const tfRows=tfs.map(k=>{ const t=tf[k]||{}; const fvg=(t.fair_value_gaps||[]).length; const ob=(t.order_blocks||[]).length; const sw=(t.liquidity_sweeps||[]).length;
    return `<tr>
    <td>${k}</td>
    <td>${_paBadge(t.trend||t.status||'—')}</td>
    <td>${_paEsc(t.market_structure||'—')}<div style="font-size:11px;color:#94a3b8">BOS:${_paEsc(t.bos?.type||'—')} CHoCH:${_paEsc(t.choch?.type||'—')} | FVG:${fvg} OB:${ob} Sweep:${sw}</div></td>
    <td>EMA50 ${_paEsc(t.ema50_pos||'—')} / EMA200 ${_paEsc(t.ema200_pos||'—')} | RSI ${_paNum(t.rsi,1)} ${_paEsc(t.rsi_condition||'')} | MACD ${_paEsc(t.macd?.condition||'—')}</td>
    <td>${_paBadge(t.bias||'—')}<div style="font-size:11px;color:#94a3b8">${_paEsc(t.setup_state||'—')}</div></td>
  </tr>`; }).join('');
  const reasons=(r.reasons||[]).map(x=>`<li>${_paEsc(x)}</li>`).join('') || '<li>No reasons provided.</li>';
  const inv=(r.invalidation||[]).map(x=>`<li>${_paEsc(x)}</li>`).join('');
  const planRows=[['Direction',plan.direction],['Entry price',plan.entry_price],['Stop-loss',plan.stop_loss],['Take-profit 1',plan.take_profit_1],['Take-profit 2',plan.take_profit_2],['Risk-to-reward',plan.risk_to_reward],['Entry timeframe',plan.entry_timeframe],['Confirmation',plan.confirmation],['Confidence',plan.confidence]].map(([k,v])=>`<tr><th style="text-align:left;color:#94a3b8">${_paEsc(k)}</th><td>${_paEsc(v==null?'—':v)}</td></tr>`).join('');
  out.innerHTML=`
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:8px;">
      <div style="padding:12px;border:1px solid #334155;border-radius:8px;background:rgba(15,23,42,.35)"><div style="color:#94a3b8;font-size:12px">XAU/USD</div><div style="font-size:24px;font-weight:700;font-variant-numeric:tabular-nums">${price}</div><div style="font-size:12px;color:#94a3b8">Spread ${spread} | ATR(M15) ${atr}</div></div>
      <div style="padding:12px;border:1px solid #334155;border-radius:8px;background:rgba(15,23,42,.35)"><div style="color:#94a3b8;font-size:12px">Overall condition</div><div style="margin-top:4px">${_paBadge(mo.overall_condition||'—')}</div><div style="font-size:12px;color:#94a3b8;margin-top:6px">Last update: ${_paEsc(r.last_update||'—')}</div></div>
      <div style="padding:12px;border:1px solid ${sigColor}55;border-radius:8px;background:${sigColor}11"><div style="color:#94a3b8;font-size:12px">Signal</div><div style="font-size:28px;font-weight:800;color:${sigColor}">${_paEsc(signal)}</div><div style="font-size:12px;color:#94a3b8">Advisory only. No orders placed.</div></div>
    </div>
    <div style="padding:12px;border:1px solid #334155;border-radius:8px;background:rgba(15,23,42,.35)">
      <div style="font-weight:600;margin-bottom:8px">Multi-Timeframe Analysis</div>
      <div class="table-wrap"><table class="data-table"><thead><tr><th>TF</th><th>Trend</th><th>Market Structure</th><th>Indicator Confirmation</th><th>Bias</th></tr></thead><tbody>${tfRows}</tbody></table></div>
    </div>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:8px;">
      <div style="padding:12px;border:1px solid #334155;border-radius:8px;background:rgba(15,23,42,.35)">
        <div style="font-weight:600;margin-bottom:8px">Trade Execution Plan</div>
        <table class="data-table"><tbody>${planRows}</tbody></table>
      </div>
      <div style="padding:12px;border:1px solid #334155;border-radius:8px;background:rgba(15,23,42,.35)">
        <div style="font-weight:600;margin-bottom:8px">Reasons / Invalidation</div>
        <ul style="margin:0 0 8px 18px;color:#cbd5e1">${reasons}</ul>
        <div style="font-weight:600;margin:8px 0 4px;color:#94a3b8">Invalidation</div>
        <ul style="margin:0 0 0 18px;color:#cbd5e1">${inv}</ul>
      </div>
    </div>
    <div style="padding:12px;border:1px solid #334155;border-radius:8px;background:rgba(15,23,42,.35)">
      <div style="font-weight:600;margin-bottom:8px">Important Levels</div>
      <div style="font-size:12px;color:#cbd5e1">Resistance: ${_paEsc((lv.major_resistance||[]).map(x=>_paNum(x,2)).join(', ')||'—')} | Support: ${_paEsc((lv.major_support||[]).map(x=>_paNum(x,2)).join(', ')||'—')}</div>
      <div style="font-size:12px;color:#94a3b8;margin-top:4px">Buy-side liquidity: ${_paEsc(lv.buy_side_liquidity||'—')}</div>
      <div style="font-size:12px;color:#94a3b8">Sell-side liquidity: ${_paEsc(lv.sell_side_liquidity||'—')}</div>
      <div style="font-size:12px;color:#f59e0b;margin-top:8px">${_paEsc(r.disclaimer||'Advisory only.')}</div>
    </div>`;
}
document.addEventListener('DOMContentLoaded',()=>{
  const btn=document.getElementById('pro-analyst-refresh'); if(btn) btn.addEventListener('click', fetchProAnalyst);
  document.querySelectorAll('[data-tab="pro-analyst"]').forEach(el=>el.addEventListener('click', ()=>{ fetchProAnalyst(); }));
});


async function fetchVEIStatus() {
  const status = document.getElementById('vei-status');
  const content = document.getElementById('vei-content');
  if (!status || !content) return;
  status.textContent = 'Loading VEI shadow decisions...';
  try {
    const r = await fetch('/api/vei/summary', { cache: 'no-store' });
    const d = await r.json();
    if (!d.success) { status.textContent = 'VEI unavailable: ' + (d.error || 'unknown'); content.innerHTML=''; return; }
    const sum = d.summary || {};
    const by = sum.by_decision || {};
    status.textContent = `Shadow mode (no orders). Decisions: ${sum.total_decisions||0} (ACCEPT ${by.ACCEPT||0}, WAIT ${by.WAIT||0}, REJECT ${by.REJECT||0}, EXPIRED ${by.EXPIRED||0}). Shadow outcomes: ${sum.shadow_outcomes||0}.`;
    const latest = d.latest || [];
    if (!latest.length) { content.innerHTML = '<div class="muted">No VEI decisions recorded yet.</div>'; return; }
    const renderTargets = (x) => {
      const pa = x.proposed_alternative || {};
      const ladder = pa.target_ladder || [];
      const targets = ladder.length ? ladder : (pa.targets||[]).map((p,i)=>({rank:i+1,price:p,rr:(pa.rr_targets||[])[i],bucket:'TARGET',classification:'LEGACY',source_timeframe:'n/a',distance_from_entry:null,obstacle_count:null,valid:true,data_freshness:'UNKNOWN',recommended_exit_fraction:null}));
      if (!targets.length) return '<div style="font-size:12px;color:#94a3b8;margin-top:6px;">No TP ladder available.</div>';
      const rows = targets.map(t => {
        const price = t.price ?? t.target_price ?? '-';
        const rr = t.rr ?? t.risk_reward ?? '-';
        const dist = t.distance_from_entry ?? '-';
        const alloc = (t.recommended_exit_fraction!=null) ? (Number(t.recommended_exit_fraction)*100).toFixed(0)+'%' : '-';
        const rem = (t.remaining_position_after!=null) ? (Number(t.remaining_position_after)*100).toFixed(0)+'%' : '-';
        const obs = t.obstacle_count ?? ((t.obstacles||[]).length ?? '-');
        const fresh = t.data_freshness || (t.valid===false?'STALE':'n/a');
        const cls = t.bucket || t.classification || 'TARGET';
        const tf = t.source_timeframe || '-';
        return `<tr><td>${t.rank ?? '-'}</td><td>${price}</td><td>${cls}</td><td>${tf}</td><td>${rr}</td><td>${dist}</td><td>${obs}</td><td>${alloc}</td><td>${rem}</td><td>${fresh}</td></tr>`;
      }).join('');
      return `<details style="margin-top:8px;"><summary style="cursor:pointer;color:#93c5fd;font-size:12px;">TP ladder (${targets.length}) — no fixed cap</summary>
        <div style="overflow:auto;margin-top:6px;"><table class="positions-table" style="min-width:760px;font-size:11px;"><thead><tr><th>#</th><th>Price</th><th>Type</th><th>TF</th><th>RR</th><th>Dist</th><th>Obs</th><th>Alloc</th><th>Rem</th><th>Fresh</th></tr></thead><tbody>${rows}</tbody></table></div>
        <div style="font-size:11px;color:#64748b;margin-top:4px;">Analysis only. Suggested allocations are not execution orders. Stale/invalid targets must not be treated as executable.</div>
      </details>`;
    };
    content.innerHTML = latest.map(x => {
      const friendlyDecision = (dec) => {
        const d = String(dec || 'UNKNOWN').toUpperCase();
        if (d === 'WAIT') return 'Wait — no clear entry yet';
        if (d === 'ACCEPT') return 'Good setup (shadow only)';
        if (d === 'REJECT') return 'Skip — conditions not good';
        if (d === 'NO_TRADE') return 'No trade right now';
        if (d === 'NEUTRAL') return 'No clear direction';
        if (d === 'EXPIRED') return 'Expired — old setup';
        return d.replace(/_/g,' ');
      };
      const friendlyDirection = (dir) => {
        const d = String(dir || '').toUpperCase();
        if (d === 'BUY') return 'Buy idea';
        if (d === 'SELL') return 'Sell idea';
        if (d === 'NEUTRAL') return 'No clear direction';
        return dir || '';
      };
      const dec = x.decision || 'UNKNOWN';
      const color = dec==='ACCEPT' ? '#22c55e' : dec==='WAIT' ? '#f59e0b' : dec==='REJECT' ? '#ef4444' : '#94a3b8';
      const ev = (x.supporting_factors||[]).slice(0,3).join(' • ') || 'No supporting factors';
      const cf = (x.contradicting_factors||[]).slice(0,2).join(' • ');
      const blockers = (x.execution_blockers||[]).join(', ');
      const pa = x.proposed_alternative || {};
      const tcount = pa.target_count ?? (pa.target_ladder||pa.targets||[]).length ?? 0;
      return `<div style="border:1px solid #334155;border-radius:8px;padding:10px;background:#0f172a;">
        <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;"><strong>${x.symbol||'XAUUSD'} ${friendlyDirection(x.direction)} (${x.strategy||'vidollar'})</strong><span style="color:${color};font-weight:700;">${friendlyDecision(dec)}</span></div>
        <div style="font-size:12px;color:#cbd5e1;margin-top:4px;">Score: ${x.setup_quality_score ?? 'n/a'} | Data quality: ${x.data_reliability||'n/a'} | Affordable: ${x.execution_affordable===true?'YES':x.execution_affordable===false?'NO':'n/a'} | TP levels: ${tcount}</div>
        <div style="font-size:12px;color:#94a3b8;margin-top:4px;">${(x.explanation||'').slice(0,260)}</div>
        <div style="font-size:12px;color:#86efac;margin-top:4px;">Support: ${ev}</div>
        ${cf?`<div style="font-size:12px;color:#fca5a5;margin-top:2px;">Conflicts: ${cf}</div>`:''}
        ${blockers?`<div style="font-size:12px;color:#fbbf24;margin-top:2px;">Blockers: ${blockers}</div>`:''}
        ${renderTargets(x)}
        <div style="font-size:11px;color:#64748b;margin-top:4px;">${x.decision_timestamp||''}</div>
      </div>`;
    }).join('');
  } catch (e) {
    status.textContent = 'VEI load error: ' + e;
  }
}
document.addEventListener('click', (t)=>{ const el=t.target; if(el && el.id==='vei-refresh-btn'){ fetchVEIStatus(); } });
setTimeout(fetchVEIStatus, 2500);
