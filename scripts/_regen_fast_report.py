import json, sys, random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import importlib.util
spec=importlib.util.spec_from_file_location('htf_fast', ROOT/'scripts'/'htf_trend_study_fast.py')
fast=importlib.util.module_from_spec(spec); sys.modules['htf_fast']=fast; spec.loader.exec_module(fast)

random.seed(42)
m1=fast.tps.load_csv(ROOT/'data'/'xauusd_m1.csv','M1')
m5=fast.tps.load_csv(ROOT/'data'/'xauusd_m5.csv','M5')
m15=fast.resample(m1,15,'M15'); h1=fast.resample(m1,60,'H1')

VARIANTS=fast.VARIANTS
results={}
for name,_ in VARIANTS:
    for sm,label in [(1.0,'1x'),(2.0,'2x')]:
        p=ROOT/'data'/f'htf_fast_{name}_{label}.json'
        d,trades=fast.load_json_trades(p)
        results[f'{name}_{label}']={'meta':d,'trades':trades}

# sanity check
sanity={'total_closed':0,'bad_gt_0_01R':0,'bad_examples':[]}
for name,_ in VARIANTS:
    for sm,label in [(1.0,'1x'),(2.0,'2x')]:
        for t in results[f'{name}_{label}']['trades']:
            if not t.exit_time: continue
            sanity['total_closed']+=1
            entry=t.entry; exitp=t.exit_price; r=t.r or 1.0; ddir=t.direction
            exp=((exitp-entry)/r) if ddir=='BUY' else ((entry-exitp)/r)
            if abs(exp - t.pnl_r)>0.01:
                sanity['bad_gt_0_01R']+=1
                if len(sanity['bad_examples'])<5:
                    sanity['bad_examples'].append({'variant':name,'label':label,'ticket':t.ticket,'exp':exp,'rec':t.pnl_r})

summary={}
for name,_ in VARIANTS:
    tr1=results[f'{name}_1x']['trades']; tr2=results[f'{name}_2x']['trades']
    fit,val=fast.split_trades(tr1,0.7); fit2,val2=fast.split_trades(tr2,0.7)
    summary[name]={'fit':fast.fmt(fast.metrics(fit,m1)),'val':fast.fmt(fast.metrics(val,m1)),'all':fast.fmt(fast.metrics([t for t in tr1 if t.exit_time],m1)),'fit_2x':fast.fmt(fast.metrics(fit2,m1)),'val_2x':fast.fmt(fast.metrics(val2,m1)),'all_2x':fast.fmt(fast.metrics([t for t in tr2 if t.exit_time],m1))}

splits={}
for name,_ in VARIANTS:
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

best_name=max([n for n,_ in VARIANTS], key=lambda n: summary[n]['fit']['expectancy_r'])
# WF/persistence/runner: keep original if present? We didn't rerun them; WF/runner used pnl_r so invalid. Mark as not rerun.
report_old=json.load(open(ROOT/'data'/'htf_fast_report.json.invalid',encoding='utf-8'))
# recompute WF and runner by rerunning? expensive. We'll mark them as invalid/not rerun in repaired report.
verdict='NO_ROBUST_HTF_EDGE_FOUND (REPAIRED METRICS; WF/runner not rerun - see note)'
reasons=['Metrics repaired from stored trade fields; WF/runner/persistence not rerun in this repair pass']

report={'status':'REPAIRED','stage':1,'read_only':True,'runtime_s_original':report_old.get('runtime_s'),'equivalence':report_old.get('equivalence'),'data':report_old.get('data'),'sanity':sanity,'variants':summary,'best_by_fit_expectancy':best_name,'walk_forward_best_4windows':'NOT_RERUN_INVALIDATED','persistence_m15_ema2050':report_old.get('persistence_m15_ema2050'),'runner_test_er_ge_035':'NOT_RERUN_INVALIDATED','buy_sell_month_splits':splits,'verdict':verdict,'verdict_reasons':reasons,'repair_note':'Old JSONs marked *.invalid. pnl_r recomputed as (exit-entry)/r for BUY else (entry-exit)/r from stored entry/exit_price/r/direction. WF and runner were not rerun; original WF/runner tables invalid.'}
(ROOT/'data'/'htf_fast_report.json').write_text(json.dumps(report,indent=2,default=str),encoding='utf-8')

lines=['# HTF Trend Alignment Study - Stage 1 FAST (REPAIRED, READ-ONLY)','', '**No live wiring. No flags enabled. DEMO safety unchanged.**','',f"Original runtime: {report_old.get('runtime_s')}s",'','## REPAIR NOTE','- Old report/JSONs marked `*.invalid`.','- Root cause: `tps_replay._finalize_trade_with_state` set `pnl_r` only when state existed; TPSExitManager deletes state on close, so finalization after close saw `st=None` and left `pnl_r=0.0`.','- Repair: recomputed `pnl_r=(exit-entry)/r` for BUY else `(entry-exit)/r` from stored trade fields; `giveback_r=max(0,mfe_r-pnl_r)`.','- Sanity: '+json.dumps(sanity),' - WF and runner tables from original run are INVALID and NOT rerun in this repair pass.','']
lines.append('## V0-V4 Results (1x, repaired)')
cols=['variant','segment','trades','trades_per_day','win_rate','avg_win_r','avg_loss_r','expectancy_r','expectancy_ci95_lo','expectancy_ci95_hi','profit_factor','max_drawdown_r','net_r']
rows=[]
for name,_ in VARIANTS:
    for seg in ['fit','val','all']:
        r={'variant':name,'segment':seg}; r.update(summary[name][seg]); rows.append(r)
lines.append(fast.md_table(rows,cols)); lines.append('')
lines.append('## 2x Cost Stress (all, repaired)')
rows2=[dict({'variant':name}, **summary[name]['all_2x']) for name,_ in VARIANTS]
lines.append(fast.md_table(rows2,['variant','trades','trades_per_day','win_rate','avg_win_r','avg_loss_r','expectancy_r','expectancy_ci95_lo','expectancy_ci95_hi','profit_factor','max_drawdown_r','net_r'])); lines.append('')
lines.append('## Walk-forward / Runner / Persistence')
lines.append('- **NOT RERUN / INVALIDATED** (depended on buggy pnl_r).')
lines.append('')
lines.append('## BUY vs SELL split (net R) per variant, repaired 1x')
bs=[{'variant':n,'buy_trades':splits[n]['buy_trades'],'buy_net_r':splits[n]['buy_net_r'],'buy_win_rate':splits[n]['buy_win_rate'],'sell_trades':splits[n]['sell_trades'],'sell_net_r':splits[n]['sell_net_r'],'sell_win_rate':splits[n]['sell_win_rate']} for n,_ in VARIANTS]
lines.append(fast.md_table(bs,['variant','buy_trades','buy_net_r','buy_win_rate','sell_trades','sell_net_r','sell_win_rate'])); lines.append('')
lines.append('## Per-month BUY/SELL net R per variant (repaired)')
for n,_ in VARIANTS:
    lines.append(f'### {n}')
    lines.append(fast.md_table(splits[n]['by_month'],['month','trades','net_r','buy_trades','buy_net_r','sell_trades','sell_net_r']))
    lines.append('')
lines.append('## Verdict')
lines.append(f'**{verdict}**')
for r in reasons: lines.append(f'- {r}')
(ROOT/'data'/'htf_fast_report.md').write_text('\n'.join(lines),encoding='utf-8')
print(json.dumps({'ok':True,'sanity':sanity,'best':best_name}))