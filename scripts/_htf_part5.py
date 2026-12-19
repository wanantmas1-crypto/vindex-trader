

def verdict(v0_fit, v0_val, best_name, best_fit, best_val, best_2x):
    reasons=[]
    ok=True
    if best_fit['expectancy_r'] <= v0_fit['expectancy_r']:
        ok=False; reasons.append('expectancy not higher in fit')
    if best_val['expectancy_r'] <= v0_val['expectancy_r']:
        ok=False; reasons.append('expectancy not higher in validation')
    if best_2x['expectancy_r'] <= 0:
        ok=False; reasons.append('not positive at 2x costs')
    v0_tpd=v0_fit['trades_per_day'] if v0_fit['trades_per_day']>0 else 0.0
    best_tpd=best_fit['trades_per_day']
    if v0_tpd>0 and not (0.5*v0_tpd <= best_tpd <= 1.5*v0_tpd):
        ok=False; reasons.append(f'trades/day {best_tpd:.2f} outside 50-150% of V0 {v0_tpd:.2f}')
    if best_val['expectancy_ci95_lo'] < v0_val['expectancy_ci95_lo']:
        ok=False; reasons.append('validation CI lower bound worse than V0')
    if ok:
        return f'PROMOTE_CANDIDATE: {best_name} beats V0 on stated criteria (Stage 1 evidence only, no live wiring)', reasons
    return 'NO_ROBUST_HTF_EDGE_FOUND', reasons

def md_table(rows, cols):
    if not rows: return '(none)'
    head='| '+' | '.join(cols)+' |'
    sep='| '+' | '.join(['---']*len(cols))+' |'
    lines=[head,sep]
    for r in rows:
        vals=[]
        for c in cols:
            v=r.get(c,'')
            if isinstance(v,float): v=f'{v:.4f}'
            vals.append(str(v))
        lines.append('| '+' | '.join(vals)+' |')
    return '\n'.join(lines)

def main():
    random.seed(SEED)
    root=ROOT
    m1p=root/'data'/'xauusd_m1.csv'; m5p=root/'data'/'xauusd_m5.csv'
    if not m1p.exists() or not m5p.exists():
        print(json.dumps({'status':'NO_DATA','message':f'missing {m1p} or {m5p}'}))
        return 2
    m1=tps.load_csv(m1p,'M1'); m5=tps.load_csv(m5p,'M5')
    m15=resample(m1,15,'M15'); h1=resample(m1,60,'H1')
    # also include m5 csv bars? we have m5.csv; use it. resampled m15/h1 from M1 for consistency.
    ass = {
        'data':'data/xauusd_m1.csv,data/xauusd_m5.csv; M15/H1 resampled from M1 closed bars',
        'no_lookahead':True,
        'spread':'per-bar M1 spread_points*0.01, fallback 0.30',
        'slippage':SLIP,
        'exits':'TPSExitManager same exits as V0',
        'stacking':'max 2 simultaneous positions, max 1 new entry per M1 bar loop, no opposite hedge, same-direction allowed if slot available (simplified 2-slot assumption)',
        'v4':'HTF agrees if majority (>=2 of 3) A/B/C agree with trade direction; else 0.5x size (min lot 0.01)',
        'persistence_same_dir':'M5 candle close>open for up trend, close<open for down trend',
        'runner_tighten':'base 0.6*ATR above 2R; runner test scales tighten proportionally (1.0->0.6,1.5->0.9,2.0->1.2) as explicit assumption',
        'walk_forward':'4 expanding windows, best selected on FIT expectancy only (no validation tuning)',
    }

    # Run V0-V4
    results=run_all(m1,m5,m15,h1, spread_mult=1.0)
    # 2x cost stress
    results_2x=run_all(m1,m5,m15,h1, spread_mult=2.0)

    summary={}
    for name in [n for n,_ in VARIANTS]:
        tr=results[name]['trades']
        fit, val = split_trades(tr, 0.7)
        tr2=results_2x[name]['trades']
        fit2,val2 = split_trades(tr2,0.7)
        summary[name]={
            'reasons':results[name]['reasons'],
            'fit':fmt(metrics(fit,m1)), 'val':fmt(metrics(val,m1)),
            'all':fmt(metrics([t for t in tr if t.exit_time],m1)),
            'fit_2x':fmt(metrics(fit2,m1)), 'val_2x':fmt(metrics(val2,m1)),
            'all_2x':fmt(metrics([t for t in tr2 if t.exit_time],m1)),
        }

    # Select best by FIT expectancy only (no validation tuning)
    v0_name='V0_M5_only'
    best_name=max([n for n,_ in VARIANTS], key=lambda n: summary[n]['fit']['expectancy_r'])
    best_wf=walk_forward(m1,m5,m15,h1, dict(VARIANTS)[best_name], n=4)

    # Persistence
    pers=persistence_study(m15,m5,N_list=(4,8,16))

    # Runner test ER>=0.35 only on V0 baseline
    runner_rows=[]
    for tm in [1.0,1.5,2.0]:
        tr, reasons = run_variant_runner(f'RUNNER_{tm}', m1,m5,m15,h1, v0, trail_mult=tm, spread_mult=1.0, er_only=True)
        fit,val = split_trades(tr,0.7)
        runner_rows.append({'trail_atr':tm,'filter':'ER>=0.35','fit':fmt(metrics(fit,m1)),'val':fmt(metrics(val,m1)),'all':fmt(metrics([t for t in tr if t.exit_time],m1)),'reasons':reasons})

    v0_fit=summary[v0_name]['fit']; v0_val=summary[v0_name]['val']
    best_fit=summary[best_name]['fit']; best_val=summary[best_name]['val']; best_2x=summary[best_name]['all_2x']
    verd, verd_reasons = verdict(v0_fit,v0_val,best_name,best_fit,best_val,best_2x)

    report={
        'status':'OK','stage':1,'read_only':True,'no_live_wiring':True,
        'assumptions':ass,
        'data':{'m1':str(m1p),'m5':str(m5p),'m1_bars':len(m1),'m5_bars':len(m5),'m15_bars':len(m15),'h1_bars':len(h1),'start':m1[0].time.isoformat(),'end':m1[-1].time.isoformat()},
        'variants':summary,
        'best_by_fit_expectancy':best_name,
        'walk_forward_best_4windows':best_wf,
        'persistence_m15_ema2050':pers,
        'runner_test_er_ge_035':runner_rows,
        'verdict':verd,
        'verdict_reasons':verd_reasons,
    }

    out_json = root/'data'/'htf_stage1_report.json'
    out_json.write_text(json.dumps(report, indent=2, default=str), encoding='utf-8')

    # Markdown summary
    lines=[]
    lines.append('# HTF Trend Alignment Study - Stage 1 (READ-ONLY)')
    lines.append('')
    lines.append('**No live wiring. No flags enabled. DEMO safety unchanged.**')
    lines.append('')
    lines.append('## Assumptions')
    for k,v in ass.items(): lines.append(f'- **{k}**: {v}')
    lines.append('')
    lines.append(f"## Data: {len(m1)} M1 bars, {len(m5)} M5 bars, {len(m15)} M15, {len(h1)} H1 ({m1[0].time.date()} to {m1[-1].time.date()})")
    lines.append('')
    lines.append('## V0-V4 Results (1x cost)')
    cols=['variant','segment','trades','trades_per_day','win_rate','avg_win_r','avg_loss_r','expectancy_r','expectancy_ci95_lo','expectancy_ci95_hi','profit_factor','max_drawdown_r','net_r']
    rows=[]
    for name in [n for n,_ in VARIANTS]:
        for seg in ['fit','val','all']:
            m=summary[name][seg]; r={'variant':name,'segment':seg}; r.update(m); rows.append(r)
    lines.append(md_table(rows,cols))
    lines.append('')
    lines.append('## V0-V4 2x Cost Stress (all)')
    rows2=[]
    for name in [n for n,_ in VARIANTS]:
        m=summary[name]['all_2x']; r={'variant':name}; r.update(m); rows2.append(r)
    lines.append(md_table(rows2,['variant','trades','trades_per_day','win_rate','avg_win_r','avg_loss_r','expectancy_r','expectancy_ci95_lo','expectancy_ci95_hi','profit_factor','max_drawdown_r','net_r']))
    lines.append('')
    lines.append(f'## Best by FIT expectancy (no validation tuning): {best_name}')
    lines.append('### 4 Walk-Forward Windows (best variant)')
    wf_rows=[]
    for w in best_wf:
        r={'window':w['window'],'test_start':w['test_start'],'test_end':w['test_end'],'test_trades':w['test_trades']}
        r.update(w['metrics']); wf_rows.append(r)
    lines.append(md_table(wf_rows,['window','test_start','test_end','test_trades','trades_per_day','win_rate','expectancy_r','expectancy_ci95_lo','expectancy_ci95_hi','profit_factor','max_drawdown_r']))
    lines.append('')
    lines.append('## Persistence: M15 EMA20/50 trend held N bars -> next 10 M5 bars same direction prob')
    lines.append(md_table(pers.get('rows',[]),['N','segment','n','prob_same_dir','ci95_lo','ci95_hi','vs_50pct']))
    lines.append('')
    lines.append('## Runner Test (ER>=0.35 only, V0 baseline)')
    rr=[]
    for rrow in runner_rows:
        for seg in ['fit','val','all']:
            m=rrow[seg]; r={'trail_atr':rrow['trail_atr'],'segment':seg}; r.update(m); rr.append(r)
    lines.append(md_table(rr,['trail_atr','segment','trades','trades_per_day','win_rate','avg_win_r','avg_loss_r','expectancy_r','expectancy_ci95_lo','expectancy_ci95_hi','profit_factor','max_drawdown_r','net_r']))
    lines.append('')
    lines.append('## Verdict')
    lines.append(f'**{verd}**')
    for r in verd_reasons: lines.append(f'- {r}')
    lines.append('')
    lines.append('## Notes')
    lines.append('- This is Stage 1 read-only evidence. No live trading logic/config changed.')
    lines.append('- V4 uses majority vote (>=2 of 3 HTF signals agree) for full size, else 0.5x. This is an explicit assumption.')
    lines.append('- Runner tighten above 2R scaled proportionally with trail mult (explicit assumption); base behavior unchanged for 1.0 ATR.')
    out_md = root/'data'/'htf_stage1_report.md'
    out_md.write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'status':'OK','report_json':str(out_json),'report_md':str(out_md),'verdict':verd,'verdict_reasons':verd_reasons,'best_by_fit':best_name}, indent=2))

if __name__ == '__main__':
    raise SystemExit(main())
