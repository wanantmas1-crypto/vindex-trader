/* Position overlay & what-if tool - READ-ONLY / ADVISORY. Never places/modifies/closes orders. */
(function(){
  'use strict';
  const W = window;
  const PO = W.PositionOverlay = W.PositionOverlay || {};
  PO.state = {
    enabled: true,
    boxes: [],
    whatIf: null,
    planned: null,
    staleAfterMs: 3000,
    lastTickAt: 0,
    lastPosAt: 0,
    drag: null,
    layers: {ema:true,sr:true,sessions:true,news:true,positions:true,entries:true,partials:true},
  };
  PO.setLayer = function(k,v){ PO.state.layers[k]=!!v; PO.render(); PO.renderPanel(); };

  const clamp = (v,a,b)=>Math.max(a,Math.min(b,v));
  const num = (v)=>{ const n=Number(v); return Number.isFinite(n)?n:NaN; };
  const fmt = (v,d=2)=>{ const n=num(v); return Number.isFinite(n)?n.toFixed(d):'—'; };
  const esc = (s)=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const isBuy = (side)=>String(side||'').toUpperCase()==='BUY' || String(side||'').toUpperCase()==='LONG';

  PO.calc = {
    money(priceDist, contractSize, lot){ const d=num(priceDist), cs=num(contractSize), l=num(lot); if(![d,cs,l].every(Number.isFinite)) return NaN; return d*cs*l; },
    roundLot(lot, minLot, step){
      const l=num(lot), mn=num(minLot), st=num(step);
      if(![l,mn,st].every(Number.isFinite) || st<=0) return NaN;
      const floored = Math.floor((l+1e-12)/st)*st;
      return Math.max(mn, Number(floored.toFixed(8)));
    },
    costR(spread, slippage, riskDist){ const c=num(spread)+num(slippage); const r=num(riskDist); if(!Number.isFinite(c)||!Number.isFinite(r)||r<=0) return NaN; return c/r; },
    riskPct(riskMoney, equity){ const rm=num(riskMoney), eq=num(equity); if(!Number.isFinite(rm)||!Number.isFinite(eq)||eq<=0) return NaN; return (rm/eq)*100; },
    scenarios(box, spec, equity, costs){
      // box: {side,entry,sl,tp1,tp2,lot} spec: {contract_size,volume_min,volume_step} costs: {spread,slippage}
      const side = box.side; const buy=isBuy(side);
      const entry=num(box.entry), sl=num(box.sl), tp1=num(box.tp1), tp2=num(box.tp2);
      const lot=num(box.lot), cs=num(spec?.contract_size||100);
      const spread=num(costs?.spread)||0, slip=num(costs?.slippage)||0;
      const costMoney = (spread+slip)*cs*lot;
      const riskDist = Math.abs(entry-sl);
      const rDist = (p)=> riskDist>0 ? ((buy?(p-entry):(entry-p))/riskDist) : NaN;
      const moneyAt = (p, lots=lot)=>{ const dist = buy?(p-entry):(entry-p); return dist*cs*lots - costMoney*(lots/lot); };
      const riskMoney = riskDist*cs*lot + costMoney;
      const fullSL = -riskMoney;
      const tp1Lots = Math.max(0, Math.floor((lot*0.5 + 1e-12)/num(spec?.volume_step||0.01)) * num(spec?.volume_step||0.01));
      const tp2Lots = Math.max(0, Math.floor((lot*0.25 + 1e-12)/num(spec?.volume_step||0.01)) * num(spec?.volume_step||0.01));
      const runnerLots = Math.max(0, Number((lot - tp1Lots - tp2Lots).toFixed(8)));
      const be = buy ? entry + (spread+slip) : entry - (spread+slip);
      const tp1Money = moneyAt(tp1, tp1Lots);
      const tp2MoneyPart = moneyAt(tp2, tp2Lots);
      const runnerTarget = num(box.tpRunner) || (buy ? entry + riskDist*3 : entry - riskDist*3);
      const runnerMoney = moneyAt(runnerTarget, runnerLots);
      const scen = [
        {name:'Stopped out full', money:fullSL, r: riskDist>0?fullSL/(riskDist*cs*lot):-1},
        {name:'TP1 then breakeven', money:tp1Money, r: riskDist>0?tp1Money/(riskDist*cs*lot):NaN},
        {name:'TP1 then TP2', money:tp1Money+tp2MoneyPart, r: riskDist>0?(tp1Money+tp2MoneyPart)/(riskDist*cs*lot):NaN},
        {name:'Full run (TP1+TP2+runner target)', money:tp1Money+tp2MoneyPart+runnerMoney, r: riskDist>0?(tp1Money+tp2MoneyPart+runnerMoney)/(riskDist*cs*lot):NaN},
      ];
      return {riskMoney, riskPct: PO.calc.riskPct(riskMoney,equity), costMoney, costR: PO.calc.costR(spread+slip,0,riskDist), be, scen, tp1Lots,tp2Lots,runnerLots};
    }
  };

  function getChart(){ return W.lwcChart || W.chart || null; }
  function getSeries(){ return W.candlesSeries || W.candleSeries || null; }
  function getContainer(){ return document.getElementById('chart-container'); }

  PO.ensureLayer = function(){
    const c = getContainer(); if(!c) return null;
    let layer = document.getElementById('position-overlay-layer');
    if(!layer){
      layer = document.createElement('div');
      layer.id='position-overlay-layer';
      layer.style.cssText='position:absolute;inset:0;pointer-events:none;z-index:20;overflow:hidden;';
      c.style.position = c.style.position || 'relative';
      c.appendChild(layer);
    }
    let labelLayer = document.getElementById('position-overlay-labels');
    if(!labelLayer){
      labelLayer = document.createElement('div');
      labelLayer.id='position-overlay-labels';
      labelLayer.style.cssText='position:absolute;inset:0;pointer-events:none;z-index:21;overflow:hidden;font:11px/1.2 system-ui;';
      c.appendChild(labelLayer);
    }
    let note = document.getElementById('whatif-note');
    if(!note){
      note = document.createElement('div');
      note.id='whatif-note';
      note.style.cssText='position:absolute;left:8px;bottom:8px;z-index:22;font-size:11px;color:#94a3b8;background:rgba(15,23,42,.75);padding:4px 6px;border-radius:4px;pointer-events:none;display:none;';
      note.textContent='Planning only. This tool never places orders.';
      c.appendChild(note);
    }
    return {layer,labelLayer,note};
  };

  function clearLayer(){
    const l=document.getElementById('position-overlay-layer');
    const lb=document.getElementById('position-overlay-labels');
    if(l) l.innerHTML='';
    if(lb) lb.innerHTML='';
  }

  function yForPrice(price){
    const s=getSeries(); if(!s||!Number.isFinite(price)) return NaN;
    try { return s.priceToCoordinate(Number(price)); } catch(e){ return NaN; }
  }
  function priceForY(y){
    const s=getSeries(); if(!s||!Number.isFinite(y)) return NaN;
    try { return s.coordinateToPrice(Number(y)); } catch(e){ return NaN; }
  }

  function addBoxDiv(parent, x,y,w,h,cls,styleExtra=''){
    const d=document.createElement('div');
    d.className=cls;
    d.style.cssText=`position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${h}px;${styleExtra}`;
    parent.appendChild(d); return d;
  }
  function addLine(parent,x1,y,w,color,dashed=false,opacity=1){
    if(![x1,y,w].every(Number.isFinite)) return null;
    return addBoxDiv(parent,x1,y,w,1,'po-line',`background:${color};opacity:${opacity};${dashed?'background:repeating-linear-gradient(90deg,'+color+' 0,'+color+' 6px,transparent 6px,transparent 10px);':''}`);
  }
  function addLabel(labels,x,y,text,color,bg){
    if(![x,y].every(Number.isFinite)) return null;
    const d=document.createElement('div');
    d.style.cssText=`position:absolute;right:4px;top:${y-9}px;padding:2px 5px;border-radius:999px;background:${bg};color:${color};font-size:10px;white-space:nowrap;border:1px solid rgba(255,255,255,.08);pointer-events:none;`;
    d.textContent=text;
    labels.appendChild(d); return d;
  }

  PO.render = function(){
    const els = PO.ensureLayer(); if(!els) return;
    clearLayer();
    const chart=getChart(), series=getSeries(), cont=getContainer();
    if(!chart||!series||!cont) return;
    const w = cont.clientWidth||300;
    const {layer,labelLayer,note} = els;
    note.style.display = PO.state.whatIf ? 'block' : 'none';
    const stale = (Date.now() - (PO.state.lastTickAt||0)) > PO.state.staleAfterMs;
    layer.style.opacity = stale ? '0.45' : '1';
    labelLayer.style.opacity = stale ? '0.6' : '1';

    const boxes = [...(PO.state.boxes||[])];
    if(PO.state.planned) boxes.push(PO.state.planned);
    if(PO.state.whatIf) boxes.push(PO.state.whatIf);
    if(!PO.state.layers.positions){ boxes.splice(0,boxes.length, ...(PO.state.whatIf?[PO.state.whatIf]:[]), ...(PO.state.planned?[PO.state.planned]:[])); }

    boxes.forEach(box=>{
      const entry=num(box.entry), sl=num(box.sl), tp1=num(box.tp1), tp2=num(box.tp2), be=num(box.be);
      const buy=isBuy(box.side);
      const yE=yForPrice(entry), ySL=yForPrice(sl), yTP1=yForPrice(tp1), yTP2=yForPrice(tp2), yBE=yForPrice(be);
      if(!Number.isFinite(yE)) return;
      const x0=8, bw=Math.max(80,w-70);
      const red='rgba(239,68,68,', green='rgba(34,197,94,', accent='rgba(148,163,184,';
      // zones
      if(Number.isFinite(ySL)){
        const top=Math.min(yE,ySL), h=Math.abs(yE-ySL);
        addBoxDiv(layer,x0,top,bw,h,'po-zone',`background:${red}0.15);border:1px solid ${red}0.35);`);
      }
      if(Number.isFinite(yTP1)){
        const top=Math.min(yE,yTP1), h=Math.abs(yE-yTP1);
        addBoxDiv(layer,x0,top,bw,h,'po-zone',`background:${green}0.15);border:1px solid ${green}0.35);`);
      }
      if(Number.isFinite(yTP2)){
        const top=Math.min(yE,yTP2), h=Math.abs(yE-yTP2);
        addBoxDiv(layer,x0,top,bw,h,'po-zone-tp2',`background:${green}0.10);border:1px dashed ${green}0.35);`);
      }
      // lines
      addLine(layer,x0,yE,bw,'rgba(148,163,184,0.95)',false,1);
      if(Number.isFinite(ySL)) addLine(layer,x0,ySL,bw,'rgba(239,68,68,0.95)',false,1);
      if(Number.isFinite(yTP1)) addLine(layer,x0,yTP1,bw,'rgba(34,197,94,0.95)',false,1);
      if(Number.isFinite(yTP2)) addLine(layer,x0,yTP2,bw,'rgba(34,197,94,0.95)',true,1);
      if(Number.isFinite(yBE)) addLine(layer,x0,yBE,bw,'rgba(245,158,11,0.95)',true,1);
      // labels
      const eq = Number(W._lastAccount?.equity);
      const spec = W._lastSpec || {contract_size:100,volume_min:0.01,volume_step:0.01};
      const lot = Number(box.lot||spec.volume_min||0.01);
      const riskDist=Math.abs(entry-sl);
      const cs=num(spec.contract_size||100);
      const moneyR = (p)=>{ if(!Number.isFinite(p)||!Number.isFinite(riskDist)||riskDist<=0) return {m:NaN,r:NaN}; const dist=buy?(p-entry):(entry-p); return {m:dist*cs*lot, r:dist/riskDist}; };
      const eM=moneyR(entry), slM=moneyR(sl), tp1M=moneyR(tp1), tp2M=moneyR(tp2), beM=moneyR(be);
      addLabel(labelLayer,w,yE,`Entry ${fmt(entry)} ${fmt(eM.m,2)}$ ${fmt(eM.r,2)}R`,'#e2e8f0','rgba(51,65,85,.95)');
      if(Number.isFinite(ySL)) addLabel(labelLayer,w,ySL,`SL ${fmt(sl)} ${fmt(slM.m,2)}$ ${fmt(slM.r,2)}R`,'#fecaca','rgba(127,29,29,.9)');
      if(Number.isFinite(yTP1)) addLabel(labelLayer,w,yTP1,`TP1 ${fmt(tp1)} ${fmt(tp1M.m,2)}$ ${fmt(tp1M.r,2)}R`,'#bbf7d0','rgba(20,83,45,.9)');
      if(Number.isFinite(yTP2)) addLabel(labelLayer,w,yTP2,`TP2 ${fmt(tp2)} ${fmt(tp2M.m,2)}$ ${fmt(tp2M.r,2)}R`,'#bbf7d0','rgba(20,83,45,.75)');
      if(Number.isFinite(yBE)) addLabel(labelLayer,w,yBE,`BE ${fmt(be)} ${fmt(beM.m,2)}$ ${fmt(beM.r,2)}R`,'#fde68a','rgba(120,53,15,.85)');

      // what-if drag handles
      if(box.id==='whatif'){
        const handle = (yy, key, color)=>{
          if(!Number.isFinite(yy)) return;
          const hdl=document.createElement('div');
          hdl.style.cssText=`position:absolute;left:${x0+bw-10}px;top:${yy-6}px;width:12px;height:12px;border-radius:2px;background:${color};cursor:ns-resize;pointer-events:auto;border:1px solid rgba(255,255,255,.5);`;
          hdl.title=`Drag ${key}`;
          hdl.addEventListener('pointerdown',(ev)=>{ ev.preventDefault(); PO.state.drag={key, startY:ev.clientY, startPrice:num(box[key])}; hdl.setPointerCapture(ev.pointerId); });
          hdl.addEventListener('pointermove',(ev)=>{ if(!PO.state.drag||PO.state.drag.key!==key) return; const p=priceForY(ev.offsetY+yy-ev.clientY?ev.clientY:ev.clientY); });
          layer.appendChild(hdl);
        };
        // simpler: transparent drag zones across width
        const mk = (yy,key,color)=>{
          if(!Number.isFinite(yy)) return;
          const z=document.createElement('div');
          z.style.cssText=`position:absolute;left:${x0}px;top:${yy-5}px;width:${bw}px;height:10px;cursor:ns-resize;pointer-events:auto;`;
          z.innerHTML=`<div style="position:absolute;right:0;top:2px;width:12px;height:6px;background:${color};border:1px solid #fff;"></div>`;
          z.addEventListener('pointerdown',(ev)=>{ ev.preventDefault(); PO.state.drag={key, pointerId:ev.pointerId}; z.setPointerCapture(ev.pointerId); });
          z.addEventListener('pointermove',(ev)=>{ if(!PO.state.drag||PO.state.drag.key!==key) return; const rect=getContainer().getBoundingClientRect(); const y=ev.clientY-rect.top; const p=priceForY(y); if(Number.isFinite(p)){ box[key]=Number(p.toFixed(2)); PO.updateWhatIfDerived(); PO.render(); PO.renderPanel(); } });
          z.addEventListener('pointerup',()=>{ PO.state.drag=null; });
          layer.appendChild(z);
        };
        mk(ySL,'sl','rgba(239,68,68,.95)');
        mk(yTP1,'tp1','rgba(34,197,94,.95)');
        mk(yTP2,'tp2','rgba(34,197,94,.75)');
        mk(yE,'entry','rgba(148,163,184,.95)');
      }

      // top label
      const top=document.createElement('div');
      top.style.cssText=`position:absolute;left:${x0+6}px;top:${Math.min(yE,ySL||yE,yTP1||yE,yTP2||yE)-22}px;padding:2px 6px;border-radius:4px;font-size:11px;background:rgba(15,23,42,.85);color:#e2e8f0;pointer-events:none;border:1px solid rgba(148,163,184,.25);`;
      top.textContent = `${box.label||box.side} ${box.source? '('+box.source+')':''}`;
      labelLayer.appendChild(top);
    });
    // stale badge
    {
      const b=document.createElement('div');
      b.style.cssText='position:absolute;right:8px;top:8px;padding:4px 8px;border-radius:4px;background:rgba(71,85,105,.9);color:#e2e8f0;font-size:11px;pointer-events:none;';
      const age=Math.max(0,Math.floor((Date.now()-(PO.state.lastTickAt||0))/1000)); b.textContent=age>3?`stale ${age}s ago`:`updated ${age}s ago`; b.style.background=age>3?'rgba(71,85,105,.9)':'rgba(15,23,42,.75)';
      labelLayer.appendChild(b);
    }
  };

  PO.updateWhatIfDerived = function(){
    const b=PO.state.whatIf; if(!b) return;
    const buy=isBuy(b.side); const entry=num(b.entry), sl=num(b.sl);
    const riskDist=Math.abs(entry-sl);
    if(Number.isFinite(riskDist) && riskDist>0){
      b.tp1 = buy ? entry + riskDist : entry - riskDist;
      b.tp2 = buy ? entry + riskDist*1.5 : entry - riskDist*1.5;
      b.tpRunner = buy ? entry + riskDist*3 : entry - riskDist*3;
      const spread=num(W._lastTick?.spread) || 0.30; const slip=0.05;
      b.be = buy ? entry + spread + slip : entry - spread - slip;
    }
  };

  PO.evStats = PO.evStats || {n:0,win_rate:0,avg_win_r:0,avg_loss_r:0,expectancy_r:0,ci_lo:0,ci_hi:0,source:'none'};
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
  };

  PO.setPositions = function(positions){
    const spec=W._lastSpec||{contract_size:100,volume_min:0.01,volume_step:0.01};
    PO.state.boxes = (positions||[]).map(p=>{
      const side = String(p.direction||p.type||'').toUpperCase();
      const buy=isBuy(side);
      const entry=num(p.open_price??p.entry_price??p.price_open);
      const sl=num(p.stop_loss??p.sl);
      const tp=num(p.take_profit??p.tp);
      const lot=num(p.volume??p.lot??(spec.volume_min||0.01));
      const riskDist=Math.abs(entry-sl);
      const tp1 = Number.isFinite(tp)?tp:(Number.isFinite(riskDist)&&riskDist>0?(buy?entry+riskDist:entry-riskDist):NaN);
      const tp2 = Number.isFinite(riskDist)&&riskDist>0?(buy?entry+riskDist*1.5:entry-riskDist*1.5):NaN;
      const spread=num(W._lastTick?.spread)||0.3; const slip=0.05;
      const be = buy?entry+spread+slip:entry-spread-slip;
      const magic = p.magic ?? 0;
      return {id:'pos-'+(p.ticket||Math.random()), type:'position', side, entry, sl, tp1, tp2, be, lot, ticket:p.ticket, magic, label:`#${p.ticket||'?'} ${side}`, source: (Number(magic)!==0?'Bot':'Manual')};
    });
    PO.state.lastPosAt = Date.now();
    PO.render(); PO.renderPanel();
  };

  PO.setPlanned = function(plan){
    // plan: {side,entry,sl,tp1,tp2,lot,reason,valid}
    if(!plan || !plan.valid){ PO.state.planned=null; PO.render(); PO.renderPanel(); return; }
    const buy=isBuy(plan.side);
    const entry=num(plan.entry), sl=num(plan.sl), tp1=num(plan.tp1), tp2=num(plan.tp2);
    const spread=num(W._lastTick?.spread)||0.3, slip=0.05;
    PO.state.planned = {id:'planned',type:'planned',side:plan.side,entry,sl,tp1,tp2,be:buy?entry+spread+slip:entry-spread-slip,lot:num(plan.lot)||0.01,label:`Planned ${plan.side}`,source:'TPS'};
    PO.render(); PO.renderPanel();
  };

  PO.toggleWhatIf = function(side){
    const cur=W._lastTick || {}; const price=num(cur.bid)||num(cur.ask)||num(W._lastChartPrice)||0;
    if(!Number.isFinite(price)||price<=0) return;
    const buy=isBuy(side); const atr=Number(W._lastAnalysis?.atr||W._lastAnalysis?.atr_m1||2.5) || 2.5;
    const entry=price; const sl= buy?entry-atr:entry+atr;
    PO.state.whatIf={id:'whatif',type:'whatif',side:buy?'BUY':'SELL',entry,sl,tp1:0,tp2:0,be:0,lot:Number((W._lastSpec?.volume_min||0.01)),label:`What-if ${buy?'Long':'Short'}`,source:'Planning only'};
    PO.updateWhatIfDerived(); PO.render(); PO.renderPanel();
  };
  PO.clearWhatIf = function(){ PO.state.whatIf=null; PO.render(); PO.renderPanel(); };

  PO.onTick = function(tick){
    PO.state.lastTickAt = Date.now();
    // throttle render to 5/s
    const now=Date.now();
    if(!PO._lastRender || now-PO._lastRender>200){ PO._lastRender=now; PO.render(); PO.renderPanel(); }
  };

  PO.init = function(){
    PO.ensureLayer();
    const chart=getChart();
    if(chart && chart.timeScale){
      try{ chart.timeScale().subscribeVisibleLogicalRangeChange(()=>{ PO.render(); }); }catch(e){}
    }
    window.addEventListener('resize', ()=>PO.render());
    setInterval(()=>{ PO.render(); }, 1000); // stale badge / follow
  };
})();
