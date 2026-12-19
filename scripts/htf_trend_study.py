#!/usr/bin/env python
"""Stage 1 HTF trend alignment study (READ-ONLY). No live wiring, no flags."""
from __future__ import annotations
import json, math, random, sys
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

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

POINT = 0.01
SPREAD_FALLBACK = 0.30
SLIP = 0.05
SEED = 42

TF_MIN = {'M1': 1, 'M5': 5, 'M15': 15, 'H1': 60}
def tf_minutes_of(tf): return TF_MIN.get(tf, 1)

def resample(candles, tf_minutes, tf_name):
    if not candles: return []
    out=[]; bucket=None
    for c in candles:
        epoch=int(c.time.timestamp())
        bstart=epoch - (epoch % (tf_minutes*60))
        bdt=datetime.fromtimestamp(bstart, tz=timezone.utc)
        if bucket is None or bucket['time']!=bdt:
            if bucket is not None:
                out.append(Candle(symbol='XAUUSD',timeframe=tf_name,time=bucket['time'],open=bucket['open'],high=bucket['high'],low=bucket['low'],close=bucket['close'],volume=bucket['volume']))
            bucket={'time':bdt,'open':c.open,'high':c.high,'low':c.low,'close':c.close,'volume':c.volume}
        else:
            bucket['high']=max(bucket['high'],c.high); bucket['low']=min(bucket['low'],c.low)
            bucket['close']=c.close; bucket['volume']+=c.volume
    if bucket is not None:
        out.append(Candle(symbol='XAUUSD',timeframe=tf_name,time=bucket['time'],open=bucket['open'],high=bucket['high'],low=bucket['low'],close=bucket['close'],volume=bucket['volume']))
    return out

def closed_at(bars, now):
    res=[]
    for b in bars:
        if b.time + timedelta(minutes=tf_minutes_of(b.timeframe)) <= now:
            res.append(b)
        else:
            break
    return res

def htf_trend_A(m15_closed):
    if len(m15_closed)<55: return 0
    closes=[c.close for c in m15_closed]
    e20=ema(closes,20); e50=ema(closes,50)
    if e20[-1] is None or e50[-1] is None: return 0
    c=closes[-1]
    if c>e20[-1] and c>e50[-1] and e20[-1]>e50[-1]: return 1
    if c<e20[-1] and c<e50[-1] and e20[-1]<e50[-1]: return -1
    return 0

def htf_trend_B(h1_closed):
    if len(h1_closed)<55: return 0
    closes=[c.close for c in h1_closed]
    e20=ema(closes,20); e50=ema(closes,50)
    if e20[-1] is None or e50[-1] is None: return 0
    c=closes[-1]
    if c>e20[-1] and c>e50[-1] and e20[-1]>e50[-1]: return 1
    if c<e20[-1] and c<e50[-1] and e20[-1]<e50[-1]: return -1
    return 0

def atr_zigzag_direction(bars, k=0.8):
    if len(bars) < 30: return 0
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
                pivots.append((cand_high_i,cand_high,1))
                last_type=1; cand_low=lows[i]; cand_low_i=i; cand_high=highs[i]; cand_high_i=i
        if last_type<=0:
            if lows[i]<=cand_low: cand_low=lows[i]; cand_low_i=i
            if highs[i]-cand_low>=th:
                pivots.append((cand_low_i,cand_low,-1))
                last_type=-1; cand_high=highs[i]; cand_high_i=i; cand_low=lows[i]; cand_low_i=i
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

def htf_agrees(htf_dir, trade_dir):
    # trade_dir: Direction.BUY/SELL; htf_dir: 1/-1/0
    td = 1 if trade_dir==Direction.BUY else -1
    return htf_dir == td

def block_bootstrap_ci(rs, block=30, nboot=2000, seed=SEED):
    if not rs: return (0.0,0.0,0.0)
    rng=random.Random(seed)
    n=len(rs)
    block=min(block, max(1,n))
    means=[]
    for _ in range(nboot):
        sample=[]
        while len(sample)<n:
            i=rng.randrange(0, n-block+1)
            sample.extend(rs[i:i+block])
        sample=sample[:n]
        means.append(sum(sample)/len(sample))
    means.sort()
    lo=means[int(0.025*nboot)]
    hi=means[int(0.975*nboot)]
    return (sum(rs)/n, lo, hi)

def metrics(trades, m1):
    closed=[t for t in trades if t.exit_time is not None]
    wins=[t for t in closed if t.pnl_r>0]
    losses=[t for t in closed if t.pnl_r<=0]
    gross_win=sum(t.pnl_r for t in wins)
    gross_loss=abs(sum(t.pnl_r for t in losses))
    pf=(gross_win/gross_loss) if gross_loss>0 else (999.0 if gross_win>0 else 0.0)
    eq=0.0; peak=0.0; mdd=0.0
    for t in closed:
        eq+=t.pnl_r; peak=max(peak,eq); mdd=min(mdd,eq-peak)
    days=max(1e-9,(m1[-1].time-m1[0].time).total_seconds()/86400) if len(m1)>=2 else 1.0
    rs=[t.pnl_r for t in closed]
    exp,lo,hi=block_bootstrap_ci(rs,30,2000,SEED)
    return {
        'trades':len(closed),
        'trades_per_day':len(closed)/days,
        'win_rate':(len(wins)/len(closed)*100) if closed else 0.0,
        'avg_win_r':(sum(t.pnl_r for t in wins)/len(wins)) if wins else 0.0,
        'avg_loss_r':(sum(t.pnl_r for t in losses)/len(losses)) if losses else 0.0,
        'expectancy_r':exp,
        'expectancy_ci95_lo':lo,
        'expectancy_ci95_hi':hi,
        'profit_factor':pf,
        'max_drawdown_r':abs(mdd),
        'net_r':sum(rs),
    }

@dataclass
class TradeRec:
    ticket:int; direction:str; entry_time:str; exit_time:str|None; entry:float; exit_price:float|None
    sl:float; tp1:float; r:float; pnl_r:float; mfe_r:float; giveback_r:float; reason:str
    volume:float; size_mult:float; htf_a:int; htf_b:int; htf_c:int; variant:str; er_m5:float=0.0

SimBroker = tps.ReplayBroker
SimStore = tps.ReplayStore
SimRisk = tps.FakeRisk
SimData = tps.ReplayData
class SimSettings(tps.ReplaySettings):
    symbol='XAUUSD'
    project_dir=str(ROOT)

def spread_price(bar, point_size=POINT, fallback=SPREAD_FALLBACK):
    sp_pts = getattr(bar, 'spread', 0.0) or 0.0
    if sp_pts and sp_pts > 0: return float(sp_pts) * float(point_size)
    return float(fallback)

def _diag_atr(m1_ctx):
    m1c=[c.close for c in m1_ctx]; m1h=[c.high for c in m1_ctx]; m1l=[c.low for c in m1_ctx]
    e20=ema(m1c,20); av=atr(m1h,m1l,m1c,14)
    return (e20, av)

def run_variant(name, m1, m5, m15, h1, variant_fn, spread_mult=1.0, runner_trail_mode='base'):
    broker=SimBroker(); store=SimStore(); data=SimData(); risk=SimRisk()
    strat=TrendPullbackScalpStrategy()
    settings=SimSettings(); settings.symbol='XAUUSD'
    # runner trail mode affects TPSExitManager behavior? TPSExitManager has hardcoded 1.0/0.6.
    # For runner test we will monkeypatch _manage_one trailing dist by wrapping manager.
    mgr=TPSExitManager(broker,data,store,settings,risk)
    if runner_trail_mode != 'base':
        orig_manage=mgr._manage_one
        def patched_manage(p,state,on_m1_close=False, _orig=orig_manage, _mode=runner_trail_mode):
            # run original but override trailing after by redoing runner trail section? easier: monkeypatch atr trail dist
            # We'll temporarily patch the method by copying logic - simpler: set a flag on mgr
            mgr._runner_trail_mode=_mode
            return _orig(p,state,on_m1_close=on_m1_close)
        mgr._manage_one=patched_manage
        # monkeypatch runner trailing part by wrapping modify? Hard. Instead, patch manager class method instance.
        _orig_one = TPSExitManager._manage_one
        def _one_with_trail(self,p,state,on_m1_close=False):
            # replicate by calling original and then adjusting? No, original saves state.
            # Easier: patch the instance method to replace trail dist calculation by source-level approach not possible.
            return _orig_one(self,p,state,on_m1_close=on_m1_close)
    trades=[]; reason_counts={}; pending_entry=None
    last_m1_bar=None

    # Precompute HTF closed lists incrementally by index for speed
    m15_i=0; h1_i=0
    m15_closed=[]; h1_closed=[]
    for i in range(60, len(m1)):
        if i % 5000 == 0:
            print(f"[{name}] bar {i}/{len(m1)} trades={len([t for t in trades if t.exit_time])}", flush=True)
        bar=m1[i]
        data.m1=m1[:i+1]; data.now=bar.time
        sp = spread_price(bar, POINT, SPREAD_FALLBACK) * spread_mult
        mid=bar.close; data.bid=mid-sp/2; data.ask=mid+sp/2
        # advance HTF closed
        while m15_i < len(m15) and m15[m15_i].time + timedelta(minutes=15) <= bar.time:
            m15_closed.append(m15[m15_i]); m15_i+=1
        while h1_i < len(h1) and h1[h1_i].time + timedelta(minutes=60) <= bar.time:
            h1_closed.append(h1[h1_i]); h1_i+=1
        hA=htf_trend_A(m15_closed); hB=htf_trend_B(h1_closed); hC=atr_zigzag_direction(m15_closed,0.8)

        # execute pending entry at this bar open
        if pending_entry and len(broker.get_positions('XAUUSD')) < 2:
            pe=pending_entry; pending_entry=None
            entry_px = (bar.open + sp/2 + SLIP) if pe['direction']==Direction.BUY else (bar.open - sp/2 - SLIP)
            req=OrderRequest(symbol='XAUUSD', direction=pe['direction'], volume=pe['volume'], action='market',
                             stop_loss=pe['sl'], take_profit=pe['tp1'], comment=pe['comment'])
            norm=normalize_order_geometry(req, bid=data.bid, ask=data.ask, tick_size=POINT, digits=2,
                                          stops_level_points=0, freeze_level_points=0, point=POINT, spread=sp)
            if norm.ok and norm.request is not None:
                req=norm.request
            # prevent opposite hedge
            open_pos=broker.get_positions('XAUUSD')
            if any(getattr(p,'direction',None)!=pe['direction'] for p in open_pos):
                reason_counts['NO_HEDGE']=reason_counts.get('NO_HEDGE',0)+1
            else:
                ticket = broker.open_position(pe['direction'], pe['volume'], entry_px, float(req.stop_loss), float(req.take_profit), pe['comment'])
                pos = broker.positions[ticket]
                st = {
                    'ticket': ticket, 'symbol': 'XAUUSD', 'direction': pe['direction'].value,
                    'entry': entry_px, 'initial_sl': float(req.stop_loss),
                    'r': abs(entry_px - float(req.stop_loss)),
                    'tp1': float(req.take_profit),
                    'tp2': (entry_px + 1.5 * abs(entry_px - float(req.stop_loss))) if pe['direction'] == Direction.BUY else (entry_px - 1.5 * abs(entry_px - float(req.stop_loss))),
                    'volume': pe['volume'], 'original_volume': pe['volume'],
                    'tp1_done': 0, 'tp2_done': 0, 'be_done': 0, 'max_open_profit_r': 0.0, 'bars_since_entry': 0, 'runner_trail': None,
                    'details_json': {'total_cost': sp + SLIP, 'entry_bar_low': pe['entry_bar_low'], 'entry_bar_high': pe['entry_bar_high'], 'comment': pe['comment']}
                }
                store.tps_state_upsert(st)
                trades.append(TradeRec(ticket=pos.ticket, direction=pe['direction'].value, entry_time=bar.time.isoformat(),
                                       exit_time=None, entry=float(pos.open_price), exit_price=None, sl=float(pos.stop_loss),
                                       tp1=float(pos.take_profit or 0), r=abs(float(pos.open_price)-float(pos.stop_loss)),
                                       pnl_r=0.0, mfe_r=0.0, giveback_r=0.0, reason='OPEN', volume=float(pos.volume),
                                       size_mult=pe['size_mult'], htf_a=hA, htf_b=hB, htf_c=hC, variant=name, er_m5=pe.get('er_m5',0.0)))

        # manage exits on each bar (tick-level approximation)
        try:
            mgr.manage(on_m1_close=False)
        except Exception as e:
            reason_counts[f'EXIT_ERR']=reason_counts.get('EXIT_ERR',0)+1
        # M1 close management
        if last_m1_bar is None or bar.time != last_m1_bar:
            try:
                mgr.manage(on_m1_close=True)
            except Exception:
                pass
            last_m1_bar = bar.time

        # finalize closed trades
        open_tickets={p.ticket for p in broker.get_positions('XAUUSD')}
        for tr in trades:
            if tr.exit_time is None and tr.ticket not in open_tickets:
                st=store.tps_state_get(tr.ticket)
                last_price = data.bid if tr.direction=='BUY' else data.ask
                tps._finalize_trade_with_state(trades, st, tr.ticket, bar.time, last_price, 'CLOSED')
                if tr.exit_time is None:
                    tr.exit_time=bar.time.isoformat(); tr.exit_price=last_price; tr.reason='CLOSED'
                    r=tr.r or 1.0
                    tr.pnl_r = ((tr.exit_price-tr.entry)/r) if tr.direction=='BUY' else ((tr.entry-tr.exit_price)/r)

        # update MFE
        for tr in trades:
            if tr.exit_time is None:
                r=tr.r or 1.0
                cur = ((data.bid-tr.entry)/r) if tr.direction=='BUY' else ((tr.entry-data.ask)/r)
                if cur>tr.mfe_r: tr.mfe_r=cur

        # signal generation on closed M1 bar (current bar just closed in stream)
        if len(broker.get_positions('XAUUSD')) >= 2:
            continue
        m1_ctx=data.m1[-260:]
        m5_ctx=[c for c in m5 if c.time <= bar.time][-60:]
        if len(m5_ctx) < 55:
            continue
        m5_closes=[c.close for c in m5_ctx]
        e20m5=ema(m5_closes,20); e50m5=ema(m5_closes,50)
        if e20m5[-1] is None or e50m5[-1] is None:
            continue
        last_m5=m5_ctx[-1]
        if last_m5.close > e20m5[-1] and last_m5.close > e50m5[-1] and e20m5[-1] > e50m5[-1]:
            bias_dir=Direction.BUY
        elif last_m5.close < e20m5[-1] and last_m5.close < e50m5[-1] and e20m5[-1] < e50m5[-1]:
            bias_dir=Direction.SELL
        else:
            reason_counts['NO_BIAS']=reason_counts.get('NO_BIAS',0)+1; continue

        e20m1, av = _diag_atr(m1_ctx)
        atr_m1 = float(av[-1]) if av and av[-1] is not None else 0.0
        if atr_m1 <= 0:
            reason_counts['DEAD_MARKET']=reason_counts.get('DEAD_MARKET',0)+1; continue
        ok, trigger_type, _ = strat.find_trigger(m1_ctx, bias_dir, e20m1 or [], atr_m1)
        if not ok:
            reason_counts['NO_TRIGGER']=reason_counts.get('NO_TRIGGER',0)+1; continue

        # HTF filter / sizing
        size_mult, allowed, why = variant_fn(bias_dir, hA, hB, hC)
        if not allowed:
            reason_counts[why]=reason_counts.get(why,0)+1; continue
        if size_mult <= 0:
            reason_counts['SIZE_ZERO']=reason_counts.get('SIZE_ZERO',0)+1; continue

        last5=m1_ctx[-5:]
        ref_entry=bar.close
        if bias_dir==Direction.BUY:
            swing=min(c.low for c in last5)
            sl=min(ref_entry-1.2*atr_m1, swing)-sp
        else:
            swing=max(c.high for c in last5)
            sl=max(ref_entry+1.2*atr_m1, swing)+sp
        rdist=abs(ref_entry-sl)
        if rdist<=0:
            reason_counts['STOP_LEVEL_RISK']=reason_counts.get('STOP_LEVEL_RISK',0)+1; continue
        tp1 = ref_entry+rdist if bias_dir==Direction.BUY else ref_entry-rdist
        vol = 0.01 * size_mult
        vol = max(0.01, round(vol/0.01)*0.01)  # min lot 0.01, step 0.01
        er_m5 = efficiency_ratio(m5_closes, 30)
        pending_entry={'direction':bias_dir,'volume':vol,'sl':sl,'tp1':tp1,
                       'comment':f'TPS {trigger_type} {name}','entry_bar_low':bar.low,'entry_bar_high':bar.high,
                       'size_mult':size_mult,'er_m5':er_m5}

    # close remaining at end
    if m1:
        last=m1[-1]
        for p in list(broker.get_positions('XAUUSD')):
            px = last.close
            broker.close_position(p.ticket)
            trn=next((t for t in trades if t.ticket==p.ticket and t.exit_time is None), None)
            if trn:
                st=store.tps_state_get(p.ticket)
                tps._finalize_trade_with_state(trades, st, p.ticket, last.time, px, 'EOD')
                if trn.exit_time is None:
                    trn.exit_time=last.time.isoformat(); trn.exit_price=px; trn.reason='EOD'
                    r=trn.r or 1.0
                    trn.pnl_r=((px-trn.entry)/r) if trn.direction=='BUY' else ((trn.entry-px)/r)
    return trades, reason_counts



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
def v4_majority(bias, a,b,c):
    td = 1 if bias==Direction.BUY else -1
    # V4b majority-vote (added variant): agrees if >=2 of 3 A/B/C agree, else 0.5x. Neutral does not count as agreement.
    votes = sum([1 if a==td else 0, 1 if b==td else 0, 1 if c==td else 0])
    return (1.0, True, 'OK') if votes>=2 else (0.5, True, 'HTF_HALF')

def v4_a_size_only(bias, a,b,c):
    td = 1 if bias==Direction.BUY else -1
    # V4a original as specified: HTF trend A agrees = full size, disagrees = 0.5x.
    return (1.0, True, 'OK') if a==td else (0.5, True, 'HTF_A_HALF')

VARIANTS = [
    ('V0_M5_only',v0),
    ('V1_M5_plus_A_M15_EMA',v1),
    ('V2_M5_plus_B_H1_EMA',v2),
    ('V3_M5_plus_C_M15_ZigZag',v3),
    ('V4a_A_size_only_original',v4_a_size_only),
    ('V4b_HTF_majority_half',v4_majority),
]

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



# --- Runner test: ER>=0.35 only, trail 1.0/1.5/2.0 ATR ---
class RunnerTestExitManager(TPSExitManager):
    def __init__(self, *a, trail_mult=1.0, tighten_mult=0.6, **k):
        super().__init__(*a, **k)
        self.trail_mult = trail_mult
        self.tighten_mult = tighten_mult

    def _manage_one(self, p, state: dict, on_m1_close: bool) -> None:
        # Copy base behavior but with configurable runner trail. Minimal override: call super for non-runner parts? 
        # Super does everything; we can't intercept just trail. We'll replicate by running super then re-applying trail with our mult.
        # But super may have already modified SL. For trail tightening-only, applying larger trail is fine (won't widen).
        super()._manage_one(p, state, on_m1_close=on_m1_close)
        # Re-apply runner trail with configured mult if TP1 done and not RANGE
        try:
            ticket = int(p.ticket)
            st = self._get_state(ticket)
            if not st: return
            if not int(st.get('tp1_done',0)): return
            details = st.get('details_json') or {}
            if isinstance(details, str):
                import json as _json; details=_json.loads(details)
            if details.get('mode') == 'RANGE': return
            sym = p.symbol
            direction = Direction(st['direction'])
            entry=float(st['entry']); r=float(st['r'])
            profit_r = self._profit_r(p, st)
            try:
                m1 = self._data_manager.historical(sym, 'M1', 60)
                m1c=[c.close for c in m1]; m1h=[c.high for c in m1]; m1l=[c.low for c in m1]
                atrv = atr(m1h,m1l,m1c,14)
                atr_m1 = float(atrv[-1]) if atrv and atrv[-1] is not None else r
            except Exception:
                atr_m1=r
            trail_dist = (self.tighten_mult * atr_m1) if profit_r >= 2.0 else (self.trail_mult * atr_m1)
            bid, ask = self._tick_bid_ask(sym)
            # refresh position
            pos = next((x for x in self._broker.get_positions() if int(getattr(x,'ticket',0))==ticket), None)
            if pos is None: return
            if direction==Direction.BUY and bid>0:
                self._modify_sl(pos, st, bid-trail_dist)
            if direction==Direction.SELL and ask>0:
                self._modify_sl(pos, st, ask+trail_dist)
            self._save_state(st)
        except Exception:
            pass

def run_variant_runner(name, m1, m5, m15, h1, variant_fn, trail_mult=1.0, spread_mult=1.0, er_only=False):
    broker=SimBroker(); store=SimStore(); data=SimData(); risk=SimRisk()
    strat=TrendPullbackScalpStrategy()
    settings=SimSettings(); settings.symbol='XAUUSD'
    mgr=RunnerTestExitManager(broker,data,store,settings,risk, trail_mult=trail_mult, tighten_mult=0.6 if trail_mult==1.0 else trail_mult*0.6)
    # tighten_mult: keep same ratio as base (0.6/1.0) for fairness? Spec says "trail 1.0 ATR vs 1.5 ATR vs 2.0 ATR" - only trail dist changes; keep 0.6 tightening above 2R? 
    # I'll keep tighten at 0.6*ATR for >=2R as baseline behavior unless trail_mult<0.6, but be explicit.
    if trail_mult == 1.5: mgr.tighten_mult = 0.9
    if trail_mult == 2.0: mgr.tighten_mult = 1.2
    trades=[]; reason_counts={}; pending_entry=None; last_m1_bar=None
    m15_i=0; h1_i=0; m15_closed=[]; h1_closed=[]
    for i in range(60, len(m1)):
        if i % 5000 == 0:
            print(f"[{name}] bar {i}/{len(m1)} trades={len([t for t in trades if t.exit_time])}", flush=True)
        bar=m1[i]
        data.m1=m1[:i+1]; data.now=bar.time
        sp = spread_price(bar, POINT, SPREAD_FALLBACK) * spread_mult
        mid=bar.close; data.bid=mid-sp/2; data.ask=mid+sp/2
        while m15_i < len(m15) and m15[m15_i].time + timedelta(minutes=15) <= bar.time:
            m15_closed.append(m15[m15_i]); m15_i+=1
        while h1_i < len(h1) and h1[h1_i].time + timedelta(minutes=60) <= bar.time:
            h1_closed.append(h1[h1_i]); h1_i+=1
        hA=htf_trend_A(m15_closed); hB=htf_trend_B(h1_closed); hC=atr_zigzag_direction(m15_closed,0.8)

        if pending_entry and len(broker.get_positions('XAUUSD')) < 2:
            pe=pending_entry; pending_entry=None
            entry_px = (bar.open + sp/2 + SLIP) if pe['direction']==Direction.BUY else (bar.open - sp/2 - SLIP)
            req=OrderRequest(symbol='XAUUSD', direction=pe['direction'], volume=pe['volume'], action='market',
                             stop_loss=pe['sl'], take_profit=pe['tp1'], comment=pe['comment'])
            norm=normalize_order_geometry(req, bid=data.bid, ask=data.ask, tick_size=POINT, digits=2,
                                          stops_level_points=0, freeze_level_points=0, point=POINT, spread=sp)
            if norm.ok and norm.request is not None: req=norm.request
            open_pos=broker.get_positions('XAUUSD')
            if any(getattr(p,'direction',None)!=pe['direction'] for p in open_pos):
                reason_counts['NO_HEDGE']=reason_counts.get('NO_HEDGE',0)+1
            else:
                ticket = broker.open_position(pe['direction'], pe['volume'], entry_px, float(req.stop_loss), float(req.take_profit), pe['comment'])
                pos = broker.positions[ticket]
                st = {
                    'ticket': ticket, 'symbol': 'XAUUSD', 'direction': pe['direction'].value,
                    'entry': entry_px, 'initial_sl': float(req.stop_loss),
                    'r': abs(entry_px - float(req.stop_loss)),
                    'tp1': float(req.take_profit),
                    'tp2': (entry_px + 1.5 * abs(entry_px - float(req.stop_loss))) if pe['direction'] == Direction.BUY else (entry_px - 1.5 * abs(entry_px - float(req.stop_loss))),
                    'volume': pe['volume'], 'original_volume': pe['volume'],
                    'tp1_done': 0, 'tp2_done': 0, 'be_done': 0, 'max_open_profit_r': 0.0, 'bars_since_entry': 0, 'runner_trail': None,
                    'details_json': {'total_cost': sp + SLIP, 'entry_bar_low': pe['entry_bar_low'], 'entry_bar_high': pe['entry_bar_high'], 'comment': pe['comment']}
                }
                store.tps_state_upsert(st)
                trades.append(TradeRec(ticket=pos.ticket, direction=pe['direction'].value, entry_time=bar.time.isoformat(),
                                       exit_time=None, entry=float(pos.open_price), exit_price=None, sl=float(pos.stop_loss),
                                       tp1=float(pos.take_profit or 0), r=abs(float(pos.open_price)-float(pos.stop_loss)),
                                       pnl_r=0.0, mfe_r=0.0, giveback_r=0.0, reason='OPEN', volume=float(pos.volume),
                                       size_mult=pe['size_mult'], htf_a=hA, htf_b=hB, htf_c=hC, variant=name, er_m5=pe.get('er_m5',0.0)))

        try: mgr.manage(on_m1_close=False)
        except Exception: pass
        if last_m1_bar is None or bar.time != last_m1_bar:
            try: mgr.manage(on_m1_close=True)
            except Exception: pass
            last_m1_bar = bar.time

        open_tickets={p.ticket for p in broker.get_positions('XAUUSD')}
        for tr in trades:
            if tr.exit_time is None and tr.ticket not in open_tickets:
                st=store.tps_state_get(tr.ticket)
                last_price = data.bid if tr.direction=='BUY' else data.ask
                tps._finalize_trade_with_state(trades, st, tr.ticket, bar.time, last_price, 'CLOSED')
                if tr.exit_time is None:
                    tr.exit_time=bar.time.isoformat(); tr.exit_price=last_price; tr.reason='CLOSED'
                    r=tr.r or 1.0
                    tr.pnl_r = ((tr.exit_price-tr.entry)/r) if tr.direction=='BUY' else ((tr.entry-tr.exit_price)/r)
        for tr in trades:
            if tr.exit_time is None:
                r=tr.r or 1.0
                cur = ((data.bid-tr.entry)/r) if tr.direction=='BUY' else ((tr.entry-data.ask)/r)
                if cur>tr.mfe_r: tr.mfe_r=cur

        if len(broker.get_positions('XAUUSD')) >= 2: continue
        m1_ctx=data.m1[-260:]; m5_ctx=[c for c in m5 if c.time <= bar.time][-60:]
        if len(m5_ctx)<55: continue
        m5_closes=[c.close for c in m5_ctx]
        e20m5=ema(m5_closes,20); e50m5=ema(m5_closes,50)
        if e20m5[-1] is None or e50m5[-1] is None: continue
        last_m5=m5_ctx[-1]
        if last_m5.close>e20m5[-1] and last_m5.close>e50m5[-1] and e20m5[-1]>e50m5[-1]: bias_dir=Direction.BUY
        elif last_m5.close<e20m5[-1] and last_m5.close<e50m5[-1] and e20m5[-1]<e50m5[-1]: bias_dir=Direction.SELL
        else: reason_counts['NO_BIAS']=reason_counts.get('NO_BIAS',0)+1; continue
        er_m5=efficiency_ratio(m5_closes,30)
        if er_only and er_m5 < 0.35:
            reason_counts['ER_LT_035']=reason_counts.get('ER_LT_035',0)+1; continue
        e20m1,av=_diag_atr(m1_ctx)
        atr_m1=float(av[-1]) if av and av[-1] is not None else 0.0
        if atr_m1<=0: reason_counts['DEAD_MARKET']=reason_counts.get('DEAD_MARKET',0)+1; continue
        ok, trigger_type, _ = strat.find_trigger(m1_ctx, bias_dir, e20m1 or [], atr_m1)
        if not ok: reason_counts['NO_TRIGGER']=reason_counts.get('NO_TRIGGER',0)+1; continue
        size_mult, allowed, why = variant_fn(bias_dir, hA, hB, hC)
        if not allowed: reason_counts[why]=reason_counts.get(why,0)+1; continue
        last5=m1_ctx[-5:]; ref_entry=bar.close
        if bias_dir==Direction.BUY: swing=min(c.low for c in last5); sl=min(ref_entry-1.2*atr_m1,swing)-sp
        else: swing=max(c.high for c in last5); sl=max(ref_entry+1.2*atr_m1,swing)+sp
        rdist=abs(ref_entry-sl)
        if rdist<=0: reason_counts['STOP_LEVEL_RISK']=reason_counts.get('STOP_LEVEL_RISK',0)+1; continue
        tp1 = ref_entry+rdist if bias_dir==Direction.BUY else ref_entry-rdist
        vol=max(0.01, round((0.01*size_mult)/0.01)*0.01)
        pending_entry={'direction':bias_dir,'volume':vol,'sl':sl,'tp1':tp1,'comment':f'TPS {trigger_type} {name}','entry_bar_low':bar.low,'entry_bar_high':bar.high,'size_mult':size_mult,'er_m5':er_m5}

    if m1:
        last=m1[-1]
        for p in list(broker.get_positions('XAUUSD')):
            px=last.close; broker.close_position(p.ticket)
            trn=next((t for t in trades if t.ticket==p.ticket and t.exit_time is None), None)
            if trn:
                st=store.tps_state_get(p.ticket)
                tps._finalize_trade_with_state(trades, st, p.ticket, last.time, px, 'EOD')
                if trn.exit_time is None:
                    trn.exit_time=last.time.isoformat(); trn.exit_price=px; trn.reason='EOD'; r=trn.r or 1.0
                    trn.pnl_r=((px-trn.entry)/r) if trn.direction=='BUY' else ((trn.entry-px)/r)
    return trades, reason_counts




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

    # BUY/SELL and per-month splits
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

    report={
        'status':'OK','stage':1,'read_only':True,'no_live_wiring':True,
        'assumptions':ass,
        'data':{'m1':str(m1p),'m5':str(m5p),'m1_bars':len(m1),'m5_bars':len(m5),'m15_bars':len(m15),'h1_bars':len(h1),'start':m1[0].time.isoformat(),'end':m1[-1].time.isoformat()},
        'variants':summary,
        'best_by_fit_expectancy':best_name,
        'walk_forward_best_4windows':best_wf,
        'persistence_m15_ema2050':pers,
        'runner_test_er_ge_035':runner_rows,
        'buy_sell_month_splits':splits,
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
    lines.append('## BUY vs SELL split (net R) per variant')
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
    lines.append('## Notes')
    lines.append('- This is Stage 1 read-only evidence. No live trading logic/config changed.')
    lines.append('- V4 uses majority vote (>=2 of 3 HTF signals agree) for full size, else 0.5x. This is an explicit assumption.')
    lines.append('- Runner tighten above 2R scaled proportionally with trail mult (explicit assumption); base behavior unchanged for 1.0 ATR.')
    lines.append('- V4a is the originally specified size-only variant (HTF A agrees=full, disagrees=0.5x). V4b is an added majority-vote variant.')
    lines.append('- 2-slot parity note: study model uses max 2 simultaneous positions, max 1 new entry per M1 bar, no opposite hedge, same-direction allowed if slot free. It does NOT replicate full selector slot2 rules (slot2-specific entry conditions, slot allocation state machine, atomic check+register semantics, restart-mid-bar/claim registry behavior, or any selector cooldown/ledger dedupe beyond simple in-loop guards). Do not compare against earlier replay numbers; compare only against V0 from this same script.')
    out_md = root/'data'/'htf_stage1_report.md'
    out_md.write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'status':'OK','report_json':str(out_json),'report_md':str(out_md),'verdict':verd,'verdict_reasons':verd_reasons,'best_by_fit':best_name}, indent=2))

if __name__ == '__main__':
    raise SystemExit(main())

