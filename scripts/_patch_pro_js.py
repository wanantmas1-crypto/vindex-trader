from pathlib import Path
p=Path('web/dashboard.js')
s=p.read_text(encoding='utf-8')
block=r'''

// --- Professional Analyst (read-only/advisory) ---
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
  const tfs=['H4','H1','M15','M5'];
  const tfRows=tfs.map(k=>{ const t=tf[k]||{}; return `<tr>
    <td>${k}</td>
    <td>${_paBadge(t.trend||t.status||'—')}</td>
    <td>${_paEsc(t.market_structure||'—')}</td>
    <td>EMA50 ${_paEsc(t.ema50_pos||'—')} / EMA200 ${_paEsc(t.ema200_pos||'—')} | RSI ${_paNum(t.rsi,1)} ${_paEsc(t.rsi_condition||'')} | MACD ${_paEsc(t.macd?.condition||'—')}</td>
    <td>${_paBadge(t.bias||'—')}</td>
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
'''
if 'fetchProAnalyst' not in s:
    p.write_text(s+block,encoding='utf-8')
    print('ok')
else:
    print('exists')
