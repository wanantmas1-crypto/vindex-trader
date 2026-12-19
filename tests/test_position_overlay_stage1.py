import json, subprocess, sys, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[1]

FORBIDDEN_ORDER = ['place_order', 'order_send', 'close_position', 'modify_position', 'ExecutionGateway']

def _read(rel):
    return (ROOT / rel).read_text(encoding='utf-8', errors='ignore')


def test_policy_no_order_functions_in_ui_and_overlay():
    for rel in ['web/dashboard.js', 'web/index.html', 'web/position_overlay.js', 'vindex/visual_backtest/server.py']:
        txt = _read(rel)
        for f in FORBIDDEN_ORDER:
            assert f not in txt, f'{rel} contains forbidden {f}'


def test_planned_overlay_handler_no_order_functions():
    src = _read('vindex/visual_backtest/server.py')
    blocks = re.findall(r"(def _handle_api_analysis_[a-z_]+\(self.*?\):.*?)(?=\n    def |\Z)", src, re.S)
    names = [b.split('(')[0].replace('def ','').strip() for b in blocks]
    assert '_handle_api_analysis_planned_overlay' in names
    for block in blocks:
        for f in FORBIDDEN_ORDER + ['broker.place_order', 'mt5.order_send']:
            assert f not in block, f'{f} found in analysis handler'


def test_overlay_no_nan_none_undefined_render_literals():
    js = _read('web/position_overlay.js')
    # fmt() returns '—' for non-finite; user-visible strings should not render NaN/undefined/None
    for bad in ['>NaN<', '>undefined<', '>None<', 'NaN$', 'undefined$', 'None$']:
        assert bad not in js
    assert "return Number.isFinite(n)?n.toFixed(d):'—'" in js


def test_whatif_drag_no_network_order_calls():
    js = _read('web/position_overlay.js')
    # drag handlers / what-if interactions must not place/change orders.
    # read-only analysis fetch is allowed; order endpoints/functions are forbidden.
    assert 'XMLHttpRequest' not in js
    assert '/api/orders' not in js.lower()
    assert '/api/execution' not in js.lower()
    assert 'sendOrder' not in js
    assert 'placeOrder' not in js
    assert 'closeOrder' not in js
    for f in FORBIDDEN_ORDER:
        assert f.lower() not in js.lower()


def test_position_overlay_math_node():
    # run node snippet testing calc functions
    script = r'''
    global.window = global;
    global.document = {getElementById:()=>null, createElement:()=>({style:{},appendChild(){},addEventListener(){},innerHTML:'',textContent:'',setAttribute(){}}), addEventListener(){}};
    require('./web/position_overlay.js');
    const PO=global.window.PositionOverlay;
    function approx(a,b,eps=0.01){ if(!Number.isFinite(a)||!Number.isFinite(b)||Math.abs(a-b)>eps){ throw new Error(a+' != '+b); } }
    // hand-made case: 0.01 lot, entry 3614.00, SL 3608.00, TP1 3620.00, cent spec
    const spec={contract_size:100,volume_min:0.01,volume_step:0.01};
    const box={side:'BUY',entry:3614,sl:3608,tp1:3620,tp2:3623,lot:0.01};
    const res=PO.calc.scenarios(box,spec,200,{spread:0.23,slippage:0.05});
    approx(res.riskMoney, (6*100*0.01) + (0.28*100*0.01), 0.02);
    // 0.20 lot, stop 5.27, equity 142.90 reads red at about 74%
    const riskMoney = 5.27*100*0.20;
    approx(riskMoney, 105.4, 0.01);
    const pct = PO.calc.riskPct(riskMoney, 142.90);
    approx(pct, 73.75787263820854, 0.01);
    // round down
    approx(PO.calc.roundLot(0.037,0.01,0.01), 0.03, 0.0001);
    console.log('OK');
    '''
    p = subprocess.run(['node','-e',script], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + '\n' + p.stderr
    assert 'OK' in p.stdout
