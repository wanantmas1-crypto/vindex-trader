from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any, Optional

def _f(v, default=None):
    try:
        if v is None: return default
        return float(v)
    except Exception:
        return default

def _candle_time(c: Any):
    t = getattr(c, 'time', None) or getattr(c, 'timestamp', None)
    if isinstance(t, datetime):
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    return None

def _ohlc(c: Any):
    return float(getattr(c,'open')), float(getattr(c,'high')), float(getattr(c,'low')), float(getattr(c,'close'))

def discover_take_profits(*, direction: str, entry: float, stop_loss: float, candles_by_tf: dict[str, list[Any]], atr: Optional[float]=None, tick: Optional[dict]=None) -> dict:
    """Discover/rank all valid TP candidates. No fixed 3-target cap.
    Uses only provided candle/tick data; missing data => no fabricated targets.
    """
    direction = 'BUY' if str(direction).upper() == 'BUY' else 'SELL'
    entry = float(entry); stop = float(stop_loss)
    risk = abs(entry-stop)
    if risk <= 0:
        return {'valid': False, 'reason': 'invalid_risk', 'targets': [], 'target_count': 0}
    now = datetime.now(timezone.utc)
    candidates = []
    seen = set()

    def add(price, *, kind, source_tf, reason, classification='STRUCTURE', confidence=0.5, zone_width=None):
        if price is None: return
        p = float(price)
        if direction == 'BUY' and p <= entry + 1e-9: return
        if direction == 'SELL' and p >= entry - 1e-9: return
        # dedupe by rounded price bucket
        key = (kind, round(p, 2))
        if key in seen: return
        seen.add(key)
        dist = abs(p-entry)
        rr = dist / risk if risk else None
        zone_w = float(zone_width) if zone_width else max(0.05, (atr or 0.5) * 0.15)
        spread_cost = abs(_f((tick or {}).get('spread'), 0.0) or 0.0) if tick else None
        cost_est_available = spread_cost is not None and spread_cost > 0
        net_dist = (dist - spread_cost) if cost_est_available else None
        net_rr = (net_dist / risk) if (cost_est_available and risk) else None
        candidates.append({
            'price': round(p, 2),
            'zone': {'min': round(p-zone_w,2), 'max': round(p+zone_w,2)},
            'kind': kind,
            'classification': classification,
            'source_timeframe': source_tf,
            'reason': reason,
            'distance_from_entry': round(dist, 2),
            'gross_reward': round(dist, 2),
            'estimated_cost': round(spread_cost, 4) if cost_est_available else None,
            'net_reward': round(net_dist, 4) if net_dist is not None else None,
            'rr': round(rr, 3) if rr is not None else None,
            'net_rr': round(net_rr, 3) if net_rr is not None else None,
            'cost_estimate_available': bool(cost_est_available),
            'confluence': round(confidence, 3),
            'valid': True,
            'invalidated': False,
            'obstacles': [],
            'recommended_exit_fraction': None,
        })

    # 1) Structure/swings/liquidity from each timeframe
    tf_weights = {'M1':0.2,'M5':0.3,'M15':0.45,'M30':0.55,'H1':0.7,'H4':0.85,'D1':1.0,'W1':1.1}
    for tf, candles in (candles_by_tf or {}).items():
        cnds = list(candles or [])
        if len(cnds) < 10: continue
        highs=[]; lows=[]; closes=[]; times=[]
        for c in cnds:
            try:
                o,h,l,cl=_ohlc(c); highs.append(h); lows.append(l); closes.append(cl); times.append(_candle_time(c))
            except Exception:
                pass
        if len(closes) < 10: continue
        w = tf_weights.get(tf, 0.4)
        # swing highs/lows (simple fractal)
        for i in range(2, len(highs)-2):
            if highs[i] == max(highs[i-2:i+3]):
                add(highs[i], kind='swing_high', source_tf=tf, reason=f'{tf} swing high liquidity/structure', classification='LIQUIDITY' if direction=='BUY' else 'OBSTACLE_RESISTANCE', confidence=0.45+w*0.3)
            if lows[i] == min(lows[i-2:i+3]):
                add(lows[i], kind='swing_low', source_tf=tf, reason=f'{tf} swing low liquidity/structure', classification='LIQUIDITY' if direction=='SELL' else 'OBSTACLE_SUPPORT', confidence=0.45+w*0.3)
        # previous day/week/month/session-like proxies from recent candles
        last_h=max(highs[-20:]); last_l=min(lows[-20:])
        add(last_h, kind='recent_high', source_tf=tf, reason=f'{tf} recent range high', classification='RANGE', confidence=0.35+w*0.2)
        add(last_l, kind='recent_low', source_tf=tf, reason=f'{tf} recent range low', classification='RANGE', confidence=0.35+w*0.2)

        # PDH/PDL/PWH/PWL/session levels (UTC timestamp based; only when timestamps exist)
        rows = []
        for cndl in candles:
            ct = _candle_time(cndl)
            if ct is None:
                continue
            o,h,l,cl = _ohlc(cndl)
            rows.append((ct,o,h,l,cl))
        if rows:
            ref_day = rows[-1][0].date()
            prev_day=[r for r in rows if r[0].date() < ref_day]
            if prev_day:
                pd_day = prev_day[-1][0].date()
                pd_rows=[r for r in prev_day if r[0].date()==pd_day]
                if pd_rows:
                    pdh=max(r[2] for r in pd_rows); pdl=min(r[3] for r in pd_rows)
                    add(pdh, kind='PDH', source_tf=tf, reason=f'{tf} previous day high (UTC day {pd_day})', classification='LIQUIDITY', confidence=0.62+w*0.2)
                    add(pdl, kind='PDL', source_tf=tf, reason=f'{tf} previous day low (UTC day {pd_day})', classification='LIQUIDITY', confidence=0.62+w*0.2)
            ref_iso = rows[-1][0].isocalendar()[:2]
            prev_week=[r for r in rows if r[0].isocalendar()[:2] < ref_iso]
            if prev_week:
                pw = prev_week[-1][0].isocalendar()[:2]
                pw_rows=[r for r in prev_week if r[0].isocalendar()[:2]==pw]
                if pw_rows:
                    pwh=max(r[2] for r in pw_rows); pwl=min(r[3] for r in pw_rows)
                    add(pwh, kind='PWH', source_tf=tf, reason=f'{tf} previous week high (ISO week)', classification='LIQUIDITY', confidence=0.66+w*0.2)
                    add(pwl, kind='PWL', source_tf=tf, reason=f'{tf} previous week low (ISO week)', classification='LIQUIDITY', confidence=0.66+w*0.2)
            today_rows=[r for r in rows if r[0].date()==ref_day]
            sess_defs=[('ASIA','00:00-08:00Z',0,8),('LONDON','07:00-16:00Z',7,16),('NY','12:00-21:00Z',12,21)]
            for name,label,sh,eh in sess_defs:
                srows=[r for r in today_rows if sh <= r[0].hour < eh]
                if srows:
                    shh=max(r[2] for r in srows); sll=min(r[3] for r in srows)
                    add(shh, kind=f'{name}_SESSION_HIGH', source_tf=tf, reason=f'{tf} {name} session high ({label} UTC proxy)', classification='SESSION', confidence=0.55+w*0.2)
                    add(sll, kind=f'{name}_SESSION_LOW', source_tf=tf, reason=f'{tf} {name} session low ({label} UTC proxy)', classification='SESSION', confidence=0.55+w*0.2)
        # equal highs/lows approximation
        tol = max(0.05, (atr or (max(highs)-min(lows))/20) * 0.1)
        for i in range(max(0,len(highs)-60), len(highs)):
            for j in range(i+1, len(highs)):
                if abs(highs[i]-highs[j]) <= tol:
                    add((highs[i]+highs[j])/2, kind='equal_highs', source_tf=tf, reason=f'{tf} equal highs liquidity pool', classification='LIQUIDITY', confidence=0.5+w*0.25)
                if abs(lows[i]-lows[j]) <= tol:
                    add((lows[i]+lows[j])/2, kind='equal_lows', source_tf=tf, reason=f'{tf} equal lows liquidity pool', classification='LIQUIDITY', confidence=0.5+w*0.25)
        # breakout measured move / range expansion
        rng = last_h-last_l
        if rng > 0:
            if direction=='BUY':
                add(last_h + rng*0.5, kind='measured_move', source_tf=tf, reason=f'{tf} range expansion 0.5x', classification='PROJECTION', confidence=0.3+w*0.2)
                add(last_h + rng*1.0, kind='measured_move', source_tf=tf, reason=f'{tf} measured move 1.0x', classification='PROJECTION', confidence=0.28+w*0.2)
            else:
                add(last_l - rng*0.5, kind='measured_move', source_tf=tf, reason=f'{tf} range expansion 0.5x', classification='PROJECTION', confidence=0.3+w*0.2)
                add(last_l - rng*1.0, kind='measured_move', source_tf=tf, reason=f'{tf} measured move 1.0x', classification='PROJECTION', confidence=0.28+w*0.2)
        # Fibonacci extensions from recent swing
        # find simple last swing
        sh_i=max(range(len(highs)), key=lambda i: highs[i])
        sl_i=min(range(len(lows)), key=lambda i: lows[i])
        sh=highs[sh_i]; sl=lows[sl_i]
        swing = abs(sh-sl)
        if swing > 0:
            fibs = [1.272,1.618,2.0,2.618]
            for r in fibs:
                if direction=='BUY' and sl_i < sh_i:
                    add(sh + swing*(r-1), kind=f'fib_{r}', source_tf=tf, reason=f'{tf} Fibonacci extension {r}', classification='FIB_EXTENSION', confidence=0.4+w*0.2)
                elif direction=='SELL' and sh_i < sl_i:
                    add(sl - swing*(r-1), kind=f'fib_{r}', source_tf=tf, reason=f'{tf} Fibonacci extension {r}', classification='FIB_EXTENSION', confidence=0.4+w*0.2)

    # 2) ATR/volatility projections
    if atr and atr > 0:
        for mult, label in [(1.0,'ATR_1x'),(1.5,'ATR_1.5x'),(2.0,'ATR_2x'),(3.0,'ATR_3x')]:
            p = entry + atr*mult if direction=='BUY' else entry - atr*mult
            add(p, kind=label, source_tf='ATR', reason=f'Volatility projection {mult}x ATR', classification='VOLATILITY', confidence=0.35)

    # 3) Risk-multiple projections (always valid arithmetic targets)
    for r,label in [(1.0,'R1'),(1.5,'R1.5'),(2.0,'R2'),(3.0,'R3')]:
        p = entry + risk*r if direction=='BUY' else entry - risk*r
        add(p, kind=label, source_tf='RISK', reason=f'Risk multiple {r}R', classification='R_MULTIPLE', confidence=0.3)

    # Validate/freshness/obstacles and rank
    # determine obstacles: opposing levels between entry and target
    all_levels = []
    for tf, candles in (candles_by_tf or {}).items():
        cnds=list(candles or [])
        for c in cnds[-80:]:
            try:
                o,h,l,cl=_ohlc(c); all_levels.append(('high',h,tf)); all_levels.append(('low',l,tf))
            except Exception: pass
    valid = []
    for t in candidates:
        p=t['price']
        obstacles=[]
        for kind,lvl,tf in all_levels:
            if direction=='BUY' and entry < lvl < p and kind=='high':
                obstacles.append({'price':round(lvl,2),'type':'resistance','timeframe':tf})
            if direction=='SELL' and p < lvl < entry and kind=='low':
                obstacles.append({'price':round(lvl,2),'type':'support','timeframe':tf})
        # keep nearest few obstacles
        obstacles = sorted(obstacles, key=lambda x: abs(x['price']-entry))[:5]
        t['obstacles']=obstacles
        t['obstacle_count']=len(obstacles)
        # freshness check from tick
        stale = False
        if tick and tick.get('age_seconds') is not None:
            try: stale = float(tick['age_seconds']) > 120
            except Exception: stale=False
        t['data_freshness'] = 'STALE' if stale else 'FRESH'
        t['valid'] = not stale
        # score
        score = t['confluence']
        score += min(0.2, (t.get('rr') or 0) * 0.03)
        score -= min(0.2, 0.03*len(obstacles))
        if t['kind'] in ('swing_high','swing_low','equal_highs','equal_lows','recent_high','recent_low'): score += 0.1
        t['score'] = round(max(0.0, min(1.0, score)), 4)
        valid.append(t)

    # cluster nearby targets (merge duplicates/overlaps within small tolerance)
    valid.sort(key=lambda x: (abs(x['price']-entry), -x['score']))
    clustered=[]
    tol = max(0.2, (atr or 1.0) * 0.2)
    for t in valid:
        found=None
        for c in clustered:
            if abs(c['price']-t['price']) <= tol:
                found=c; break
        if not found:
            clustered.append(t)
        else:
            # merge: keep higher score, combine reasons/timeframes
            found['confluence']=round(max(found['confluence'], t['confluence']),3)
            found['score']=round(max(found['score'], t['score']),4)
            found['reason']=found['reason'] + ' | ' + t['reason']
            tfs=set(str(found.get('source_timeframe','')).split('+')) | {str(t.get('source_timeframe',''))}
            found['source_timeframe']='+'.join([x for x in sorted(tfs) if x])
            if t.get('classification')=='LIQUIDITY': found['classification']='LIQUIDITY'
    valid = clustered
    valid.sort(key=lambda x: (abs(x['price']-entry), -x['score']))

    # assign ranking/class labels and safe partial-exit suggestions (sum <= 1.0)
    remaining_alloc = 1.0
    for i,t in enumerate(valid, start=1):
        t['rank']=i
        if i==1: t['bucket']='NEAREST_LOGICAL'
        elif t['score']>=0.75: t['bucket']='HIGH_CONFLUENCE'
        elif t['classification']=='LIQUIDITY': t['bucket']='MAJOR_LIQUIDITY'
        elif t['classification'] in ('PROJECTION','FIB_EXTENSION','VOLATILITY','MEASURED_MOVE'): t['bucket']='EXTENDED_OR_SPECULATIVE'
        else: t['bucket']='STANDARD'
        t['is_projection'] = t.get('classification') in ('PROJECTION','FIB_EXTENSION','VOLATILITY','R_MULTIPLE','MEASURED_MOVE')
        # suggested partial exit (analysis only) - never exceed 100%
        if remaining_alloc <= 0:
            frac = 0.0
        elif i==1: frac = min(0.25, remaining_alloc)
        elif i in (2,3): frac = min(0.25, remaining_alloc)
        else: frac = 0.0
        t['recommended_exit_fraction']=round(frac,4)
        remaining_alloc = round(max(0.0, remaining_alloc-frac),4)
        t['remaining_position_after']=round(remaining_alloc,4)

    return {
        'valid': True,
        'direction': direction,
        'entry': round(entry,2),
        'stop_loss': round(stop,2),
        'risk': round(risk,2),
        'target_count': len(valid),
        'targets': valid,  # ALL valid candidates, no fixed cap
        'note': 'Analysis-only TP candidates. No guarantee of attainment. No orders placed.'
    }
