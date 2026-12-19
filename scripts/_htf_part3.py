
# --- Variant filters ---
def v0(bias, a,b,c): return 1.0, True, 'OK'
def v1(bias, a,b,c):
    td = 1 if bias==Direction.BUY else -1
    return (1.0, True, 'OK') if a==td else (0.0, False, 'HTF_A_DISAGREE')
def v2(bias, a,b,c):
    td = 1 if bias==Direction.BUY else -1
    return (1.0, True, 'OK') if b==td else (0.0, False, 'HTF_B_DISAGREE')
def v3(bias, a,b,c):
    td = 1 if bias==Direction.BUY else -1
    return (1.0, True, 'OK') if c==td else (0.0, False, 'HTF_C_DISAGREE')
def v4(bias, a,b,c):
    td = 1 if bias==Direction.BUY else -1
    # V4: HTF agrees full size, disagrees 0.5x. "Agrees" = majority of A,B,C agree with trade direction.
    # Neutral (0) does not count as agreement. Documented assumption.
    votes = sum([1 if a==td else 0, 1 if b==td else 0, 1 if c==td else 0])
    return (1.0, True, 'OK') if votes>=2 else (0.5, True, 'HTF_HALF')

VARIANTS = [('V0_M5_only',v0),('V1_M5_plus_A_M15_EMA',v1),('V2_M5_plus_B_H1_EMA',v2),('V3_M5_plus_C_M15_ZigZag',v3),('V4_M5_plus_HTF_majority_half',v4)]

def split_trades(trades, ratio=0.7):
    closed=[t for t in trades if t.exit_time is not None]
    idx=int(len(closed)*ratio)
    return closed[:idx], closed[idx:]

def run_all(m1,m5,m15,h1, spread_mult=1.0):
    out={}
    for name,fn in VARIANTS:
        trades, reasons = run_variant(name,m1,m5,m15,h1,fn,spread_mult=spread_mult)
        out[name]={'trades':trades,'reasons':reasons}
    return out

def fmt(m):
    return {k:(round(v,4) if isinstance(v,float) else v) for k,v in m.items()}

def walk_forward(m1,m5,m15,h1, variant_fn, n=4):
    N=len(m1)
    if N<200: return []
    wsize=N//(n+1)
    rows=[]
    for i in range(n):
        train_end = wsize*(i+1)
        test_end = wsize*(i+2) if i < n-1 else N
        full=m1[:test_end]
        trades,_=run_variant(f'WF{i}',full,m5,m15,h1,variant_fn,spread_mult=1.0)
        test_start_time=m1[train_end].time if train_end < len(m1) else None
        test_trades=[t for t in trades if t.exit_time and test_start_time and t.entry_time >= test_start_time.isoformat()]
        rows.append({'window':i+1,'test_start':str(test_start_time),'test_end':str(m1[min(test_end-1,N-1)].time),'test_trades':len(test_trades),'metrics':fmt(metrics(test_trades, m1[train_end:test_end] if test_end<=N else m1[train_end:]))})
    return rows

def efficiency_ratio(closes, period=30):
    if len(closes)<period+1: return 0.0
    window=closes[-(period+1):]
    net=abs(window[-1]-window[0])
    denom=sum(abs(window[i]-window[i-1]) for i in range(1,len(window)))
    return (net/denom) if denom>0 else 0.0

def persistence_study(m15, m5, N_list=(4,8,16)):
    # After M15 trend held N bars, probability next 10 M5 bars close same direction.
    # Trend held N bars = same htf_trend_A sign for N consecutive closed M15 bars ending at i.
    # "Close same direction" = bar close direction matches trend: BUY trend -> close>open, SELL -> close<open.
    # This is explicit assumption.
    if len(m15)<60: return {'status':'NO_DATA','rows':[]}
    trends=[htf_trend_A(m15[:i+1]) for i in range(len(m15))]
    split=int(len(m15)*0.7)
    split_time=m15[split].time
    events=[]
    for i in range(len(trends)):
        for N in N_list:
            if i+1 < N: continue
            window=trends[i+1-N:i+1]
            if not window or any(x!=window[0] or x==0 for x in window):
                continue
            dirn=window[0]
            t_end=m15[i].time + timedelta(minutes=15)
            future=[b for b in m5 if b.time >= t_end][:10]
            if len(future)<10: continue
            same=sum(1 for b in future if (dirn==1 and b.close>b.open) or (dirn==-1 and b.close<b.open))
            events.append({'i':i,'time':m15[i].time.isoformat(),'N':N,'dir':dirn,'same':same,'total':10})
    rows=[]
    for N in N_list:
        for label, cond in [('fit', lambda e,st=split_time: datetime.fromisoformat(e['time']) < st),
                            ('val', lambda e,st=split_time: datetime.fromisoformat(e['time']) >= st)]:
            ev=[e for e in events if e['N']==N and cond(e)]
            if not ev:
                rows.append({'N':N,'segment':label,'n':0,'prob_same_dir':None,'ci95_lo':None,'ci95_hi':None,'vs_50pct':'n/a'})
                continue
            probs=[e['same']/e['total'] for e in ev]
            m=sum(probs)/len(probs)
            se=(sum((x-m)**2 for x in probs)/(len(probs)-1))**0.5/(len(probs)**0.5) if len(probs)>1 else 0.0
            ci_lo,ci_hi=m-1.96*se,m+1.96*se
            rows.append({'N':N,'segment':label,'n':len(ev),'prob_same_dir':round(m,4),'ci95_lo':round(ci_lo,4),'ci95_hi':round(ci_hi,4),'vs_50pct':'above' if ci_lo>0.5 else ('below' if ci_hi<0.5 else 'overlaps')})
    return {'rows':rows,'total_events':len(events),'assumption':'same direction = M5 candle close>open for up trend, close<open for down trend'}
