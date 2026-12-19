from __future__ import annotations
import uuid
from datetime import datetime, timezone
from typing import Any, Optional
from .contracts import EvidenceItem, EvidenceStatus, DecisionType, VEIDecision, utc_now_iso
from .config import VEIConfig


def _f(x):
    try:
        return float(x)
    except Exception:
        return None


def _candle_time(c):
    t = getattr(c, 'time', None) or getattr(c, 'timestamp', None) or (c.get('time') if isinstance(c, dict) else None)
    if isinstance(t, datetime):
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    if isinstance(t, (int, float)):
        # mt5 epoch seconds
        if t > 10_000_000_000: t = t/1000.0
        return datetime.fromtimestamp(float(t), tz=timezone.utc)
    return None


def _ohlc(c):
    if isinstance(c, dict):
        return _f(c.get('open')), _f(c.get('high')), _f(c.get('low')), _f(c.get('close'))
    return _f(getattr(c,'open',None)), _f(getattr(c,'high',None)), _f(getattr(c,'low',None)), _f(getattr(c,'close',None))


def _atr(candles, period=14):
    if len(candles) < period + 1: return None
    trs=[]
    prev_close=None
    for c in candles[-(period+20):]:
        o,h,l,cl=_ohlc(c)
        if None in (o,h,l,cl):
            prev_close=cl; continue
        tr = max(h-l, abs(h-prev_close) if prev_close is not None else 0, abs(l-prev_close) if prev_close is not None else 0)
        trs.append(tr); prev_close=cl
    if len(trs) < period: return None
    return sum(trs[-period:])/period


def _swings(candles, left=2, right=2):
    highs=[]; lows=[]
    vals=[_ohlc(c) for c in candles]
    for i in range(left, len(vals)-right):
        _,h,l,_ = vals[i]
        if h is None or l is None: continue
        window_h=[vals[j][1] for j in range(i-left,i+right+1) if vals[j][1] is not None]
        window_l=[vals[j][2] for j in range(i-left,i+right+1) if vals[j][2] is not None]
        if window_h and h == max(window_h): highs.append((i,h))
        if window_l and l == min(window_l): lows.append((i,l))
    return highs, lows


def _structure(candles):
    highs,lows=_swings(candles)
    sh=[p for _,p in highs[-6:]]
    sl=[p for _,p in lows[-6:]]
    bull = len(sh)>=2 and len(sl)>=2 and sh[-1]>sh[-2] and sl[-1]>sl[-2]
    bear = len(sh)>=2 and len(sl)>=2 and sh[-1]<sh[-2] and sl[-1]<sl[-2]
    if bull and not bear: return 'BULLISH', sh, sl
    if bear and not bull: return 'BEARISH', sh, sl
    return 'MIXED', sh, sl


def _session(now_utc: datetime):
    # XAUUSD common sessions in UTC. DST shifts exist; we mark context and don't hard-reject.
    h = now_utc.hour + now_utc.minute/60.0
    sessions=[]
    if 0 <= h < 7: sessions.append('ASIA')
    if 7 <= h < 16: sessions.append('LONDON')
    if 12 <= h < 21: sessions.append('NEW_YORK')
    overlap = 12 <= h < 16
    return {
        'sessions': sessions or ['OFF_HOURS'],
        'overlap_london_newyork': overlap,
        'utc_hour': round(h,2),
        'dst_note': 'Session windows are approximate UTC windows; DST can shift local opens. Context only.',
    }


class VEIEngine:
    def __init__(self, config: Optional[VEIConfig] = None, store=None):
        self.config = config or VEIConfig()
        self.store = store

    def evaluate_vidollar_setup(self, *, setup: dict, market: dict, candles_by_tf: dict, tick: dict | None, account: dict | None, affordability: dict | None = None, options_summary: dict | None = None) -> dict:
        now = utc_now_iso()
        decision_id = str(uuid.uuid4())
        setup_id = str(setup.get('setup_id') or setup.get('id') or decision_id)
        direction = str(setup.get('direction') or '').upper()
        symbol = str(setup.get('symbol') or market.get('symbol') or self.config.symbol).upper()
        evidence: list[EvidenceItem] = []
        supporting=[]; contradicting=[]; unavailable=[]; blockers=[]; wait=[]; reject=[]

        # Source freshness / market
        tick_ts = (tick or {}).get('timestamp') or (tick or {}).get('time')
        tick_age = _f((tick or {}).get('age_seconds'))
        spread = _f((tick or {}).get('spread')) or _f(market.get('spread'))
        bid = _f((tick or {}).get('bid'))
        ask = _f((tick or {}).get('ask'))
        price = _f((tick or {}).get('mid')) or ((bid+ask)/2 if bid and ask else None) or _f(setup.get('entry_price') or setup.get('expected_entry'))
        tick_status = EvidenceStatus.AVAILABLE.value
        if tick is None or price is None:
            tick_status = EvidenceStatus.UNAVAILABLE.value
            unavailable.append('live_tick')
            blockers.append('LIVE_TICK_UNAVAILABLE')
        elif tick_age is not None and tick_age > self.config.stale_tick_seconds:
            tick_status = EvidenceStatus.STALE.value
            blockers.append('TICK_STALE')
        evidence.append(EvidenceItem('live_tick', {'bid':bid,'ask':ask,'spread':spread,'price':price}, source='MT5/tick', source_timestamp=str(tick_ts) if tick_ts else None, collected_at=now, data_age_seconds=tick_age, freshness=('STALE' if tick_status==EvidenceStatus.STALE.value else 'FRESH'), reliability='HIGH' if tick_status==EvidenceStatus.AVAILABLE.value else 'LOW', availability=tick_status, supporting_timeframe='TICK', provenance={'symbol':symbol}))

        # Multi-timeframe structure
        tf_results={}
        supports=0; opposes=0
        for tf in ['M1','M5','M15','M30','H1','H4','D1']:
            candles = candles_by_tf.get(tf) or []
            if not candles:
                evidence.append(EvidenceItem(f'structure_{tf}', None, source='MT5/candles', collected_at=now, freshness='MISSING', reliability='UNKNOWN', availability=EvidenceStatus.UNAVAILABLE.value, reason_unavailable='No candles available', supporting_timeframe=tf, provenance={'symbol':symbol,'timeframe':tf}))
                continue
            last_t=_candle_time(candles[-1])
            age=(datetime.now(timezone.utc)-last_t).total_seconds() if last_t else None
            stale = age is not None and ((tf=='M1' and age>self.config.stale_m1_seconds) or (tf!='M1' and age>self.config.stale_m1_seconds*5))
            struct, highs, lows = _structure(candles)
            tf_results[tf]={'structure':struct,'last_candle_ts':last_t.isoformat() if last_t else None,'age_s':age,'stale':stale,'swing_highs':highs[-3:],'swing_lows':lows[-3:]}
            avail = EvidenceStatus.STALE.value if stale else EvidenceStatus.AVAILABLE.value
            if stale:
                unavailable.append(f'structure_{tf}_stale')
            evidence.append(EvidenceItem(f'structure_{tf}', tf_results[tf], source='MT5/candles+VINDEX.structure', source_timestamp=last_t.isoformat() if last_t else None, collected_at=now, data_age_seconds=age, freshness=('STALE' if stale else 'FRESH'), reliability=('LOW' if stale else 'MEDIUM'), availability=avail, supporting_timeframe=tf, provenance={'symbol':symbol,'timeframe':tf,'bars':len(candles)}))
            if struct=='BULLISH':
                (supporting if direction=='BUY' else contradicting).append(f'{tf} structure bullish')
                supports += 1 if direction=='BUY' else 0
                opposes += 1 if direction=='SELL' else 0
            elif struct=='BEARISH':
                (supporting if direction=='SELL' else contradicting).append(f'{tf} structure bearish')
                supports += 1 if direction=='SELL' else 0
                opposes += 1 if direction=='BUY' else 0
        struct_score = supports / max(1, supports+opposes) if (supports+opposes)>0 else 0.5
        evidence.append(EvidenceItem('structure_alignment_score', round(struct_score,4), source='VEI.structure', collected_at=now, freshness='DERIVED', reliability='MEDIUM', availability=EvidenceStatus.AVAILABLE.value, supporting_timeframe='MTF'))

        # Liquidity / sweep (heuristic, evidence-based on M15/M5)
        liq = self._liquidity_evidence(direction, candles_by_tf.get('M15') or candles_by_tf.get('M5') or [])
        evidence.append(liq)
        if liq.availability == EvidenceStatus.AVAILABLE.value:
            v=liq.value or {}
            if v.get('sweep_detected'):
                supporting.append(f"Liquidity sweep/reclaim detected ({v.get('type')})")
            if v.get('ambiguous'):
                contradicting.append('Liquidity event ambiguous (no strong reclaim/displacement)')

        # Momentum/displacement
        mom = self._momentum_evidence(direction, candles_by_tf.get('M5') or candles_by_tf.get('M15') or [])
        evidence.append(mom)
        mv=(mom.value or {}) if isinstance(mom.value,dict) else {}
        if mv.get('displacement'): supporting.append(f"Momentum displacement ATR-normalized ({mv.get('atr_multiple')})")
        if mv.get('exhaustion'): contradicting.append('Possible momentum exhaustion / weak follow-through')

        # Volatility/session
        atr_m5 = _atr(candles_by_tf.get('M5') or [])
        atr_m15 = _atr(candles_by_tf.get('M15') or [])
        session = _session(datetime.now(timezone.utc))
        evidence.append(EvidenceItem('volatility_atr', {'atr_m5':atr_m5,'atr_m15':atr_m15}, source='MT5/candles+ATR', collected_at=now, freshness='DERIVED', reliability='MEDIUM' if atr_m5 or atr_m15 else 'LOW', availability=EvidenceStatus.AVAILABLE.value if (atr_m5 or atr_m15) else EvidenceStatus.UNAVAILABLE.value, reason_unavailable='' if (atr_m5 or atr_m15) else 'Insufficient candles for ATR', supporting_timeframe='M5/M15'))
        evidence.append(EvidenceItem('session_context', session, source='VEI.time', collected_at=now, freshness='FRESH', reliability='MEDIUM', availability=EvidenceStatus.AVAILABLE.value, supporting_timeframe='UTC', provenance={'note':'context only'}))
        if session.get('overlap_london_newyork'): supporting.append('London/New York overlap context (liquidity often higher)')

        # Entry timing / location
        entry=_f(setup.get('entry_price') or setup.get('expected_entry'))
        sl=_f(setup.get('stop_loss'))
        tps = setup.get('take_profit') or setup.get('targets') or setup.get('tp')
        tp1 = _f(tps[0]) if isinstance(tps,(list,tuple)) and tps else _f(tps)
        dist = abs(price-entry) if price is not None and entry is not None else None
        atr_ref = atr_m5 or atr_m15
        late = dist is not None and atr_ref is not None and dist > (1.5*atr_ref)
        in_zone = dist is not None and atr_ref is not None and dist <= (0.5*atr_ref)
        if late: contradicting.append(f'Entry late/extended vs ATR (distance={dist:.3f}, atr={atr_ref:.3f})'); wait.append('Wait for pullback into entry zone or reject if invalidated')
        elif in_zone: supporting.append('Price near proposed entry zone')
        evidence.append(EvidenceItem('entry_timing', {'current_price':price,'entry':entry,'distance':dist,'atr_ref':atr_ref,'late':late,'in_zone':in_zone}, source='VEI.entry_timing', collected_at=now, freshness='DERIVED', reliability='MEDIUM', availability=EvidenceStatus.AVAILABLE.value if price and entry else EvidenceStatus.UNAVAILABLE.value, supporting_timeframe='M1/M5'))

        # Execution quality / affordability
        spread_ok = spread is not None and atr_ref is not None and spread <= max(0.2*atr_ref, 0.5)
        if spread is None: unavailable.append('spread'); blockers.append('SPREAD_UNAVAILABLE')
        elif not spread_ok: blockers.append('SPREAD_TOO_WIDE'); contradicting.append(f'Spread wide relative to ATR ({spread})')
        aff = affordability or {}
        affordable = aff.get('affordable')
        if affordable is False:
            blockers.append('UNAFFORDABLE_MIN_LOT_OR_MARGIN')
        if affordable is True:
            supporting.append('Execution affordability checks passed (current constraints)')
        evidence.append(EvidenceItem('execution_quality', {'spread':spread,'spread_ok':spread_ok,'affordable':affordable,'affordability':aff}, source='MT5/tick+runtime/preflight', collected_at=now, freshness='DERIVED', reliability='MEDIUM', availability=EvidenceStatus.AVAILABLE.value if spread is not None else EvidenceStatus.DEGRADED.value, supporting_timeframe='TICK'))

        # Order flow / volume profile / options - honest unavailable adapters
        evidence.append(EvidenceItem('order_flow', None, source='adapter.order_flow', collected_at=now, freshness='N/A', reliability='UNKNOWN', availability=EvidenceStatus.UNAVAILABLE.value, reason_unavailable='No licensed XAUUSD/GC futures order-flow or true exchange volume feed configured. MT5 tick volume is not exchange volume/footprint.', provenance={'broker_tick_volume_is_exchange_volume': False}))
        evidence.append(EvidenceItem('volume_profile_poc_vah_val', None, source='adapter.volume_profile', collected_at=now, freshness='N/A', reliability='UNKNOWN', availability=EvidenceStatus.UNAVAILABLE.value, reason_unavailable='No genuine volume-profile source configured (requires real volume data).'))
        options_intel = None
        if options_summary:
            try:
                from vindex.vei.options_intelligence import build_options_intelligence
                options_intel = build_options_intelligence(options_summary).to_dict()
                evidence.append(EvidenceItem('options_intelligence', options_intel, source='alpaca_options/GLD_OPTIONS_PROXY', collected_at=now, freshness='FRESH' if (options_intel.get('options_data_age_seconds') or 9999) < 900 else 'STALE', reliability='LOW', availability=EvidenceStatus.AVAILABLE.value, reason_unavailable='', supporting_timeframe='OPTIONS'))
            except Exception as e:
                options_intel = {'error': str(e)[:200]}
                evidence.append(EvidenceItem('options_intelligence', None, source='alpaca_options/GLD_OPTIONS_PROXY', collected_at=now, freshness='N/A', reliability='UNKNOWN', availability=EvidenceStatus.UNAVAILABLE.value, reason_unavailable=f'Options intelligence error: {str(e)[:120]}'))
                unavailable.append('options_intelligence')
        else:
            evidence.append(EvidenceItem('options_gex_oi_iv', None, source='adapter.options_intelligence', collected_at=now, freshness='N/A', reliability='UNKNOWN', availability=EvidenceStatus.UNAVAILABLE.value, reason_unavailable='No licensed gold options/GEX/OI/IV feed configured. No values fabricated.'))
            unavailable.append('options_gex_oi_iv')
        unavailable.extend(['order_flow','volume_profile'])

        # Fusion / decision
        quality_components = {
            'structure_alignment': round(struct_score,4),
            'liquidity': 0.7 if (isinstance(liq.value,dict) and liq.value.get('sweep_detected')) else (0.45 if liq.availability==EvidenceStatus.AVAILABLE.value else 0.0),
            'momentum': 0.7 if mv.get('displacement') else (0.35 if mom.availability==EvidenceStatus.AVAILABLE.value else 0.0),
            'volatility_session': 0.6 if (atr_ref and spread is not None) else 0.3,
            'entry_location': 0.75 if in_zone else (0.25 if late else 0.5),
            'execution_quality': 0.75 if (spread_ok and affordable is not False) else (0.2 if affordable is False else 0.4),
            'evidence_freshness': 1.0 if tick_status==EvidenceStatus.AVAILABLE.value else (0.2 if tick_status==EvidenceStatus.STALE.value else 0.0),
        }
        # weights sum to 1
        weights = {'structure_alignment':0.22,'liquidity':0.12,'momentum':0.14,'volatility_session':0.10,'entry_location':0.18,'execution_quality':0.16,'evidence_freshness':0.08}
        score = sum(quality_components[k]*weights[k] for k in weights)
        score = round(max(0.0,min(1.0,score)),4)

        critical_bad = any(b in blockers for b in ['LIVE_TICK_UNAVAILABLE','TICK_STALE'])
        if not direction or direction not in ('BUY','SELL'):
            decision = DecisionType.REJECT.value; reject.append('Invalid/missing direction')
        elif critical_bad:
            decision = DecisionType.REJECT.value; reject.append('Critical market data unavailable/stale')
        elif affordable is False:
            # analysed but not executable
            decision = DecisionType.WAIT.value if score >= self.config.wait_quality_floor else DecisionType.REJECT.value
            wait.append('Setup analysed but not executable under current account constraints (unaffordable/min lot/margin)')
        elif 'SPREAD_TOO_WIDE' in blockers:
            decision = DecisionType.WAIT.value; wait.append('Wait for spread to normalize')
        elif late:
            decision = DecisionType.WAIT.value
        elif score >= self.config.min_quality_for_accept and struct_score >= self.config.min_structure_score and not blockers:
            decision = DecisionType.ACCEPT.value
        elif score >= self.config.wait_quality_floor:
            decision = DecisionType.WAIT.value
            if not wait: wait.append('Evidence mixed or incomplete; wait for confirmation')
        else:
            decision = DecisionType.REJECT.value
            reject.append('Insufficient setup quality / conflicting evidence')

        # targets / invalidation proposals (analysis only)
        # Entry hypotheses (evidence-driven; advisory, no orders)
        try:
            from vindex.vei.entry_intelligence import build_entry_hypotheses
            entry_hypotheses = build_entry_hypotheses(symbol=symbol, direction_hint=direction, candles_by_tf=candles_by_tf, tick=tick, atr=atr_ref)
        except Exception as _e:
            entry_hypotheses = [{'model':'entry_intelligence','direction':'UNAVAILABLE','error':str(_e)[:120]}]

        # MTF context (advisory evidence; no look-ahead claim beyond supplied candles)
        try:
            from vindex.vei.mtf_context import build_mtf_context
            mtf_context = build_mtf_context(candles_by_tf)
        except Exception as _e:
            mtf_context = {'error': str(_e)[:120], 'available_timeframes': []}

        # Signal quality vs financial executability (separate; heuristic)
        try:
            from vindex.vei.decision_quality import assess_signal_quality, assess_financial_executability, validate_structural_stop
            _liqv = liq.value if hasattr(liq, 'value') and isinstance(getattr(liq,'value',None), dict) else (liq if isinstance(liq, dict) else {})
            _momv = mom.value if hasattr(mom, 'value') and isinstance(getattr(mom,'value',None), dict) else (locals().get('momentum') if isinstance(locals().get('momentum'), dict) else {})
            _volv = {'atr_ok': bool(atr_ref and atr_ref > 0), 'atr_ref': atr_ref}
            signal_quality = assess_signal_quality(
                structure={'trend': locals().get('struct_score'), 'structure_score': locals().get('struct_score')},
                liquidity=_liqv,
                momentum=_momv,
                volatility=_volv,
                mtf=mtf_context,
                confirmation={'confirmed': False, 'pending': True},
            )
            # Use known inputs only; missing specs => UNKNOWN
            eq = _f((account or {}).get('equity'))
            free_margin = _f((account or {}).get('free_margin'))
            min_lot = _f(((account or {}).get('symbol') or {}).get('volume_min')) if isinstance((account or {}).get('symbol'), dict) else None
            lot_step = _f(((account or {}).get('symbol') or {}).get('volume_step')) if isinstance((account or {}).get('symbol'), dict) else None
            tick_size = _f(((account or {}).get('symbol') or {}).get('trade_tick_size')) if isinstance((account or {}).get('symbol'), dict) else None
            tick_value = _f(((account or {}).get('symbol') or {}).get('trade_tick_value')) if isinstance((account or {}).get('symbol'), dict) else None
            contract_size = _f(((account or {}).get('symbol') or {}).get('trade_contract_size')) if isinstance((account or {}).get('symbol'), dict) else None
            margin_per_lot = _f(((account or {}).get('symbol') or {}).get('margin_initial')) if isinstance((account or {}).get('symbol'), dict) else None
            financial_executability = assess_financial_executability(
                equity=eq, entry=_f(entry), stop_loss=_f(sl), min_lot=min_lot, lot_step=lot_step,
                tick_size=tick_size, tick_value=tick_value, contract_size=contract_size,
                spread=_f((tick or {}).get('spread')), commission_per_lot=None, slippage_points=None,
                margin_required_per_lot=margin_per_lot, free_margin=free_margin,
                max_risk_pct=_f(((affordability or {}).get('max_risk_pct')), 3.0) or 3.0,
            )
            # If affordability object already computed by caller, preserve its verdict as authoritative supplement
            if isinstance(affordability, dict):
                financial_executability['upstream_affordability'] = {
                    'affordable': affordability.get('affordable'),
                    'reason': affordability.get('reason') or affordability.get('status'),
                }
                if affordability.get('affordable') is False:
                    financial_executability['executable'] = False
                    financial_executability['status'] = 'BLOCKED'
                    financial_executability.setdefault('blockers', []).append('upstream_affordability_blocked')
            stop_quality = validate_structural_stop(direction=direction, entry=_f(entry), stop_loss=_f(sl), invalidation=_f(sl), atr=atr_ref, spread=_f((tick or {}).get('spread')))
        except Exception as _e:
            signal_quality = {'error': str(_e)[:120]}
            financial_executability = {'status':'UNKNOWN','error':str(_e)[:120]}
            stop_quality = {'status':'UNKNOWN','error':str(_e)[:120]}

        proposed_targets = self._propose_targets(direction, entry, sl, atr_ref, candles_by_tf.get('M15') or candles_by_tf.get('H1') or [], candles_by_tf=candles_by_tf, tick=tick)
        explanation = self._explain(decision, direction, score, supporting, contradicting, blockers, wait, reject)
        data_reliability = 'HIGH' if tick_status==EvidenceStatus.AVAILABLE.value and not any('stale' in str(u).lower() for u in unavailable) else ('LOW' if critical_bad else 'MEDIUM')

        out = VEIDecision(
            decision_id=decision_id,
            setup_id=setup_id,
            strategy=str(setup.get('strategy') or 'vidollar'),
            symbol=symbol,
            direction=direction,
            decision=decision,
            decision_timestamp=now,
            entry_zone={'min': (entry-0.25*atr_ref) if entry and atr_ref else None, 'max': (entry+0.25*atr_ref) if entry and atr_ref else None} if entry else None,
            preferred_entry=entry,
            stop_loss=sl,
            target_levels=proposed_targets.get('targets') or ([tp1] if tp1 else []),
            setup_quality_score=score,
            calibrated_probability=None,
            evidence_bundle=[e.to_dict() for e in evidence],
            supporting_factors=supporting,
            contradicting_factors=contradicting,
            unavailable_evidence=sorted(set(unavailable)),
            data_reliability=data_reliability,
            execution_affordable=affordable,
            execution_blockers=blockers,
            wait_conditions=wait,
            rejection_reasons=reject,
            expiry_conditions=['Invalidate if structure breaks against setup','Expire if price moves beyond 1.5x ATR from entry without retest/confirmation','Expire on stale critical data'],
            source_timestamps={'evaluation': now, 'tick': str(tick_ts) if tick_ts else None},
            explanation=explanation,
            shadow_mode=True,
            original_vidollar={'entry':entry,'stop_loss':sl,'tp1':tp1,'raw':setup},
            proposed_alternative=proposed_targets,
            options_intelligence=options_intel,
            entry_hypotheses=entry_hypotheses,
            mtf_context=mtf_context,
            signal_quality=signal_quality,
            financial_executability=financial_executability,
            stop_quality=stop_quality,
            quality_breakdown=quality_components,
        ).to_dict()
        if self.store is not None:
            try: self.store.save_decision(out)
            except Exception: pass
        return out

    def _liquidity_evidence(self, direction, candles):
        if len(candles) < 20:
            return EvidenceItem('liquidity_sweep', None, source='MT5/candles', collected_at=utc_now_iso(), freshness='MISSING', reliability='UNKNOWN', availability=EvidenceStatus.UNAVAILABLE.value, reason_unavailable='Insufficient candles for liquidity analysis', supporting_timeframe='M15')
        highs=[_ohlc(c)[1] for c in candles[-30:] if _ohlc(c)[1] is not None]
        lows=[_ohlc(c)[2] for c in candles[-30:] if _ohlc(c)[2] is not None]
        if len(highs)<10 or len(lows)<10:
            return EvidenceItem('liquidity_sweep', None, source='MT5/candles', collected_at=utc_now_iso(), freshness='MISSING', reliability='UNKNOWN', availability=EvidenceStatus.UNAVAILABLE.value, reason_unavailable='Invalid candle data', supporting_timeframe='M15')
        prev_high=max(highs[-20:-2]); prev_low=min(lows[-20:-2])
        o,h,l,cl=_ohlc(candles[-2])  # last closed candle
        o2,h2,l2,c2=_ohlc(candles[-1])
        sweep_detected=False; sweep_type=None; reclaim=False; ambiguous=False
        if None not in (h,l,cl,prev_high,prev_low):
            if h > prev_high and cl < prev_high:
                sweep_detected=True; sweep_type='BUY_SIDE_SWEEP_REJECTED'
                reclaim = direction=='SELL'
                ambiguous = not reclaim
            elif l < prev_low and cl > prev_low:
                sweep_detected=True; sweep_type='SELL_SIDE_SWEEP_RECLAIMED'
                reclaim = direction=='BUY'
                ambiguous = not reclaim
        return EvidenceItem('liquidity_sweep', {'sweep_detected':sweep_detected,'type':sweep_type,'reclaim':reclaim,'ambiguous':ambiguous,'prev_high':prev_high,'prev_low':prev_low,'last_closed_high':h,'last_closed_low':l,'last_closed_close':cl}, source='MT5/candles+VEI.liquidity', collected_at=utc_now_iso(), freshness='DERIVED', reliability='MEDIUM', availability=EvidenceStatus.AVAILABLE.value, supporting_timeframe='M15/M5', provenance={'method':'previous range extreme sweep + close reclaim heuristic','not_comex_orderflow':True})

    def _momentum_evidence(self, direction, candles):
        if len(candles) < 10:
            return EvidenceItem('momentum_displacement', None, source='MT5/candles', collected_at=utc_now_iso(), freshness='MISSING', reliability='UNKNOWN', availability=EvidenceStatus.UNAVAILABLE.value, reason_unavailable='Insufficient candles', supporting_timeframe='M5')
        atr=_atr(candles,14)
        o,h,l,cl=_ohlc(candles[-1])
        if None in (o,h,l,cl) or not atr or atr<=0:
            return EvidenceItem('momentum_displacement', None, source='MT5/candles', collected_at=utc_now_iso(), freshness='MISSING', reliability='UNKNOWN', availability=EvidenceStatus.UNAVAILABLE.value, reason_unavailable='Invalid candle/ATR', supporting_timeframe='M5')
        body=abs(cl-o); rng=max(h-l,1e-9)
        body_ratio=body/rng
        disp = body >= 0.8*atr
        atr_multiple=round(body/atr,4)
        exhaustion = body_ratio < 0.25 or (h-cl > 2*body and direction=='BUY') or (cl-l > 2*body and direction=='SELL')
        return EvidenceItem('momentum_displacement', {'body':body,'range':rng,'body_ratio':round(body_ratio,4),'atr':atr,'atr_multiple':atr_multiple,'displacement':disp,'exhaustion':exhaustion}, source='MT5/candles+VEI.momentum', collected_at=utc_now_iso(), freshness='DERIVED', reliability='MEDIUM', availability=EvidenceStatus.AVAILABLE.value, supporting_timeframe='M5')

    def _propose_targets(self, direction, entry, sl, atr_ref, candles, candles_by_tf=None, tick=None):
        out={'structural_invalidation':sl,'atr_stop_distance': (atr_ref*1.2 if atr_ref else None),'targets':[],'rr_targets':[],'target_ladder':[],'target_count':0,'notes':[]}
        try:
            from vindex.vei.tp_discovery import discover_take_profits
            res = discover_take_profits(direction=direction, entry=float(entry), stop_loss=float(sl), candles_by_tf=candles_by_tf or ({'M15':candles} if candles else {}), atr=atr_ref, tick=tick)
            out['target_discovery']= {k:v for k,v in res.items() if k!='targets'}
            out['target_ladder']=res.get('targets',[])
            out['targets']=[t['price'] for t in out['target_ladder']]  # all valid targets, no fixed cap
            out['rr_targets']=[t.get('rr') for t in out['target_ladder']]
            out['target_count']=len(out['target_ladder'])
            out['notes'].append('Dynamic TP discovery: all valid candidates ranked; no fixed 3-target cap. Analysis only.')
            return out
        except Exception as e:
            out['notes'].append(f'TP discovery fallback: {e}')
        try:
            risk=abs(float(entry)-float(sl))
            if risk<=0: return out
            refs=[]
            for c in (candles or [])[-60:]:
                try:
                    h=getattr(c,'high'); l=getattr(c,'low')
                    if direction=='BUY' and h is not None and h>entry: refs.append(float(h))
                    if direction=='SELL' and l is not None and l<entry: refs.append(float(l))
                except Exception: pass
            refs = sorted(set(round(x,2) for x in refs), reverse=(direction=='SELL'))
            default=[entry + risk*r if direction=='BUY' else entry - risk*r for r in (1.0,1.5,2.0)]
            targets = refs if len(refs)>=2 else default
            out['targets']=[round(float(x),3) for x in targets]
            out['rr_targets']=[round(abs(t-entry)/risk,3) for t in out['targets']]
            out['target_count']=len(out['targets'])
        except Exception:
            pass
        return out
        risk = abs(entry-sl)
        if risk <= 0:
            out['notes'].append('Invalid stop geometry')
            return out
        highs=[_ohlc(c)[1] for c in candles[-60:] if _ohlc(c)[1] is not None]
        lows=[_ohlc(c)[2] for c in candles[-60:] if _ohlc(c)[2] is not None]
        if direction=='BUY':
            refs = sorted([h for h in highs if h>entry])[:3]
            default = [entry + risk*1.0, entry + risk*1.5, entry + risk*2.0]
        else:
            refs = sorted([l for l in lows if l<entry], reverse=True)[:3]
            default = [entry - risk*1.0, entry - risk*1.5, entry - risk*2.0]
        targets = refs if len(refs)>=2 else default
        out['targets']=[round(float(x),3) for x in targets[:3]]
        out['rr_targets']=[round(abs(t-entry)/risk,3) for t in out['targets']]
        out['notes'].append('Targets are structural/default-R projections for analysis only; not broker execution guarantees.')
        return out

    def _explain(self, decision, direction, score, supporting, contradicting, blockers, wait, reject):
        parts=[f"VEI shadow decision: {decision} for {direction or 'UNKNOWN'} (quality={score:.2f}, not a calibrated probability)."]
        if supporting: parts.append('Support: ' + '; '.join(supporting[:5]))
        if contradicting: parts.append('Conflicts: ' + '; '.join(contradicting[:5]))
        if blockers: parts.append('Blockers: ' + '; '.join(blockers[:5]))
        if wait: parts.append('Wait: ' + '; '.join(wait[:4]))
        if reject: parts.append('Reject: ' + '; '.join(reject[:4]))
        return ' | '.join(parts)
