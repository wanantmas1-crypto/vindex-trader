from __future__ import annotations
import json, sqlite3, threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


class VEIStore:
    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        self._lock = threading.Lock()
        self._ensure()

    def _connect(self):
        con = sqlite3.connect(self.db_path, timeout=30, isolation_level=None)
        con.row_factory = sqlite3.Row
        return con

    def _ensure(self) -> None:
        with self._lock:
            con = self._connect()
            try:
                con.execute("""CREATE TABLE IF NOT EXISTS vei_decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    decision_id TEXT NOT NULL UNIQUE,
                    setup_id TEXT,
                    strategy TEXT,
                    symbol TEXT,
                    direction TEXT,
                    decision TEXT,
                    decision_timestamp TEXT,
                    setup_quality_score REAL,
                    calibrated_probability REAL,
                    execution_affordable INTEGER,
                    data_reliability TEXT,
                    shadow_mode INTEGER DEFAULT 1,
                    payload_json TEXT,
                    created_at_utc TEXT
                )""")
                con.execute("""CREATE TABLE IF NOT EXISTS options_snapshots (
                    id TEXT PRIMARY KEY,
                    fetched_at_utc TEXT,
                    underlying TEXT,
                    feed TEXT,
                    provider TEXT,
                    data_classification TEXT,
                    contracts_count INTEGER,
                    with_greeks INTEGER,
                    payload_json TEXT
                )""")
                con.execute("""CREATE INDEX IF NOT EXISTS idx_options_snapshots_time ON options_snapshots(fetched_at_utc)""")
                con.execute("""CREATE TABLE IF NOT EXISTS vei_shadow_decision_ledger (
                    ledger_id TEXT PRIMARY KEY,
                    evaluation_id TEXT,
                    candidate_id TEXT,
                    evaluation_ts_utc TEXT,
                    symbol TEXT,
                    market_data_source TEXT,
                    market_data_ts TEXT,
                    data_age_seconds REAL,
                    vidollar_decision_json TEXT,
                    selector_decision_json TEXT,
                    orchestrator_decision_json TEXT,
                    unified_decision_json TEXT,
                    entry_hypotheses_json TEXT,
                    mtf_context_json TEXT,
                    signal_quality_json TEXT,
                    financial_executability_json TEXT,
                    stop_validation_json TEXT,
                    tp_candidates_json TEXT,
                    costs_json TEXT,
                    net_rr_json TEXT,
                    conflicts_json TEXT,
                    rejection_wait_json TEXT,
                    missing_data_json TEXT,
                    differences_json TEXT,
                    component_versions_json TEXT,
                    created_at_utc TEXT
                )""")
                # additive migration for existing DBs
                try:
                    cols = [r[1] for r in con.execute("PRAGMA table_info(vei_shadow_decision_ledger)").fetchall()]
                    if 'evaluation_id' not in cols:
                        con.execute("ALTER TABLE vei_shadow_decision_ledger ADD COLUMN evaluation_id TEXT")
                except Exception:
                    pass
                con.execute("""CREATE INDEX IF NOT EXISTS idx_vei_shadow_ledger_ts ON vei_shadow_decision_ledger(evaluation_ts_utc)""")
                con.execute("""CREATE INDEX IF NOT EXISTS idx_vei_shadow_ledger_candidate ON vei_shadow_decision_ledger(candidate_id)""")
                con.execute("""CREATE INDEX IF NOT EXISTS idx_vei_shadow_ledger_eval ON vei_shadow_decision_ledger(evaluation_id)""")
                con.execute("""CREATE TABLE IF NOT EXISTS vei_shadow_outcomes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    decision_id TEXT NOT NULL,
                    setup_id TEXT,
                    symbol TEXT,
                    direction TEXT,
                    evaluated_at_utc TEXT,
                    entry_reached INTEGER,
                    invalidation_reached INTEGER,
                    tp1_reached INTEGER,
                    tp2_reached INTEGER,
                    tp3_reached INTEGER,
                    mfe_price REAL,
                    mae_price REAL,
                    mfe_r REAL,
                    mae_r REAL,
                    expired_first INTEGER,
                    hypothetical INTEGER DEFAULT 1,
                    payload_json TEXT,
                    created_at_utc TEXT,
                    UNIQUE(decision_id, evaluated_at_utc)
                )""")
                con.execute("CREATE INDEX IF NOT EXISTS idx_vei_decisions_ts ON vei_decisions(decision_timestamp)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_vei_decisions_setup ON vei_decisions(setup_id)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_vei_outcomes_decision ON vei_shadow_outcomes(decision_id)")
            finally:
                con.close()

    def save_decision(self, decision: dict) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            con = self._connect()
            try:
                con.execute("""INSERT OR REPLACE INTO vei_decisions
                    (decision_id, setup_id, strategy, symbol, direction, decision, decision_timestamp,
                     setup_quality_score, calibrated_probability, execution_affordable, data_reliability, shadow_mode, payload_json, created_at_utc)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        decision.get('decision_id'), decision.get('setup_id'), decision.get('strategy'),
                        decision.get('symbol'), decision.get('direction'), decision.get('decision'), decision.get('decision_timestamp'),
                        decision.get('setup_quality_score'), decision.get('calibrated_probability'),
                        1 if decision.get('execution_affordable') is True else (0 if decision.get('execution_affordable') is False else None),
                        decision.get('data_reliability'), 1 if decision.get('shadow_mode', True) else 0,
                        json.dumps(decision, default=str), now,
                    ))
            finally:
                con.close()

    def list_decisions(self, limit: int = 50) -> list[dict]:
        with self._lock:
            con = self._connect()
            try:
                rows = con.execute("SELECT payload_json FROM vei_decisions ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
                out = []
                for r in rows:
                    try:
                        out.append(json.loads(r['payload_json']))
                    except Exception:
                        pass
                return out
            finally:
                con.close()

    def save_shadow_outcome(self, outcome: dict) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            con = self._connect()
            try:
                con.execute("""INSERT OR REPLACE INTO vei_shadow_outcomes
                    (decision_id, setup_id, symbol, direction, evaluated_at_utc, entry_reached, invalidation_reached,
                     tp1_reached, tp2_reached, tp3_reached, mfe_price, mae_price, mfe_r, mae_r, expired_first, hypothetical, payload_json, created_at_utc)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        outcome.get('decision_id'), outcome.get('setup_id'), outcome.get('symbol'), outcome.get('direction'),
                        outcome.get('evaluated_at_utc'), outcome.get('entry_reached'), outcome.get('invalidation_reached'),
                        outcome.get('tp1_reached'), outcome.get('tp2_reached'), outcome.get('tp3_reached'),
                        outcome.get('mfe_price'), outcome.get('mae_price'), outcome.get('mfe_r'), outcome.get('mae_r'),
                        outcome.get('expired_first'), 1 if outcome.get('hypothetical', True) else 0,
                        json.dumps(outcome, default=str), now,
                    ))
            finally:
                con.close()

    def list_outcomes(self, limit: int = 100) -> list[dict]:
        with self._lock:
            con = self._connect()
            try:
                rows = con.execute("SELECT payload_json FROM vei_shadow_outcomes ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
                out = []
                for r in rows:
                    try: out.append(json.loads(r['payload_json']))
                    except Exception: pass
                return out
            finally:
                con.close()

    def save_options_snapshot(self, summary: dict) -> str:
        import uuid, hashlib
        fetched = summary.get('fetched_at') or datetime.now(timezone.utc).isoformat()
        key_src = json.dumps({'provider':summary.get('provider','alpaca'),'underlying':summary.get('underlying'),'feed':summary.get('feed'),'fetched_at':fetched,'total':summary.get('total_contracts')}, sort_keys=True)
        snap_id = hashlib.sha256(key_src.encode('utf-8')).hexdigest()[:24]
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            con = self._connect()
            try:
                con.execute(
                    """INSERT OR REPLACE INTO options_snapshots
                    (id,fetched_at_utc,underlying,feed,provider,data_classification,contracts_count,with_greeks,payload_json)
                    VALUES(?,?,?,?,?,?,?,?,?)""",
                    (
                        snap_id,
                        fetched,
                        summary.get('underlying','GLD'),
                        summary.get('feed','indicative'),
                        summary.get('provider','alpaca'),
                        summary.get('proxy_label','GLD_OPTIONS_PROXY'),
                        int(summary.get('total_contracts') or 0),
                        int(summary.get('with_greeks') or 0),
                        json.dumps({**summary,'stored_at_utc':now,'snapshot_id':snap_id}, default=str),
                    ),
                )
            finally:
                con.close()
        return snap_id

    def latest_options_snapshot(self, *, as_of_utc: str | None = None, provider: str | None = None, underlying: str | None = None, feed: str | None = None, max_age_seconds: int | None = None) -> dict | None:
        q = "SELECT * FROM options_snapshots WHERE 1=1"
        args = []
        if as_of_utc:
            q += " AND fetched_at_utc <= ?"
            args.append(as_of_utc)
        if provider:
            q += " AND provider = ?"
            args.append(provider)
        if underlying:
            q += " AND underlying = ?"
            args.append(underlying)
        if feed:
            q += " AND feed = ?"
            args.append(feed)
        q += " ORDER BY fetched_at_utc DESC LIMIT 1"
        with self._lock:
            con = self._connect()
            try:
                row = con.execute(q, tuple(args)).fetchone()
            finally:
                con.close()
        if not row:
            return None
        d = dict(row)
        try:
            d['payload'] = json.loads(d.get('payload_json') or '{}')
        except Exception:
            d['payload'] = None
        # max age relative to as_of or now
        if max_age_seconds is not None:
            try:
                ref = datetime.fromisoformat(str(as_of_utc).replace('Z','+00:00')) if as_of_utc else datetime.now(timezone.utc)
                ft = datetime.fromisoformat(str(d.get('fetched_at_utc')).replace('Z','+00:00'))
                if (ref - ft).total_seconds() > max_age_seconds:
                    return None
            except Exception:
                pass
        return d

    def list_options_snapshots(self, *, limit: int = 50, provider: str | None = None, underlying: str | None = None) -> list[dict]:
        q = "SELECT id,fetched_at_utc,underlying,feed,provider,data_classification,contracts_count,with_greeks FROM options_snapshots WHERE 1=1"
        args=[]
        if provider:
            q += " AND provider=?"; args.append(provider)
        if underlying:
            q += " AND underlying=?"; args.append(underlying)
        q += " ORDER BY fetched_at_utc DESC LIMIT ?"; args.append(int(limit))
        with self._lock:
            con = self._connect()
            try:
                rows = con.execute(q, tuple(args)).fetchall()
            finally:
                con.close()
        return [dict(r) for r in rows]

    def save_shadow_ledger_entry(self, entry: dict) -> str:
        import uuid
        evaluation_id = str(entry.get('evaluation_id') or uuid.uuid4())
        # ledger_id defaults to evaluation_id so distinct evaluations never overwrite each other
        ledger_id = str(entry.get('ledger_id') or evaluation_id)
        now = datetime.now(timezone.utc).isoformat()
        def j(v):
            try: return json.dumps(v, default=str)
            except Exception: return json.dumps({'_unserializable': str(v)[:500]})
        with self._lock:
            con = self._connect()
            try:
                con.execute("""INSERT OR REPLACE INTO vei_shadow_decision_ledger
                    (ledger_id,evaluation_id,candidate_id,evaluation_ts_utc,symbol,market_data_source,market_data_ts,data_age_seconds,
                     vidollar_decision_json,selector_decision_json,orchestrator_decision_json,unified_decision_json,
                     entry_hypotheses_json,mtf_context_json,signal_quality_json,financial_executability_json,stop_validation_json,
                     tp_candidates_json,costs_json,net_rr_json,conflicts_json,rejection_wait_json,missing_data_json,differences_json,component_versions_json,created_at_utc)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        ledger_id,
                        evaluation_id,
                        entry.get('candidate_id'),
                        entry.get('evaluation_ts_utc') or now,
                        entry.get('symbol','XAUUSD'),
                        entry.get('market_data_source'),
                        entry.get('market_data_ts'),
                        entry.get('data_age_seconds'),
                        j(entry.get('vidollar_decision')),
                        j(entry.get('selector_decision')),
                        j(entry.get('orchestrator_decision')),
                        j(entry.get('unified_decision')),
                        j(entry.get('entry_hypotheses')),
                        j(entry.get('mtf_context')),
                        j(entry.get('signal_quality')),
                        j(entry.get('financial_executability')),
                        j(entry.get('stop_validation')),
                        j(entry.get('tp_candidates')),
                        j(entry.get('costs')),
                        j(entry.get('net_rr')),
                        j(entry.get('conflicts')),
                        j(entry.get('rejection_wait')),
                        j(entry.get('missing_data')),
                        j(entry.get('differences')),
                        j(entry.get('component_versions')),
                        now,
                    ))
            finally:
                con.close()
        return ledger_id

    def list_shadow_ledger(self, limit: int = 50, *, offset: int = 0, symbol: str | None = None, candidate_id: str | None = None, evaluation_id: str | None = None) -> list[dict]:
        q = "SELECT * FROM vei_shadow_decision_ledger WHERE 1=1"
        args = []
        if symbol:
            q += " AND symbol = ?"; args.append(symbol)
        if candidate_id:
            q += " AND candidate_id = ?"; args.append(candidate_id)
        if evaluation_id:
            q += " AND evaluation_id = ?"; args.append(evaluation_id)
        q += " ORDER BY evaluation_ts_utc DESC, ledger_id DESC LIMIT ? OFFSET ?"
        args.extend([int(limit), int(offset)])
        with self._lock:
            con = self._connect()
            try:
                rows = con.execute(q, tuple(args)).fetchall()
            finally:
                con.close()
        out = []
        for row in rows:
            d = dict(row)
            for k in list(d.keys()):
                if k.endswith('_json') and isinstance(d.get(k), str):
                    try: d[k[:-5]] = json.loads(d[k])
                    except Exception: d[k[:-5]] = {'_parse_error': True}
            out.append(d)
        return out

    def summary(self) -> dict:
        with self._lock:
            con = self._connect()
            try:
                rows = con.execute("SELECT decision, COUNT(*) c FROM vei_decisions GROUP BY decision").fetchall()
                by = {r['decision']: int(r['c']) for r in rows}
                total = sum(by.values())
                out_n = con.execute("SELECT COUNT(*) c FROM vei_shadow_outcomes").fetchone()['c']
                return {'total_decisions': total, 'by_decision': by, 'shadow_outcomes': int(out_n)}
            finally:
                con.close()
