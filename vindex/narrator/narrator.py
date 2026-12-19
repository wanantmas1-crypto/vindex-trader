from __future__ import annotations
import json, os, re, sqlite3, threading, time, queue
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]
LOCALE_PATH = ROOT / 'vindex' / 'narrator' / 'narrator_locale_en.json'

REASON_CODES = [
    'NO_BIAS','NO_TRIGGER','SPREAD_SPIKE','COST_TOO_HIGH','DEAD_MARKET','NEWS_WINDOW','PRE_CLOSE','DATA_STALE',
    'MAX_POSITIONS','DAILY_LOSS','MIN_LOT_EXCEEDS_RISK','STOP_LEVEL_RISK','BROKER_REJECT','EXECUTED','RANGE_TOO_SMALL','MODE_COOLDOWN'
]
EXIT_TYPES = ['TP1','TP2','SL','SL_AMBIGUOUS','QUICK_FAIL','TIME_STOP','MOMENTUM_FADE','EMA_CROSS','TRAIL','MANAGED_EXIT','EOD']

_instance: Optional['Narrator'] = None
_lock = threading.Lock()


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _safe_num(v, digits=2):
    try:
        if v is None: return 'unknown'
        if isinstance(v, float) and (v != v): return 'unknown'
        return f"{float(v):.{digits}f}"
    except Exception:
        return 'unknown'


class Narrator:
    def __init__(self, db_path: str | Path | None = None, locale_path: str | Path | None = None):
        self.db_path = str(db_path or (ROOT / 'narrator.db'))
        self.locale_path = Path(locale_path or LOCALE_PATH)
        self.locale = self._load_locale()
        self._q: queue.Queue = queue.Queue(maxsize=2000)
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._last_msg: Optional[dict] = None
        self._repeat_count = 0
        self._pending_actions: dict[str, dict] = {}
        self._init_db()
        self.start()

    def _load_locale(self) -> dict:
        try:
            return json.loads(self.locale_path.read_text(encoding='utf-8'))
        except Exception:
            return {'reasons': {}, 'exits': {}, 'events': {}, 'glossary': {}}

    def _conn(self):
        c = sqlite3.connect(self.db_path, check_same_thread=False)
        c.row_factory = sqlite3.Row
        return c

    def _init_db(self):
        with self._conn() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS narrator_feed (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                time TEXT NOT NULL,
                level TEXT NOT NULL,
                category TEXT NOT NULL,
                text TEXT NOT NULL,
                ticket INTEGER,
                data_json TEXT
            )''')
            c.execute('CREATE INDEX IF NOT EXISTS idx_nf_time ON narrator_feed(time)')
            c.commit()

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._worker, daemon=True, name='narrator')
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _worker(self):
        while not self._stop.is_set():
            try:
                item = self._q.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self._write(item)
            except Exception:
                pass

    def _write(self, item: dict):
        text = str(item.get('text', '') or '')
        level = str(item.get('level', 'INFO'))
        category = str(item.get('category', 'general'))
        ticket = item.get('ticket')
        data_json = json.dumps(item.get('data') or {}, default=str)
        # collapsing repeated identical non-DANGER messages
        if level != 'DANGER' and self._last_msg and self._last_msg.get('text') == text and self._last_msg.get('category') == category:
            self._repeat_count += 1
            with self._conn() as c:
                c.execute('UPDATE narrator_feed SET text=?, data_json=? WHERE id=?', (
                    f"Still waiting ({self._repeat_count} checks). Last update: {text}",
                    data_json, self._last_msg['id']
                ))
                c.commit()
            return
        # flush previous repeat count? keep last as-is
        self._repeat_count = 1
        with self._conn() as c:
            cur = c.execute('INSERT INTO narrator_feed (time,level,category,text,ticket,data_json) VALUES (?,?,?,?,?,?)',
                            (_now_iso(), level, category, text, ticket, data_json))
            c.commit()
            self._last_msg = {'id': cur.lastrowid, 'text': text, 'category': category}

    def emit(self, level: str, category: str, text: str, ticket=None, data=None):
        try:
            # never let narrator crash caller
            if not text or not isinstance(text, str):
                return
            # strip unfilled placeholders
            if '{' in text and '}' in text:
                text = re.sub(r'\{[^}]+\}', 'unknown', text)
            if 'None' in text or 'nan' in text.lower():
                text = text.replace('None', 'unknown').replace('nan', 'unknown').replace('NaN', 'unknown')
            self._q.put_nowait({'level': level, 'category': category, 'text': text, 'ticket': ticket, 'data': data or {}})
        except Exception:
            pass

    def reason_text(self, code: str, detail: str = '') -> str:
        base = (code or '').split(':')[0]
        tpl = self.locale.get('reasons', {}).get(base)
        if not tpl:
            tpl = self.locale.get('reasons', {}).get('BROKER_REJECT') if base.startswith('BROKER_REJECT') else 'I skipped this check for a safety reason.'
        txt = tpl.replace('{detail}', detail or (code.split(':',1)[1] if ':' in code else 'unknown'))
        return txt

    def exit_text(self, exit_type: str, **kw) -> str:
        tpl = self.locale.get('exits', {}).get(exit_type, 'The trade was closed.')
        txt = tpl
        for k,v in kw.items():
            txt = txt.replace('{'+k+'}', str(v))
        if '{' in txt and '}' in txt:
            txt = re.sub(r'\{[^}]+\}', 'unknown', txt)
        return txt

    def feed(self, since: str | None = None, level: str | None = None, limit: int = 200) -> list[dict]:
        q = 'SELECT id,time,level,category,text,ticket,data_json FROM narrator_feed'
        where=[]; args=[]
        if since:
            where.append('time>=?'); args.append(since)
        if level:
            where.append('level=?'); args.append(level)
        if where: q += ' WHERE ' + ' AND '.join(where)
        q += ' ORDER BY id DESC LIMIT ?'; args.append(max(1,min(limit,1000)))
        with self._conn() as c:
            rows = c.execute(q, args).fetchall()
        return [dict(r) for r in reversed(rows)]

    def summary(self, period: str = 'today') -> dict:
        since = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0).isoformat() if period=='today' else (datetime.now(timezone.utc)-timedelta(days=7)).isoformat()
        with self._conn() as c:
            rows = c.execute('SELECT level,category,COUNT(*) c FROM narrator_feed WHERE time>=? GROUP BY level,category', (since,)).fetchall()
        return {'period': period, 'since': since, 'counts': [dict(r) for r in rows]}

    # --- chat ---
    def chat(self, message: str, context: dict | None = None) -> dict:
        msg = (message or '').strip()
        low = msg.lower()
        ctx = context or {}
        data_used = {}
        # forbidden
        forbidden = ['go live','live trading','enable live','remove stop','disable sl','disable stop','change risk','change symbol','edit strategy','set risk','increase risk','remove stop loss']
        if any(f in low for f in forbidden):
            self.emit('WARNING','chat','User asked for a forbidden safety change via chat; request refused.', data={'message':msg})
            return {'reply': "I can't change safety settings from chat. They are locked to protect your account.", 'data_used': {'forbidden': True}}
        # safe actions
        if low.startswith('confirm '):
            return self._confirm_action(low.split(None,1)[1].strip(), ctx)
        if low in ('pause','pause bot','stop new entries'):
            return self._request_action('pause', {}, ctx)
        if low in ('resume','resume bot','start bot'):
            return self._request_action('resume', {}, ctx)
        m = re.match(r'close trade #?(\d+)', low)
        if m:
            return self._request_action('close_trade', {'ticket': int(m.group(1))}, ctx)
        if low in ('close all trades','close all'):
            return self._request_action('close_all', {}, ctx)

        if any(k in low for k in ['what are you doing','what are you doing now','status now','what now']):
            return self._ans_status(ctx)
        if any(k in low for k in ["why didn't you trade","why no trade","no trade in the last hour","why not trading"]):
            return self._ans_why_no_trade(ctx)
        if any(k in low for k in ['open trades','show open trades','positions']):
            return self._ans_open_trades(ctx)
        if any(k in low for k in ['how am i doing','today','this week','profit','performance']):
            return self._ans_performance(ctx, period='week' if 'week' in low else 'today')
        m = re.match(r'.*(why did you (take|close) trade #?(\d+)).*', low)
        if m:
            return self._ans_trade_reason(int(m.group(3)), m.group(2), ctx)
        if low.startswith('explain '):
            term = low.replace('explain ','').strip()
            return self._ans_explain(term)
        if any(k in low for k in ['how much can i lose','daily loss','loss budget','risk left']):
            return self._ans_risk(ctx)
        if any(k in low for k in ['is it safe','is it live','demo','live?']):
            return self._ans_safety(ctx)
        if any(k in low for k in ["what's the strategy","strategy","how does it work"]):
            reply = ("Trend Pullback Scalp (simple): 1) I check the 5-minute chart to see if gold is going up or down. "
                     "2) I wait for a small pullback on the 1-minute chart. 3) If price bounces back in trend direction, I enter. "
                     "4) I always set a safety exit (stop loss) and profit targets. 5) I skip trades when cost is high, data is bad, or risk limits are reached.")
            return {'reply': reply, 'data_used': {'strategy': 'trend_pullback_scalp'}}
        if any(k in low for k in ['healthy','health','bot healthy']):
            return self._ans_health(ctx)
        return {'reply': "I can answer about: what I'm doing, why no trade, open trades, results, risk, strategy, or explain a term. Try: 'What are you doing now?', 'Why no trade?', 'Show open trades', 'How am I doing today?'", 'data_used': {'help': True}}

    def _request_action(self, action: str, params: dict, ctx: dict) -> dict:
        token = str(int(time.time()*1000))
        self._pending_actions[token] = {'action': action, 'params': params, 'time': _now_iso()}
        desc = {'pause':'pause new entries (open trades will still be managed)','resume':'resume the bot','close_trade':f"close trade #{params.get('ticket')}",'close_all':'close all open trades'}.get(action, action)
        return {'reply': f"I can {desc}. Please press Confirm to continue. (confirm {token})", 'data_used': {'action': action, 'params': params, 'confirm_token': token, 'requires_confirmation': True}}

    def _confirm_action(self, token: str, ctx: dict) -> dict:
        act = self._pending_actions.pop(token, None)
        if not act:
            return {'reply': 'I could not find that confirmation request. Please ask again.', 'data_used': {'confirmed': False}}
        # execute via callbacks in context
        cb = (ctx or {}).get('action_callback')
        if not callable(cb):
            self.emit('WARNING','chat',f"Action {act['action']} confirmed but no action callback available.", data=act)
            return {'reply': f"Action {act['action']} was confirmed, but I cannot execute it in this context.", 'data_used': {'confirmed': True, 'executed': False, 'action': act}}
        try:
            result = cb(act['action'], act['params'])
            self.emit('INFO','chat',f"User confirmed action {act['action']}. Result: {result}", data={'action':act,'result':str(result)})
            return {'reply': f"Done: {result}", 'data_used': {'confirmed': True, 'executed': True, 'action': act, 'result': str(result)}}
        except Exception as e:
            self.emit('WARNING','chat',f"Action {act['action']} failed: {e}", data={'action':act,'error':str(e)})
            return {'reply': f"I tried but got an error: {e}", 'data_used': {'confirmed': True, 'executed': False, 'error': str(e)}}

    def _ans_status(self, ctx):
        d = ctx.get('status') or {}
        state = d.get('state','unknown')
        reason = d.get('reason','no recent reason available')
        return {'reply': f"Current state: {state}. {reason}", 'data_used': d}

    def _ans_why_no_trade(self, ctx):
        counts = (ctx.get('ledger_summary') or {}).get('counts') or {}
        if not counts:
            return {'reply': "I don't have enough recent decision data yet.", 'data_used': {}}
        top = sorted(counts.items(), key=lambda kv: -kv[1])[:5]
        parts = [f"{self.reason_text(k)} ({v} times)" for k,v in top]
        return {'reply': "In recent checks, here's why I didn't trade: " + ' '.join(parts), 'data_used': {'counts': counts}}

    def _ans_open_trades(self, ctx):
        pos = ctx.get('positions') or []
        if not pos:
            return {'reply': "No open trades right now.", 'data_used': {'count': 0}}
        lines=[]
        for p in pos[:10]:
            lines.append(f"{p.get('direction')} {p.get('symbol')} ticket {p.get('ticket')} entry {_safe_num(p.get('open_price'))} P/L ${_safe_num(p.get('profit'))} safety exit {_safe_num(p.get('stop_loss'))} target {_safe_num(p.get('take_profit'))}.")
        return {'reply': ' '.join(lines), 'data_used': {'count': len(pos), 'positions': pos[:10]}}

    def _ans_performance(self, ctx, period='today'):
        p = ctx.get('performance') or {}
        if not p:
            return {'reply': "I don't have performance data yet.", 'data_used': {}}
        reply = f"{period.title()}: {p.get('trades',0)} trades, {p.get('wins',0)} wins, {p.get('losses',0)} losses, profit ${_safe_num(p.get('profit_usd',0))}. Expectancy {_safe_num(p.get('expectancy_r',0),3)}R per trade."
        return {'reply': reply, 'data_used': p}

    def _ans_trade_reason(self, ticket: int, action: str, ctx):
        t = (ctx.get('trade_lookup') or {}).get(int(ticket))
        if not t:
            return {'reply': f"I don't have stored details for trade #{ticket} yet.", 'data_used': {'ticket': ticket}}
        return {'reply': f"Trade #{ticket}: {t}", 'data_used': {'ticket': ticket, 'trade': t}}

    def _ans_explain(self, term: str):
        g = self.locale.get('glossary', {})
        k = term.lower().strip()
        if k in g: return {'reply': g[k], 'data_used': {'term': k}}
        for key,val in g.items():
            if key in k or k in key:
                return {'reply': val, 'data_used': {'term': key}}
        return {'reply': "I can explain: spread, stop loss, R, breakeven, partial close, trend, pullback, ATR, expectancy, drawdown, slippage.", 'data_used': {'term': term}}

    def _ans_risk(self, ctx):
        r = ctx.get('risk') or {}
        if not r:
            return {'reply': "I don't have risk data yet.", 'data_used': {}}
        return {'reply': f"Remaining daily loss budget: ${_safe_num(r.get('remaining_daily_loss_usd'))}. Open risk: ${_safe_num(r.get('open_risk_usd'))}.", 'data_used': r}

    def _ans_safety(self, ctx):
        s = ctx.get('safety') or {}
        mode = s.get('mode','DEMO')
        live = s.get('live_authorized', False)
        health = s.get('health','unknown')
        return {'reply': f"Mode is {mode}. Live trading authorized: {'yes' if live else 'no'}. Safety checks are active. Health: {health}.", 'data_used': s}

    def _ans_health(self, ctx):
        h = ctx.get('health') or {}
        if not h: return {'reply': "I don't have health data yet.", 'data_used': {}}
        return {'reply': f"Data feed: {h.get('data','unknown')}. Broker: {h.get('broker','unknown')}. Loop: {h.get('loop','unknown')}. Last tick age: {h.get('last_tick_age_s','unknown')} seconds.", 'data_used': h}


def init_narrator(**kwargs) -> Narrator:
    global _instance
    with _lock:
        if _instance is None:
            _instance = Narrator(**kwargs)
        return _instance


def get_narrator() -> Optional[Narrator]:
    return _instance
