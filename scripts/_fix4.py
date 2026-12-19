from pathlib import Path, PurePosixPath
import re
p=Path('scripts/htf_trend_study.py')
s=p.read_text(encoding='utf-8')

old_anchor = """    v0_fit=summary[v0_name]['fit']; v0_val=summary[v0_name]['val']
    best_fit=summary[best_name]['fit']; best_val=summary[best_name]['val']; best_2x=summary[best_name]['all_2x']
    verd, verd_reasons = verdict(v0_fit,v0_val,best_name,best_fit,best_val,best_2x)

    report={"""

new_anchor = """    # BUY/SELL and per-month splits
    splits = {}
    for name in [n for n,_ in VARIANTS]:
        closed=[t for t in results[name]['trades'] if t.exit_time]
        buy=[t for t in closed if t.direction=='BUY']
        sell=[t for t in closed if t.direction=='SELL']
        by_month={}
        for t in closed:
            m=t.entry_time[:7]
            by_month.setdefault(m,[]).append(t)
        month_rows=[]
        for m in sorted(by_month.keys()):
            ts=by_month[m]
            b=[x for x in ts if x.direction=='BUY']
            s_=[x for x in ts if x.direction=='SELL']
            month_rows.append({'month':m,'trades':len(ts),'net_r':round(sum(x.pnl_r for x in ts),4),
                               'buy_trades':len(b),'buy_net_r':round(sum(x.pnl_r for x in b),4),
                               'sell_trades':len(s_),'sell_net_r':round(sum(x.pnl_r for x in s_),4)})
        splits[name]={
            'buy_trades':len(buy),'buy_net_r':round(sum(t.pnl_r for t in buy),4),
            'sell_trades':len(sell),'sell_net_r':round(sum(t.pnl_r for t in sell),4),
            'buy_win_rate':round((sum(1 for t in buy if t.pnl_r>0)/len(buy)*100) if buy else 0.0,4),
            'sell_win_rate':round((sum(1 for t in sell if t.pnl_r>0)/len(sell)*100) if sell else 0.0,4),
            'by_month':month_rows,
        }

    v0_fit=summary[v0_name]['fit']; v0_val=summary[v0_name]['val']
    best_fit=summary[best_name]['fit']; best_val=summary[best_name]['val']; best_2x=summary[best_name]['all_2x']
    verd, verd_reasons = verdict(v0_fit,v0_val,best_name,best_fit,best_val,best_2x)

    report={"""
if old_anchor not in s:
    print('not found')
    raise SystemExit(1)
s=s.replace(old_anchor,new_anchor)

# add splits to report dict
s=s.replace("'runner_test_er_ge_035':runner_rows,\n        'verdict':verd,",
            "'runner_test_er_ge_035':runner_rows,\n        'buy_sell_month_splits':splits,\n        'verdict':verd,",1)

# add markdown tables
old_md = """    lines.append('## Verdict')
    lines.append(f'**{verd}**')
    for r in verd_reasons: lines.append(f'- {r}')
    lines.append('')
    lines.append('## Notes')"""
new_md = """    lines.append('## BUY vs SELL split (net R) per variant')
    bs_rows=[]
    for name in [n for n,_ in VARIANTS]:
        sp=splits[name]
        bs_rows.append({'variant':name,'buy_trades':sp['buy_trades'],'buy_net_r':sp['buy_net_r'],'buy_win_rate':sp['buy_win_rate'],'sell_trades':sp['sell_trades'],'sell_net_r':sp['sell_net_r'],'sell_win_rate':sp['sell_win_rate']})
    lines.append(md_table(bs_rows,['variant','buy_trades','buy_net_r','buy_win_rate','sell_trades','sell_net_r','sell_win_rate']))
    lines.append('')
    lines.append('## Per-month BUY/SELL net R per variant')
    for name in [n for n,_ in VARIANTS]:
        lines.append(f'### {name}')
        lines.append(md_table(splits[name]['by_month'],['month','trades','net_r','buy_trades','buy_net_r','sell_trades','sell_net_r']))
        lines.append('')
    lines.append('## Verdict')
    lines.append(f'**{verd}**')
    for r in verd_reasons: lines.append(f'- {r}')
    lines.append('')
    lines.append('## Notes')"""
if old_md not in s:
    print('md not found')
    raise SystemExit(1)
s=s.replace(old_md,new_md)

# add parity note
s=s.replace("lines.append('- Runner tighten above 2R scaled proportionally with trail mult (explicit assumption); base behavior unchanged for 1.0 ATR.')",
            "lines.append('- Runner tighten above 2R scaled proportionally with trail mult (explicit assumption); base behavior unchanged for 1.0 ATR.')\n    lines.append('- V4a is the originally specified size-only variant (HTF A agrees=full, disagrees=0.5x). V4b is an added majority-vote variant.')\n    lines.append('- 2-slot parity note: study model uses max 2 simultaneous positions, max 1 new entry per M1 bar, no opposite hedge, same-direction allowed if slot free. It does NOT replicate full selector slot2 rules (slot2-specific entry conditions, slot allocation state machine, atomic check+register semantics, restart-mid-bar/claim registry behavior, or any selector cooldown/ledger dedupe beyond simple in-loop guards). Do not compare against earlier replay numbers; compare only against V0 from this same script.')",1)

p.write_text(s,encoding='utf-8')
print('ok')