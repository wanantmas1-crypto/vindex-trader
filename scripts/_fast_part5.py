
def persistence_study(m15,m5,N_list=(4,8,16)):
    if len(m15)<60: return {'status':'NO_DATA','rows':[]}
    trends=[htf_ema_trend(m15[:i+1]) for i in range(len(m15))]
    split=int(len(m15)*0.7); split_time=m15[split].time
    events=[]
    for i in range(len(trends)):
        for N in N_list:
            if i+1<N: continue
            window=trends[i+1-N:i+1]
            if not window or any(x!=window[0] or x==0 for x in window): continue
            dirn=window[0]; t_end=m15[i].time+timedelta(minutes=15)
            future=[b for b in m5 if b.time>=t_end][:10]
            if len(future)<10: continue
            same=sum(1 for b in future if (dirn==1 and b.close>b.open) or (dirn==-1 and b.close<b.open))
            events.append({'i':i,'time':m15[i].time.isoformat(),'N':N,'dir':dirn,'same':same,'total':10})
    rows=[]
    for N in N_list:
        for label in ['fit','val']:
            ev=[e for e in events if e['N']==N and ((datetime.fromisoformat(e['time'])<split_time) if label=='fit' else (datetime.fromisoformat(e['time'])>=split_time))]
            if not ev:
                rows.append({'N':N,'segment':label,'n':0,'prob_same_dir':None,'ci95_lo':None,'ci95_hi':None,'vs_50pct':'n/a'}); continue
            probs=[e['same']/e['total'] for e in ev]; m=sum(probs)/len(probs)
            se=(sum((x-m)**2 for x in probs)/(len(probs)-1))**0.5/(len(probs)**0.5) if len(probs)>1 else 0.0
            ci_lo,ci_hi=m-1.96*se,m+1.96*se
            rows.append({'N':N,'segment':label,'n':len(ev),'prob_same_dir':round(m,4),'ci95_lo':round(ci_lo,4),'ci95_hi':round(ci_hi,4),'vs_50pct':'above' if ci_lo>0.5 else ('below' if ci_hi<0.5 else 'overlaps')})
    return {'rows':rows,'total_events':len(events),'assumption':'same direction = M5 candle close>open for up trend, close<open for down trend'}

def walk_forward(m1,m5,pre,variant_fn,n=4):
    N=len(m1)
    if N<200: return []
    wsize=N//(n+1); rows=[]
    for i in range(n):
        train_end=wsize*(i+1); test_end=wsize*(i+2) if i<n-1 else N
        full=m1[:test_end]
        # precompute subset: reuse arrays sliced? pre arrays are indexed by m1 index; slicing is fine
        pre_sub={k:v[:test_end] for k,v in pre.items()}
        trades,_=run_variant_fast(f'WF{i}',full,m5,pre_sub,variant_fn,spread_mult=1.0)
        test_start_time=m1[train_end].time if train_end<len(m1) else None
        test_trades=[t for t in trades if t.exit_time and test_start_time and t.entry_time>=test_start_time.isoformat()]
        rows.append({'window':i+1,'test_start':str(test_start_time),'test_end':str(m1[min(test_end-1,N-1)].time),'test_trades':len(test_trades),'metrics':fmt(metrics(test_trades, m1[train_end:test_end] if test_end<=N else m1[train_end:]))})
    return rows

def md_table(rows, cols):
    if not rows: return '(none)'
    head='| '+' | '.join(cols)+' |'; sep='| '+' | '.join(['---']*len(cols))+' |'
    lines=[head,sep]
    for r in rows:
        vals=[]
        for c in cols:
            v=r.get(c,'')
            if isinstance(v,float): v=f'{v:.4f}'
            vals.append(str(v))
        lines.append('| '+' | '.join(vals)+' |')
    return '\n'.join(lines)
