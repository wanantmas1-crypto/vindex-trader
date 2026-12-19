from pathlib import Path
p=Path('web/dashboard.js')
s=p.read_text(encoding='utf-8')
old="""  const tfs=['H4','H1','M15','M5'];
  const tfRows=tfs.map(k=>{ const t=tf[k]||{}; return `<tr>
    <td>${k}</td>
    <td>${_paBadge(t.trend||t.status||'—')}</td>
    <td>${_paEsc(t.market_structure||'—')}</td>
    <td>EMA50 ${_paEsc(t.ema50_pos||'—')} / EMA200 ${_paEsc(t.ema200_pos||'—')} | RSI ${_paNum(t.rsi,1)} ${_paEsc(t.rsi_condition||'')} | MACD ${_paEsc(t.macd?.condition||'—')}</td>
    <td>${_paBadge(t.bias||'—')}</td>
  </tr>`; }).join('');"""
new="""  const tfs=['H4','H1','M15','M5','M1'];
  const tfRows=tfs.map(k=>{ const t=tf[k]||{}; const fvg=(t.fair_value_gaps||[]).length; const ob=(t.order_blocks||[]).length; const sw=(t.liquidity_sweeps||[]).length;
    return `<tr>
    <td>${k}</td>
    <td>${_paBadge(t.trend||t.status||'—')}</td>
    <td>${_paEsc(t.market_structure||'—')}<div style="font-size:11px;color:#94a3b8">BOS:${_paEsc(t.bos?.type||'—')} CHoCH:${_paEsc(t.choch?.type||'—')} | FVG:${fvg} OB:${ob} Sweep:${sw}</div></td>
    <td>EMA50 ${_paEsc(t.ema50_pos||'—')} / EMA200 ${_paEsc(t.ema200_pos||'—')} | RSI ${_paNum(t.rsi,1)} ${_paEsc(t.rsi_condition||'')} | MACD ${_paEsc(t.macd?.condition||'—')}</td>
    <td>${_paBadge(t.bias||'—')}<div style="font-size:11px;color:#94a3b8">${_paEsc(t.setup_state||'—')}</div></td>
  </tr>`; }).join('');"""
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
