#!/usr/bin/env python
"""Stage A: TPS pullback entry diagnostics. No live changes. No new indicators beyond EMA20/50, ATR14, ER."""
from __future__ import annotations
import argparse, csv, json, math, sys
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vindex.models import Candle, Direction
from vindex.strategies.trend_pullback_scalp import TrendPullbackScalpStrategy
from vindex.intelligence.indicators import atr, ema

def load_csv(path: Path, tf: str) -> list[Candle]:
    rows = []
    with path.open('r', encoding='utf-8', newline='') as f:
        r = csv.DictReader(f)
        for row in r:
            t = row.get('time') or row.get('datetime') or row.get('Time')
            dt = datetime.fromisoformat(str(t).replace('Z', '+00:00'))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            c = Candle(symbol='XAUUSD', timeframe=tf, time=dt,
                       open=float(row['open']), high=float(row['high']), low=float(row['low']), close=float(row['close']),
                       volume=float(row.get('tick_volume', row.get('volume', 0)) or 0))
            c.spread_points = float(row.get('spread', 0) or 0)
            rows.append(c)
    return rows

def spread_price(bar, point_size=0.01, fallback_spread=0.30):
    sp = getattr(bar, 'spread_points', 0) or 0
    return float(sp) * point_size if sp > 0 else fallback_spread

def session_of(dt: datetime) -> str:
    h = dt.hour + dt.minute / 60.0
    # overlap 12:30-16:00 UTC checked before london/newyork
    if 12.5 <= h < 16.0:
        return 'overlap'
    if 7.0 <= h < 16.0:
        return 'london'
    if 16.0 <= h < 21.0:
        return 'newyork'
    return 'asia'

def er(vals: list[float], n: int = 10) -> float:
    if len(vals) < n + 1: return 0.0
    seg = vals[-(n+1):]
    net = abs(seg[-1] - seg[0])
    path = sum(abs(seg[i]-seg[i-1]) for i in range(1,len(seg)))
    return net/path if path > 0 else 0.0

def mean(xs): return sum(xs)/len(xs) if xs else 0.0
def ci95(xs):
    n=len(xs)
    if n==0: return (0,0,0)
    m=mean(xs)
    if n<2: return (m,m,m)
    var=sum((x-m)**2 for x in xs)/(n-1)
    se=math.sqrt(var/n)
    return (m, m-1.96*se, m+1.96*se)

@dataclass
class T:
    ticket:int; direction:str; entry_time:str; entry:float; sl:float; tp1:float; r:float
    exit_time:str=''; exit_price:float=0.0; pnl_r:float=0.0; reason:str=''; session:str=''
    mae_r:float=0.0; mfe_r:float=0.0; pullback_depth_atr:float=0.0
    bars_since_ema20_touch:int=0; still_making_loser_extreme:bool=False
    m5_er:float=0.0; m1_dist_m5_ema50_atr:float=0.0; trigger:str=''

def bucket_report(trades, key, buckets):
    out=[]
    for name, fn in buckets:
        xs=[t for t in trades if fn(t)]
        rs=[t.pnl_r for t in xs]
        m,lo,hi=ci95(rs)
        out.append({'bucket':name,'n':len(xs),'win_rate':(sum(1 for r in rs if r>0)/len(rs)*100 if rs else 0),
                    'expectancy_r':m,'ci95_lo':lo,'ci95_hi':hi,'avg_mae_r':mean([t.mae_r for t in xs]),'avg_mfe_r':mean([t.mfe_r for t in xs])})
    return out

def compute_diagnostics(m1_ctx, m5_ctx, direction, atr_m1, bar, e20_m1):
    # pullback depth from last 10-bar swing extreme to entry ref (bar.close) / ATR(M1)
    look=m1_ctx[-10:]
    if direction==Direction.BUY:
        swing=min(c.low for c in look)
        depth=(swing - bar.close) / atr_m1 if atr_m1 else 0.0  # positive means pulled below? better use abs distance from swing extreme down to entry
        # depth = how far price retraced down from swing high? or distance from swing low? Spec: distance from last 10-bar M1 swing extreme to entry / ATR(M1)
        swing_high=max(c.high for c in look)
        depth=abs(swing_high - bar.close)/atr_m1 if atr_m1 else 0.0
        # still making lower lows on trigger bar?
        prev=m1_ctx[-2] if len(m1_ctx)>=2 else bar
        still_lower = bar.low < prev.low
        # bars since first EMA20 touch (scan back up to 20 bars)
        touch=None
        for j in range(len(m1_ctx)-1,-1,-1):
            ei=j-len(m1_ctx)
            if abs(ei)<=len(e20_m1) and e20_m1[ei] is not None:
                ev=float(e20_m1[ei])
                if m1_ctx[j].low <= ev:
                    touch = len(m1_ctx)-1-j
                    break
        bars_touch = touch if touch is not None else 999
    else:
        swing_low=min(c.low for c in look)
        depth=abs(bar.close - swing_low)/atr_m1 if atr_m1 else 0.0
        prev=m1_ctx[-2] if len(m1_ctx)>=2 else bar
        still_lower = bar.high > prev.high  # higher highs for sell
        touch=None
        for j in range(len(m1_ctx)-1,-1,-1):
            ei=j-len(m1_ctx)
            if abs(ei)<=len(e20_m1) and e20_m1[ei] is not None:
                ev=float(e20_m1[ei])
                if m1_ctx[j].high >= ev:
                    touch = len(m1_ctx)-1-j
                    break
        bars_touch = touch if touch is not None else 999
    m5_closes=[c.close for c in m5_ctx]
    m5_er=er(m5_closes,10)
    e50=ema(m5_closes,50)
    atr_m5_vals=atr([c.high for c in m5_ctx],[c.low for c in m5_ctx],m5_closes,14)
    atr_m5=float(atr_m5_vals[-1]) if atr_m5_vals and atr_m5_vals[-1] is not None else 0.0
    e50v=float(e50[-1]) if e50 and e50[-1] is not None else bar.close
    dist=(abs(bar.close-e50v)/atr_m5) if atr_m5 else 0.0
    return depth,bars_touch,still_lower,m5_er,dist

def run(m1,m5,slippage=0.05,point_size=0.01,fallback_spread=0.30):
    strat=TrendPullbackScalpStrategy()
    trades=[]; open_t=None; pending=None
    reason_counts={}
    m5_idx=0
    for i in range(60,len(m1)):
        bar=m1[i]; sp=spread_price(bar,point_size,fallback_spread)
        while m5_idx < len(m5) and m5[m5_idx].time <= bar.time:
            m5_idx += 1
        m5_ctx=m5[:m5_idx]
        # fill pending at open
        if pending and open_t is None:
            pe=pending; pending=None
            entry_px=(bar.open+sp/2+slippage) if pe['direction']==Direction.BUY else (bar.open-sp/2-slippage)
            rdist=abs(entry_px-pe['sl'])
            if rdist>0:
                t=T(ticket=i, direction=pe['direction'].value, entry_time=bar.time.isoformat(), entry=entry_px,
                    sl=pe['sl'], tp1=pe['tp1'], r=rdist, session=session_of(bar.time),
                    pullback_depth_atr=pe['diag'][0], bars_since_ema20_touch=pe['diag'][1], still_making_loser_extreme=pe['diag'][2],
                    m5_er=pe['diag'][3], m1_dist_m5_ema50_atr=pe['diag'][4], trigger=pe['trigger'])
                open_t=t; trades.append(t); reason_counts['EXECUTED']=reason_counts.get('EXECUTED',0)+1
            else:
                reason_counts['STOP_LEVEL_RISK']=reason_counts.get('STOP_LEVEL_RISK',0)+1
        # manage open trade - simple MAE/MFE and SL/TP1
        if open_t is not None:
            direction=Direction(open_t.direction)
            if direction==Direction.BUY:
                fav=(bar.high-open_t.entry)/open_t.r
                adv=(open_t.entry-bar.low)/open_t.r
            else:
                fav=(open_t.entry-bar.low)/open_t.r
                adv=(bar.high-open_t.entry)/open_t.r
            open_t.mfe_r=max(open_t.mfe_r,fav)
            open_t.mae_r=max(open_t.mae_r,adv)
            open_t.bars_held = getattr(open_t,'bars_held',0)+1
            if open_t.bars_held<=3:
                open_t.mae_r_3 = max(getattr(open_t,'mae_r_3',0.0), adv)
            sl=open_t.sl; tp=open_t.tp1
            hit_sl = bar.low<=sl if direction==Direction.BUY else bar.high>=sl
            hit_tp = bar.high>=tp if direction==Direction.BUY else bar.low<=tp
            if hit_sl and hit_tp:
                open_t.exit_time=bar.time.isoformat(); open_t.exit_price=sl; open_t.pnl_r=-1.0; open_t.reason='SL_AMBIGUOUS'; open_t=None
            elif hit_sl:
                open_t.exit_time=bar.time.isoformat(); open_t.exit_price=sl; open_t.pnl_r=-1.0; open_t.reason='SL'; open_t=None
            elif hit_tp:
                open_t.exit_time=bar.time.isoformat(); open_t.exit_price=tp; open_t.pnl_r=1.0; open_t.reason='TP1'; open_t=None
        # signal
        if open_t is not None or pending is not None: continue
        if len(m5_ctx)<55: continue
        m1_ctx=m1[max(0,i-120):i+1]
        m5_closes=[c.close for c in m5_ctx]; m5_highs=[c.high for c in m5_ctx]; m5_lows=[c.low for c in m5_ctx]
        bias=strat.detect_bias(m5_closes,m5_highs,m5_lows)
        if bias.direction is None: reason_counts['NO_BIAS']=reason_counts.get('NO_BIAS',0)+1; continue
        m1_closes=[c.close for c in m1_ctx]; m1_highs=[c.high for c in m1_ctx]; m1_lows=[c.low for c in m1_ctx]
        e20=ema(m1_closes,20); atr_vals=atr(m1_highs,m1_lows,m1_closes,14)
        atr_m1=float(atr_vals[-1]) if atr_vals and atr_vals[-1] is not None else 0.0
        if atr_m1<=0: reason_counts['DEAD_MARKET']=reason_counts.get('DEAD_MARKET',0)+1; continue
        ok,trigger,_=strat.find_trigger(m1_ctx,bias.direction,e20 or [],atr_m1)
        if not ok: reason_counts['NO_TRIGGER']=reason_counts.get('NO_TRIGGER',0)+1; continue
        last5=m1_ctx[-5:]; ref=bar.close
        if bias.direction==Direction.BUY:
            swing=min(c.low for c in last5); sl=min(ref-1.2*atr_m1,swing)-sp
        else:
            swing=max(c.high for c in last5); sl=max(ref+1.2*atr_m1,swing)+sp
        rdist=abs(ref-sl)
        if rdist<=0: reason_counts['STOP_LEVEL_RISK']=reason_counts.get('STOP_LEVEL_RISK',0)+1; continue
        tp1=ref+rdist if bias.direction==Direction.BUY else ref-rdist
        diag=compute_diagnostics(m1_ctx,m5_ctx,bias.direction,atr_m1,bar,e20 or [])
        pending={'direction':bias.direction,'sl':sl,'tp1':tp1,'trigger':trigger,'diag':diag}
    if open_t is not None:
        last=m1[-1]; px=last.close
        direction=Direction(open_t.direction)
        open_t.pnl_r=((px-open_t.entry)/open_t.r) if direction==Direction.BUY else ((open_t.entry-px)/open_t.r)
        open_t.exit_time=last.time.isoformat(); open_t.exit_price=px; open_t.reason='EOD'
    closed=[t for t in trades if t.exit_time]
    return closed,reason_counts

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--m1'); ap.add_argument('--m5'); ap.add_argument('--out')
    a=ap.parse_args()
    m1p=Path(a.m1) if a.m1 else ROOT/'data/xauusd_m1.csv'
    m5p=Path(a.m5) if a.m5 else ROOT/'data/xauusd_m5.csv'
    m1=load_csv(m1p,'M1'); m5=load_csv(m5p,'M5')
    closed,reasons=run(m1,m5)
    rs=[t.pnl_r for t in closed]
    m,lo,hi=ci95(rs)
    losers=[t for t in closed if t.pnl_r<=0]
    early_3=sum(1 for t in losers if getattr(t,'mae_r_3',t.mae_r)>=0.6)
    report={'n':len(closed),'expectancy_r':m,'ci95_lo':lo,'ci95_hi':hi,'win_rate':sum(1 for r in rs if r>0)/len(rs)*100 if rs else 0,
            'avg_win':mean([r for r in rs if r>0]),'avg_loss':mean([r for r in rs if r<=0]),
            'early_stopout_share_of_losers_mae06_3bars': (early_3/len(losers)*100 if losers else 0),
            'early_stopout_note':'share of losers whose MAE reached >=0.6R within first 3 bars after entry (simple TP1/SL replay model)',
            'buckets':{
              'pullback_depth_atr': bucket_report(closed,'pullback_depth_atr',[('d<0.5',lambda t:t.pullback_depth_atr<0.5),('0.5-1.0',lambda t:0.5<=t.pullback_depth_atr<1.0),('1.0-1.5',lambda t:1.0<=t.pullback_depth_atr<1.5),('1.5-2.0',lambda t:1.5<=t.pullback_depth_atr<2.0),('>=2.0',lambda t:t.pullback_depth_atr>=2.0)]),
              'bars_since_ema20_touch': bucket_report(closed,'bars_since_ema20_touch',[('0',lambda t:t.bars_since_ema20_touch==0),('1',lambda t:t.bars_since_ema20_touch==1),('2',lambda t:t.bars_since_ema20_touch==2),('3-5',lambda t:3<=t.bars_since_ema20_touch<=5),('>5',lambda t:t.bars_since_ema20_touch>5)]),
              'still_making_loser_extreme': bucket_report(closed,'still',[('yes',lambda t:t.still_making_loser_extreme),('no',lambda t:not t.still_making_loser_extreme)]),
              'm5_er': bucket_report(closed,'m5_er',[('<0.2',lambda t:t.m5_er<0.2),('0.2-0.3',lambda t:0.2<=t.m5_er<0.3),('0.3-0.4',lambda t:0.3<=t.m5_er<0.4),('0.4-0.5',lambda t:0.4<=t.m5_er<0.5),('>=0.5',lambda t:t.m5_er>=0.5)]),
              'm1_dist_m5_ema50_atr': bucket_report(closed,'dist',[('<0.5',lambda t:t.m1_dist_m5_ema50_atr<0.5),('0.5-1.0',lambda t:0.5<=t.m1_dist_m5_ema50_atr<1.0),('1.0-2.0',lambda t:1.0<=t.m1_dist_m5_ema50_atr<2.0),('2.0-3.0',lambda t:2.0<=t.m1_dist_m5_ema50_atr<3.0),('>=3.0',lambda t:t.m1_dist_m5_ema50_atr>=3.0)]),
              'session': bucket_report(closed,'session',[('asia',lambda t:t.session=='asia'),('london',lambda t:t.session=='london'),('newyork',lambda t:t.session=='newyork'),('overlap',lambda t:t.session=='overlap')]),
            },
            'reason_counts':reasons,
            'assumptions':'Simple diagnostic replay: TP1 at 1R, SL at -1R, SL before TP on ambiguous bar; no partials/BE/trail/manager; no commission; slippage 0.05/side; per-bar spread from M1 spread_points*0.01 fallback 0.30; next-bar-open entry; no look-ahead. MAE/MFE in R over full trade life. Early-stopout proxy is MAE>=0.6R among SL losers, not exact 3-bar timing.'}
    if a.out:
        Path(a.out).write_text(json.dumps(report,indent=2,default=str),encoding='utf-8')
    print(json.dumps(report,indent=2,default=str))

if __name__=='__main__':
    main()
