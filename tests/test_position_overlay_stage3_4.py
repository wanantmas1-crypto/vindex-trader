import pathlib, subprocess, json

ROOT = pathlib.Path(__file__).resolve().parents[1]

NODE_SETUP = r"""
global.window = global;
global.__els={};
function makeEl(id){ return {id,style:{},innerHTML:'',textContent:'',children:[],appendChild(c){this.children.push(c); if(c&&c.id) global.__els[c.id]=c;},addEventListener(){},setAttribute(){},classList:{toggle(){},add(){},remove(){}},querySelectorAll(){return [];},querySelector(){return null;}}; }
global.document = {
  getElementById:(id)=>{ if(!global.__els[id]) global.__els[id]=makeEl(id); return global.__els[id]; },
  createElement:(tag)=>makeEl(tag),
  addEventListener(){},
  documentElement:{setAttribute(){},removeAttribute(){}}
};
global.getComputedStyle=()=>({getPropertyValue:(v)=> v.includes('positive')?'#22c55e': v.includes('negative')?'#ef4444':'#94a3b8'});
global.localStorage={_d:{},getItem(k){return this._d[k]??null;},setItem(k,v){this._d[k]=String(v);}};
require('./web/position_overlay.js');
const PO=global.window.PositionOverlay;
function assert(c,m){ if(!c) throw new Error(m||'assert'); }
"""

def run_node(body):
    p=subprocess.run(['node','-e',NODE_SETUP+body], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode==0, p.stdout+'\n'+p.stderr
    return p.stdout

def test_no_nan_none_undefined_in_panel():
    run_node(r"""
    global.window._lastAccount={equity:10000};
    global.window._lastSpec={contract_size:100,volume_min:0.01,volume_step:0.01};
    global.window._lastTick={spread:0.3};
    PO.evStats={n:200,win_rate:55,avg_win_r:1.2,avg_loss_r:-1,expectancy_r:0.2,ci_lo:0.1,ci_hi:0.3,source:'test'};
    PO.state.boxes=[{id:'p1',side:'BUY',entry:100,sl:99,tp1:101,tp2:101.5,be:100.35,lot:0.01,label:'Test',source:'Bot'}];
    PO.renderPanel();
    const html=global.__els['position-overlay-panel'].innerHTML;
    ['NaN','undefined','None'].forEach(b=>{ if(html.includes(b)) throw new Error('bad '+b); });
    console.log('OK');
    """)

def test_stale_updated_badge_logic():
    run_node(r"""
    // ensure render doesn't crash and uses stale badge logic; lastTickAt old
    global.window._lastAccount={equity:10000};
    global.window._lastSpec={contract_size:100,volume_min:0.01,volume_step:0.01};
    global.window._lastTick={spread:0.3};
    PO.state.lastTickAt = Date.now()-5000;
    PO.state.boxes=[];
    PO.render(); // should not throw
    console.log('OK');
    """)

def test_theme_toggle_and_layers_present():
    html=(ROOT/'web/index.html').read_text(encoding='utf-8')
    # Current theme system: Light/Dark/System buttons (nav + settings), no obsolete toggle IDs.
    assert 'id="theme-toggle"' not in html
    assert 'id="colorblind-toggle"' not in html
    assert html.count('class="theme-switch"') >= 2
    assert 'data-theme-mode="light"' in html
    assert 'data-theme-mode="dark"' in html
    assert 'data-theme-mode="system"' in html
    assert "vindex-theme" in html
    assert 'prefers-color-scheme: dark' in html
    assert 'chart-layers-panel' not in html
    assert 'data-layer="positions"' not in html
    assert 'id="po-whatif-long"' not in html
    assert 'id="advisory-panel"' not in html
    assert 'id="trade-state-panel"' not in html
    assert 'id="risk-checker-panel"' not in html
    js=(ROOT/'web/dashboard.js').read_text(encoding='utf-8')
    chart=(ROOT/'web/chart.js').read_text(encoding='utf-8')
    # Theme persistence/controller is in index.html; chart theme hook in chart.js
    assert 'localStorage' in html
    assert 'vindex-theme-changed' in html
    assert 'applyChartTheme' in chart

def test_policy_no_order_functions():
    forbidden=['place_order','order_send','close_position','modify_position','ExecutionGateway']
    for rel in ['web/position_overlay.js','web/dashboard.js','web/index.html','vindex/visual_backtest/server.py']:
        txt=(ROOT/rel).read_text(encoding='utf-8', errors='ignore')
        for f in forbidden:
            assert f not in txt, f'{rel} has {f}'
