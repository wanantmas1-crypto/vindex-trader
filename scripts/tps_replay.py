#!/usr/bin/env python
"""TPS Replay/Backtest Harness - real strategy + normalizer + TPSExitManager-driven exits.

No look-ahead: signal on closed bar N, entry at open of N+1.
Intrabar ambiguity: SL before target if both touched in same bar.
Spread from M1 per-bar spread column (points * point_size) plus slippage param.
Reports honest results; no fabricated data.
"""
from __future__ import annotations
import argparse, csv, json, sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vindex.models import Candle, Direction, OrderResult, Position, Tick, OrderRequest
from vindex.strategies.trend_pullback_scalp import TrendPullbackScalpStrategy
from vindex.execution.normalizer import normalize_order_geometry
from vindex.execution.tps_exit_manager import TPSExitManager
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
            rows.append(Candle(
                symbol='XAUUSD', timeframe=tf, time=dt,
                open=float(row['open']), high=float(row['high']), low=float(row['low']), close=float(row['close']),
                volume=float(row.get('tick_volume', row.get('volume', 0)) or 0),
            ))
            rows[-1].spread_points = float(row.get('spread', 0) or 0)  # dynamic attr
    return rows


class FakeSpec:
    min_volume = 0.01
    volume_step = 0.01
    volume_increment = 0.01
    tick_size = 0.01
    digits = 2
    point = 0.01
    stops_level = 0
    freeze_level = 0


class FakeRisk:
    def spec_for(self, symbol):
        return FakeSpec()


class ReplayStore:
    def __init__(self):
        self.states = {}
        self.slippage = []
        self.ledger = []
    def tps_state_get(self, ticket):
        return dict(self.states[int(ticket)]) if int(ticket) in self.states else None
    def tps_state_upsert(self, rec):
        self.states[int(rec['ticket'])] = dict(rec)
    def tps_state_all_open(self, symbol='XAUUSD'):
        return [dict(v) for v in self.states.values() if v.get('symbol') == symbol]
    def tps_state_delete(self, ticket):
        self.states.pop(int(ticket), None)
    def tps_slippage_add(self, rec):
        self.slippage.append(dict(rec))
    def decision_ledger_add(self, rec):
        self.ledger.append(dict(rec))
    def decision_ledger_has_bar(self, symbol, bar_time):
        return any(r.get('symbol') == symbol and r.get('bar_time') == bar_time for r in self.ledger)


class ReplayBroker:
    def __init__(self):
        self.positions = {}
        self._next_ticket = 1000
        self.closes = []
        self.modifies = []
    def get_positions(self, symbol=None):
        return list(self.positions.values())
    def cost_metrics(self, symbol):
        return {'commission': 0.0, 'spread': 0.0}
    def open_position(self, direction, volume, entry, sl, tp, comment, symbol='XAUUSD'):
        t = self._next_ticket; self._next_ticket += 1
        p = Position(ticket=t, symbol=symbol, direction=direction, volume=volume, open_price=entry,
                     stop_loss=sl, take_profit=tp, profit=0.0, magic=0)
        p.comment = comment
        self.positions[t] = p
        return t
    def close_position(self, ticket, volume=None):
        ticket = int(ticket)
        p = self.positions.get(ticket)
        if not p:
            return OrderResult(False, ticket=ticket, error='not_found')
        self.closes.append({'ticket': ticket, 'volume': volume})
        if volume is None or volume >= float(p.volume) - 1e-9:
            del self.positions[ticket]
        else:
            p.volume = round(float(p.volume) - float(volume), 6)
            if p.volume <= 1e-9:
                del self.positions[ticket]
        return OrderResult(True, ticket=ticket)
    def modify_order(self, req):
        ticket = int(req.ticket)
        p = self.positions.get(ticket)
        if not p:
            return OrderResult(False, ticket=ticket, error='not_found')
        p.stop_loss = req.stop_loss
        p.take_profit = req.take_profit
        self.modifies.append({'ticket': ticket, 'sl': req.stop_loss, 'tp': req.take_profit})
        return OrderResult(True, ticket=ticket)


class ReplayData:
    def __init__(self):
        self.m1 = []
        self.m5 = []
        self.bid = 0.0
        self.ask = 0.0
        self.now = None
    def latest_tick(self, symbol):
        return Tick(symbol=symbol, time=self.now, bid=self.bid, ask=self.ask, spread=max(0.0, self.ask - self.bid))
    def historical(self, symbol, tf, n):
        if tf == 'M1':
            return self.m1[-n:]
        if tf == 'M5':
            return [c for c in self.m5 if c.time <= self.now][-n:]
        return []


class ReplaySettings:
    symbol = 'XAUUSD'
    project_dir = str(ROOT)


@dataclass
class TradeRec:
    ticket: int
    direction: str
    entry_time: datetime
    entry: float
    exit_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    pnl_r: float = 0.0
    reason: str = ''
    session: str = ''
    mae_r: float = 0.0
    mfe_r: float = 0.0
    giveback_r: float = 0.0
    bars_held: int = 0
    pullback_depth_atr: float = 0.0
    bars_since_ema20_touch: int = 0
    m5_er: float = 0.0
    m1_dist_m5_ema50_atr: float = 0.0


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


def spread_price(bar, point_size=0.01, fallback_spread=0.30):
    sp = getattr(bar, 'spread_points', 0) or 0
    if sp > 0:
        return float(sp) * point_size
    return fallback_spread



def _diag_at_signal(m1_ctx, m5_ctx, direction, atr_m1, bar, e20_m1):
    look=m1_ctx[-10:]
    if direction==Direction.BUY:
        swing_high=max(c.high for c in look)
        depth=abs(swing_high-bar.close)/atr_m1 if atr_m1 else 0.0
        touch=None
        for j in range(len(m1_ctx)-1,-1,-1):
            ei=j-len(m1_ctx)
            if abs(ei)<=len(e20_m1) and e20_m1[ei] is not None and m1_ctx[j].low <= float(e20_m1[ei]):
                touch=len(m1_ctx)-1-j; break
        bars_touch=touch if touch is not None else 999
    else:
        swing_low=min(c.low for c in look)
        depth=abs(bar.close-swing_low)/atr_m1 if atr_m1 else 0.0
        touch=None
        for j in range(len(m1_ctx)-1,-1,-1):
            ei=j-len(m1_ctx)
            if abs(ei)<=len(e20_m1) and e20_m1[ei] is not None and m1_ctx[j].high >= float(e20_m1[ei]):
                touch=len(m1_ctx)-1-j; break
        bars_touch=touch if touch is not None else 999
    m5_closes=[c.close for c in m5_ctx]
    er_n=10
    er_v=0.0
    if len(m5_closes)>=er_n+1:
        seg=m5_closes[-(er_n+1):]; net=abs(seg[-1]-seg[0]); path=sum(abs(seg[i]-seg[i-1]) for i in range(1,len(seg)))
        er_v=net/path if path>0 else 0.0
    e50=ema(m5_closes,50); atr_m5_vals=atr([c.high for c in m5_ctx],[c.low for c in m5_ctx],m5_closes,14)
    atr_m5=float(atr_m5_vals[-1]) if atr_m5_vals and atr_m5_vals[-1] is not None else 0.0
    e50v=float(e50[-1]) if e50 and e50[-1] is not None else bar.close
    dist=(abs(bar.close-e50v)/atr_m5) if atr_m5 else 0.0
    return depth,bars_touch,er_v,dist
def run_replay(m1: list[Candle], m5: list[Candle], slippage=0.05, point_size=0.01, fallback_spread=0.30, commission_per_lot=0.0, spread_mult=1.0):
    strat = TrendPullbackScalpStrategy()
    broker = ReplayBroker()
    store = ReplayStore()
    data = ReplayData()
    data.m5 = m5
    settings = ReplaySettings()
    mgr = TPSExitManager(broker, data, store, settings, FakeRisk())
    trades: list[TradeRec] = []
    reason_counts = {}
    pending_entry = None  # signal from bar N to execute at N+1 open

    for i in range(60, len(m1)):
        bar = m1[i]
        prev = m1[i - 1] if i > 0 else bar
        data.m1 = m1[:i + 1]
        data.now = bar.time
        sp = spread_price(bar, point_size, fallback_spread) * spread_mult
        mid = bar.close
        data.bid = mid - sp / 2
        data.ask = mid + sp / 2

        # execute pending entry at this bar open (no look-ahead: signal was on i-1)
        if pending_entry and not broker.get_positions('XAUUSD'):
            pe = pending_entry
            pending_entry = None
            entry_px = (bar.open + sp / 2 + slippage) if pe['direction'] == Direction.BUY else (bar.open - sp / 2 - slippage)
            # build SL/TP from trigger bar context (i-1), not current bar
            req = OrderRequest(symbol='XAUUSD', direction=pe['direction'], volume=pe['volume'], action='market',
                               stop_loss=pe['sl'], take_profit=pe['tp1'], comment=pe['comment'])
            norm = normalize_order_geometry(req, bid=entry_px - sp / 2, ask=entry_px + sp / 2, tick_size=point_size, digits=2, point=point_size, spread=sp)
            if norm.ok:
                ticket = broker.open_position(pe['direction'], pe['volume'], entry_px, float(norm.request.stop_loss), float(norm.request.take_profit), pe['comment'])
                st = {
                    'ticket': ticket, 'symbol': 'XAUUSD', 'direction': pe['direction'].value,
                    'entry': entry_px, 'initial_sl': float(norm.request.stop_loss),
                    'r': abs(entry_px - float(norm.request.stop_loss)),
                    'tp1': float(norm.request.take_profit),
                    'tp2': (entry_px + 1.5 * abs(entry_px - float(norm.request.stop_loss))) if pe['direction'] == Direction.BUY else (entry_px - 1.5 * abs(entry_px - float(norm.request.stop_loss))),
                    'volume': pe['volume'], 'original_volume': pe['volume'],
                    'tp1_done': 0, 'tp2_done': 0, 'be_done': 0, 'max_open_profit_r': 0.0, 'bars_since_entry': 0, 'runner_trail': None,
                    'details_json': {'total_cost': sp + slippage + float(commission_per_lot)*float(pe['volume']), 'entry_bar_low': pe['entry_bar_low'], 'entry_bar_high': pe['entry_bar_high'], 'comment': pe['comment']}
                }
                store.tps_state_upsert(st)
                trades.append(TradeRec(ticket=ticket, direction=pe['direction'].value, entry_time=bar.time, entry=entry_px, session=session_of(bar.time), pullback_depth_atr=pe.get('diag',(0,0,0,0))[0], bars_since_ema20_touch=pe.get('diag',(0,0,0,0))[1], m5_er=pe.get('diag',(0,0,0,0))[2], m1_dist_m5_ema50_atr=pe.get('diag',(0,0,0,0))[3]))
                reason_counts['EXECUTED'] = reason_counts.get('EXECUTED', 0) + 1
            else:
                reason_counts['STOP_LEVEL_RISK'] = reason_counts.get('STOP_LEVEL_RISK', 0) + 1

        # track MAE/MFE and intrabar SL/TP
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
                    tr.mfe_r=max(tr.mfe_r,fav); tr.mae_r=max(tr.mae_r,adv); tr.bars_held+=1
            sl = float(p.stop_loss) if p.stop_loss is not None else None
            tp = float(p.take_profit) if p.take_profit is not None else None
            hit_sl = hit_tp = False
            if sl is not None:
                hit_sl = bar.low <= sl if direction == Direction.BUY else bar.high >= sl
            if tp is not None:
                hit_tp = bar.high >= tp if direction == Direction.BUY else bar.low <= tp
            if hit_sl and hit_tp:
                broker.close_position(p.ticket)
                _finalize_trade(trades, store, p.ticket, bar.time, sl, 'SL_AMBIGUOUS')
            elif hit_sl:
                broker.close_position(p.ticket)
                _finalize_trade(trades, store, p.ticket, bar.time, sl, 'SL')
            elif hit_tp:
                pass

        # bar close: run exit manager
        data.bid = bar.close - sp / 2
        data.ask = bar.close + sp / 2
        before = {p.ticket: store.tps_state_get(p.ticket) for p in broker.get_positions('XAUUSD')}
        try:
            mgr.manage(on_m1_close=True)
        except Exception:
            pass
        after = {p.ticket for p in broker.get_positions('XAUUSD')}
        for t, st_snap in before.items():
            if t not in after and not any(tr.ticket == t and tr.exit_time for tr in trades):
                px = bar.close
                _finalize_trade_with_state(trades, st_snap, t, bar.time, px, 'MANAGED_EXIT')

        # signal generation on closed bar i (no look-ahead beyond i)
        if broker.get_positions('XAUUSD') or pending_entry:
            continue
        m5_ctx = [c for c in m5 if c.time <= bar.time]
        if len(m5_ctx) < 55:
            continue
        m1_ctx = m1[max(0, i - 120):i + 1]
        m5_closes = [c.close for c in m5_ctx]; m5_highs = [c.high for c in m5_ctx]; m5_lows = [c.low for c in m5_ctx]
        bias = strat.detect_bias(m5_closes, m5_highs, m5_lows)
        if bias.direction is None:
            reason_counts['NO_BIAS'] = reason_counts.get('NO_BIAS', 0) + 1; continue
        m1_closes = [c.close for c in m1_ctx]; m1_highs = [c.high for c in m1_ctx]; m1_lows = [c.low for c in m1_ctx]
        e20 = ema(m1_closes, 20); atr_vals = atr(m1_highs, m1_lows, m1_closes, 14)
        atr_m1 = float(atr_vals[-1]) if atr_vals and atr_vals[-1] is not None else 0.0
        if atr_m1 <= 0:
            reason_counts['DEAD_MARKET'] = reason_counts.get('DEAD_MARKET', 0) + 1; continue
        ok, trigger_type, _ = strat.find_trigger(m1_ctx, bias.direction, e20 or [], atr_m1)
        if not ok:
            reason_counts['NO_TRIGGER'] = reason_counts.get('NO_TRIGGER', 0) + 1; continue
        # prepare entry for next bar open
        last5 = m1_ctx[-5:]
        ref_entry = bar.close
        if bias.direction == Direction.BUY:
            swing = min(c.low for c in last5)
            sl = min(ref_entry - 1.2 * atr_m1, swing) - sp
        else:
            swing = max(c.high for c in last5)
            sl = max(ref_entry + 1.2 * atr_m1, swing) + sp
        rdist = abs(ref_entry - sl)
        if rdist <= 0:
            reason_counts['STOP_LEVEL_RISK'] = reason_counts.get('STOP_LEVEL_RISK', 0) + 1; continue
        tp1 = ref_entry + rdist if bias.direction == Direction.BUY else ref_entry - rdist
        diag = _diag_at_signal(m1_ctx, m5_ctx, bias.direction, atr_m1, bar, e20 or [])
        pending_entry = {
            'direction': bias.direction, 'volume': 0.01, 'sl': sl, 'tp1': tp1,
            'comment': f'TPS {trigger_type} replay', 'entry_bar_low': bar.low, 'entry_bar_high': bar.high,
            'diag': diag,
        }

    # close any remaining at last close
    last = m1[-1] if m1 else None
    for p in list(broker.get_positions('XAUUSD')):
        if last:
            px = last.close
            broker.close_position(p.ticket)
            _finalize_trade(trades, store, p.ticket, last.time, px, 'EOD')

    return summarize(m1, m5, trades, reason_counts, slippage, point_size, fallback_spread, commission_per_lot, spread_mult)


def _finalize_trade_with_state(trades, st, ticket, exit_time, exit_price, reason):
    for tr in trades:
        if tr.ticket == ticket and tr.exit_time is None:
            tr.exit_time = exit_time
            tr.exit_price = float(exit_price)
            entry = float(st.get('entry', tr.entry)) if st else float(tr.entry)
            r = float(st.get('r', getattr(tr,'r',0.0) or 1.0)) if st else float(getattr(tr,'r',0.0) or 1.0)
            r = r if r else 1.0
            direction = str(st.get('direction', tr.direction)) if st else str(tr.direction)
            pnl = (tr.exit_price - entry) / r if direction == 'BUY' else (entry - tr.exit_price) / r
            tr.pnl_r = pnl
            tr.giveback_r = max(0.0, tr.mfe_r - tr.pnl_r)
            tr.reason = reason
            return

def _finalize_trade(trades, store, ticket, exit_time, exit_price, reason):
    st = store.tps_state_get(ticket)
    _finalize_trade_with_state(trades, st, ticket, exit_time, exit_price, reason)


def summarize(m1, m5, trades, reason_counts, slippage, point_size, fallback_spread, commission_per_lot=0.0, spread_mult=1.0):
    closed = [t for t in trades if t.exit_time is not None]
    wins = [t for t in closed if t.pnl_r > 0]
    losses = [t for t in closed if t.pnl_r <= 0]
    net = sum(t.pnl_r for t in closed)
    gross_win = sum(t.pnl_r for t in wins)
    gross_loss = abs(sum(t.pnl_r for t in losses))
    pf = (gross_win / gross_loss) if gross_loss > 0 else (999 if gross_win > 0 else 0)
    # max drawdown in R
    eq = 0.0; peak = 0.0; mdd = 0.0
    for t in closed:
        eq += t.pnl_r; peak = max(peak, eq); mdd = min(mdd, eq - peak)
    days = max(1, (m1[-1].time - m1[0].time).total_seconds() / 86400) if len(m1) >= 2 else 1
    by_session = {}
    for sname in ['asia', 'london', 'newyork', 'overlap']:
        st = [t for t in closed if t.session == sname]
        by_session[sname] = {'trades': len(st), 'net_r': sum(t.pnl_r for t in st), 'wins': len([x for x in st if x.pnl_r > 0])}
    return {
        'bars_m1': len(m1), 'bars_m5': len(m5),
        'date_start': m1[0].time.isoformat() if m1 else None,
        'date_end': m1[-1].time.isoformat() if m1 else None,
        'trades': len(closed), 'wins': len(wins), 'losses': len(losses),
        'win_rate': (len(wins) / len(closed) * 100) if closed else 0,
        'avg_win_r': (sum(t.pnl_r for t in wins) / len(wins)) if wins else 0,
        'avg_loss_r': (sum(t.pnl_r for t in losses) / len(losses)) if losses else 0,
        'net_expectancy_r': (net / len(closed)) if closed else 0,
        'profit_factor': pf,
        'max_drawdown_r': abs(mdd),
        'net_r': net,
        'trades_per_day': len(closed) / days,
        'reason_counts': reason_counts,
        'by_session': by_session,
        'assumptions': f'slippage={slippage} price units/side; commission_per_lot={commission_per_lot}; spread_mult={spread_mult}; spread from M1 spread_points*point_size ({point_size}), fallback={fallback_spread}; SL before TP if same bar ambiguous; entry at next bar open after trigger closed bar; TPSExitManager-driven exits (partials/BE/trail/quick-fail/momentum-fade/time-stop/indivisible fallback); no look-ahead; no news calendar; commission not fully modeled in replay'
    }


def _mean(xs): return sum(xs)/len(xs) if xs else 0.0
def _ci95(xs):
    n=len(xs)
    if n==0: return (0.0,0.0,0.0)
    m=_mean(xs)
    if n<2: return (m,m,m)
    var=sum((x-m)**2 for x in xs)/(n-1); se=(var/n)**0.5
    return (m,m-1.96*se,m+1.96*se)
def _bucket_rows(trades, buckets):
    rows=[]
    for name,fn in buckets:
        xs=[t for t in trades if fn(t)]
        rs=[t.pnl_r for t in xs]
        m,lo,hi=_ci95(rs)
        rows.append({'bucket':name,'n':len(xs),'expectancy_r':m,'ci95_lo':lo,'ci95_hi':hi,'win_rate':(sum(1 for r in rs if r>0)/len(rs)*100 if rs else 0)})
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--m1'); ap.add_argument('--m5')
    ap.add_argument('--slip', type=float, default=0.05)
    ap.add_argument('--point-size', type=float, default=0.01)
    ap.add_argument('--fallback-spread', type=float, default=0.30)
    ap.add_argument('--commission-per-lot', type=float, default=0.0)
    ap.add_argument('--spread-mult', type=float, default=1.0)
    ap.add_argument('--details-out', default='')
    ap.add_argument('--stage1-report', default='')
    args = ap.parse_args()
    root = ROOT
    m1p = Path(args.m1) if args.m1 else root / 'data' / 'xauusd_m1.csv'
    m5p = Path(args.m5) if args.m5 else root / 'data' / 'xauusd_m5.csv'
    if not m1p.exists() or not m5p.exists():
        print(json.dumps({'status': 'NO_DATA', 'message': f'Missing data files: {m1p.exists()=} {m5p.exists()=}. Run scripts/export_mt5_history.py', 'assumptions': 'not run on real data'}, indent=2))
        return 2
    m1 = load_csv(m1p, 'M1')
    m5 = load_csv(m5p, 'M5')
    # run and capture trades by rerunning? easier: modify run_replay to return trades; for now re-run with wrapper
    # monkey: run_replay already returns summary; we need trades. Quick approach: call internal by copying logic not ideal.
    # Instead, call run_replay and also capture via global? No. We'll reconstruct by running again is wasteful.
    # Better: temporarily patch run_replay to attach trades.
    trades_out=[]
    orig_summarize=summarize
    def summarize_cap(*a, **k):
        trades_out.extend(a[2])
        return orig_summarize(*a, **k)
    # hack: replace in module globals
    g=globals(); g['summarize']=summarize_cap
    res = run_replay(m1, m5, slippage=args.slip, point_size=args.point_size, fallback_spread=args.fallback_spread, commission_per_lot=args.commission_per_lot, spread_mult=args.spread_mult)
    g['summarize']=orig_summarize
    res['status'] = 'OK'
    res['m1_file'] = str(m1p)
    res['m5_file'] = str(m5p)
    closed=[t for t in trades_out if t.exit_time is not None]
    split_idx=int(len(closed)*0.7)
    fit=closed[:split_idx]; val=closed[split_idx:]
    buckets={
      'pullback_depth_atr':[('d<0.5',lambda t:t.pullback_depth_atr<0.5),('0.5-1.0',lambda t:0.5<=t.pullback_depth_atr<1.0),('1.0-1.5',lambda t:1.0<=t.pullback_depth_atr<1.5),('1.5-2.0',lambda t:1.5<=t.pullback_depth_atr<2.0),('>=2.0',lambda t:t.pullback_depth_atr>=2.0)],
      'bars_since_ema20_touch':[('0',lambda t:t.bars_since_ema20_touch==0),('1',lambda t:t.bars_since_ema20_touch==1),('2',lambda t:t.bars_since_ema20_touch==2),('3-5',lambda t:3<=t.bars_since_ema20_touch<=5),('>5',lambda t:t.bars_since_ema20_touch>5)],
      'm5_er':[('<0.2',lambda t:t.m5_er<0.2),('0.2-0.3',lambda t:0.2<=t.m5_er<0.3),('0.3-0.4',lambda t:0.3<=t.m5_er<0.4),('0.4-0.5',lambda t:0.4<=t.m5_er<0.5),('>=0.5',lambda t:t.m5_er>=0.5)],
      'm1_dist_m5_ema50_atr':[('<0.5',lambda t:t.m1_dist_m5_ema50_atr<0.5),('0.5-1.0',lambda t:0.5<=t.m1_dist_m5_ema50_atr<1.0),('1.0-2.0',lambda t:1.0<=t.m1_dist_m5_ema50_atr<2.0),('2.0-3.0',lambda t:2.0<=t.m1_dist_m5_ema50_atr<3.0),('>=3.0',lambda t:t.m1_dist_m5_ema50_atr>=3.0)],
      'session':[('asia',lambda t:t.session=='asia'),('london',lambda t:t.session=='london'),('newyork',lambda t:t.session=='newyork'),('overlap',lambda t:t.session=='overlap')],
    }
    stage1={}
    for k,defs in buckets.items():
        fit_rows=_bucket_rows(fit,defs); val_rows=_bucket_rows(val,defs)
        merged=[]
        for fr,vr in zip(fit_rows,val_rows):
            same_sign = (fr['expectancy_r']>0 and vr['expectancy_r']>0) or (fr['expectancy_r']<0 and vr['expectancy_r']<0) or (fr['expectancy_r']==0 and vr['expectancy_r']==0)
            confirmed = same_sign and fr['n']>=100 and vr['n']>=100
            merged.append({'bucket':fr['bucket'],'fit':fr,'val':vr,'same_sign':same_sign,'confirmed':confirmed})
        stage1[k]=merged
    res['stage1_fit_n']=len(fit); res['stage1_val_n']=len(val); res['stage1_buckets']=stage1
    if args.details_out:
        Path(args.details_out).write_text(json.dumps([t.__dict__ for t in closed],default=str,indent=2),encoding='utf-8')
    if args.stage1_report:
        Path(args.stage1_report).write_text(json.dumps({'fit_n':len(fit),'val_n':len(val),'buckets':stage1,'assumptions':res['assumptions']},default=str,indent=2),encoding='utf-8')
    print(json.dumps(res, indent=2, default=str))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
