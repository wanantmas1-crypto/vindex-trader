#!/usr/bin/env python
"""Fast HTF trend alignment study (READ-ONLY). No live wiring. Parity-targeted vs htf_trend_study.py."""
from __future__ import annotations
import json, math, os, random, sys, time, traceback
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from pathlib import Path
from multiprocessing import get_context

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vindex.models import Candle, Direction, OrderRequest
from vindex.strategies.trend_pullback_scalp import TrendPullbackScalpStrategy
from vindex.execution.normalizer import normalize_order_geometry
from vindex.execution.tps_exit_manager import TPSExitManager
from vindex.intelligence.indicators import atr, ema

import importlib.util
spec = importlib.util.spec_from_file_location('tps_replay', ROOT/'scripts'/'tps_replay.py')
tps = importlib.util.module_from_spec(spec)
sys.modules['tps_replay'] = tps
spec.loader.exec_module(tps)

POINT=0.01; SPREAD_FALLBACK=0.30; SLIP=0.05; SEED=42
TF_MIN={'M1':1,'M5':5,'M15':15,'H1':60}
def tfm(tf): return TF_MIN.get(tf,1)

SimBroker=tps.ReplayBroker; SimStore=tps.ReplayStore; SimRisk=tps.FakeRisk; SimData=tps.ReplayData
class SimSettings(tps.ReplaySettings):
    symbol='XAUUSD'; project_dir=str(ROOT)

def resample(candles, tf_minutes, tf_name):
    if not candles: return []
    out=[]; bucket=None
    for c in candles:
        epoch=int(c.time.timestamp()); bstart=epoch-(epoch%(tf_minutes*60))
        bdt=datetime.fromtimestamp(bstart,tz=timezone.utc)
        if bucket is None or bucket['time']!=bdt:
            if bucket is not None:
                out.append(Candle(symbol='XAUUSD',timeframe=tf_name,time=bucket['time'],open=bucket['open'],high=bucket['high'],low=bucket['low'],close=bucket['close'],volume=bucket['volume']))
            bucket={'time':bdt,'open':c.open,'high':c.high,'low':c.low,'close':c.close,'volume':c.volume}
        else:
            bucket['high']=max(bucket['high'],c.high); bucket['low']=min(bucket['low'],c.low); bucket['close']=c.close; bucket['volume']+=c.volume
    if bucket is not None:
        out.append(Candle(symbol='XAUUSD',timeframe=tf_name,time=bucket['time'],open=bucket['open'],high=bucket['high'],low=bucket['low'],close=bucket['close'],volume=bucket['volume']))
    return out

def ema_last(closes, period):
    e=ema(closes,period)
    return float(e[-1]) if e and e[-1] is not None else None

def htf_ema_trend(closed):
    if len(closed)<55: return 0
    closes=[c.close for c in closed]
    e20=ema(closes,20); e50=ema(closes,50)
    if e20[-1] is None or e50[-1] is None: return 0
    c=closes[-1]
    if c>e20[-1] and c>e50[-1] and e20[-1]>e50[-1]: return 1
    if c<e20[-1] and c<e50[-1] and e20[-1]<e50[-1]: return -1
    return 0

def atr_zigzag_direction(bars, k=0.8):
    if len(bars)<30: return 0
    highs=[b.high for b in bars]; lows=[b.low for b in bars]; closes=[b.close for b in bars]
    a=atr(highs,lows,closes,14)
    pivots=[]; last_type=0
    cand_high=highs[0]; cand_high_i=0
    cand_low=lows[0]; cand_low_i=0
    for i in range(1,len(bars)):
        ai=a[i] if i<len(a) and a[i] is not None else None
        if ai is None or ai<=0: continue
        th=k*ai
        if last_type>=0:
            if highs[i]>=cand_high: cand_high=highs[i]; cand_high_i=i
            if cand_high-lows[i]>=th:
                pivots.append((cand_high_i,cand_high,1)); last_type=1; cand_low=lows[i]; cand_low_i=i; cand_high=highs[i]; cand_high_i=i
        if last_type<=0:
            if lows[i]<=cand_low: cand_low=lows[i]; cand_low_i=i
            if highs[i]-cand_low>=th:
                pivots.append((cand_low_i,cand_low,-1)); last_type=-1; cand_high=highs[i]; cand_high_i=i; cand_low=lows[i]; cand_low_i=i
    if len(pivots)<2: return 0
    last_high=None; last_low=None
    for idx,price,typ in reversed(pivots):
        if typ==1 and last_high is None: last_high=(idx,price)
        if typ==-1 and last_low is None: last_low=(idx,price)
        if last_high and last_low: break
    c=closes[-1]
    if last_high and last_low:
        if c>last_high[1] and last_high[0]>=last_low[0]: return 1
        if c<last_low[1] and last_low[0]>=last_high[0]: return -1
    return pivots[-1][2]

def efficiency_ratio(closes, period=30):
    if len(closes)<period+1: return 0.0
    window=closes[-(period+1):]
    net=abs(window[-1]-window[0])
    denom=sum(abs(window[i]-window[i-1]) for i in range(1,len(window)))
    return (net/denom) if denom>0 else 0.0

@dataclass
class TradeRec:
    ticket:int; direction:str; entry_time:str; exit_time:str|None; entry:float; exit_price:float|None
    sl:float; tp1:float; r:float; pnl_r:float; mfe_r:float; giveback_r:float; reason:str
    volume:float; size_mult:float; htf_a:int; htf_b:int; htf_c:int; variant:str; er_m5:float=0.0
    eod:bool=False; mae_r:float=0.0; bars_held:int=0

def spread_price(bar):
    sp=getattr(bar,'spread',0.0) or 0.0
    return float(sp)*POINT if sp and sp>0 else SPREAD_FALLBACK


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
    m15_i=0; h1_i=0; m15_closed=[]; h1_closed=[]; m5_j=0
    for i in range(n):
        bar=m1[i]
        sp = spread_price(bar)
        spread[i]=sp
        while m15_i < len(m15) and m15[m15_i].time + timedelta(minutes=15) <= bar.time:
            m15_closed.append(m15[m15_i]); m15_i+=1
        while h1_i < len(h1) and h1[h1_i].time + timedelta(minutes=60) <= bar.time:
            h1_closed.append(h1[h1_i]); h1_i+=1
        while m5_j < len(m5) and m5[m5_j].time <= bar.time:
            m5_j += 1
        hA[i]=htf_ema_trend(m15_closed); hB[i]=htf_ema_trend(h1_closed); hC[i]=atr_zigzag_direction(m15_closed,0.8)
        if i < 60: continue
        m1_ctx=m1[max(0,i-259):i+1]
        m5_ctx=m5[max(0,m5_j-60):m5_j]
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


def run_variant_fast(name, m1, m5, pre, variant_fn, spread_mult=1.0):
    broker=SimBroker(); store=SimStore(); data=SimData(); risk=SimRisk()
    strat=TrendPullbackScalpStrategy()
    settings=SimSettings(); settings.symbol='XAUUSD'
    mgr=TPSExitManager(broker,data,store,settings,risk)
    trades=[]; reason_counts={}; pending_entry=None; last_m1_bar=None
    bias=pre['bias']; trigger_ok=pre['trigger_ok']; atr_m1_arr=pre['atr_m1']
    hA=pre['hA']; hB=pre['hB']; hC=pre['hC']; er_arr=pre['er_m5']
    spread_arr=pre['spread']; sl_px=pre['sl_px']; tp1_px=pre['tp1_px']
    n=len(m1)
    for i in range(60,n):
        bar=m1[i]
        if i % 5000 == 0:
            print(f'[{name}] bar {i}/{n} trades={len([t for t in trades if t.exit_time])}', flush=True)
        data.m1=m1[:i+1]; data.now=bar.time
        sp=float(spread_arr[i])*spread_mult
        mid=bar.close; data.bid=mid-sp/2; data.ask=mid+sp/2
        ha=int(hA[i]); hb=int(hB[i]); hc=int(hC[i])

        if pending_entry and len(broker.get_positions('XAUUSD')) < 2:
            pe=pending_entry; pending_entry=None
            entry_px = (bar.open + sp/2 + SLIP) if pe['direction']==Direction.BUY else (bar.open - sp/2 - SLIP)
            req=OrderRequest(symbol='XAUUSD', direction=pe['direction'], volume=pe['volume'], action='market', stop_loss=pe['sl'], take_profit=pe['tp1'], comment=pe['comment'])
            norm=normalize_order_geometry(req, bid=data.bid, ask=data.ask, tick_size=POINT, digits=2, stops_level_points=0, freeze_level_points=0, point=POINT, spread=sp)
            if norm.ok and norm.request is not None: req=norm.request
            open_pos=broker.get_positions('XAUUSD')
            if any(getattr(p,'direction',None)!=pe['direction'] for p in open_pos):
                reason_counts['NO_HEDGE']=reason_counts.get('NO_HEDGE',0)+1
            else:
                ticket = broker.open_position(pe['direction'], pe['volume'], entry_px, float(req.stop_loss), float(req.take_profit), pe['comment'])
                pos = broker.positions[ticket]
                st = {'ticket':ticket,'symbol':'XAUUSD','direction':pe['direction'].value,'entry':entry_px,'initial_sl':float(req.stop_loss),
                      'r':abs(entry_px-float(req.stop_loss)),'tp1':float(req.take_profit),
                      'tp2':(entry_px+1.5*abs(entry_px-float(req.stop_loss))) if pe['direction']==Direction.BUY else (entry_px-1.5*abs(entry_px-float(req.stop_loss))),
                      'volume':pe['volume'],'original_volume':pe['volume'],'tp1_done':0,'tp2_done':0,'be_done':0,'max_open_profit_r':0.0,'bars_since_entry':0,'runner_trail':None,
                      'details_json':{'total_cost':sp+SLIP,'entry_bar_low':pe['entry_bar_low'],'entry_bar_high':pe['entry_bar_high'],'comment':pe['comment']}}
                store.tps_state_upsert(st)
                trades.append(TradeRec(ticket=pos.ticket,direction=pe['direction'].value,entry_time=bar.time.isoformat(),exit_time=None,entry=float(pos.open_price),exit_price=None,sl=float(pos.stop_loss),tp1=float(pos.take_profit or 0),r=abs(float(pos.open_price)-float(pos.stop_loss)),pnl_r=0.0,mfe_r=0.0,giveback_r=0.0,reason='OPEN',volume=float(pos.volume),size_mult=pe['size_mult'],htf_a=ha,htf_b=hb,htf_c=hc,variant=name,er_m5=pe.get('er_m5',0.0)))

        # intrabar SL/TP simulation identical to tps_replay: SL before TP on ambiguity, close at SL price
        for p in list(broker.get_positions('XAUUSD')):
            st = store.tps_state_get(p.ticket)
            if not st:
                continue
            direction = Direction(st['direction'])
            entry_px_st = float(st.get('entry', p.open_price))
            r_st = float(st.get('r', 1.0)) or 1.0
            if direction == Direction.BUY:
                fav=(bar.high-entry_px_st)/r_st; adv=(entry_px_st-bar.low)/r_st
            else:
                fav=(entry_px_st-bar.low)/r_st; adv=(bar.high-entry_px_st)/r_st
            for tr in trades:
                if tr.ticket==p.ticket and tr.exit_time is None:
                    tr.mfe_r=max(tr.mfe_r,fav); tr.mae_r=max(getattr(tr,'mae_r',0.0),adv); tr.bars_held=getattr(tr,'bars_held',0)+1
            sl_p = float(p.stop_loss) if p.stop_loss is not None else None
            tp_p = float(p.take_profit) if p.take_profit is not None else None
            hit_sl = hit_tp = False
            if sl_p is not None:
                hit_sl = bar.low <= sl_p if direction == Direction.BUY else bar.high >= sl_p
            if tp_p is not None:
                hit_tp = bar.high >= tp_p if direction == Direction.BUY else bar.low <= tp_p
            if hit_sl and hit_tp:
                broker.close_position(p.ticket)
                st2 = store.tps_state_get(p.ticket)
                tps._finalize_trade_with_state(trades, st2, p.ticket, bar.time, sl_p, 'SL_AMBIGUOUS')
                for tr in trades:
                    if tr.ticket==p.ticket and tr.exit_time is None:
                        tr.exit_time=bar.time.isoformat(); tr.exit_price=sl_p; tr.reason='SL_AMBIGUOUS'
                        tr.pnl_r=((sl_p-tr.entry)/tr.r) if tr.direction=='BUY' else ((tr.entry-sl_p)/tr.r)
            elif hit_sl:
                broker.close_position(p.ticket)
                st2 = store.tps_state_get(p.ticket)
                tps._finalize_trade_with_state(trades, st2, p.ticket, bar.time, sl_p, 'SL')
                for tr in trades:
                    if tr.ticket==p.ticket and tr.exit_time is None:
                        tr.exit_time=bar.time.isoformat(); tr.exit_price=sl_p; tr.reason='SL'
                        tr.pnl_r=((sl_p-tr.entry)/tr.r) if tr.direction=='BUY' else ((tr.entry-sl_p)/tr.r)
            elif hit_tp:
                pass

        try: mgr.manage(on_m1_close=False)
        except Exception: reason_counts['EXIT_ERR']=reason_counts.get('EXIT_ERR',0)+1
        if last_m1_bar is None or bar.time != last_m1_bar:
            try: mgr.manage(on_m1_close=True)
            except Exception: pass
            last_m1_bar=bar.time

        open_tickets={p.ticket for p in broker.get_positions('XAUUSD')}
        for tr in trades:
            if tr.exit_time is None and tr.ticket not in open_tickets:
                st=store.tps_state_get(tr.ticket)
                last_price = data.bid if tr.direction=='BUY' else data.ask
                tps._finalize_trade_with_state(trades, st, tr.ticket, bar.time, last_price, 'CLOSED')
                if tr.exit_time is None:
                    tr.exit_time=bar.time.isoformat(); tr.exit_price=last_price; tr.reason='CLOSED'
                    r=tr.r or 1.0
                    tr.pnl_r=((tr.exit_price-tr.entry)/r) if tr.direction=='BUY' else ((tr.entry-tr.exit_price)/r)
        for tr in trades:
            if tr.exit_time is None:
                r=tr.r or 1.0
                cur=((data.bid-tr.entry)/r) if tr.direction=='BUY' else ((tr.entry-data.ask)/r)
                if cur>tr.mfe_r: tr.mfe_r=cur

        if len(broker.get_positions('XAUUSD')) >= 2: continue
        if not trigger_ok[i]: continue
        b=bias[i]
        if b==0: continue
        bias_dir = Direction.BUY if b==1 else Direction.SELL
        size_mult, allowed, why = variant_fn(bias_dir, ha, hb, hc)
        if not allowed:
            reason_counts[why]=reason_counts.get(why,0)+1; continue
        vol=max(0.01, round((0.01*size_mult)/0.01)*0.01)
        pending_entry={'direction':bias_dir,'volume':vol,'sl':float(sl_px[i]),'tp1':float(tp1_px[i]),
                       'comment':f'TPS fast {name}','entry_bar_low':bar.low,'entry_bar_high':bar.high,'size_mult':size_mult,'er_m5':float(er_arr[i])}

    if m1:
        last=m1[-1]
        for p in list(broker.get_positions('XAUUSD')):
            px=last.close; broker.close_position(p.ticket)
            trn=next((t for t in trades if t.ticket==p.ticket and t.exit_time is None), None)
            if trn:
                st=store.tps_state_get(p.ticket)
                tps._finalize_trade_with_state(trades, st, p.ticket, last.time, px, 'EOD')
                if trn.exit_time is None:
                    trn.exit_time=last.time.isoformat(); trn.exit_price=px; trn.reason='EOD'; trn.eod=True; r=trn.r or 1.0
                    trn.pnl_r=((px-trn.entry)/r) if trn.direction=='BUY' else ((trn.entry-px)/r)
                else:
                    trn.eod=True
    return trades, reason_counts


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
    closed=[t for t in trades if t.exit_time is not None and not getattr(t,'eod',False) and t.reason!='EOD']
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

def sanity_check_trades(trades, tol=0.01):
    bad=[]
    big_losses=[]
    for t in trades:
        if not t.exit_time or t.exit_price is None or not t.r: continue
        exp=((t.exit_price-t.entry)/t.r) if t.direction=='BUY' else ((t.entry-t.exit_price)/t.r)
        if abs(exp - t.pnl_r)>tol:
            bad.append({'ticket':t.ticket,'exp':exp,'rec':t.pnl_r,'reason':t.reason})
        if t.pnl_r < -1.5 - 1e-9 and not getattr(t,'eod',False) and t.reason!='EOD':
            big_losses.append({'ticket':t.ticket,'direction':t.direction,'pnl_r':t.pnl_r,'reason':t.reason,'entry':t.entry,'exit_price':t.exit_price,'sl':t.sl,'r':t.r,'entry_time':t.entry_time,'exit_time':t.exit_time})
    return {'total_closed':len([t for t in trades if t.exit_time]),'non_eod_closed':len([t for t in trades if t.exit_time and not getattr(t,'eod',False) and t.reason!='EOD']),'bad':len(bad),'bad_examples':bad[:5],'losses_gt_1_5R':big_losses}

def trade_to_dict(t):
    return {'ticket':t.ticket,'direction':t.direction,'entry_time':t.entry_time,'exit_time':t.exit_time,'entry':t.entry,'exit_price':t.exit_price,'sl':t.sl,'tp1':t.tp1,'r':t.r,'pnl_r':t.pnl_r,'mfe_r':t.mfe_r,'giveback_r':t.giveback_r,'reason':t.reason,'volume':t.volume,'size_mult':t.size_mult,'htf_a':t.htf_a,'htf_b':t.htf_b,'htf_c':t.htf_c,'variant':t.variant,'er_m5':t.er_m5,'eod':getattr(t,'eod',False),'mae_r':getattr(t,'mae_r',0.0),'bars_held':getattr(t,'bars_held',0)}

def dict_to_trade(d):
    d2=dict(d)
    d2.setdefault('eod', False)
    d2.setdefault('mae_r', 0.0)
    d2.setdefault('bars_held', 0)
    return TradeRec(**d2)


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


class RunnerTestExitManager(TPSExitManager):
    def __init__(self, *a, trail_mult=1.0, tighten_mult=0.6, **k):
        super().__init__(*a, **k)
        self.trail_mult=trail_mult; self.tighten_mult=tighten_mult
    def _manage_one(self, p, state: dict, on_m1_close: bool) -> None:
        super()._manage_one(p, state, on_m1_close=on_m1_close)
        try:
            ticket=int(p.ticket); st=self._get_state(ticket)
            if not st or not int(st.get('tp1_done',0)): return
            details=st.get('details_json') or {}
            if isinstance(details,str):
                import json as _json; details=_json.loads(details)
            if details.get('mode')=='RANGE': return
            sym=p.symbol; direction=Direction(st['direction']); entry=float(st['entry']); r=float(st['r'])
            profit_r=self._profit_r(p,st)
            try:
                m1=self._data_manager.historical(sym,'M1',60)
                m1c=[c.close for c in m1]; m1h=[c.high for c in m1]; m1l=[c.low for c in m1]
                atrv=atr(m1h,m1l,m1c,14); atr_m1=float(atrv[-1]) if atrv and atrv[-1] is not None else r
            except Exception: atr_m1=r
            trail_dist = (self.tighten_mult*atr_m1) if profit_r>=2.0 else (self.trail_mult*atr_m1)
            bid,ask=self._tick_bid_ask(sym)
            pos=next((x for x in self._broker.get_positions() if int(getattr(x,'ticket',0))==ticket), None)
            if pos is None: return
            if direction==Direction.BUY and bid>0: self._modify_sl(pos,st,bid-trail_dist)
            if direction==Direction.SELL and ask>0: self._modify_sl(pos,st,ask+trail_dist)
            self._save_state(st)
        except Exception: pass

def run_variant_runner_fast(name,m1,m5,pre,variant_fn,trail_mult=1.0,spread_mult=1.0,er_only=False):
    broker=SimBroker(); store=SimStore(); data=SimData(); risk=SimRisk()
    settings=SimSettings(); settings.symbol='XAUUSD'
    tighten=0.6 if trail_mult==1.0 else (0.9 if trail_mult==1.5 else 1.2)
    mgr=RunnerTestExitManager(broker,data,store,settings,risk,trail_mult=trail_mult,tighten_mult=tighten)
    trades=[]; reason_counts={}; pending_entry=None; last_m1_bar=None
    bias=pre['bias']; trigger_ok=pre['trigger_ok']; hA=pre['hA']; hB=pre['hB']; hC=pre['hC']
    er_arr=pre['er_m5']; spread_arr=pre['spread']; sl_px=pre['sl_px']; tp1_px=pre['tp1_px']
    n=len(m1)
    for i in range(60,n):
        bar=m1[i]
        if i%5000==0: print(f'[{name}] bar {i}/{n} trades={len([t for t in trades if t.exit_time])}', flush=True)
        data.m1=m1[:i+1]; data.now=bar.time
        sp=float(spread_arr[i])*spread_mult; mid=bar.close; data.bid=mid-sp/2; data.ask=mid+sp/2
        ha=int(hA[i]); hb=int(hB[i]); hc=int(hC[i])
        if pending_entry and len(broker.get_positions('XAUUSD'))<2:
            pe=pending_entry; pending_entry=None
            entry_px=(bar.open+sp/2+SLIP) if pe['direction']==Direction.BUY else (bar.open-sp/2-SLIP)
            req=OrderRequest(symbol='XAUUSD',direction=pe['direction'],volume=pe['volume'],action='market',stop_loss=pe['sl'],take_profit=pe['tp1'],comment=pe['comment'])
            norm=normalize_order_geometry(req,bid=data.bid,ask=data.ask,tick_size=POINT,digits=2,stops_level_points=0,freeze_level_points=0,point=POINT,spread=sp)
            if norm.ok and norm.request is not None: req=norm.request
            open_pos=broker.get_positions('XAUUSD')
            if any(getattr(p,'direction',None)!=pe['direction'] for p in open_pos):
                reason_counts['NO_HEDGE']=reason_counts.get('NO_HEDGE',0)+1
            else:
                ticket=broker.open_position(pe['direction'],pe['volume'],entry_px,float(req.stop_loss),float(req.take_profit),pe['comment'])
                pos=broker.positions[ticket]
                st={'ticket':ticket,'symbol':'XAUUSD','direction':pe['direction'].value,'entry':entry_px,'initial_sl':float(req.stop_loss),'r':abs(entry_px-float(req.stop_loss)),'tp1':float(req.take_profit),'tp2':(entry_px+1.5*abs(entry_px-float(req.stop_loss))) if pe['direction']==Direction.BUY else (entry_px-1.5*abs(entry_px-float(req.stop_loss))),'volume':pe['volume'],'original_volume':pe['volume'],'tp1_done':0,'tp2_done':0,'be_done':0,'max_open_profit_r':0.0,'bars_since_entry':0,'runner_trail':None,'details_json':{'total_cost':sp+SLIP,'entry_bar_low':pe['entry_bar_low'],'entry_bar_high':pe['entry_bar_high'],'comment':pe['comment']}}
                store.tps_state_upsert(st)
                trades.append(TradeRec(ticket=pos.ticket,direction=pe['direction'].value,entry_time=bar.time.isoformat(),exit_time=None,entry=float(pos.open_price),exit_price=None,sl=float(pos.stop_loss),tp1=float(pos.take_profit or 0),r=abs(float(pos.open_price)-float(pos.stop_loss)),pnl_r=0.0,mfe_r=0.0,giveback_r=0.0,reason='OPEN',volume=float(pos.volume),size_mult=pe['size_mult'],htf_a=ha,htf_b=hb,htf_c=hc,variant=name,er_m5=pe.get('er_m5',0.0)))
        try: mgr.manage(on_m1_close=False)
        except Exception: pass
        if last_m1_bar is None or bar.time!=last_m1_bar:
            try: mgr.manage(on_m1_close=True)
            except Exception: pass
            last_m1_bar=bar.time
        open_tickets={p.ticket for p in broker.get_positions('XAUUSD')}
        for tr in trades:
            if tr.exit_time is None and tr.ticket not in open_tickets:
                st=store.tps_state_get(tr.ticket); last_price=data.bid if tr.direction=='BUY' else data.ask
                tps._finalize_trade_with_state(trades, st, tr.ticket, bar.time, last_price, 'CLOSED')
                if tr.exit_time is None:
                    tr.exit_time=bar.time.isoformat(); tr.exit_price=last_price; tr.reason='CLOSED'; r=tr.r or 1.0
                    tr.pnl_r=((tr.exit_price-tr.entry)/r) if tr.direction=='BUY' else ((tr.entry-tr.exit_price)/r)
        for tr in trades:
            if tr.exit_time is None:
                r=tr.r or 1.0; cur=((data.bid-tr.entry)/r) if tr.direction=='BUY' else ((tr.entry-data.ask)/r)
                if cur>tr.mfe_r: tr.mfe_r=cur
        if len(broker.get_positions('XAUUSD'))>=2: continue
        if not trigger_ok[i]: continue
        b=bias[i]
        if b==0: continue
        if er_only and float(er_arr[i]) < 0.35:
            reason_counts['ER_LT_035']=reason_counts.get('ER_LT_035',0)+1; continue
        bias_dir=Direction.BUY if b==1 else Direction.SELL
        size_mult,allowed,why=variant_fn(bias_dir,ha,hb,hc)
        if not allowed: reason_counts[why]=reason_counts.get(why,0)+1; continue
        vol=max(0.01, round((0.01*size_mult)/0.01)*0.01)
        pending_entry={'direction':bias_dir,'volume':vol,'sl':float(sl_px[i]),'tp1':float(tp1_px[i]),'comment':f'TPS fast {name}','entry_bar_low':bar.low,'entry_bar_high':bar.high,'size_mult':size_mult,'er_m5':float(er_arr[i])}
    if m1:
        last=m1[-1]
        for p in list(broker.get_positions('XAUUSD')):
            px=last.close; broker.close_position(p.ticket)
            trn=next((t for t in trades if t.ticket==p.ticket and t.exit_time is None), None)
            if trn:
                st=store.tps_state_get(p.ticket); tps._finalize_trade_with_state(trades, st, p.ticket, last.time, px, 'EOD')
                if trn.exit_time is None:
                    trn.exit_time=last.time.isoformat(); trn.exit_price=px; trn.reason='EOD'; trn.eod=True; r=trn.r or 1.0
                    trn.pnl_r=((px-trn.entry)/r) if trn.direction=='BUY' else ((trn.entry-px)/r)
                else:
                    trn.eod=True
    return trades, reason_counts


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
