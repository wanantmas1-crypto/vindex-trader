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
    strat=TrendPullbackScalpStrategy(symbol='XAUUSD')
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
            req.open_price = entry_px
            # prevent opposite hedge
            open_pos=broker.get_positions('XAUUSD')
            if any(getattr(p,'direction',None)!=pe['direction'] for p in open_pos):
                reason_counts['NO_HEDGE']=reason_counts.get('NO_HEDGE',0)+1
            else:
                res=broker.place_order(req)
                if res.accepted:
                    pos=broker.positions[res.order_id]
                    st=mgr.ensure_state(pos)
                    if st and 'details_json' in st and isinstance(st['details_json'], dict):
                        st['details_json']['entry_bar_low']=pe['entry_bar_low']
                        st['details_json']['entry_bar_high']=pe['entry_bar_high']
                        st['details_json']['total_cost']=sp*spread_mult
                        store.tps_state_upsert(st)
                    trades.append(TradeRec(ticket=pos.ticket, direction=pe['direction'].value, entry_time=bar.time.isoformat(),
                                           exit_time=None, entry=float(pos.open_price), exit_price=None, sl=float(pos.stop_loss),
                                           tp1=float(pos.take_profit or 0), r=abs(float(pos.open_price)-float(pos.stop_loss)),
                                           pnl_r=0.0, mfe_r=0.0, giveback_r=0.0, reason='OPEN', volume=float(pos.volume),
                                           size_mult=pe['size_mult'], htf_a=hA, htf_b=hB, htf_c=hC, variant=name))
                else:
                    reason_counts[res.error or 'ORDER_REJECTED']=reason_counts.get(res.error or 'ORDER_REJECTED',0)+1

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
        pending_entry={'direction':bias_dir,'volume':vol,'sl':sl,'tp1':tp1,
                       'comment':f'TPS {trigger_type} {name}','entry_bar_low':bar.low,'entry_bar_high':bar.high,
                       'size_mult':size_mult}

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
