from pathlib import Path
p=Path('web/dashboard.js')
s=p.read_text(encoding='utf-8')
changes=0

# init
old1='''        console.log('LightweightCharts initialized successfully');
        
    } catch (error) {'''
new1='''        console.log('LightweightCharts initialized successfully');
        try{ window.PositionOverlay?.init(); }catch(e){ console.warn('PO init',e); }
        _wirePositionOverlayControls();
        
    } catch (error) {'''
if old1 in s:
    s=s.replace(old1,new1); changes+=1

# positions display hook
old2='''    _lastPositions = Array.isArray(positions) ? positions : [];
    renderTradeStateCards(_lastPositions);
    if (!openPositionsList) return;'''
new2='''    _lastPositions = Array.isArray(positions) ? positions : [];
    try{ window.PositionOverlay?.setPositions(_lastPositions); }catch(e){}
    renderTradeStateCards(_lastPositions);
    if (!openPositionsList) return;'''
# replace only first occurrence in updatePositionsDisplay
s=s.replace(old2,new2,1); changes+=1

# WS tick hook
old3='''            case 'market_tick': {
                const t0 = performance.now();
                console.log('Market tick:', data.bid, data.ask);
                window._lastTick = data;
                _lastTickMs = Date.now();
                updateMarketTickDisplay(data);
                updateCurrentCandle(data);
                renderTradeStateCards(_lastPositions||[]);
                _advMarkUpdated();
                requestAnimationFrame(()=>_recordLatency(performance.now()-t0));
                break;
            }'''
new3='''            case 'market_tick': {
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
            }'''
if old3 in s:
    s=s.replace(old3,new3); changes+=1

# positions WS
old4='''            case 'positions_update':
                console.log('Positions update:', data.length);
                updatePositionsDisplay(data);
                renderTradeStateCards(Array.isArray(data)?data:[]);
                _advMarkUpdated();
                break;'''
new4='''            case 'positions_update':
                console.log('Positions update:', data.length);
                updatePositionsDisplay(data);
                renderTradeStateCards(Array.isArray(data)?data:[]);
                try{ window.PositionOverlay?.setPositions(Array.isArray(data)?data:[]); }catch(e){}
                _advMarkUpdated();
                break;'''
if old4 in s:
    s=s.replace(old4,new4); changes+=1

# add control wiring + planned fetch
helper=r'''
function _wirePositionOverlayControls(){
  const L=document.getElementById('po-whatif-long');
  const S=document.getElementById('po-whatif-short');
  const C=document.getElementById('po-whatif-clear');
  if(L) L.onclick=()=>{ try{ window.PositionOverlay?.toggleWhatIf('BUY'); }catch(e){} };
  if(S) S.onclick=()=>{ try{ window.PositionOverlay?.toggleWhatIf('SELL'); }catch(e){} };
  if(C) C.onclick=()=>{ try{ window.PositionOverlay?.clearWhatIf(); }catch(e){} };
  fetchPlannedOverlay();
  setInterval(fetchPlannedOverlay, 15000);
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
'''
if 'function _wirePositionOverlayControls' not in s:
    s += '\n' + helper
    changes+=1

p.write_text(s,encoding='utf-8')
print('changes',changes)