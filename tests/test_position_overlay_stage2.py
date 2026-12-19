import json, subprocess, pathlib, os

ROOT = pathlib.Path(__file__).resolve().parents[1]

NODE_SETUP = r'''
global.window = global;
global.document = {
  getElementById:(id)=>{ if(!global.__els) global.__els={}; if(!global.__els[id]) global.__els[id]={style:{},innerHTML:'',textContent:'',appendChild(){},addEventListener(){},setAttribute(){},classList:{toggle(){},add(){},remove(){}}}; return global.__els[id]; },
  createElement:(tag)=>{ return {style:{},innerHTML:'',textContent:'',appendChild(){},addEventListener(){},setAttribute(){},classList:{toggle(){},add(){},remove(){}}, children:[], title:''}; },
  addEventListener(){}
};
require('./web/position_overlay.js');
const PO=global.window.PositionOverlay;
function approx(a,b,eps=0.02){ if(!Number.isFinite(a)||!Number.isFinite(b)||Math.abs(a-b)>eps){ throw new Error('approx fail '+a+' != '+b+' eps='+eps); } }
'''

def run_node(body):
    script = NODE_SETUP + body
    p = subprocess.run(['node','-e',script], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + '\n' + p.stderr
    return p.stdout


def test_money_math_handmade():
    run_node(r'''
    const spec={contract_size:100,volume_min:0.01,volume_step:0.01};
    const box={side:'BUY',entry:3614.00,sl:3608.00,tp1:3620.00,tp2:3623.00,lot:0.01};
    const res=PO.calc.scenarios(box,spec,200,{spread:0.23,slippage:0.05});
    // loss if SL: (6*100*0.01) + cost(0.28*100*0.01)=6+0.28=6.28
    approx(res.riskMoney, 6.28, 0.03);
    approx(res.scen[0].money, -6.28, 0.03);
    // 0.20 lot, stop 5.27, equity 142.90 reads red at about 74%
    const riskMoney = 5.27*100*0.20;
    approx(riskMoney, 105.4, 0.01);
    const pct = PO.calc.riskPct(riskMoney, 142.90);
    approx(pct, 73.75787263820854, 0.01);
    console.log('OK');
    ''')


def test_partial_close_scenario_math_long_short():
    run_node(r'''
    const spec={contract_size:100,volume_min:0.01,volume_step:0.01};
    // Long
    const boxL={side:'BUY',entry:100,sl:90,tp1:110,tp2:115,lot:0.10,tpRunner:130};
    const sL=PO.calc.scenarios(boxL,spec,10000,{spread:0,slippage:0});
    approx(sL.scen[0].r, -1.0, 0.001); // stopped out full
    // TP1 50% = 0.05 lot, 10R? no: 1R distance = 10 price, money per 0.05 lot at +10 = 10*100*0.05=50
    approx(sL.scen[1].money, 50, 0.5);
    // TP1 then TP2: +50 + (15*100*0.02?) wait step 0.01, 0.10*0.25=0.025 -> rounds down to 0.02
    // better use clean numbers
    const boxL2={side:'BUY',entry:100,sl:90,tp1:110,tp2:115,lot:1.00,tpRunner:130};
    const sL2=PO.calc.scenarios(boxL2,spec,100000,{spread:0,slippage:0});
    // TP1 50%=0.5 lot, 10 price * 100 * 0.5 = 500
    approx(sL2.scen[1].money, 500, 1.0);
    // TP1+TP2: 500 + (15*100*0.25)=500+375=875
    approx(sL2.scen[2].money, 875, 1.0);
    // full run: 875 + (30*100*0.25)=875+750=1625
    approx(sL2.scen[3].money, 1625, 1.0);
    // Short mirror
    const boxS={side:'SELL',entry:100,sl:110,tp1:90,tp2:85,lot:1.00,tpRunner:70};
    const sS=PO.calc.scenarios(boxS,spec,100000,{spread:0,slippage:0});
    approx(sS.scen[1].money, 500, 1.0);
    approx(sS.scen[2].money, 875, 1.0);
    approx(sS.scen[3].money, 1625, 1.0);
    console.log('OK');
    ''')


def test_min_lot_rounddown_and_min_lot_exceeds_risk():
    run_node(r'''
    approx(PO.calc.roundLot(0.037,0.01,0.01), 0.03, 0.0001);
    approx(PO.calc.roundLot(0.01,0.01,0.01), 0.01, 0.0001);
    // panel text for MIN_LOT_EXCEEDS_RISK
    global.window._lastAccount={equity:100};
    global.window._lastSpec={contract_size:100,volume_min:1.0,volume_step:0.01};
    global.window._lastTick={spread:0.0};
    PO.state.boxes=[{id:'p1',side:'BUY',entry:100,sl:90,tp1:110,tp2:115,be:100,lot:1.0,label:'Test',source:'Bot'}];
    PO.renderPanel();
    const html=global.__els['position-overlay-panel'].innerHTML;
    if(!html.includes('MIN_LOT_EXCEEDS_RISK')) throw new Error('missing MIN_LOT_EXCEEDS_RISK');
    console.log('OK');
    ''')


def test_cost_r_warning_and_ev_hidden():
    run_node(r'''
    global.window._lastAccount={equity:10000};
    global.window._lastSpec={contract_size:100,volume_min:0.01,volume_step:0.01};
    global.window._lastTick={spread:2.0}; // big spread
    PO.evStats={n:50,win_rate:50,avg_win_r:1,avg_loss_r:-1,expectancy_r:0.1,ci_lo:-0.1,ci_hi:0.3,source:'test'};
    PO.state.boxes=[{id:'p1',side:'BUY',entry:100,sl:99,tp1:101,tp2:101.5,be:100,lot:0.01,label:'Test',source:'Bot'}];
    PO.renderPanel();
    const html=global.__els['position-overlay-panel'].innerHTML;
    if(!html.includes('cost_R>0.15')) throw new Error('missing cost_R warning');
    if(!html.includes('No proven edge')) throw new Error('missing no proven edge for n<100');
    // CI includes zero
    PO.evStats={n:200,win_rate:50,avg_win_r:1,avg_loss_r:-1,expectancy_r:0.01,ci_lo:-0.1,ci_hi:0.12,source:'test'};
    PO.renderPanel();
    const html2=global.__els['position-overlay-panel'].innerHTML;
    if(!html2.includes('No proven edge')) throw new Error('missing no proven edge for CI includes zero');
    console.log('OK');
    ''')


def test_profit_not_larger_font_than_loss():
    run_node(r'''
    global.window._lastAccount={equity:10000};
    global.window._lastSpec={contract_size:100,volume_min:0.01,volume_step:0.01};
    global.window._lastTick={spread:0.3};
    PO.evStats={n:200,win_rate:55,avg_win_r:1.2,avg_loss_r:-1,expectancy_r:0.2,ci_lo:0.1,ci_hi:0.3,source:'test'};
    PO.state.boxes=[{id:'p1',side:'BUY',entry:100,sl:99,tp1:101,tp2:101.5,be:100,lot:0.01,label:'Test',source:'Bot'}];
    PO.renderPanel();
    const html=global.__els['position-overlay-panel'].innerHTML;
    // loss style 14px bold, profit style 12px
    if(!html.includes('font-size:14px;font-weight:700;color:#ef4444')) throw new Error('loss style missing');
    if(!html.includes('font-size:12px;font-weight:600;color:#22c55e')) throw new Error('profit style missing');
    console.log('OK');
    ''')
