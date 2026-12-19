
def set_below_normal():
    if os.name == 'nt':
        try:
            import ctypes
            BELOW_NORMAL = 0x00004000
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), BELOW_NORMAL)
        except Exception:
            pass

def _worker(args):
    set_below_normal()
    name, fn_name, spread_mult, pre_path, m1_path, m5_path, out_path = args
    try:
        m1=tps.load_csv(Path(m1_path),'M1'); m5=tps.load_csv(Path(m5_path),'M5')
        pre=np.load(pre_path, allow_pickle=True)
        pre={k:pre[k] for k in pre.files}
        fn=dict(VARIANTS)[fn_name]
        t0=time.time()
        trades,reasons = run_variant_fast(name,m1,m5,pre,fn,spread_mult=spread_mult)
        elapsed=time.time()-t0
        res={'name':name,'variant':fn_name,'spread_mult':spread_mult,'elapsed_s':elapsed,'reasons':reasons,'trades':[trade_to_dict(t) for t in trades]}
        Path(out_path).write_text(json.dumps(res, default=str), encoding='utf-8')
        return {'name':name,'ok':True,'elapsed_s':elapsed,'trades':len([t for t in trades if t.exit_time])}
    except Exception as e:
        Path(out_path).write_text(json.dumps({'name':name,'ok':False,'error':str(e),'tb':traceback.format_exc()}, default=str), encoding='utf-8')
        return {'name':name,'ok':False,'error':str(e)}

def load_json_trades(path):
    d=json.loads(Path(path).read_text(encoding='utf-8'))
    if not d.get('ok', True) and 'trades' not in d: return d, []
    trades=[dict_to_trade(x) for x in d.get('trades',[])]
    return d, trades

def verdict(v0_fit,v0_val,best_name,best_fit,best_val,best_2x):
    reasons=[]; ok=True
    if best_fit['expectancy_r'] <= v0_fit['expectancy_r']: ok=False; reasons.append('expectancy not higher in fit')
    if best_val['expectancy_r'] <= v0_val['expectancy_r']: ok=False; reasons.append('expectancy not higher in validation')
    if best_2x['expectancy_r'] <= 0: ok=False; reasons.append('not positive at 2x costs')
    v0_tpd=v0_fit['trades_per_day'] if v0_fit['trades_per_day']>0 else 0.0
    best_tpd=best_fit['trades_per_day']
    if v0_tpd>0 and not (0.5*v0_tpd <= best_tpd <= 1.5*v0_tpd): ok=False; reasons.append(f'trades/day {best_tpd:.2f} outside 50-150% of V0 {v0_tpd:.2f}')
    if best_val['expectancy_ci95_lo'] < v0_val['expectancy_ci95_lo']: ok=False; reasons.append('validation CI lower bound worse than V0')
    if ok: return f'PROMOTE_CANDIDATE: {best_name} beats V0 on stated criteria (Stage 1 evidence only, no live wiring)', reasons
    return 'NO_ROBUST_HTF_EDGE_FOUND', reasons

def main():
    t0_all=time.time()
    set_below_normal()
    random.seed(SEED)
    root=ROOT
    m1p=root/'data'/'xauusd_m1.csv'; m5p=root/'data'/'xauusd_m5.csv'
    if not m1p.exists() or not m5p.exists():
        print(json.dumps({'status':'NO_DATA'})); return 2
    m1=tps.load_csv(m1p,'M1'); m5=tps.load_csv(m5p,'M5')
    m15=resample(m1,15,'M15'); h1=resample(m1,60,'H1')
    cache=root/'data'/'htf_precompute.npz'
    print(f'[precompute] start bars={len(m1)}', flush=True)
    pre=precompute(m1,m5,m15,h1,cache)
    print(f'[precompute] done cache={cache}', flush=True)

    # Equivalence proof on first 10000 M1 bars, V0
    eq_n=10000
    m1_e=m1[:eq_n]
    pre_e={k:v[:eq_n] for k,v in pre.items()}
    fast_trades,_=run_variant_fast('V0_EQ_FAST', m1_e, m5, pre_e, v0, spread_mult=1.0)
    # old script
    import importlib.util as iu
    spec_old=iu.spec_from_file_location('htf_old', root/'scripts'/'htf_trend_study.py')
    old=iu.module_from_spec(spec_old); sys.modules['htf_old']=old; spec_old.loader.exec_module(old)
    old_trades,_=old.run_variant('V0_EQ_OLD', m1_e, m5, resample(m1_e,15,'M15'), resample(m1_e,60,'H1'), old.v0, spread_mult=1.0)
    def norm_trades(ts):
        return [{'entry_time':t.entry_time,'direction':t.direction,'r':round(t.pnl_r,6),'exit_time':t.exit_time,'entry':round(t.entry,5),'exit_price':(round(t.exit_price,5) if t.exit_price is not None else None)} for t in ts if t.exit_time]
    ft=norm_trades(fast_trades); ot=norm_trades(old_trades)
    diff=[]
    for i in range(max(len(ft),len(ot))):
        a=ft[i] if i<len(ft) else None; b=ot[i] if i<len(ot) else None
        if a!=b: diff.append({'i':i,'fast':a,'old':b})
    equiv={'eq_bars':eq_n,'fast_n':len(ft),'old_n':len(ot),'same':len(diff)==0,'diff_count':len(diff),'diff_head':diff[:20]}
    print(json.dumps({'equivalence':equiv}, default=str), flush=True)
    if not equiv['same']:
        print('EQUIVALENCE_FAILED - stopping before full run', flush=True)
        Path(root/'data'/'htf_fast_equivalence.json').write_text(json.dumps(equiv,indent=2,default=str),encoding='utf-8')
        return 3
    Path(root/'data'/'htf_fast_equivalence.json').write_text(json.dumps(equiv,indent=2,default=str),encoding='utf-8')

    # Run V0-V4a/V4b at 1x and 2x in separate processes, max 2 at a time
    jobs=[]
    for name,fn in VARIANTS:
        for sm,label in [(1.0,'1x'),(2.0,'2x')]:
            jname=f'{name}_{label}'
            outp=root/'data'/f'htf_fast_{jname}.json'
            jobs.append((jname,name,sm,str(cache),str(m1p),str(m5p),str(outp)))
    from concurrent.futures import ProcessPoolExecutor, as_completed
    print(f'[run] jobs={len(jobs)} max_workers=2', flush=True)
    results={}
    with ProcessPoolExecutor(max_workers=2) as ex:
        futs={ex.submit(_worker,j):j for j in jobs}
        for fut in as_completed(futs):
            r=fut.result()
            print(f'[done] {r}', flush=True)
            # load result
            j=futs[fut]; outp=j[-1]
            d,trades=load_json_trades(outp)
            results[j[0]]={'meta':d,'trades':trades}

    # Assemble summaries
    summary={}
    for name,fn in VARIANTS:
        tr1=results[f'{name}_1x']['trades']; tr2=results[f'{name}_2x']['trades']
        fit,val=split_trades(tr1,0.7); fit2,val2=split_trades(tr2,0.7)
        summary[name]={'fit':fmt(metrics(fit,m1)),'val':fmt(metrics(val,m1)),'all':fmt(metrics([t for t in tr1 if t.exit_time],m1)),'fit_2x':fmt(metrics(fit2,m1)),'val_2x':fmt(metrics(val2,m1)),'all_2x':fmt(metrics([t for t in tr2 if t.exit_time],m1))}

    # BUY/SELL + month splits from 1x
    splits={}
    for name,fn in VARIANTS:
        closed=[t for t in results[f'{name}_1x']['trades'] if t.exit_time]
        buy=[t for t in closed if t.direction=='BUY']; sell=[t for t in closed if t.direction=='SELL']
        by_month={}
        for t in closed:
            m=t.entry_time[:7]; by_month.setdefault(m,[]).append(t)
        month_rows=[]
        for m in sorted(by_month.keys()):
            ts=by_month[m]; b=[x for x in ts if x.direction=='BUY']; s_=[x for x in ts if x.direction=='SELL']
            month_rows.append({'month':m,'trades':len(ts),'net_r':round(sum(x.pnl_r for x in ts),4),'buy_trades':len(b),'buy_net_r':round(sum(x.pnl_r for x in b),4),'sell_trades':len(s_),'sell_net_r':round(sum(x.pnl_r for x in s_),4)})
        splits[name]={'buy_trades':len(buy),'buy_net_r':round(sum(t.pnl_r for t in buy),4),'sell_trades':len(sell),'sell_net_r':round(sum(t.pnl_r for t in sell),4),'buy_win_rate':round((sum(1 for t in buy if t.pnl_r>0)/len(buy)*100) if buy else 0.0,4),'sell_win_rate':round((sum(1 for t in sell if t.pnl_r>0)/len(sell)*100) if sell else 0.0,4),'by_month':month_rows}

    # Best on FIT expectancy only
    best_name=max([n for n,_ in VARIANTS], key=lambda n: summary[n]['fit']['expectancy_r'])
    best_fn=dict(VARIANTS)[best_name]
    best_wf=walk_forward(m1,m5,pre,best_fn,n=4)

    pers=persistence_study(m15,m5,N_list=(4,8,16))

    # Runner ER>=0.35 on V0 baseline
    runner_rows=[]
    for tm in [1.0,1.5,2.0]:
        tr, reasons = run_variant_runner_fast(f'RUNNER_{tm}', m1,m5,pre,v0,trail_mult=tm,spread_mult=1.0,er_only=True)
        fit,val=split_trades(tr,0.7)
        runner_rows.append({'trail_atr':tm,'filter':'ER>=0.35','fit':fmt(metrics(fit,m1)),'val':fmt(metrics(val,m1)),'all':fmt(metrics([t for t in tr if t.exit_time],m1)),'reasons':reasons})

    v0_fit=summary['V0_M5_only']['fit']; v0_val=summary['V0_M5_only']['val']
    best_fit=summary[best_name]['fit']; best_val=summary[best_name]['val']; best_2x=summary[best_name]['all_2x']
    verd, verd_reasons = verdict(v0_fit,v0_val,best_name,best_fit,best_val,best_2x)

    runtime_s=round(time.time()-t0_all,2)
    report={'status':'OK','stage':1,'read_only':True,'no_live_wiring':True,'runtime_s':runtime_s,'equivalence':equiv,'data':{'m1':str(m1p),'m5':str(m5p),'m1_bars':len(m1),'m5_bars':len(m5)},'variants':summary,'best_by_fit_expectancy':best_name,'walk_forward_best_4windows':best_wf,'persistence_m15_ema2050':pers,'runner_test_er_ge_035':runner_rows,'buy_sell_month_splits':splits,'verdict':verd,'verdict_reasons':verd_reasons}
    (root/'data'/'htf_fast_report.json').write_text(json.dumps(report,indent=2,default=str),encoding='utf-8')

    lines=['# HTF Trend Alignment Study - Stage 1 FAST (READ-ONLY)','','**No live wiring. No flags enabled. DEMO safety unchanged.**','',f'Runtime: {runtime_s}s','',f"Data: M1 {len(m1)} rows, M5 {len(m5)} rows ({m1[0].time.date()} to {m1[-1].time.date()})",'', '## Equivalence proof (first 10000 M1 bars, V0)',f"- same: {equiv['same']}, fast_n={equiv['fast_n']}, old_n={equiv['old_n']}, diff_count={equiv['diff_count']}",'','```json',json.dumps(equiv['diff_head'],indent=2,default=str),'```','']
    lines.append('## V0-V4 Results (1x)')
    cols=['variant','segment','trades','trades_per_day','win_rate','avg_win_r','avg_loss_r','expectancy_r','expectancy_ci95_lo','expectancy_ci95_hi','profit_factor','max_drawdown_r','net_r']
    rows=[]
    for name,_ in VARIANTS:
        for seg in ['fit','val','all']:
            r={'variant':name,'segment':seg}; r.update(summary[name][seg]); rows.append(r)
    lines.append(md_table(rows,cols)); lines.append('')
    lines.append('## 2x Cost Stress (all)')
    rows2=[dict({'variant':name}, **summary[name]['all_2x']) for name,_ in VARIANTS]
    lines.append(md_table(rows2,['variant','trades','trades_per_day','win_rate','avg_win_r','avg_loss_r','expectancy_r','expectancy_ci95_lo','expectancy_ci95_hi','profit_factor','max_drawdown_r','net_r'])); lines.append('')
    lines.append(f'## Best by FIT expectancy (no validation tuning): {best_name}')
    lines.append('### 4 Walk-Forward Windows')
    wf_rows=[]
    for w in best_wf:
        r={'window':w['window'],'test_start':w['test_start'],'test_end':w['test_end'],'test_trades':w['test_trades']}; r.update(w['metrics']); wf_rows.append(r)
    lines.append(md_table(wf_rows,['window','test_start','test_end','test_trades','trades_per_day','win_rate','expectancy_r','expectancy_ci95_lo','expectancy_ci95_hi','profit_factor','max_drawdown_r'])); lines.append('')
    lines.append('## Persistence: M15 EMA20/50 trend held N bars -> next 10 M5 bars same direction prob')
    lines.append(md_table(pers.get('rows',[]),['N','segment','n','prob_same_dir','ci95_lo','ci95_hi','vs_50pct'])); lines.append('')
    lines.append('## Runner Test (ER>=0.35 only, V0 baseline)')
    rr=[]
    for rrow in runner_rows:
        for seg in ['fit','val','all']:
            r={'trail_atr':rrow['trail_atr'],'segment':seg}; r.update(rrow[seg]); rr.append(r)
    lines.append(md_table(rr,['trail_atr','segment','trades','trades_per_day','win_rate','avg_win_r','avg_loss_r','expectancy_r','expectancy_ci95_lo','expectancy_ci95_hi','profit_factor','max_drawdown_r','net_r'])); lines.append('')
    lines.append('## BUY vs SELL split (net R) per variant')
    bs=[{'variant':n,'buy_trades':splits[n]['buy_trades'],'buy_net_r':splits[n]['buy_net_r'],'buy_win_rate':splits[n]['buy_win_rate'],'sell_trades':splits[n]['sell_trades'],'sell_net_r':splits[n]['sell_net_r'],'sell_win_rate':splits[n]['sell_win_rate']} for n,_ in VARIANTS]
    lines.append(md_table(bs,['variant','buy_trades','buy_net_r','buy_win_rate','sell_trades','sell_net_r','sell_win_rate'])); lines.append('')
    lines.append('## Per-month BUY/SELL net R per variant')
    for n,_ in VARIANTS:
        lines.append(f'### {n}')
        lines.append(md_table(splits[n]['by_month'],['month','trades','net_r','buy_trades','buy_net_r','sell_trades','sell_net_r']))
        lines.append('')
    lines.append('## Verdict')
    lines.append(f'**{verd}**')
    for r in verd_reasons: lines.append(f'- {r}')
    lines.append('')
    lines.append('## Parity/assumptions')
    lines.append('- Fast script precomputes HTF/EMA/ATR/ER/trigger/SL/TP arrays; replay uses same TPSExitManager and normalize_order_geometry for parity.')
    lines.append('- V4a original: HTF A agrees=full size, disagrees=0.5x. V4b: majority >=2 of 3 agrees=full, else 0.5x.')
    lines.append('- 2-slot simplified model: max 2 simultaneous, max 1 new entry per M1 bar, no opposite hedge, same-direction if slot free. Does not replicate full selector slot2 state machine/atomic claim/restart semantics.')
    lines.append('- Compare only against V0 from this same script/run.')
    (root/'data'/'htf_fast_report.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps({'status':'OK','runtime_s':runtime_s,'report_md':str(root/'data'/'htf_fast_report.md'),'verdict':verd},default=str), flush=True)

if __name__ == '__main__':
    raise SystemExit(main())
