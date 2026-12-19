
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
                    trn.exit_time=last.time.isoformat(); trn.exit_price=px; trn.reason='EOD'; r=trn.r or 1.0
                    trn.pnl_r=((px-trn.entry)/r) if trn.direction=='BUY' else ((trn.entry-px)/r)
    return trades, reason_counts
