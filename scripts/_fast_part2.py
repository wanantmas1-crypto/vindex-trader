
def precompute(m1, m5, m15, h1, cache_path: Path):
    """Precompute per-M1-bar signals. Cache to npz for reuse."""
    if cache_path.exists():
        d=np.load(cache_path, allow_pickle=True)
        return {k:d[k] for k in d.files}
    n=len(m1)
    bias=np.zeros(n,dtype=np.int8)      # 1 buy, -1 sell, 0 none
    trigger_ok=np.zeros(n,dtype=np.bool_)
    atr_m1=np.zeros(n,dtype=np.float32)
    hA=np.zeros(n,dtype=np.int8); hB=np.zeros(n,dtype=np.int8); hC=np.zeros(n,dtype=np.int8)
    er_m5=np.zeros(n,dtype=np.float32)
    spread=np.zeros(n,dtype=np.float32)
    # for trigger/sl/tp we need context; store necessary values
    sl_px=np.zeros(n,dtype=np.float64)
    tp1_px=np.zeros(n,dtype=np.float64)
    entry_ref=np.zeros(n,dtype=np.float64) # bar close ref
    strat=TrendPullbackScalpStrategy()
    m15_i=0; h1_i=0; m15_closed=[]; h1_closed=[]; m5_i=0
    for i in range(n):
        bar=m1[i]
        sp = spread_price(bar)
        spread[i]=sp
        while m15_i < len(m15) and m15[m15_i].time + timedelta(minutes=15) <= bar.time:
            m15_closed.append(m15[m15_i]); m15_i+=1
        while h1_i < len(h1) and h1[h1_i].time + timedelta(minutes=60) <= bar.time:
            h1_closed.append(h1[h1_i]); h1_i+=1
        hA[i]=htf_ema_trend(m15_closed); hB[i]=htf_ema_trend(h1_closed); hC[i]=atr_zigzag_direction(m15_closed,0.8)
        if i < 60: continue
        m1_ctx=m1[max(0,i-259):i+1]
        m5_ctx=[c for c in m5 if c.time <= bar.time][-60:]  # simple; can optimize
        if len(m5_ctx)<55: continue
        m5_closes=[c.close for c in m5_ctx]
        e20m5=ema(m5_closes,20); e50m5=ema(m5_closes,50)
        if e20m5[-1] is None or e50m5[-1] is None: continue
        last_m5=m5_ctx[-1]
        if last_m5.close>e20m5[-1] and last_m5.close>e50m5[-1] and e20m5[-1]>e50m5[-1]: bias[i]=1
        elif last_m5.close<e20m5[-1] and last_m5.close<e50m5[-1] and e20m5[-1]<e50m5[-1]: bias[i]=-1
        else: continue
        er_m5[i]=efficiency_ratio(m5_closes,30)
        m1_closes=[c.close for c in m1_ctx]; m1_highs=[c.high for c in m1_ctx]; m1_lows=[c.low for c in m1_ctx]
        e20m1=ema(m1_closes,20); av=atr(m1_highs,m1_lows,m1_closes,14)
        atrv=float(av[-1]) if av and av[-1] is not None else 0.0
        atr_m1[i]=atrv
        if atrv<=0: continue
        ok,_,_ = strat.find_trigger(m1_ctx, Direction.BUY if bias[i]==1 else Direction.SELL, e20m1 or [], atrv)
        if not ok: continue
        trigger_ok[i]=True
        last5=m1_ctx[-5:]
        ref=bar.close; entry_ref[i]=ref
        if bias[i]==1:
            swing=min(c.low for c in last5)
            sl=min(ref-1.2*atrv, swing)-sp
        else:
            swing=max(c.high for c in last5)
            sl=max(ref+1.2*atrv, swing)+sp
        rdist=abs(ref-sl)
        if rdist<=0: trigger_ok[i]=False; continue
        sl_px[i]=sl
        tp1_px[i]=ref+rdist if bias[i]==1 else ref-rdist
        if i % 10000 == 0:
            print(f'[precompute] {i}/{n}', flush=True)
    out=dict(bias=bias,trigger_ok=trigger_ok,atr_m1=atr_m1,hA=hA,hB=hB,hC=hC,er_m5=er_m5,spread=spread,sl_px=sl_px,tp1_px=tp1_px,entry_ref=entry_ref)
    np.savez_compressed(cache_path, **out)
    return out
