from pathlib import Path
p=Path('scripts/htf_trend_study_fast.py')
s=p.read_text(encoding='utf-8')

# TradeRec
s=s.replace(
'''@dataclass
class TradeRec:
    ticket:int; direction:str; entry_time:str; exit_time:str|None; entry:float; exit_price:float|None
    sl:float; tp1:float; r:float; pnl_r:float; mfe_r:float; giveback_r:float; reason:str
    volume:float; size_mult:float; htf_a:int; htf_b:int; htf_c:int; variant:str; er_m5:float=0.0''',
'''@dataclass
class TradeRec:
    ticket:int; direction:str; entry_time:str; exit_time:str|None; entry:float; exit_price:float|None
    sl:float; tp1:float; r:float; pnl_r:float; mfe_r:float; giveback_r:float; reason:str
    volume:float; size_mult:float; htf_a:int; htf_b:int; htf_c:int; variant:str; er_m5:float=0.0
    eod:bool=False; mae_r:float=0.0; bars_held:int=0''',1)

# trade_to_dict
s=s.replace(
    "return {'ticket':t.ticket,'direction':t.direction,'entry_time':t.entry_time,'exit_time':t.exit_time,'entry':t.entry,'exit_price':t.exit_price,'sl':t.sl,'tp1':t.tp1,'r':t.r,'pnl_r':t.pnl_r,'mfe_r':t.mfe_r,'giveback_r':t.giveback_r,'reason':t.reason,'volume':t.volume,'size_mult':t.size_mult,'htf_a':t.htf_a,'htf_b':t.htf_b,'htf_c':t.htf_c,'variant':t.variant,'er_m5':t.er_m5}",
    "return {'ticket':t.ticket,'direction':t.direction,'entry_time':t.entry_time,'exit_time':t.exit_time,'entry':t.entry,'exit_price':t.exit_price,'sl':t.sl,'tp1':t.tp1,'r':t.r,'pnl_r':t.pnl_r,'mfe_r':t.mfe_r,'giveback_r':t.giveback_r,'reason':t.reason,'volume':t.volume,'size_mult':t.size_mult,'htf_a':t.htf_a,'htf_b':t.htf_b,'htf_c':t.htf_c,'variant':t.variant,'er_m5':t.er_m5,'eod':getattr(t,'eod',False),'mae_r':getattr(t,'mae_r',0.0),'bars_held':getattr(t,'bars_held',0)}",
    1)

# dict_to_trade - allow missing new fields
s=s.replace(
'''def dict_to_trade(d):
    return TradeRec(**d)''',
'''def dict_to_trade(d):
    d2=dict(d)
    d2.setdefault('eod', False)
    d2.setdefault('mae_r', 0.0)
    d2.setdefault('bars_held', 0)
    return TradeRec(**d2)''',1)

# metrics exclude EOD
s=s.replace(
'''def metrics(trades, m1):
    closed=[t for t in trades if t.exit_time is not None]
''',
'''def metrics(trades, m1):
    closed=[t for t in trades if t.exit_time is not None and not getattr(t,'eod',False) and t.reason!='EOD']
''',1)

# sanity: add >1.5R loss check
s=s.replace(
'''def sanity_check_trades(trades, tol=0.01):
    bad=[]
    for t in trades:
        if not t.exit_time or t.exit_price is None or not t.r: continue
        exp=((t.exit_price-t.entry)/t.r) if t.direction=='BUY' else ((t.entry-t.exit_price)/t.r)
        if abs(exp - t.pnl_r)>tol:
            bad.append({'ticket':t.ticket,'exp':exp,'rec':t.pnl_r})
    return {'total_closed':len([t for t in trades if t.exit_time]),'bad':len(bad),'bad_examples':bad[:5]}''',
'''def sanity_check_trades(trades, tol=0.01):
    bad=[]
    big_losses=[]
    for t in trades:
        if not t.exit_time or t.exit_price is None or not t.r: continue
        exp=((t.exit_price-t.entry)/t.r) if t.direction=='BUY' else ((t.entry-t.exit_price)/t.r)
        if abs(exp - t.pnl_r)>tol:
            bad.append({'ticket':t.ticket,'exp':exp,'rec':t.pnl_r,'reason':t.reason})
        if t.pnl_r < -1.5 - 1e-9 and not getattr(t,'eod',False) and t.reason!='EOD':
            big_losses.append({'ticket':t.ticket,'direction':t.direction,'pnl_r':t.pnl_r,'reason':t.reason,'entry':t.entry,'exit_price':t.exit_price,'sl':t.sl,'r':t.r,'entry_time':t.entry_time,'exit_time':t.exit_time})
    return {'total_closed':len([t for t in trades if t.exit_time]),'non_eod_closed':len([t for t in trades if t.exit_time and not getattr(t,'eod',False) and t.reason!='EOD']),'bad':len(bad),'bad_examples':bad[:5],'losses_gt_1_5R':big_losses}''',1)

# intrabar SL/TP in run_variant_fast before manager/manage close
old_block='''        try: mgr.manage(on_m1_close=False)
        except Exception: reason_counts['EXIT_ERR']=reason_counts.get('EXIT_ERR',0)+1
        if last_m1_bar is None or bar.time != last_m1_bar:
            try: mgr.manage(on_m1_close=True)
            except Exception: pass
            last_m1_bar=bar.time

        open_tickets={p.ticket for p in broker.get_positions('XAUUSD')}
        for tr in trades:
            if tr.exit_time is None and tr.ticket not in open_tickets:
'''
new_block='''        # intrabar SL/TP simulation identical to tps_replay: SL before TP on ambiguity, close at SL price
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
'''
if old_block in s:
    s=s.replace(old_block,new_block,1)
    print('intrabar ok')
else:
    print('intrabar not found')

# EOD flagging
s=s.replace(
'''                st=store.tps_state_get(p.ticket)
                tps._finalize_trade_with_state(trades, st, p.ticket, last.time, px, 'EOD')
                if trn.exit_time is None:
                    trn.exit_time=last.time.isoformat(); trn.exit_price=px; trn.reason='EOD'; r=trn.r or 1.0
                    trn.pnl_r=((px-trn.entry)/r) if trn.direction=='BUY' else ((trn.entry-px)/r)''',
'''                st=store.tps_state_get(p.ticket)
                tps._finalize_trade_with_state(trades, st, p.ticket, last.time, px, 'EOD')
                if trn.exit_time is None:
                    trn.exit_time=last.time.isoformat(); trn.exit_price=px; trn.reason='EOD'; trn.eod=True; r=trn.r or 1.0
                    trn.pnl_r=((px-trn.entry)/r) if trn.direction=='BUY' else ((trn.entry-px)/r)
                else:
                    trn.eod=True''',1)

# also any other EOD finalization
s=s.replace("trn.reason='EOD'; r=trn.r or 1.0\n                    trn.pnl_r=((px-trn.entry)/r) if trn.direction=='BUY' else ((trn.entry-px)/r)\n    return trades, reason_counts",
            "trn.reason='EOD'; trn.eod=True; r=trn.r or 1.0\n                    trn.pnl_r=((px-trn.entry)/r) if trn.direction=='BUY' else ((trn.entry-px)/r)\n                else:\n                    trn.eod=True\n    return trades, reason_counts",1)

p.write_text(s,encoding='utf-8')
print('ok')
