from pathlib import Path
p=Path('web/position_overlay.js')
s=p.read_text(encoding='utf-8')
old='''  PO.state = {
    enabled: true,
    boxes: [], // {id,type,side,entry,sl,tp1,tp2,be,lot,label,source,ticket,magic,updatedAt}
    whatIf: null,
    planned: null,
    staleAfterMs: 3000,
    lastTickAt: 0,
    lastPosAt: 0,
    drag: null,
  };'''
new='''  PO.state = {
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
  PO.setLayer = function(k,v){ PO.state.layers[k]=!!v; PO.render(); PO.renderPanel(); };'''
if old in s:
    s=s.replace(old,new)
    # use css vars
    s=s.replace("const red='rgba(239,68,68,'; const green='rgba(34,197,94,'; const accent='rgba(148,163,184,';", "const style=getComputedStyle(document.documentElement); const posC=style.getPropertyValue('--color-positive').trim()||'#22c55e'; const negC=style.getPropertyValue('--color-negative').trim()||'#ef4444'; const toRgba=(hex,a)=>{ const h=hex.replace('#',''); const full=h.length===3?h.split('').map(x=>x+x).join(''):h; const n=parseInt(full,16); const r=(n>>16)&255,g=(n>>8)&255,b=n&255; return `rgba(${r},${g},${b},${a})`; }; const red=toRgba(negC,1).replace(',1)',','); const green=toRgba(posC,1).replace(',1)',',');")
    s=s.replace('if(PO.state.planned) boxes.push(PO.state.planned);\n    if(PO.state.whatIf) boxes.push(PO.state.whatIf);', 'if(PO.state.planned) boxes.push(PO.state.planned);\n    if(PO.state.whatIf) boxes.push(PO.state.whatIf);\n    if(!PO.state.layers.positions){ boxes.splice(0,boxes.length, ...(PO.state.whatIf?[PO.state.whatIf]:[]), ...(PO.state.planned?[PO.state.planned]:[])); }')
    # stale badge with updated Xs ago
    s=s.replace("b.textContent=`stale ${Math.max(0,Math.floor((Date.now()-(PO.state.lastTickAt||0))/1000))}s ago`;", "const age=Math.max(0,Math.floor((Date.now()-(PO.state.lastTickAt||0))/1000)); b.textContent=age>3?`stale ${age}s ago`:`updated ${age}s ago`; b.style.background=age>3?'rgba(71,85,105,.9)':'rgba(15,23,42,.75)';")
    # always show updated badge
    s=s.replace('    if(stale){\n      const b=document.createElement(\'div\');', '    {\n      const b=document.createElement(\'div\');')
    s=s.replace('      labelLayer.appendChild(b);\n    }\n  };', '      labelLayer.appendChild(b);\n    }\n  };',1)
    p.write_text(s,encoding='utf-8'); print('ok')
else:
    print('no')
