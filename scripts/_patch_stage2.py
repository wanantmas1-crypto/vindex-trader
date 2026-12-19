from pathlib import Path
p=Path('web/position_overlay.js')
s=p.read_text(encoding='utf-8')

old_panel=r'''  PO.renderPanel = function(){
    // stage 2 will fill; keep simple placeholder for stage 1
    const panel=document.getElementById('position-overlay-panel');
    if(!panel) return;
    const boxes=[...(PO.state.boxes||[])]; if(PO.state.planned) boxes.push(PO.state.planned); if(PO.state.whatIf) boxes.push(PO.state.whatIf);
    if(!boxes.length){ panel.innerHTML='<div style="color:#94a3b8;font-size:12px;">No position overlays. <span style="color:#64748b">Planning only. This tool never places orders.</span></div>'; return; }
    panel.innerHTML = boxes.map(b=>{
      const buy=isBuy(b.side); const eq=Number(W._lastAccount?.equity); const spec=W._lastSpec||{contract_size:100,volume_min:0.01,volume_step:0.01};
      const s=PO.calc.scenarios(b,spec,eq,{spread:Number(W._lastTick?.spread)||0.3,slippage:0.05});
      const rp = s.riskPct; const rc = !Number.isFinite(rp)?'#94a3b8':(rp<=1?'#22c55e':rp<=2?'#f59e0b':'#ef4444');
      const lossStyle='font-size:14px;font-weight:700;color:#ef4444'; const profStyle='font-size:12px;font-weight:600;color:#22c55e';
      return `<div style="border:1px solid #334155;border-radius:8px;padding:8px;margin-bottom:8px;background:rgba(15,23,42,.35)">
        <div style="font-weight:600;margin-bottom:4px">${esc(b.label||b.side)} <span style="color:#94a3b8;font-weight:400">${esc(b.source||'')}</span></div>
        <div>Loss if SL: <span style="${lossStyle}">${fmt(s.riskMoney,2)}$ (${fmt(s.scen[0].r,2)}R)</span> | Risk: <span style="color:${rc}">${fmt(rp,2)}%</span></div>
        <div>TP1: <span style="${profStyle}">${fmt(PO.calc.money(Math.abs(num(b.tp1)-num(b.entry)),spec.contract_size||100,num(b.lot)),2)}$</span> TP2: <span style="${profStyle}">${fmt(PO.calc.money(Math.abs(num(b.tp2)-num(b.entry)),spec.contract_size||100,num(b.lot)),2)}$</span></div>
        <div style="color:#94a3b8;font-size:11px">Planning only. This tool never places orders.</div>
      </div>`;
    }).join('');
  };'''

new_panel=r'''  PO.evStats = PO.evStats || {n:0,win_rate:0,avg_win_r:0,avg_loss_r:0,expectancy_r:0,ci_lo:0,ci_hi:0,source:'none'};
  PO.fetchEvStats = async function(){
    try{
      const d = await fetch('/api/analysis/ev_stats').then(r=>r.json());
      if(d && typeof d==='object') PO.evStats = Object.assign({n:0,win_rate:0,avg_win_r:0,avg_loss_r:0,expectancy_r:0,ci_lo:0,ci_hi:0,source:'none'}, d);
    }catch(e){}
  };
  PO.renderPanel = function(){
    const panel=document.getElementById('position-overlay-panel');
    if(!panel) return;
    const boxes=[...(PO.state.boxes||[])]; if(PO.state.planned) boxes.push(PO.state.planned); if(PO.state.whatIf) boxes.push(PO.state.whatIf);
    if(!boxes.length){ panel.innerHTML='<div style="color:#94a3b8;font-size:12px;">No position overlays. <span style="color:#64748b">Planning only. This tool never places orders.</span></div>'; return; }
    panel.innerHTML = boxes.map(b=>{
      const buy=isBuy(b.side); const eq=Number(W._lastAccount?.equity); const spec=W._lastSpec||{contract_size:100,volume_min:0.01,volume_step:0.01};
      const lotRaw=num(b.lot)||num(spec.volume_min)||0.01;
      const lot=PO.calc.roundLot(lotRaw, spec.volume_min||0.01, spec.volume_step||0.01);
      b.lot=lot;
      const spread=num(W._lastTick?.spread)||0.3; const slip=0.05;
      const s=PO.calc.scenarios(b,spec,eq,{spread,slippage:slip});
      const rp=s.riskPct; const rc=!Number.isFinite(rp)?'#94a3b8':(rp<=1?'#22c55e':rp<=2?'#f59e0b':'#ef4444');
      const riskDist=Math.abs(num(b.entry)-num(b.sl));
      const cs=num(spec.contract_size||100);
      const costMoney=(spread+slip)*cs*lot;
      const costR = riskDist>0 ? (spread+slip)/riskDist : NaN;
      const minLot=num(spec.volume_min||0.01);
      const minLotRiskMoney = riskDist*cs*minLot + (spread+slip)*cs*minLot;
      const minLotRiskPct = eq>0 ? (minLotRiskMoney/eq*100) : NaN;
      const minLotExceeds = Number.isFinite(minLotRiskPct) && minLotRiskPct > 3.0;
      const lossStyle='font-size:14px;font-weight:700;color:#ef4444'; const profStyle='font-size:12px;font-weight:600;color:#22c55e';
      const moneyAtR = (r)=> riskDist*cs*lot*r;
      const tp1Money = moneyAtR(1.0) - costMoney; const tp2Money = moneyAtR(1.5) - costMoney; const runnerMoney = moneyAtR(3.0) - costMoney;
      const scenRows = s.scen.map(x=>`<tr><td>${esc(x.name)}</td><td style="color:${x.money>=0?'#22c55e':'#ef4444'}">${fmt(x.money,2)} $</td><td>${fmt(x.r,2)}R</td></tr>`).join('');
      const ev=PO.evStats||{}; const n=Number(ev.n||0); const ciLo=num(ev.ci_lo); const ciHi=num(ev.ci_hi);
      const evOk = n>=100 && Number.isFinite(ciLo) && Number.isFinite(ciHi) && !(ciLo<=0 && ciHi>=0);
      const evHtml = evOk
        ? `<div style="font-size:12px;color:#cbd5e1">Expected value about ${fmt(ev.expectancy_r,3)}R per trade (CI ${fmt(ciLo,3)} to ${fmt(ciHi,3)}, n=${n}). <span style="color:#94a3b8">Based on past data, not a forecast.</span></div>`
        : `<div style="font-size:12px;color:#94a3b8">No proven edge (n=${n}, CI ${fmt(ciLo,3)} to ${fmt(ciHi,3)}). <span style="color:#94a3b8">Based on past data, not a forecast.</span></div>`;
      return `<div style="border:1px solid #334155;border-radius:8px;padding:8px;margin-bottom:8px;background:rgba(15,23,42,.35)">
        <div style="font-weight:600;margin-bottom:4px">${esc(b.label||b.side)} <span style="color:#94a3b8;font-weight:400">${esc(b.source||'')}</span> <span style="color:#64748b;font-size:11px">lot ${fmt(lot,2)}</span></div>
        <div>Loss if SL: <span style="${lossStyle}">${fmt(s.riskMoney,2)} $ (${fmt(-1,2)}R)</span> <span style="margin-left:8px">Risk: <span style="color:${rc};font-weight:600">${fmt(rp,2)}% of equity</span></span></div>
        <div>Profit TP1: <span style="${profStyle}">${fmt(tp1Money,2)} $ (1.00R)</span> | TP2: <span style="${profStyle}">${fmt(tp2Money,2)} $ (1.50R)</span> | Runner: <span style="${profStyle}">${fmt(runnerMoney,2)} $ (3.00R)</span></div>
        <div style="font-size:12px;color:#cbd5e1;margin-top:4px">Cost: ${fmt(costMoney,2)} $ (spread+slippage), cost_R ${fmt(costR,3)} ${Number.isFinite(costR)&&costR>0.15?'<span style="color:#f59e0b;font-weight:600">WARN cost_R>0.15</span>':''}</div>
        ${minLotExceeds?'<div style="color:#ef4444;font-size:12px;font-weight:600">MIN_LOT_EXCEEDS_RISK: minimum lot exceeds the 3% equity cap at this stop distance.</div>':''}
        <table style="width:100%;font-size:12px;margin-top:6px;border-collapse:collapse"><thead><tr><th style="text-align:left;color:#94a3b8">Scenario</th><th style="text-align:left;color:#94a3b8">Money</th><th style="text-align:left;color:#94a3b8">R</th></tr></thead><tbody>${scenRows}</tbody></table>
        ${evHtml}
        <div style="color:#94a3b8;font-size:11px;margin-top:4px">Planning only. This tool never places orders.</div>
      </div>`;
    }).join('');
  };'''
if old_panel not in s:
    print('not found')
else:
    p.write_text(s.replace(old_panel,new_panel),encoding='utf-8')
    print('ok')