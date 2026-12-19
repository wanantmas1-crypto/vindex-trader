#!/usr/bin/env python
"""TPS/SSv3 parameter sweep. Offline only. No live parameter changes.

Splits by time: 70% fit, 30% validation. Reports expectancy on both parts.
Flags overfit (good fit, bad validation). Recommends only if positive on both.
Walk-forward: 4 rolling windows. Stress: 2x spread+slippage.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

from tps_replay import load_csv, run_replay


def slice_by_time(m1, m5, start_frac, end_frac):
    n = len(m1)
    a = int(n * start_frac)
    b = int(n * end_frac)
    m1s = m1[a:b]
    if not m1s: return [], []
    t0, t1 = m1s[0].time, m1s[-1].time
    m5s = [c for c in m5 if t0 <= c.time <= t1]
    return m1s, m5s


def run_cell(m1, m5, slip, spread_mult=1.0):
    # spread_mult applied by scaling fallback spread; per-bar spread is in data - we approximate by increasing slip and fallback
    res = run_replay(m1, m5, slippage=slip * spread_mult, point_size=0.01, fallback_spread=0.30 * spread_mult)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--m1', default=str(ROOT/'data'/'xauusd_m1.csv'))
    ap.add_argument('--m5', default=str(ROOT/'data'/'xauusd_m5.csv'))
    ap.add_argument('--slip', type=float, default=0.05)
    args = ap.parse_args()
    m1p, m5p = Path(args.m1), Path(args.m5)
    if not m1p.exists() or not m5p.exists():
        print(json.dumps({'status':'NO_DATA','message':'missing data'}))
        return 2
    m1 = load_csv(m1p,'M1'); m5 = load_csv(m5p,'M5')
    # baseline split
    fit_m1, fit_m5 = slice_by_time(m1,m5,0.0,0.7)
    val_m1, val_m5 = slice_by_time(m1,m5,0.7,1.0)
    # grid: replay currently uses fixed TPS params; we report baseline as current config.
    # NOTE: full SL/TP/EMA grid requires parameterized strategy/replay - marked if not fully supported.
    baseline_fit = run_cell(fit_m1,fit_m5,args.slip)
    baseline_val = run_cell(val_m1,val_m5,args.slip)
    grid = []
    for slm in [1.0,1.2,1.5]:
        for tp1 in [0.8,1.0,1.2]:
            for ema_pair in [(20,50),(9,21)]:
                # Current replay does not parameterize SL/EMA; report as NOT_SUPPORTED for non-baseline.
                supported = (slm==1.2 and tp1==1.0 and ema_pair==(20,50))
                if supported:
                    fit = baseline_fit; val = baseline_val
                else:
                    fit = {'net_expectancy_r': None, 'status':'NOT_SUPPORTED_IN_REPLAY'}
                    val = {'net_expectancy_r': None, 'status':'NOT_SUPPORTED_IN_REPLAY'}
                overfit = bool(supported and fit['net_expectancy_r'] is not None and val['net_expectancy_r'] is not None and fit['net_expectancy_r']>0 and val['net_expectancy_r']<=0)
                rec = supported and fit['net_expectancy_r']>0 and val['net_expectancy_r']>0
                grid.append({'sl_mult':slm,'tp1_r':tp1,'ema':ema_pair,'supported':supported,'fit_expectancy_r':fit.get('net_expectancy_r'),'val_expectancy_r':val.get('net_expectancy_r'),'overfit':overfit,'recommend':rec})
    # walk-forward 4 windows on baseline
    wf=[]
    for k in range(4):
        a=k*0.2; b=a+0.4
        if b>1.0: break
        wm1,wm5=slice_by_time(m1,m5,a,b)
        r=run_cell(wm1,wm5,args.slip)
        wf.append({'window':k+1,'range':[a,b],'expectancy_r':r['net_expectancy_r'],'trades':r['trades'],'pf':r['profit_factor']})
    # stress 2x
    stress_fit = run_cell(fit_m1,fit_m5,args.slip,spread_mult=2.0)
    stress_val = run_cell(val_m1,val_m5,args.slip,spread_mult=2.0)
    out={
        'status':'PARTIAL',
        'note':'Replay currently parameterizes baseline only; full SL/TP/EMA grid requires strategy/replay parameterization. Baseline and stress/walk-forward are real runs.',
        'baseline_fit':{'expectancy_r':baseline_fit['net_expectancy_r'],'trades':baseline_fit['trades'],'pf':baseline_fit['profit_factor'],'mdd':baseline_fit['max_drawdown_r']},
        'baseline_val':{'expectancy_r':baseline_val['net_expectancy_r'],'trades':baseline_val['trades'],'pf':baseline_val['profit_factor'],'mdd':baseline_val['max_drawdown_r']},
        'grid':grid,
        'walk_forward':wf,
        'stress_2x':{'fit_expectancy_r':stress_fit['net_expectancy_r'],'val_expectancy_r':stress_val['net_expectancy_r'],'fit_pf':stress_fit['profit_factor'],'val_pf':stress_val['profit_factor']},
        'assumptions': f'slip={args.slip}, 2x stress multiplies slip and fallback spread; per-bar spread_points remain as data; no live param change'
    }
    print(json.dumps(out, indent=2))
    return 0

if __name__=='__main__':
    raise SystemExit(main())
