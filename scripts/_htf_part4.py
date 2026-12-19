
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
    strat=TrendPullbackScalpStrategy(symbol='XAUUSD')
    settings=SimSettings(); settings.symbol='XAUUSD'
    mgr=RunnerTestExitManager(broker,data,store,settings,risk, trail_mult=trail_mult, tighten_mult=0.6 if trail_mult==1.0 else trail_mult*0.6)
    # tighten_mult: keep same ratio as base (0.6/1.0) for fairness? Spec says "trail 1.0 ATR vs 1.5 ATR vs 2.0 ATR" - only trail dist changes; keep 0.6 tightening above 2R? 
    # I'll keep tighten at 0.6*ATR for >=2R as baseline behavior unless trail_mult<0.6, but be explicit.
    if trail_mult == 1.5: mgr.tighten_mult = 0.9
    if trail_mult == 2.0: mgr.tighten_mult = 1.2
    trades=[]; reason_counts={}; pending_entry=None; last_m1_bar=None
    m15_i=0; h1_i=0; m15_closed=[]; h1_closed=[]
    for i in range(60, len(m1)):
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
            req.open_price = entry_px
            open_pos=broker.get_positions('XAUUSD')
            if any(getattr(p,'direction',None)!=pe['direction'] for p in open_pos):
                reason_counts['NO_HEDGE']=reason_counts.get('NO_HEDGE',0)+1
            else:
                res=broker.place_order(req)
                if res.accepted:
                    pos=broker.positions[res.order_id]
                    st=mgr.ensure_state(pos)
                    if st and isinstance(st.get('details_json'), dict):
                        st['details_json']['entry_bar_low']=pe['entry_bar_low']
                        st['details_json']['entry_bar_high']=pe['entry_bar_high']
                        st['details_json']['total_cost']=sp*spread_mult
                        store.tps_state_upsert(st)
                    trades.append(TradeRec(ticket=pos.ticket, direction=pe['direction'].value, entry_time=bar.time.isoformat(),
                                           exit_time=None, entry=float(pos.open_price), exit_price=None, sl=float(pos.stop_loss),
                                           tp1=float(pos.take_profit or 0), r=abs(float(pos.open_price)-float(pos.stop_loss)),
                                           pnl_r=0.0, mfe_r=0.0, giveback_r=0.0, reason='OPEN', volume=float(pos.volume),
                                           size_mult=pe['size_mult'], htf_a=hA, htf_b=hB, htf_c=hC, variant=name, er_m5=pe.get('er_m5',0.0)))
                else:
                    reason_counts[res.error or 'ORDER_REJECTED']=reason_counts.get(res.error or 'ORDER_REJECTED',0)+1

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
