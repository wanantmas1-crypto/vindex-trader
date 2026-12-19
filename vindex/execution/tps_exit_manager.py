"""TPS Exit State Manager - manages only TPS-tagged positions.

Rules (evaluated on every tick for stops/targets, every closed M1 bar for bar rules):
- R = initial SL distance after normalization.
- TP1 = max(1.0R, 3*total_cost): close 50%, move SL to breakeven + cost.
- TP2 = 1.5R: close 25%.
- Runner 25%: trail 1.0*ATR(M1), tighten to 0.6*ATR above 2R. SL only tightens.
- Breakeven: at +0.8R move SL to breakeven + cost.
- Quick-fail: 0.6R against within 2 bars of entry AND entry bar low/high broken -> market exit.
- Momentum fade: after TP1, two consecutive M1 closes against us AND giveback > 50% of max_open_profit_R -> close runner.
- Runner exit if M1 closes back across EMA20 against trade.
- Time stop: 15 M1 bars with progress < 0.3R -> market close.
- Indivisible volume: single TP at 1.2R plus +0.8R breakeven rule.
All modifications go through geometry normalizer. Rejected modify must not crash loop.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable, Optional

from vindex.execution.normalizer import normalize_order_geometry
from vindex.intelligence.indicators import atr, ema
from vindex.log import log_event
from vindex.models import Direction, OrderRequest, VINDEX_BOT_MAGIC


def _is_tps_position(p, state: dict | None) -> bool:
    if state is not None:
        return True
    return 'TPS' in str(getattr(p, 'comment', '') or '')


class TPSExitManager:
    def __init__(self, broker, data_manager, store, settings, risk_engine, now_fn: Optional[Callable[[], datetime]] = None):
        self._broker = broker
        self._data_manager = data_manager
        self._store = store
        self._settings = settings
        self._risk_engine = risk_engine
        self._now = now_fn or (lambda: datetime.now(timezone.utc))

    def _get_state(self, ticket: int) -> dict | None:
        if self._store is None or not hasattr(self._store, 'tps_state_get'):
            return None
        try:
            return self._store.tps_state_get(ticket)
        except Exception:
            return None

    def _save_state(self, rec: dict) -> None:
        if self._store is None or not hasattr(self._store, 'tps_state_upsert'):
            return
        try:
            self._store.tps_state_upsert(rec)
        except Exception as e:
            log_event('tps_exit.state_save_error', error=str(e), ticket=rec.get('ticket'))

    def _delete_state(self, ticket: int) -> None:
        if self._store is None or not hasattr(self._store, 'tps_state_delete'):
            return
        try:
            self._store.tps_state_delete(ticket)
        except Exception:
            pass

    def _spec(self, symbol: str):
        try:
            return self._risk_engine.spec_for(symbol)
        except Exception:
            return None

    def _tick_bid_ask(self, symbol: str) -> tuple[float, float]:
        try:
            tick = self._data_manager.latest_tick(symbol)
            return float(getattr(tick, 'bid', 0.0) or 0.0), float(getattr(tick, 'ask', 0.0) or 0.0)
        except Exception:
            return 0.0, 0.0

    def _normalize_modify(self, req: OrderRequest) -> OrderRequest | None:
        try:
            bid, ask = self._tick_bid_ask(req.symbol)
            spec = self._spec(req.symbol)
            point = float(getattr(spec, 'point', getattr(spec, 'tick_size', 0.01)) or 0.01)
            spread = max(0.0, ask - bid)
            norm = normalize_order_geometry(
                req, bid=bid, ask=ask,
                tick_size=float(getattr(spec, 'tick_size', point) or point),
                digits=int(getattr(spec, 'digits', 2) or 2),
                stops_level_points=float(getattr(spec, 'stops_level', 0) or 0),
                freeze_level_points=float(getattr(spec, 'freeze_level', 0) or 0),
                point=point, spread=spread,
            )
            if not norm.ok:
                log_event('tps_exit.modify_rejected', ticket=req.ticket, reason=norm.reason)
                return None
            return norm.request
        except Exception as e:
            log_event('tps_exit.modify_error', ticket=req.ticket, error=str(e))
            return None

    def _is_bot_owned(self, p) -> bool:
        if int(getattr(p, 'magic', 0) or 0) == int(VINDEX_BOT_MAGIC):
            return True
        comment = str(getattr(p, 'comment', '') or '')
        if 'TPS' not in comment:
            return False
        try:
            ticket = int(getattr(p, 'ticket', 0) or 0)
            row = self._store.tps_state_get(ticket) if self._store and hasattr(self._store, 'tps_state_get') else None
            return row is not None
        except Exception:
            return False

    def _close(self, ticket: int, volume: float | None = None) -> bool:
        try:
            pos = next((x for x in self._broker.get_positions() if int(getattr(x,'ticket',0)) == int(ticket)), None)
            if pos is not None and not self._is_bot_owned(pos):
                log_event('tps_exit.skip_foreign_magic', ticket=ticket, magic=getattr(pos,'magic',None))
                return False
            res = self._broker.close_position(int(ticket), volume=volume)
            ok = bool(getattr(res, 'accepted', False))
            log_event('tps_exit.close', ticket=ticket, volume=volume, accepted=ok, error=getattr(res, 'error', ''))
            if ok and self._store and hasattr(self._store, 'tps_slippage_add'):
                try:
                    self._store.tps_slippage_add({'symbol': self._settings.symbol, 'ticket': int(ticket), 'kind': 'exit', 'expected': None, 'actual': None, 'slippage': None, 'details_json': {'volume': volume}})
                except Exception:
                    pass
            return ok
        except Exception as e:
            log_event('tps_exit.close_error', ticket=ticket, error=str(e))
            return False

    def _modify_sl(self, p, state: dict, new_sl: float) -> bool:
        if not self._is_bot_owned(p):
            log_event('tps_exit.skip_foreign_magic_modify', ticket=getattr(p,'ticket',None), magic=getattr(p,'magic',None))
            return False
        direction = Direction(state['direction'])
        old_sl = p.stop_loss
        # never widen
        if old_sl is not None:
            old = float(old_sl)
            if direction == Direction.BUY and new_sl <= old + 1e-9:
                return False
            if direction == Direction.SELL and new_sl >= old - 1e-9:
                return False
        req = OrderRequest(
            symbol=p.symbol, direction=direction, volume=float(p.volume), ticket=int(p.ticket),
            action='modify', stop_loss=float(new_sl),
            take_profit=float(p.take_profit) if p.take_profit is not None else None,
        )
        req = self._normalize_modify(req)
        if req is None:
            return False
        # post-normalize never-widen guard
        if old_sl is not None:
            old = float(old_sl)
            if direction == Direction.BUY and float(req.stop_loss) <= old + 1e-9:
                return False
            if direction == Direction.SELL and float(req.stop_loss) >= old - 1e-9:
                return False
        try:
            res = self._broker.modify_order(req)
            ok = bool(getattr(res, 'accepted', False))
            log_event('tps_exit.modify_sl', ticket=p.ticket, new_sl=req.stop_loss, accepted=ok, error=getattr(res, 'error', ''))
            if ok:
                p.stop_loss = req.stop_loss
            return ok
        except Exception as e:
            log_event('tps_exit.modify_error', ticket=p.ticket, error=str(e))
            return False

    def _total_cost(self, symbol: str, volume: float) -> float:
        """Total cost in price distance (spread + commission converted via tick value + slippage estimate)."""
        try:
            bid, ask = self._tick_bid_ask(symbol)
            spread = max(0.0, ask - bid)
        except Exception:
            spread = 0.0
        commission_price = 0.0
        try:
            cm = self._broker.cost_metrics(symbol)
            commission = float(cm.get('commission', 0.0) or 0.0)  # monetary per lot/side as broker reports
            spec = self._spec(symbol)
            tick_size = float(getattr(spec, 'tick_size', 0.01) or 0.01)
            tick_value = float(getattr(spec, 'tick_value', 0.0) or getattr(spec, 'trade_tick_value', 0.0) or 0.0)
            contract = float(getattr(spec, 'contract_size', 100.0) or 100.0)
            if tick_value > 0 and tick_size > 0:
                # monetary -> price distance: commission / (tick_value/tick_size * volume)
                per_price = (tick_value / tick_size) * max(volume, 1e-9)
                commission_price = commission / per_price if per_price > 0 else 0.0
            elif contract > 0:
                commission_price = commission / (contract * max(volume, 1e-9))
        except Exception:
            pass
        slip = spread * 0.2
        return max(spread + slip + commission_price, 0.0)

    def ensure_state(self, p) -> dict | None:
        ticket = int(getattr(p, 'ticket', 0) or 0)
        if ticket <= 0:
            return None
        st = self._get_state(ticket)
        if st:
            return st
        comment = str(getattr(p, 'comment', '') or '')
        if 'TPS' not in comment:
            return None
        entry = float(getattr(p, 'open_price', 0.0) or 0.0)
        sl = float(getattr(p, 'stop_loss', 0.0) or 0.0)
        vol = float(getattr(p, 'volume', 0.0) or 0.0)
        direction = getattr(p, 'direction', None)
        if entry <= 0 or sl <= 0 or direction is None or vol <= 0:
            return None
        r = abs(entry - sl)
        if r <= 0:
            return None
        total_cost = self._total_cost(getattr(p, 'symbol', self._settings.symbol), vol)
        tp1_dist = max(1.0 * r, 3.0 * total_cost)
        tp1 = entry + tp1_dist if direction == Direction.BUY else entry - tp1_dist
        tp2 = entry + 1.5 * r if direction == Direction.BUY else entry - 1.5 * r
        # entry bar low/high for quick-fail
        entry_bar_low = entry_bar_high = None
        try:
            m1 = self._data_manager.historical(getattr(p, 'symbol', self._settings.symbol), 'M1', 5)
            if m1:
                b = m1[-1]
                entry_bar_low = float(getattr(b, 'low', entry))
                entry_bar_high = float(getattr(b, 'high', entry))
        except Exception:
            pass
        st = {
            'ticket': ticket, 'symbol': getattr(p, 'symbol', self._settings.symbol),
            'direction': direction.value, 'entry': entry, 'initial_sl': sl, 'r': r,
            'tp1': tp1, 'tp2': tp2, 'volume': vol, 'original_volume': vol,
            'tp1_done': 0, 'tp2_done': 0, 'be_done': 0,
            'max_open_profit_r': 0.0, 'bars_since_entry': 0, 'runner_trail': None,
            'details_json': {
                'comment': comment, 'total_cost': total_cost,
                'entry_bar_low': entry_bar_low, 'entry_bar_high': entry_bar_high,
            },
        }
        self._save_state(st)
        return st

    def _profit_r(self, p, state: dict) -> float:
        entry = float(state['entry'])
        r = float(state['r']) or 1e-9
        direction = Direction(state['direction'])
        bid, ask = self._tick_bid_ask(p.symbol)
        if direction == Direction.BUY:
            px = bid if bid > 0 else float(getattr(p, 'current_price', entry) or entry)
            return (px - entry) / r
        px = ask if ask > 0 else float(getattr(p, 'current_price', entry) or entry)
        return (entry - px) / r

    def _be_price(self, state: dict) -> float:
        entry = float(state['entry'])
        r = float(state['r'])
        direction = Direction(state['direction'])
        details = state.get('details_json') or {}
        if isinstance(details, str):
            try:
                import json as _json; details = _json.loads(details)
            except Exception:
                details = {}
        cost = float(details.get('total_cost', 0.0) or 0.0)
        # breakeven + cost, at least small buffer
        buf = max(cost, r * 0.01)
        return entry + buf if direction == Direction.BUY else entry - buf

    def manage(self, on_m1_close: bool = False) -> None:
        try:
            positions = self._broker.get_positions(self._settings.symbol) or []
        except Exception as e:
            log_event('tps_exit.positions_error', error=str(e))
            return
        open_tickets = set()
        for p in positions:
            ticket = int(getattr(p, 'ticket', 0) or 0)
            if ticket <= 0:
                continue
            state = self._get_state(ticket)
            if not _is_tps_position(p, state):
                continue
            open_tickets.add(ticket)
            state = state or self.ensure_state(p)
            if not state:
                continue
            try:
                self._manage_one(p, state, on_m1_close=on_m1_close)
            except Exception as e:
                log_event('tps_exit.manage_one_error', ticket=ticket, error=str(e))
        # cleanup states for closed positions
        try:
            all_states = self._store.tps_state_all_open(self._settings.symbol) if self._store and hasattr(self._store, 'tps_state_all_open') else []
            for st in all_states:
                if int(st['ticket']) not in open_tickets:
                    self._delete_state(int(st['ticket']))
        except Exception:
            pass

    def _volume_split(self, vol: float, spec) -> tuple[float, float, float]:
        min_vol = float(getattr(spec, 'min_volume', 0.01) or 0.01)
        step = float(getattr(spec, 'volume_step', getattr(spec, 'volume_increment', 0.01)) or 0.01)
        return vol, min_vol, step

    def _floor_step(self, v: float, step: float) -> float:
        if step <= 0:
            return v
        return int(v / step + 1e-9) * step

    def _manage_one(self, p, state: dict, on_m1_close: bool) -> None:
        ticket = int(p.ticket)
        direction = Direction(state['direction'])
        entry = float(state['entry'])
        r = float(state['r'])
        sym = p.symbol
        spec = self._spec(sym)
        vol = float(getattr(p, 'volume', state.get('volume', 0.0)) or 0.0)
        state['volume'] = vol
        _v, min_vol, step = self._volume_split(vol, spec)
        profit_r = self._profit_r(p, state)
        state['max_open_profit_r'] = max(float(state.get('max_open_profit_r', 0.0)), profit_r)
        if on_m1_close:
            state['bars_since_entry'] = int(state.get('bars_since_entry', 0)) + 1

        profile = str(getattr(self._settings, 'exit_profile', 'current') or 'current').lower()
        if profile == 'risk_reduce':
            return self._manage_one_risk_reduce(p, state, on_m1_close, direction, entry, r, sym, spec, vol, min_vol, step, profit_r)

        can_split = vol >= (2 * min_vol - 1e-9)
        # indivisible: single TP at 1.2R plus +0.8R BE rule; still honor bar-based safety exits
        if not can_split:
            if profit_r >= 1.2:
                if self._close(ticket):
                    self._delete_state(ticket)
                return
            if profit_r >= 0.8 and not int(state.get('be_done', 0)):
                be = self._be_price(state)
                if self._modify_sl(p, state, be):
                    state['be_done'] = 1
            if on_m1_close:
                details = state.get('details_json') or {}
                if isinstance(details, str):
                    try:
                        import json as _json; details = _json.loads(details)
                    except Exception:
                        details = {}
                details_mode = (details.get('mode') if isinstance(details, dict) else None)
                time_limit = 10 if details_mode == 'RANGE' else 15
                if int(state.get('bars_since_entry', 0)) >= time_limit and float(state.get('max_open_profit_r', 0.0)) < 0.3:
                    if self._close(ticket):
                        self._delete_state(ticket)
                    return
            self._save_state(state)
            return

        # +0.8R breakeven
        if profit_r >= 0.8 and not int(state.get('be_done', 0)):
            be = self._be_price(state)
            if self._modify_sl(p, state, be):
                state['be_done'] = 1

        # TP1: max(1.0R,3*cost) close 50%, SL to BE+cost
        details = state.get('details_json') or {}
        if isinstance(details, str):
            try:
                import json as _json; details = _json.loads(details)
            except Exception:
                details = {}
        total_cost = float(details.get('total_cost', 0.0) or 0.0)
        tp1_dist = max(1.0 * r, 3.0 * total_cost)
        tp1_r = tp1_dist / r if r > 0 else 1.0
        if profit_r >= tp1_r and not int(state.get('tp1_done', 0)):
            orig = float(state.get('original_volume', vol) or vol)
            close_vol = self._floor_step(max(min_vol, orig * 0.5), step)
            rem = round(vol - close_vol, 6)
            if rem >= min_vol - 1e-9 and close_vol >= min_vol - 1e-9:
                if self._close(ticket, volume=close_vol):
                    state['tp1_done'] = 1
                    vol = max(min_vol, rem)
                    state['volume'] = vol
                    p.volume = vol
                    be = self._be_price(state)
                    self._modify_sl(p, state, be)
                    state['be_done'] = 1
                    log_event('tps_exit.tp1', ticket=ticket, close_vol=close_vol, rem=vol)
            else:
                # cannot split cleanly -> indivisible fallback behavior
                if profit_r >= 1.2:
                    if self._close(ticket):
                        self._delete_state(ticket)
                    return

        # TP2: 1.5R for TREND (close 25% original), or range opposite for RANGE (close remaining 50%)
        details_mode_tp2 = (details.get('mode') if isinstance(details, dict) else None)
        tp2_price = float(state.get('tp2', 0.0) or 0.0)
        tp2_hit = False
        if tp2_price > 0:
            if direction == Direction.BUY:
                tp2_hit = profit_r >= ((tp2_price - entry) / r) if r > 0 else profit_r >= 1.5
            else:
                tp2_hit = profit_r >= ((entry - tp2_price) / r) if r > 0 else profit_r >= 1.5
        else:
            tp2_hit = profit_r >= 1.5
        if tp2_hit and int(state.get('tp1_done', 0)) and not int(state.get('tp2_done', 0)):
            orig = float(state.get('original_volume', state.get('volume', vol)) or vol)
            if details_mode_tp2 == 'RANGE':
                close_vol = float(state.get('volume', vol))  # close remaining (50% after TP1)
            else:
                close_vol = self._floor_step(max(min_vol, orig * 0.25), step)
            rem = round(float(state.get('volume', vol)) - close_vol, 6)
            if details_mode_tp2 == 'RANGE' or (rem >= min_vol - 1e-9 and close_vol >= min_vol - 1e-9):
                if self._close(ticket, volume=close_vol if rem > 1e-9 else None):
                    state['tp2_done'] = 1
                    if rem <= 1e-9:
                        self._delete_state(ticket)
                        return
                    state['volume'] = rem
                    p.volume = rem
                    vol = rem
                    log_event('tps_exit.tp2', ticket=ticket, close_vol=close_vol, rem=rem)

        # bar-based rules
        if on_m1_close:
            m1 = []
            try:
                m1 = self._data_manager.historical(sym, 'M1', 40)
            except Exception:
                pass
            if len(m1) >= 3:
                last = m1[-1]
                prev = m1[-2]
                prev2 = m1[-3]
                # quick-fail: within 2 bars of entry, 0.6R against, and entry bar low/high broken
                if int(state.get('bars_since_entry', 0)) <= 2 and profit_r <= -0.6:
                    eb_low = details.get('entry_bar_low')
                    eb_high = details.get('entry_bar_high')
                    broken = False
                    if direction == Direction.BUY and eb_low is not None:
                        broken = float(last.close) < float(eb_low)
                    if direction == Direction.SELL and eb_high is not None:
                        broken = float(last.close) > float(eb_high)
                    if broken:
                        if self._close(ticket):
                            self._delete_state(ticket)
                        return
                # time stop: 15 bars with progress < 0.3R (10 bars for RANGE mode)
                details_mode = (details.get('mode') if isinstance(details, dict) else None)
                time_limit = 10 if details_mode == 'RANGE' else 15
                if int(state.get('bars_since_entry', 0)) >= time_limit and float(state.get('max_open_profit_r', 0.0)) < 0.3:
                    if self._close(ticket):
                        self._delete_state(ticket)
                    return
                # momentum fade after TP1: two consecutive M1 closes against us AND giveback > 50% of max_open_profit_R
                if int(state.get('tp1_done', 0)):
                    maxp = float(state.get('max_open_profit_r', 0.0))
                    if direction == Direction.BUY:
                        two_against = float(last.close) < float(prev.close) and float(prev.close) < float(prev2.close)
                    else:
                        two_against = float(last.close) > float(prev.close) and float(prev.close) > float(prev2.close)
                    if maxp > 0 and two_against and profit_r <= maxp * 0.5:
                        if self._close(ticket):
                            self._delete_state(ticket)
                        return
                # runner exit on M1 close across EMA20 against trade
                if int(state.get('tp1_done', 0)):
                    closes = [c.close for c in m1]
                    e20 = ema(closes, 20)
                    if e20 and e20[-1] is not None:
                        e20v = float(e20[-1])
                        cross_against = (direction == Direction.BUY and float(last.close) < e20v) or \
                                        (direction == Direction.SELL and float(last.close) > e20v)
                        if cross_against:
                            if self._close(ticket):
                                self._delete_state(ticket)
                            return

        # runner trailing after TP1 (skip for RANGE mode - TP2/range opposite managed instead)
        details_mode2 = (details.get('mode') if isinstance(details, dict) else None)
        if int(state.get('tp1_done', 0)) and details_mode2 != 'RANGE':
            try:
                m1 = self._data_manager.historical(sym, 'M1', 60)
                m1c = [c.close for c in m1]; m1h = [c.high for c in m1]; m1l = [c.low for c in m1]
                atrv = atr(m1h, m1l, m1c, 14)
                atr_m1 = float(atrv[-1]) if atrv and atrv[-1] is not None else r
            except Exception:
                atr_m1 = r
            trail_dist = (0.6 * atr_m1) if profit_r >= 2.0 else (1.0 * atr_m1)
            bid, ask = self._tick_bid_ask(sym)
            if direction == Direction.BUY and bid > 0:
                new_sl = bid - trail_dist
                if self._modify_sl(p, state, new_sl):
                    state['runner_trail'] = new_sl
            if direction == Direction.SELL and ask > 0:
                new_sl = ask + trail_dist
                if self._modify_sl(p, state, new_sl):
                    state['runner_trail'] = new_sl

        self._save_state(state)

    def _rr_log(self, code, ticket, **kw):
        try:
            log_event(f'tps_exit.{code.lower()}', ticket=ticket, reason_code=code, **kw)
            if self._store is not None and hasattr(self._store,'decision_ledger_add'):
                # no bar-level dedupe for exit events; just log best-effort
                pass
        except Exception:
            pass

    def _daily_loss_pct(self):
        try:
            acct = self._broker.discover().account
            eq = float(getattr(acct,'equity',0) or 0)
            bal = float(getattr(acct,'balance',eq) or eq)
            if bal<=0: return 0.0
            # rough: use equity drop from balance as proxy; real daily loss tracked elsewhere
            return max(0.0, (bal-eq)/bal*100.0)
        except Exception:
            return 0.0

    def _in_event_window(self, now):
        try:
            # pre-close: last 5 min before 16:55/20:55 UTC windows as simple guard; also 16:55-17:05 rollover
            h=now.hour+now.minute/60.0
            for start,end in [(16+50/60,17+5/60),(20+50/60,21+5/60)]:
                if start-5/60 <= h <= end:
                    return True
            # news window config if present
            nw = Path(getattr(self._settings,'project_root','.'))/'config'/'tps_news_windows.json'
            if nw.exists():
                import json
                wins=json.loads(nw.read_text(encoding='utf-8'))
                for w in wins if isinstance(wins,list) else []:
                    # expect {start_utc:'HH:MM', end_utc:'HH:MM'} or minutes
                    try:
                        sh,sm=map(int,str(w.get('start_utc','00:00')).split(':'))
                        eh,em=map(int,str(w.get('end_utc','00:00')).split(':'))
                        smin=sh*60+sm; emin=eh*60+em; nmin=now.hour*60+now.minute
                        if smin-5 <= nmin <= emin:
                            return True
                    except Exception:
                        pass
        except Exception:
            pass
        return False

    def _manage_one_risk_reduce(self, p, state, on_m1_close, direction, entry, r, sym, spec, vol, min_vol, step, profit_r):
        ticket=int(p.ticket)
        details = state.get('details_json') or {}
        if isinstance(details, str):
            try:
                import json as _json; details=_json.loads(details)
            except Exception:
                details={}
        state['details_json']=details
        now=self._now()
        maxp=float(state.get('max_open_profit_r',0.0))
        be=self._be_price(state)
        can_split = vol >= (2*min_vol - 1e-9)

        # account guard (g): tighten profitable SLs at 50% daily loss limit; never force-close loser
        try:
            daily_limit=float(getattr(self._settings.risk,'max_daily_loss_pct',20.0) or 20.0)
            if daily_limit>0 and self._daily_loss_pct() >= daily_limit*0.5 and profit_r>0:
                target=be
                if self._modify_sl(p,state,target):
                    self._rr_log('ACCOUNT_TIGHTEN', ticket, profit_r=profit_r)
        except Exception as e:
            log_event('tps_exit.account_guard_error', ticket=ticket, error=str(e))

        # event guard (f)
        try:
            if self._in_event_window(now):
                if profit_r>0:
                    if self._modify_sl(p,state,be):
                        self._rr_log('EVENT_TIGHTEN', ticket, profit_r=profit_r)
                if not int(state.get('rr_event_half_done',0)) and not int(state.get('be_done',0)) and can_split:
                    close_vol=self._floor_step(max(min_vol, vol*0.5), step)
                    rem=round(vol-close_vol,6)
                    if rem>=min_vol-1e-9 and close_vol>=min_vol-1e-9:
                        if self._close(ticket, volume=close_vol):
                            vol=rem; p.volume=vol; state['volume']=vol
                            state['rr_event_half_done']=1
                            self._rr_log('EVENT_TIGHTEN', ticket, close_vol=close_vol)
                # if not protected and cannot split, just tighten to BE if profit>0 already handled
        except Exception as e:
            log_event('tps_exit.event_guard_error', ticket=ticket, error=str(e))

        # vol spike (d)
        try:
            atr_entry=float(details.get('atr_m1_entry',0.0) or 0.0)
            if atr_entry<=0:
                try:
                    m1=self._data_manager.historical(sym,'M1',30)
                    m1c=[c.close for c in m1]; m1h=[c.high for c in m1]; m1l=[c.low for c in m1]
                    av=atr(m1h,m1l,m1c,14)
                    atr_entry=float(av[-1]) if av and av[-1] is not None else r
                except Exception:
                    atr_entry=r
                details['atr_m1_entry']=atr_entry
            m1=self._data_manager.historical(sym,'M1',30)
            m1c=[c.close for c in m1]; m1h=[c.high for c in m1]; m1l=[c.low for c in m1]
            av=atr(m1h,m1l,m1c,14)
            atr_now=float(av[-1]) if av and av[-1] is not None else atr_entry
            if atr_entry>0 and atr_now>2.0*atr_entry and not int(state.get('rr_vol_spike_done',0)):
                # tighten to BE or -0.3R whichever is tighter (closer to price / more protective)
                neg03 = entry - 0.3*r if direction==Direction.BUY else entry + 0.3*r
                # tighter = higher for BUY, lower for SELL
                target = max(be,neg03) if direction==Direction.BUY else min(be,neg03)
                if self._modify_sl(p,state,target):
                    self._rr_log('VOL_SPIKE_TIGHTEN', ticket, atr_now=atr_now, atr_entry=atr_entry)
                if profit_r>0 and can_split and not int(state.get('rr_vol_spike_half_done',0)):
                    close_vol=self._floor_step(max(min_vol, vol*0.5), step)
                    rem=round(vol-close_vol,6)
                    if rem>=min_vol-1e-9 and close_vol>=min_vol-1e-9:
                        if self._close(ticket, volume=close_vol):
                            vol=rem; p.volume=vol; state['volume']=vol
                            state['rr_vol_spike_half_done']=1
                            self._rr_log('VOL_SPIKE_TIGHTEN', ticket, close_vol=close_vol)
                state['rr_vol_spike_done']=1
        except Exception as e:
            log_event('tps_exit.vol_spike_error', ticket=ticket, error=str(e))

        # indivisible fallback
        if not can_split:
            if profit_r >= 1.0:
                if self._close(ticket):
                    self._delete_state(ticket)
                return
            # ladder still applies
            self._apply_risk_ladder(p,state,direction,entry,r,be,profit_r)
            if on_m1_close:
                if int(state.get('bars_since_entry',0))>=8 and maxp < 0.3:
                    if self._close(ticket): self._delete_state(ticket); return
            self._save_state(state)
            return

        # ladder (a)
        self._apply_risk_ladder(p,state,direction,entry,r,be,profit_r)

        # partials (b)
        if profit_r >= 0.8 and not int(state.get('rr_partial1_done',0)):
            orig=float(state.get('original_volume',vol) or vol)
            close_vol=self._floor_step(max(min_vol, orig*0.4), step)
            rem=round(vol-close_vol,6)
            if rem>=min_vol-1e-9 and close_vol>=min_vol-1e-9 and self._close(ticket,volume=close_vol):
                vol=rem; p.volume=vol; state['volume']=vol
                state['rr_partial1_done']=1
                self._rr_log('PARTIAL_1', ticket, close_vol=close_vol, rem=vol)
        if profit_r >= 1.5 and int(state.get('rr_partial1_done',0)) and not int(state.get('rr_partial2_done',0)):
            orig=float(state.get('original_volume',state.get('volume',vol)) or vol)
            close_vol=self._floor_step(max(min_vol, orig*0.3), step)
            rem=round(vol-close_vol,6)
            if rem>=min_vol-1e-9 and close_vol>=min_vol-1e-9 and self._close(ticket,volume=close_vol):
                vol=rem; p.volume=vol; state['volume']=vol
                state['rr_partial2_done']=1
                self._rr_log('PARTIAL_2', ticket, close_vol=close_vol, rem=vol)
            elif rem < min_vol-1e-9 and close_vol>=min_vol-1e-9:
                # close remainder
                if self._close(ticket):
                    self._rr_log('PARTIAL_2', ticket, close_vol=vol, rem=0)
                    self._delete_state(ticket); return

        # giveback guard (e)
        if maxp >= 1.0 and profit_r <= maxp * 0.6 and vol>0:
            if self._close(ticket):
                self._rr_log('GIVEBACK_EXIT', ticket, maxp=maxp, profit_r=profit_r)
                self._delete_state(ticket); return

        # stall (c) - on close bars
        if on_m1_close:
            if maxp < 0.3 and int(state.get('bars_since_entry',0)) >= 8:
                if self._close(ticket):
                    self._rr_log('STALL_EXIT', ticket, bars=state.get('bars_since_entry'))
                    self._delete_state(ticket); return

        # runner trail after 1.5R lock / partial1 done
        if profit_r >= 1.5 or int(state.get('rr_partial2_done',0)):
            try:
                m1=self._data_manager.historical(sym,'M1',60)
                m1c=[c.close for c in m1]; m1h=[c.high for c in m1]; m1l=[c.low for c in m1]
                av=atr(m1h,m1l,m1c,14)
                atr_m1=float(av[-1]) if av and av[-1] is not None else r
            except Exception:
                atr_m1=r
            trail_dist=0.8*atr_m1
            bid,ask=self._tick_bid_ask(sym)
            if direction==Direction.BUY and bid>0:
                self._modify_sl(p,state,bid-trail_dist)
            if direction==Direction.SELL and ask>0:
                self._modify_sl(p,state,ask+trail_dist)

        self._save_state(state)

    def _apply_risk_ladder(self,p,state,direction,entry,r,be,profit_r):
        ticket=int(p.ticket)
        steps=[(0.4, entry-0.5*r if direction==Direction.BUY else entry+0.5*r, '0.4'),
               (0.6, be, '0.6'),
               (1.0, entry+0.3*r if direction==Direction.BUY else entry-0.3*r, '1.0'),
               (1.5, entry+0.8*r if direction==Direction.BUY else entry-0.8*r, '1.5')]
        for thr, target, name in steps:
            key=f'rr_ladder_{name.replace(".","_")}'
            if profit_r>=thr and not int(state.get(key,0)):
                if self._modify_sl(p,state,target):
                    state[key]=1
                    self._rr_log('LADDER_STEP', ticket, step=name, target=target, profit_r=profit_r)
