
# --- variants ---
def v0(bias,a,b,c): return 1.0,True,'OK'
def v1(bias,a,b,c):
    td=1 if bias==Direction.BUY else -1
    return (1.0,True,'OK') if a==td else (0.0,False,'HTF_A_DISAGREE')
def v2(bias,a,b,c):
    td=1 if bias==Direction.BUY else -1
    return (1.0,True,'OK') if b==td else (0.0,False,'HTF_B_DISAGREE')
def v3(bias,a,b,c):
    td=1 if bias==Direction.BUY else -1
    return (1.0,True,'OK') if c==td else (0.0,False,'HTF_C_DISAGREE')
def v4a(bias,a,b,c):
    td=1 if bias==Direction.BUY else -1
    return (1.0,True,'OK') if a==td else (0.5,True,'HTF_A_HALF')
def v4b(bias,a,b,c):
    td=1 if bias==Direction.BUY else -1
    votes=sum([1 if a==td else 0,1 if b==td else 0,1 if c==td else 0])
    return (1.0,True,'OK') if votes>=2 else (0.5,True,'HTF_HALF')
VARIANTS=[('V0_M5_only',v0),('V1_M5_plus_A_M15_EMA',v1),('V2_M5_plus_B_H1_EMA',v2),('V3_M5_plus_C_M15_ZigZag',v3),('V4a_A_size_only_original',v4a),('V4b_HTF_majority_half',v4b)]

def block_bootstrap_ci(rs, block=30, nboot=2000, seed=SEED):
    if not rs: return (0.0,0.0,0.0)
    rng=random.Random(seed); n=len(rs); block=min(block,max(1,n)); means=[]
    for _ in range(nboot):
        sample=[]
        while len(sample)<n:
            i=rng.randrange(0,n-block+1); sample.extend(rs[i:i+block])
        sample=sample[:n]; means.append(sum(sample)/len(sample))
    means.sort(); lo=means[int(0.025*nboot)]; hi=means[int(0.975*nboot)]
    return (sum(rs)/n, lo, hi)

def metrics(trades, m1):
    closed=[t for t in trades if t.exit_time is not None]
    wins=[t for t in closed if t.pnl_r>0]; losses=[t for t in closed if t.pnl_r<=0]
    gross_win=sum(t.pnl_r for t in wins); gross_loss=abs(sum(t.pnl_r for t in losses))
    pf=(gross_win/gross_loss) if gross_loss>0 else (999.0 if gross_win>0 else 0.0)
    eq=0.0; peak=0.0; mdd=0.0
    for t in closed: eq+=t.pnl_r; peak=max(peak,eq); mdd=min(mdd,eq-peak)
    days=max(1e-9,(m1[-1].time-m1[0].time).total_seconds()/86400) if len(m1)>=2 else 1.0
    rs=[t.pnl_r for t in closed]; exp,lo,hi=block_bootstrap_ci(rs,30,2000,SEED)
    return {'trades':len(closed),'trades_per_day':len(closed)/days,'win_rate':(len(wins)/len(closed)*100) if closed else 0.0,'avg_win_r':(sum(t.pnl_r for t in wins)/len(wins)) if wins else 0.0,'avg_loss_r':(sum(t.pnl_r for t in losses)/len(losses)) if losses else 0.0,'expectancy_r':exp,'expectancy_ci95_lo':lo,'expectancy_ci95_hi':hi,'profit_factor':pf,'max_drawdown_r':abs(mdd),'net_r':sum(rs)}

def fmt(m): return {k:(round(v,4) if isinstance(v,float) else v) for k,v in m.items()}
def split_trades(trades, ratio=0.7):
    closed=[t for t in trades if t.exit_time is not None]; idx=int(len(closed)*ratio); return closed[:idx], closed[idx:]

def trade_to_dict(t):
    return {'ticket':t.ticket,'direction':t.direction,'entry_time':t.entry_time,'exit_time':t.exit_time,'entry':t.entry,'exit_price':t.exit_price,'sl':t.sl,'tp1':t.tp1,'r':t.r,'pnl_r':t.pnl_r,'mfe_r':t.mfe_r,'giveback_r':t.giveback_r,'reason':t.reason,'volume':t.volume,'size_mult':t.size_mult,'htf_a':t.htf_a,'htf_b':t.htf_b,'htf_c':t.htf_c,'variant':t.variant,'er_m5':t.er_m5}

def dict_to_trade(d):
    return TradeRec(**d)
