from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from .config import VEIConfig
from .engine import VEIEngine
from .store import VEIStore


def _default_db_path() -> str:
    try:
        from vindex.config.settings import Settings
        return str(Settings().db_path)
    except Exception:
        return str(Path.home() / '.vindex' / 'vindex.sqlite')


def get_vei_store(db_path: str | None = None) -> VEIStore:
    return VEIStore(db_path or _default_db_path())


def evaluate_shadow_setup(*, setup: dict, data_manager=None, account: dict | None = None, affordability: dict | None = None, config: VEIConfig | None = None, store: VEIStore | None = None) -> dict | None:
    cfg = config or VEIConfig()
    if not cfg.enabled:
        return None
    symbol = str(setup.get('symbol') or cfg.symbol).upper()
    candles_by_tf = {}
    tick = None
    if data_manager is not None:
        for tf in ['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1']:
            try:
                candles_by_tf[tf] = list(data_manager.historical(symbol, tf, 120) or [])
            except Exception:
                candles_by_tf[tf] = []
        try:
            t = data_manager.latest_tick(symbol)
            if t is not None:
                ts = getattr(t, 'time', None) or getattr(t, 'timestamp', None)
                age = None
                if isinstance(ts, datetime):
                    ts = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
                    age = (datetime.now(timezone.utc) - ts).total_seconds()
                bid = getattr(t, 'bid', None)
                ask = getattr(t, 'ask', None)
                tick = {'bid': bid, 'ask': ask, 'spread': (ask - bid) if bid is not None and ask is not None else None, 'mid': ((bid + ask) / 2) if bid is not None and ask is not None else None, 'timestamp': ts.isoformat() if isinstance(ts, datetime) else ts, 'age_seconds': age}
        except Exception:
            tick = None
    st = store or get_vei_store()
    engine = VEIEngine(config=cfg, store=st)
    result = engine.evaluate_vidollar_setup(setup=setup, market={'symbol': symbol}, candles_by_tf=candles_by_tf, tick=tick, account=account, affordability=affordability)
    # Shadow ledger (advisory-only; must never affect decision/execution)
    try:
        from .shadow_ledger import record_shadow_evaluation
        if isinstance(result, dict):
            record_shadow_evaluation(
                store=st,
                candidate_id=str(result.get('setup_id') or setup.get('setup_id') or result.get('decision_id') or ''),
                symbol=symbol,
                market_data_source='MT5/data_manager',
                market_data_ts=(tick or {}).get('timestamp') if isinstance(tick, dict) else None,
                data_age_seconds=(tick or {}).get('age_seconds') if isinstance(tick, dict) else None,
                vidollar_decision={'decision': setup.get('direction'), 'setup': {'entry': setup.get('entry'), 'sl': setup.get('stop_loss'), 'tp1': setup.get('tp1')}},
                selector_decision=None,
                orchestrator_decision=None,
                unified_decision=result,
                entry_hypotheses=result.get('entry_hypotheses'),
                mtf_context=result.get('mtf_context'),
                signal_quality=result.get('signal_quality'),
                financial_executability=result.get('financial_executability'),
                stop_validation=result.get('stop_quality'),
                tp_candidates=(result.get('proposed_alternative') or {}).get('target_ladder') if isinstance(result.get('proposed_alternative'), dict) else None,
                costs=(result.get('financial_executability') or {}).get('upstream_affordability') if isinstance(result.get('financial_executability'), dict) else None,
                net_rr=(result.get('proposed_alternative') or {}).get('rr_targets') if isinstance(result.get('proposed_alternative'), dict) else None,
                conflicts=result.get('contradicting_factors'),
                rejection_wait={'rejection_reasons': result.get('rejection_reasons'), 'wait_conditions': result.get('wait_conditions')},
                missing_data={'unavailable_evidence': result.get('unavailable_evidence'), 'degraded_evidence': result.get('degraded_evidence')},
                options_intelligence=result.get('options_intelligence') if isinstance(result, dict) else None,
                component_versions={'vei_engine':'m18','shadow':'advisory_only'},
            )
    except Exception:
        pass
    return result


def _ema(vals,n):
    k=2/(n+1); e=sum(vals[:n])/n
    for v in vals[n:]: e=v*k+e*(1-k)
    return e

def _rsi(closes,n=14):
    gains=[]; losses=[]
    for i in range(1,len(closes)):
        d=closes[i]-closes[i-1]; gains.append(max(d,0)); losses.append(max(-d,0))
    if len(gains)<n: return None
    ag=sum(gains[-n:])/n; al=sum(losses[-n:])/n
    return 100 - (100/(1+(ag/al))) if al!=0 else 100.0

def _atr_hlc(highs,lows,closes,n=14):
    trs=[]
    for i in range(1,len(closes)):
        trs.append(max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])))
    if len(trs)<n: return None
    return sum(trs[-n:])/n

def _swings_vals(highs,lows,left=2,right=2):
    sh=[]; sl=[]
    for i in range(left,len(highs)-right):
        if highs[i]==max(highs[i-left:i+right+1]): sh.append((i,highs[i]))
        if lows[i]==min(lows[i-left:i+right+1]): sl.append((i,lows[i]))
    return sh,sl

def scan_shadow_opportunities(*, data_manager=None, symbol: str = 'XAUUSD', account: dict | None = None, affordability: dict | None = None, store: VEIStore | None = None, config: VEIConfig | None = None) -> list[dict]:
    """Strategy-neutral shadow scan (no Vidollar required, no orders)."""
    cfg = config or VEIConfig()
    if not cfg.enabled:
        return []
    store = store or get_vei_store()
    engine = VEIEngine(config=cfg, store=store)
    candles_by_tf = {}
    tick = None
    if data_manager is not None:
        for tf in ['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1']:
            try: candles_by_tf[tf] = list(data_manager.historical(symbol, tf, 120) or [])
            except Exception: candles_by_tf[tf] = []
        try:
            t = data_manager.latest_tick(symbol)
            if t is not None:
                ts = getattr(t, 'time', None) or getattr(t, 'timestamp', None)
                age = None
                if isinstance(ts, datetime):
                    ts = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
                    age=(datetime.now(timezone.utc)-ts).total_seconds()
                bid=getattr(t,'bid',None); ask=getattr(t,'ask',None)
                tick={'bid':bid,'ask':ask,'spread':(ask-bid) if bid is not None and ask is not None else None,'mid':((bid+ask)/2) if bid is not None and ask is not None else None,'timestamp':ts.isoformat() if isinstance(ts,datetime) else ts,'age_seconds':age}
        except Exception:
            tick=None
    candidates = []
    base = candles_by_tf.get('M15') or candles_by_tf.get('H1') or candles_by_tf.get('M5') or []
    opens=[]; closes=[]; highs=[]; lows=[]
    for c in base:
        try:
            o=getattr(c,'open',None); h=getattr(c,'high',None); l=getattr(c,'low',None); cl=getattr(c,'close',None)
            if None in (o,h,l,cl): continue
            opens.append(float(o)); highs.append(float(h)); lows.append(float(l)); closes.append(float(cl))
        except Exception:
            pass
    if len(closes) >= 55:
        ema20=_ema(closes,20); ema50=_ema(closes,50); price=closes[-1]; atr=_atr_hlc(highs,lows,closes,14); rsi=_rsi(closes,14)
        sh,sl=_swings_vals(highs,lows)
        struct='MIXED'
        if len(sh)>=2 and len(sl)>=2:
            if sh[-1][1]>sh[-2][1] and sl[-1][1]>sl[-2][1]: struct='BULLISH'
            elif sh[-1][1]<sh[-2][1] and sl[-1][1]<sl[-2][1]: struct='BEARISH'
        ts_id=int(datetime.now(timezone.utc).timestamp())
        recent_high=max(highs[-20:-2]) if len(highs)>=22 else max(highs[:-1])
        recent_low=min(lows[-20:-2]) if len(lows)>=22 else min(lows[:-1])
        last_o,last_h,last_l,last_c = opens[-1],highs[-1],lows[-1],closes[-1]
        prev_h,prev_l,prev_c = highs[-2],lows[-2],closes[-2]
        def add(direction, model, reason, entry, slv, tp):
            if not (entry and slv and tp): return
            candidates.append({'setup_id':f'{symbol}-{model}-{direction}-{ts_id}','symbol':symbol,'strategy':'unified_entry_intelligence','model':model,'direction':direction,'entry_price':entry,'stop_loss':slv,'take_profit':tp,'reason':reason,'timeframe':'M15' if base is candles_by_tf.get('M15') else ('H1' if base is candles_by_tf.get('H1') else 'M5')})
        if atr and ema20 and ema50:
            ema_bull = ema20>=ema50 and price>=ema20
            ema_bear = ema20<=ema50 and price<=ema20
            # 1 EMA trend continuation
            if ema_bull and struct in ('BULLISH','MIXED') and (rsi is None or rsi>=45):
                add('BUY','ema_trend_continuation','Bullish EMA alignment (EMA20>=EMA50, price above EMA20) with non-bearish structure', price, price-1.2*atr, price+1.8*atr)
            if ema_bear and struct in ('BEARISH','MIXED') and (rsi is None or rsi<=55):
                add('SELL','ema_trend_continuation','Bearish EMA alignment (EMA20<=EMA50, price below EMA20) with non-bullish structure', price, price+1.2*atr, price-1.8*atr)
            # 2 EMA pullback/reclaim
            if struct=='BULLISH' and abs(price-ema20)<=0.3*atr and (rsi is None or 40<=rsi<=60):
                add('BUY','ema_pullback_reclaim','Bullish structure with pullback near EMA20', price, min(lows[-5:])-0.2*atr, price+1.5*atr)
            if struct=='BEARISH' and abs(price-ema20)<=0.3*atr and (rsi is None or 40<=rsi<=60):
                add('SELL','ema_pullback_reclaim','Bearish structure with pullback near EMA20', price, max(highs[-5:])+0.2*atr, price-1.5*atr)
            # 3 Fibonacci retracement continuation (last swing)
            if len(sh)>=2 and len(sl)>=2:
                swing_low = min(sl[-2][1], sl[-1][1]); swing_high=max(sh[-2][1], sh[-1][1])
                rng=swing_high-swing_low
                if rng>0:
                    fib618_buy = swing_high - rng*0.618
                    fib618_sell = swing_low + rng*0.618
                    if struct=='BULLISH' and abs(price-fib618_buy)<=0.25*atr:
                        add('BUY','fibonacci_retracement_continuation','Bullish pullback near 61.8% fib retracement', price, swing_low-0.2*atr, swing_high + rng*0.272)
                    if struct=='BEARISH' and abs(price-fib618_sell)<=0.25*atr:
                        add('SELL','fibonacci_retracement_continuation','Bearish pullback near 61.8% fib retracement', price, swing_high+0.2*atr, swing_low - rng*0.272)
                    # 4 Fibonacci + structure confluence
                    if struct=='BULLISH' and price>ema20 and min(abs(price-fib618_buy),abs(price-(swing_high-rng*0.5)))<=0.2*atr:
                        add('BUY','fibonacci_structure_confluence','Fib retracement aligns with bullish structure/EMA context', price, swing_low-0.2*atr, swing_high)
                    if struct=='BEARISH' and price<ema20 and min(abs(price-fib618_sell),abs(price-(swing_low+rng*0.5)))<=0.2*atr:
                        add('SELL','fibonacci_structure_confluence','Fib retracement aligns with bearish structure/EMA context', price, swing_high+0.2*atr, swing_low)
            # 5 BOS and retest (proxy)
            if struct=='BULLISH' and prev_c>recent_high and abs(price-recent_high)<=0.35*atr:
                add('BUY','bos_retest','Break above recent high then retest/hold area', price, recent_low, price+max(atr, price-recent_low))
            if struct=='BEARISH' and prev_c<recent_low and abs(price-recent_low)<=0.35*atr:
                add('SELL','bos_retest','Break below recent low then retest/hold area', price, recent_high, price-max(atr, recent_high-price))
            # 6 CHoCH and reversal (simple structure flip)
            if struct=='BEARISH' and price>ema20 and last_c>last_o:
                add('BUY','choch_reversal','Potential bullish change-of-character after bearish structure', price, min(lows[-5:])-0.2*atr, price+1.5*atr)
            if struct=='BULLISH' and price<ema20 and last_c<last_o:
                add('SELL','choch_reversal','Potential bearish change-of-character after bullish structure', price, max(highs[-5:])+0.2*atr, price-1.5*atr)
            # 7 Liquidity sweep and reclaim
            if prev_l < recent_low and prev_c > recent_low and last_c > recent_low:
                add('BUY','liquidity_sweep_reclaim','Sell-side sweep below recent low with reclaim close', price, min(prev_l,last_l)-0.1*atr, price+1.5*atr)
            if prev_h > recent_high and prev_c < recent_high and last_c < recent_high:
                add('SELL','liquidity_sweep_reclaim','Buy-side sweep above recent high with reclaim/reject close', price, max(prev_h,last_h)+0.1*atr, price-1.5*atr)
            # 8 Failed breakout reversal
            if last_h > recent_high and last_c < recent_high:
                add('SELL','failed_breakout_reversal','Failed breakout above recent high closed back inside range', price, last_h+0.1*atr, recent_low)
            if last_l < recent_low and last_c > recent_low:
                add('BUY','failed_breakout_reversal','Failed breakdown below recent low closed back inside range', price, last_l-0.1*atr, recent_high)
            # 9 Range breakout and retest
            if price>recent_high and struct!='BEARISH':
                add('BUY','range_breakout_retest','Price above recent range high (breakout context)', price, recent_low, price+max(atr, price-recent_low))
            if price<recent_low and struct!='BULLISH':
                add('SELL','range_breakout_retest','Price below recent range low (breakdown context)', price, recent_high, price-max(atr, recent_high-price))
            # 10 Momentum displacement continuation
            body=abs(last_c-last_o); rngc=max(last_h-last_l,1e-9)
            if body>=1.0*atr and body/rngc>=0.6:
                if last_c>last_o and struct!='BEARISH':
                    add('BUY','momentum_displacement_continuation','Bullish displacement candle with strong body/ATR', price, last_l-0.2*atr, price+1.5*atr)
                if last_c<last_o and struct!='BULLISH':
                    add('SELL','momentum_displacement_continuation','Bearish displacement candle with strong body/ATR', price, last_h+0.2*atr, price-1.5*atr)
            # 11 Support/resistance rejection
            if abs(last_h-recent_high)<=0.15*atr and last_c < recent_high and last_c < last_o:
                add('SELL','support_resistance_rejection','Rejection near recent resistance/high', price, recent_high+0.2*atr, price-1.2*atr)
            if abs(last_l-recent_low)<=0.15*atr and last_c > recent_low and last_c > last_o:
                add('BUY','support_resistance_rejection','Rejection near recent support/low', price, recent_low-0.2*atr, price+1.2*atr)
            # 12 Volatility expansion
            prev_ranges=[max(highs[i]-lows[i],1e-9) for i in range(max(1,len(highs)-11),len(highs)-1)]
            avg_rng=sum(prev_ranges)/len(prev_ranges) if prev_ranges else None
            if avg_rng and rngc >= 1.8*avg_rng:
                if last_c>last_o:
                    add('BUY','volatility_expansion','Volatility expansion bullish candle vs recent average range', price, last_l-0.2*atr, price+1.5*atr)
                elif last_c<last_o:
                    add('SELL','volatility_expansion','Volatility expansion bearish candle vs recent average range', price, last_h+0.2*atr, price-1.5*atr)

    # dedupe same direction+model; also collapse opposite duplicates by keeping both? no, keep distinct
    seen=set(); dedup=[]
    for c in candidates:
        k=(c['direction'],c['model'])
        if k in seen: continue
        seen.add(k); dedup.append(c)
    results=[]
    for setup in dedup[:12]:
        try:
            results.append(engine.evaluate_vidollar_setup(setup=setup, market={'symbol':symbol}, candles_by_tf=candles_by_tf, tick=tick, account=account, affordability=affordability))
        except Exception:
            continue
    return results
