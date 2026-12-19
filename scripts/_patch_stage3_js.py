from pathlib import Path
p=Path('web/dashboard.js')
s=p.read_text(encoding='utf-8')
old='''function _wirePositionOverlayControls(){
  const L=document.getElementById('po-whatif-long');
  const S=document.getElementById('po-whatif-short');
  const C=document.getElementById('po-whatif-clear');
  if(L) L.onclick=()=>{ try{ window.PositionOverlay?.toggleWhatIf('BUY'); }catch(e){} };
  if(S) S.onclick=()=>{ try{ window.PositionOverlay?.toggleWhatIf('SELL'); }catch(e){} };
  if(C) C.onclick=()=>{ try{ window.PositionOverlay?.clearWhatIf(); }catch(e){} };
  fetchPlannedOverlay();
  setInterval(fetchPlannedOverlay, 15000);
  try{ window.PositionOverlay?.fetchEvStats(); setInterval(()=>window.PositionOverlay?.fetchEvStats(), 60000);}catch(e){}
}'''
new='''function _wirePositionOverlayControls(){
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
}'''
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
