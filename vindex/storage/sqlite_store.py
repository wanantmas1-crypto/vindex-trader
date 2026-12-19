"""Persistent SQLite store (Milestones 6, 9, 11).

Machine-readable records behind the readable VINDEX_*.md memory documents:
learning records, trade journal, decision history, system health,
experiments. All records include timestamps and structured fields (Section 15).
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from vindex.models import TradeRecord

if TYPE_CHECKING:  # Avoid a runtime import cycle: storage -> learning -> storage.
    from vindex.learning.records import LearningRecord


class SQLiteStore:
    """Thread-safe SQLite store for VINDEX records (Section 15)."""

    SCHEMA = """
CREATE TABLE IF NOT EXISTS learning_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id TEXT UNIQUE NOT NULL,
    timestamp TEXT NOT NULL,
    source TEXT NOT NULL,
    instrument TEXT NOT NULL,
    broker TEXT,
    market_regime TEXT,
    strategy TEXT,
    observation TEXT NOT NULL,
    outcome TEXT,
    confidence REAL,
    data_quality TEXT,
    evidence TEXT,
    details_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_lr_source ON learning_records(source);
CREATE INDEX IF NOT EXISTS idx_lr_instrument ON learning_records(instrument);

CREATE TABLE IF NOT EXISTS trade_journal (
    ticket INTEGER PRIMARY KEY,
    symbol TEXT NOT NULL,
    direction TEXT NOT NULL,
    volume REAL NOT NULL,
    entry_price REAL NOT NULL,
    exit_price REAL,
    exit_time TEXT,
    gross_profit REAL,
    cost REAL DEFAULT 0,
    net_profit REAL,
    strategy_id TEXT,
    regime TEXT,
    risk_usd REAL,
    idempotency_key TEXT,
    broker TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS decision_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    decision TEXT NOT NULL,
    regime TEXT,
    instrument TEXT,
    strategy TEXT,
    confidence REAL,
    evidence TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS system_health (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    component TEXT NOT NULL,
    status TEXT NOT NULL,
    details TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS experiments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    experiment_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    target TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'proposed',
    variant TEXT,
    backtest_metrics TEXT,
    notes TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS session_memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_date TEXT NOT NULL,
    session_name TEXT NOT NULL,
    symbol TEXT NOT NULL DEFAULT 'XAUUSD',
    open_time_utc TEXT,
    close_time_utc TEXT,
    open_price REAL,
    close_price REAL,
    high_price REAL,
    low_price REAL,
    range_size REAL,
    atr REAL,
    realized_volatility REAL,
    avg_candle_range REAL,
    spread_mean REAL,
    spread_p95 REAL,
    tick_count INTEGER,
    trend_direction TEXT,
    trend_strength REAL,
    market_regime TEXT,
    structure_json TEXT,
    liquidity_json TEXT,
    notes_json TEXT,
    data_quality TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(session_date, session_name, symbol)
);

CREATE TABLE IF NOT EXISTS session_trade_performance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_id TEXT NOT NULL,
    symbol TEXT NOT NULL DEFAULT 'XAUUSD',
    entry_time_utc TEXT,
    exit_time_utc TEXT,
    entry_session TEXT,
    exit_session TEXT,
    overlap_status TEXT,
    market_regime TEXT,
    strategy TEXT,
    setup_type TEXT,
    volume REAL,
    gross_pl REAL,
    spread_cost REAL,
    commission REAL,
    slippage REAL,
    swap REAL,
    net_pl REAL,
    mfe REAL,
    mae REAL,
    exit_reason TEXT,
    data_source TEXT NOT NULL DEFAULT 'unknown',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_stp_session ON session_trade_performance(entry_session);
CREATE INDEX IF NOT EXISTS idx_stp_strategy ON session_trade_performance(strategy);

CREATE TABLE IF NOT EXISTS opportunity_capture (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    setup_id TEXT,
    timestamp TEXT NOT NULL,
    last_update TEXT,
    symbol TEXT NOT NULL,
    timeframe TEXT,
    strategy TEXT,
    direction TEXT,
    setup_type TEXT,
    market_regime TEXT,
    expected_entry REAL,
    stop_loss REAL,
    take_profit REAL,
    estimated_net_rr REAL,
    estimated_net_expectancy REAL,
    risk_capacity_usd REAL,
    open_risk_usd REAL,
    decision TEXT NOT NULL,
    stage TEXT,
    rejection_reason TEXT,
    safely_executable INTEGER,
    executed INTEGER DEFAULT 0,
    ticket INTEGER,
    vidollar_score REAL,
    score_components_json TEXT,
    proposed_volume REAL,
    min_broker_volume REAL,
    estimated_monetary_risk REAL,
    permitted_monetary_risk REAL,
    execution_result TEXT,
    stage_history_json TEXT,
    details_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_oc_ts ON opportunity_capture(timestamp);
CREATE INDEX IF NOT EXISTS idx_oc_symbol ON opportunity_capture(symbol);
CREATE INDEX IF NOT EXISTS idx_oc_decision ON opportunity_capture(decision);
CREATE INDEX IF NOT EXISTS idx_oc_setup_id ON opportunity_capture(setup_id);
CREATE INDEX IF NOT EXISTS idx_oc_stage ON opportunity_capture(stage);


CREATE TABLE IF NOT EXISTS broker_deals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL DEFAULT 'mt5',
    deal_id INTEGER NOT NULL,
    position_id INTEGER,
    order_id INTEGER,
    symbol TEXT,
    deal_type TEXT,
    entry_type TEXT,
    volume REAL,
    price REAL,
    profit REAL,
    commission REAL,
    swap REAL,
    fee REAL,
    magic INTEGER,
    comment TEXT,
    deal_time_utc TEXT,
    raw_json TEXT,
    retrieved_at_utc TEXT NOT NULL,
    UNIQUE(provider, deal_id)
);
CREATE INDEX IF NOT EXISTS idx_broker_deals_position ON broker_deals(position_id);
CREATE INDEX IF NOT EXISTS idx_broker_deals_time ON broker_deals(deal_time_utc);

CREATE TABLE IF NOT EXISTS trade_reconciliation (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    journal_ticket INTEGER,
    mt5_position_id INTEGER,
    symbol TEXT,
    status TEXT NOT NULL,
    broker_net REAL,
    broker_gross REAL,
    broker_commission REAL,
    broker_swap REAL,
    broker_fee REAL,
    journal_net REAL,
    difference_net REAL,
    deal_count INTEGER DEFAULT 0,
    deal_ids_json TEXT,
    open_time_utc TEXT,
    close_time_utc TEXT,
    last_seen_at_utc TEXT,
    reconciled_at_utc TEXT,
    note TEXT,
    raw_json TEXT,
    UNIQUE(journal_ticket, mt5_position_id)
);
CREATE INDEX IF NOT EXISTS idx_trade_recon_ticket ON trade_reconciliation(journal_ticket);
CREATE INDEX IF NOT EXISTS idx_trade_recon_status ON trade_reconciliation(status);
CREATE TABLE IF NOT EXISTS decision_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    symbol TEXT NOT NULL DEFAULT 'XAUUSD',
    bar_time TEXT,
    bias TEXT,
    trigger INTEGER DEFAULT 0,
    grade INTEGER DEFAULT 0,
    size_multiplier REAL DEFAULT 1.0,
    sl REAL,
    tp REAL,
    lots REAL,
    gateway_result TEXT,
    reason_code TEXT NOT NULL,
    details_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_dl_ts ON decision_ledger(timestamp);
CREATE INDEX IF NOT EXISTS idx_dl_reason ON decision_ledger(reason_code);

CREATE TABLE IF NOT EXISTS bot_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    updated_by TEXT,
    reason TEXT
);

CREATE TABLE IF NOT EXISTS tps_pending_entry (
    symbol TEXT PRIMARY KEY,
    direction TEXT NOT NULL,
    trigger_bar_time TEXT NOT NULL,
    bars_waited INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    details_json TEXT
);

CREATE TABLE IF NOT EXISTS tps_slippage_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    symbol TEXT NOT NULL,
    ticket INTEGER,
    kind TEXT NOT NULL,
    expected REAL,
    actual REAL,
    slippage REAL,
    details_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_tps_slip_ts ON tps_slippage_log(timestamp);

CREATE TABLE IF NOT EXISTS shadow_trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    symbol TEXT NOT NULL DEFAULT 'XAUUSD',
    direction TEXT NOT NULL,
    variant_sl REAL NOT NULL,
    variant_tp1 REAL NOT NULL,
    entry REAL,
    exit REAL,
    pnl_r REAL,
    reason TEXT,
    details_json TEXT
);

CREATE TABLE IF NOT EXISTS tps_position_state (
    ticket INTEGER PRIMARY KEY,
    symbol TEXT NOT NULL DEFAULT 'XAUUSD',
    direction TEXT NOT NULL,
    entry REAL NOT NULL,
    initial_sl REAL NOT NULL,
    r REAL NOT NULL,
    tp1 REAL,
    tp2 REAL,
    volume REAL NOT NULL,
    tp1_done INTEGER DEFAULT 0,
    tp2_done INTEGER DEFAULT 0,
    be_done INTEGER DEFAULT 0,
    max_open_profit_r REAL DEFAULT 0,
    bars_since_entry INTEGER DEFAULT 0,
    runner_trail REAL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    details_json TEXT
);

CREATE TABLE IF NOT EXISTS entry_claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    bar_time TEXT NOT NULL,
    direction TEXT NOT NULL,
    claim_key TEXT NOT NULL,
    ticket INTEGER,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    details_json TEXT,
    UNIQUE(symbol, bar_time, direction)
);
CREATE INDEX IF NOT EXISTS idx_entry_claims_bar ON entry_claims(symbol, bar_time);

CREATE TABLE IF NOT EXISTS entry_cooldowns (
    symbol TEXT NOT NULL,
    direction TEXT NOT NULL,
    last_entry_bar_time TEXT NOT NULL,
    cooldown_bars INTEGER NOT NULL DEFAULT 3,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(symbol, direction)
);
"""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        if self.db_path.parent:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self.init_schema()

    def init_schema(self) -> None:
        with self._lock:
            try:
                self._conn.executescript(self.SCHEMA)
            except Exception:
                # Existing DBs may lack M15.32 columns referenced by new indexes.
                # Run statements individually so migration can add columns.
                for stmt in self.SCHEMA.split(';'):
                    s = stmt.strip()
                    if not s:
                        continue
                    try:
                        self._conn.execute(s)
                    except Exception:
                        pass
            self._migrate_opportunity_capture()
            self._migrate_p0c_accounting()
            # Ensure M15.32 indexes exist after migration
            for idx in [
                "CREATE INDEX IF NOT EXISTS idx_oc_setup_id ON opportunity_capture(setup_id)",
                "CREATE INDEX IF NOT EXISTS idx_oc_stage ON opportunity_capture(stage)",
            ]:
                try:
                    self._conn.execute(idx)
                except Exception:
                    pass
            self._conn.commit()

    def _migrate_p0c_accounting(self) -> None:
        """Additive P0c accounting columns/tables. Never rewrites historical values."""
        for col, ddl in [
            ("mt5_position_id", "ALTER TABLE trade_journal ADD COLUMN mt5_position_id INTEGER"),
            ("broker_net_profit", "ALTER TABLE trade_journal ADD COLUMN broker_net_profit REAL"),
            ("broker_gross_profit", "ALTER TABLE trade_journal ADD COLUMN broker_gross_profit REAL"),
            ("broker_commission", "ALTER TABLE trade_journal ADD COLUMN broker_commission REAL"),
            ("broker_swap", "ALTER TABLE trade_journal ADD COLUMN broker_swap REAL"),
            ("broker_fee", "ALTER TABLE trade_journal ADD COLUMN broker_fee REAL"),
            ("accounting_source", "ALTER TABLE trade_journal ADD COLUMN accounting_source TEXT"),
            ("reconciled_status", "ALTER TABLE trade_journal ADD COLUMN reconciled_status TEXT"),
            ("reconciled_at_utc", "ALTER TABLE trade_journal ADD COLUMN reconciled_at_utc TEXT"),
            ("reconciliation_note", "ALTER TABLE trade_journal ADD COLUMN reconciliation_note TEXT"),
        ]:
            try:
                cols = {r[1] for r in self._conn.execute("PRAGMA table_info(trade_journal)").fetchall()}
                if col not in cols:
                    self._conn.execute(ddl)
            except Exception:
                pass
        for stmt in [
            "CREATE INDEX IF NOT EXISTS idx_broker_deals_position ON broker_deals(position_id)",
            "CREATE INDEX IF NOT EXISTS idx_broker_deals_time ON broker_deals(deal_time_utc)",
            "CREATE INDEX IF NOT EXISTS idx_trade_recon_ticket ON trade_reconciliation(journal_ticket)",
            "CREATE INDEX IF NOT EXISTS idx_trade_recon_status ON trade_reconciliation(status)",
        ]:
            try:
                self._conn.execute(stmt)
            except Exception:
                pass

    def _migrate_opportunity_capture(self) -> None:
        """M15.32: add stage/history columns to existing opportunity_capture tables."""
        cols = {
            "setup_id": "TEXT", "last_update": "TEXT", "stage": "TEXT", "setup_type": "TEXT",
            "vidollar_score": "REAL", "score_components_json": "TEXT", "proposed_volume": "REAL",
            "min_broker_volume": "REAL", "estimated_monetary_risk": "REAL",
            "permitted_monetary_risk": "REAL", "execution_result": "TEXT", "stage_history_json": "TEXT",
        }
        existing = {r[1] for r in self._conn.execute("PRAGMA table_info(opportunity_capture)").fetchall()}
        for col, typ in cols.items():
            if col not in existing:
                try:
                    self._conn.execute(f"ALTER TABLE opportunity_capture ADD COLUMN {col} {typ}")
                except Exception:
                    pass

    # -- P0c accounting / reconciliation --------------------------------------

    def upsert_broker_deal(self, deal: dict) -> None:
        """Idempotent insert of a broker deal (additive overlay)."""
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO broker_deals
                (provider, deal_id, position_id, order_id, symbol, deal_type, entry_type,
                 volume, price, profit, commission, swap, fee, magic, comment, deal_time_utc, raw_json, retrieved_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(deal.get('provider') or 'mt5'),
                    int(deal.get('deal_id') or 0),
                    int(deal.get('position_id') or 0) or None,
                    int(deal.get('order_id') or 0) or None,
                    deal.get('symbol'),
                    str(deal.get('deal_type') or ''),
                    str(deal.get('entry_type') or ''),
                    float(deal.get('volume') or 0.0),
                    float(deal.get('price') or 0.0),
                    float(deal.get('profit') or 0.0),
                    float(deal.get('commission') or 0.0),
                    float(deal.get('swap') or 0.0),
                    float(deal.get('fee') or 0.0),
                    int(deal.get('magic') or 0) or None,
                    deal.get('comment'),
                    deal.get('deal_time_utc'),
                    json.dumps(deal.get('raw') or {}, default=str) if deal.get('raw') is not None else None,
                    now,
                ),
            )
            self._conn.commit()

    def upsert_trade_reconciliation(self, row: dict) -> None:
        """Idempotent reconciliation overlay keyed by (journal_ticket, mt5_position_id)."""
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO trade_reconciliation
                (journal_ticket, mt5_position_id, symbol, status, broker_net, broker_gross, broker_commission,
                 broker_swap, broker_fee, journal_net, difference_net, deal_count, deal_ids_json,
                 open_time_utc, close_time_utc, last_seen_at_utc, reconciled_at_utc, note, raw_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(journal_ticket, mt5_position_id) DO UPDATE SET
                    symbol=excluded.symbol,
                    status=excluded.status,
                    broker_net=excluded.broker_net,
                    broker_gross=excluded.broker_gross,
                    broker_commission=excluded.broker_commission,
                    broker_swap=excluded.broker_swap,
                    broker_fee=excluded.broker_fee,
                    journal_net=excluded.journal_net,
                    difference_net=excluded.difference_net,
                    deal_count=excluded.deal_count,
                    deal_ids_json=excluded.deal_ids_json,
                    open_time_utc=COALESCE(excluded.open_time_utc, trade_reconciliation.open_time_utc),
                    close_time_utc=COALESCE(excluded.close_time_utc, trade_reconciliation.close_time_utc),
                    last_seen_at_utc=excluded.last_seen_at_utc,
                    reconciled_at_utc=COALESCE(excluded.reconciled_at_utc, trade_reconciliation.reconciled_at_utc),
                    note=excluded.note,
                    raw_json=excluded.raw_json
                """,
                (
                    int(row.get('journal_ticket') or 0) or None,
                    int(row.get('mt5_position_id') or 0) or None,
                    row.get('symbol'),
                    str(row.get('status') or 'pending'),
                    row.get('broker_net'),
                    row.get('broker_gross'),
                    row.get('broker_commission'),
                    row.get('broker_swap'),
                    row.get('broker_fee'),
                    row.get('journal_net'),
                    row.get('difference_net'),
                    int(row.get('deal_count') or 0),
                    json.dumps(row.get('deal_ids') or [], default=str),
                    row.get('open_time_utc'),
                    row.get('close_time_utc'),
                    row.get('last_seen_at_utc') or datetime.now(timezone.utc).isoformat(),
                    row.get('reconciled_at_utc'),
                    row.get('note'),
                    json.dumps(row.get('raw') or {}, default=str),
                ),
            )
            self._conn.commit()

    def reconciliation_rows(self, limit: int = 1000) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM trade_reconciliation ORDER BY id DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        out = []
        for r in reversed(rows):
            d = {k: r[k] for k in r.keys()}
            for k in ('deal_ids_json', 'raw_json'):
                try:
                    d[k.replace('_json','')] = json.loads(d.get(k) or '[]' if k=='deal_ids_json' else '{}')
                except Exception:
                    d[k.replace('_json','')] = [] if k=='deal_ids_json' else {}
            out.append(d)
        return out

    def reconciliation_summary(self) -> dict:
        with self._lock:
            rows = self._conn.execute(
                "SELECT status, COUNT(*) c, COALESCE(SUM(broker_net),0) broker_net, COALESCE(SUM(journal_net),0) journal_net FROM trade_reconciliation GROUP BY status"
            ).fetchall()
            last = self._conn.execute("SELECT MAX(reconciled_at_utc) AS last_reconciled, MAX(last_seen_at_utc) AS last_seen FROM trade_reconciliation").fetchone()
        by_status = {r['status']: int(r['c']) for r in rows}
        return {
            'by_status': by_status,
            'matched': int(by_status.get('matched', 0)),
            'mismatch': int(by_status.get('mismatch', 0)),
            'unresolved': int(by_status.get('unresolved', 0) + by_status.get('pending', 0) + by_status.get('missing_deals', 0)),
            'last_reconciled_at_utc': last['last_reconciled'] if last else None,
            'last_seen_at_utc': last['last_seen'] if last else None,
        }

    def journal_reconciled_authoritative(self) -> list[TradeRecord]:
        """Closed trades with MT5-deal-authoritative realised outcome only.
        Includes overlay statuses matched/mismatch (broker net known) and rows
        explicitly marked accounting_source=mt5_deals. Excludes pending/missing/unresolved/estimated.
        """
        try:
            with self._lock:
                rows = self._conn.execute(
                    """
                    SELECT journal_ticket, mt5_position_id FROM trade_reconciliation
                    WHERE status IN ('matched','mismatch')
                    """
                ).fetchall()
            ok_tickets = set()
            for r in rows:
                for k in ('journal_ticket','mt5_position_id'):
                    try:
                        v = int(r[k]) if r[k] is not None else 0
                        if v > 0:
                            ok_tickets.add(v)
                    except Exception:
                        pass
        except Exception:
            ok_tickets = set()
        # also include journal rows explicitly marked as mt5_deals (future closes)
        try:
            with self._lock:
                rows2 = self._conn.execute(
                    "SELECT ticket FROM trade_journal WHERE accounting_source='mt5_deals' AND exit_price IS NOT NULL AND ticket IS NOT NULL"
                ).fetchall()
            for r in rows2:
                try:
                    v = int(r['ticket'])
                    if v > 0:
                        ok_tickets.add(v)
                except Exception:
                    pass
        except Exception:
            pass
        if not ok_tickets:
            return []
        return [t for t in self.journal_all() if t.exit_price is not None and int(t.ticket or 0) in ok_tickets]


    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # -- learning records ------------------------------------------------------

    def add_learning_record(self, record: "LearningRecord") -> int:
        from vindex.learning.records import LearningRecord

        errors = record.validate()
        if errors:
            raise ValueError(f"invalid learning record: {'; '.join(errors)}")
        with self._lock:
            cursor = self._conn.execute(
                "INSERT INTO learning_records (record_id, timestamp, source, instrument, broker,"
                " market_regime, strategy, observation, outcome, confidence, data_quality, evidence,"
                " details_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    record.record_id,
                    record.timestamp.isoformat(),
                    record.source,
                    record.instrument,
                    record.broker or None,
                    record.market_regime or None,
                    record.strategy or None,
                    record.observation,
                    record.outcome or None,
                    record.confidence if record.confidence is not None else None,
                    record.data_quality or None,
                    record.evidence or None,
                    json.dumps(record.details) if record.details else None,
                ),
            )
            self._conn.commit()
            return int(cursor.lastrowid)

    def records(
        self, source: Optional[str] = None, instrument: Optional[str] = None, limit: int = 500
    ) -> list["LearningRecord"]:
        from vindex.learning.records import LearningRecord

        clauses = []
        params: list = []
        if source:
            clauses.append("source = ?")
            params.append(source)
        if instrument:
            clauses.append("instrument = ?")
            params.append(instrument)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM learning_records{where} ORDER BY id DESC LIMIT ?",
                (*params, limit),
            ).fetchall()
        records = []
        for row in reversed(rows):
            data = {key: row[key] for key in row.keys() if key != "id"}
            data["details"] = json.loads(data.pop("details_json") or "{}")
            try:
                records.append(LearningRecord.from_dict(data))
            except Exception:  # noqa: BLE001 - skip malformed legacy rows
                continue
        return records

    def count(self, source: Optional[str] = None) -> int:
        with self._lock:
            if source:
                row = self._conn.execute("SELECT COUNT(*) AS n FROM learning_records WHERE source = ?", (source,)).fetchone()
            else:
                row = self._conn.execute("SELECT COUNT(*) AS n FROM learning_records").fetchone()
        return int(row["n"])

    # -- trade journal ---------------------------------------------------------

    def journal_add(self, trade: TradeRecord) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO trade_journal (ticket, symbol, direction, volume, entry_price,"
                " exit_price, exit_time, gross_profit, cost, net_profit, strategy_id, regime, risk_usd,"
                " idempotency_key, broker, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    int(trade.ticket) if trade.ticket is not None else None,
                    trade.symbol,
                    trade.direction.value,
                    trade.volume,
                    trade.entry_price,
                    trade.exit_price,
                    trade.exit_time.isoformat() if trade.exit_time else None,
                    trade.gross_profit,
                    trade.cost,
                    trade.net_profit,
                    trade.strategy_id or None,
                    trade.regime or None,
                    trade.risk_usd or None,
                    trade.idempotency_key or None,
                    trade.broker or None,
                    trade.timestamp.isoformat(),
                ),
            )
            self._conn.commit()

    def journal_all(self) -> list[TradeRecord]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM trade_journal ORDER BY created_at, ticket").fetchall()
        trades = []
        for row in rows:
            trades.append(
                TradeRecord(
                    record_id=str(row["ticket"]),
                    timestamp=datetime.fromisoformat(row["created_at"]) if row["created_at"] else datetime.now(timezone.utc),
                    symbol=row["symbol"],
                    direction=_direction(row["direction"]),
                    volume=row["volume"],
                    entry_price=row["entry_price"],
                    ticket=int(row["ticket"]) if row["ticket"] is not None else None,
                    exit_price=row["exit_price"],
                    exit_time=datetime.fromisoformat(row["exit_time"]) if row["exit_time"] else None,
                    stop_loss=None,
                    take_profit=None,
                    gross_profit=row["gross_profit"] or 0.0,
                    cost=row["cost"] or 0.0,
                    net_profit=row["net_profit"] or 0.0,
                    strategy_id=row["strategy_id"] or "",
                    regime=row["regime"] or "",
                    risk_usd=row["risk_usd"] or 0.0,
                    idempotency_key=row["idempotency_key"] or "",
                    broker=row["broker"] or "",
                )
            )
        return trades

    def journal_open(self) -> list[TradeRecord]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM trade_journal WHERE exit_price IS NULL ORDER BY created_at").fetchall()
        return [t for t in self.journal_all() if t.exit_price is None]

    # -- decision history ------------------------------------------------------

    def decision_add(
        self,
        decision: str,
        regime: str = "",
        instrument: str = "",
        strategy: str = "",
        confidence: float = 0.0,
        evidence: str = "",
    ) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO decision_history (decision, regime, instrument, strategy, confidence, evidence,"
                " created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (decision, regime or None, instrument or None, strategy or None, confidence, evidence or None,
                 datetime.now(timezone.utc).isoformat()),
            )
            self._conn.commit()

    def decisions(self, limit: int = 200) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM decision_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        result = []
        for row in reversed(rows):
            result.append(
                {
                    "decision": row["decision"],
                    "regime": row["regime"],
                    "instrument": row["instrument"],
                    "strategy": row["strategy"],
                    "confidence": row["confidence"],
                    "evidence": row["evidence"],
                    "timestamp": row["created_at"],
                }
            )
        return result

    # -- system health ----------------------------------------------------------

    def health_add(self, component: str, status: str, details: str = "") -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO system_health (component, status, details, created_at) VALUES (?, ?, ?, ?)",
                (component, status, details or None, datetime.now(timezone.utc).isoformat()),
            )
            self._conn.commit()

    def health_all(self, limit: int = 100) -> list[dict]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM system_health ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [
            {
                "component": row["component"],
                "status": row["status"],
                "details": row["details"],
                "timestamp": row["created_at"],
            }
            for row in reversed(rows)
        ]

    # -- experiments -------------------------------------------------------------

    def experiment_create(self, experiment_id: str, name: str, target: str, variant: str = "") -> dict:
        experiment = {
            "experiment_id": experiment_id,
            "name": name,
            "target": target,
            "status": "proposed",
            "variant": variant,
            "backtest_metrics": "",
            "notes": "",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        with self._lock:
            self._conn.execute(
                "INSERT INTO experiments (experiment_id, name, target, status, variant, backtest_metrics, notes,"
                " created_at) VALUES (?, ?, ?, 'proposed', ?, '', '', ?)",
                (experiment_id, name, target, variant, experiment["created_at"]),
            )
            self._conn.commit()
        return experiment

    def experiment_update(
        self,
        experiment_id: str,
        status: Optional[str] = None,
        variant: Optional[str] = None,
        backtest_metrics: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> None:
        sets = []
        params: list = []
        if status is not None:
            sets.append("status = ?")
            params.append(status)
        if variant is not None:
            sets.append("variant = ?")
            params.append(variant)
        if backtest_metrics is not None:
            sets.append("backtest_metrics = ?")
            params.append(backtest_metrics)
        if notes is not None:
            sets.append("notes = ?")
            params.append(notes)
        if not sets:
            return
        params.append(experiment_id)
        with self._lock:
            self._conn.execute(f"UPDATE experiments SET {', '.join(sets)} WHERE experiment_id = ?", params)
            self._conn.commit()

    def experiments(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM experiments ORDER BY id DESC").fetchall()
        result = []
        for row in reversed(rows):
            result.append(
                {
                    "experiment_id": row["experiment_id"],
                    "name": row["name"],
                    "target": row["target"],
                    "status": row["status"],
                    "variant": row["variant"],
                    "backtest_metrics": row["backtest_metrics"],
                    "notes": row["notes"],
                    "created_at": row["created_at"],
                }
            )
        return result


    # -- session intelligence (M15.30 foundation) --------------------------------

    def upsert_session_memory(self, record: dict) -> None:
        now = datetime.now(timezone.utc).isoformat()
        record = dict(record)
        record.setdefault("symbol", "XAUUSD")
        record.setdefault("created_at", now)
        record["updated_at"] = now
        cols = [
            "session_date","session_name","symbol","open_time_utc","close_time_utc",
            "open_price","close_price","high_price","low_price","range_size","atr",
            "realized_volatility","avg_candle_range","spread_mean","spread_p95",
            "tick_count","trend_direction","trend_strength","market_regime",
            "structure_json","liquidity_json","notes_json","data_quality","created_at","updated_at"
        ]
        vals = [record.get(c) for c in cols]
        placeholders = ",".join(["?"] * len(cols))
        updates = ",".join([f"{c}=excluded.{c}" for c in cols if c not in ("session_date","session_name","symbol","created_at")])
        with self._lock:
            self._conn.execute(
                f"INSERT INTO session_memory ({','.join(cols)}) VALUES ({placeholders}) "
                f"ON CONFLICT(session_date,session_name,symbol) DO UPDATE SET {updates}",
                vals,
            )
            self._conn.commit()

    def get_session_memory(self, symbol: str = "XAUUSD", limit: int = 200) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM session_memory WHERE symbol=? ORDER BY session_date DESC, id DESC LIMIT ?",
                (symbol, limit),
            ).fetchall()
        return [dict(r) for r in reversed(rows)]

    def add_session_trade_performance(self, record: dict) -> None:
        now = datetime.now(timezone.utc).isoformat()
        record = dict(record)
        record.setdefault("symbol", "XAUUSD")
        record.setdefault("data_source", "unknown")
        record.setdefault("created_at", now)
        cols = [
            "trade_id","symbol","entry_time_utc","exit_time_utc","entry_session","exit_session",
            "overlap_status","market_regime","strategy","setup_type","volume","gross_pl",
            "spread_cost","commission","slippage","swap","net_pl","mfe","mae","exit_reason",
            "data_source","created_at"
        ]
        vals = [record.get(c) for c in cols]
        with self._lock:
            self._conn.execute(
                f"INSERT INTO session_trade_performance ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})",
                vals,
            )
            self._conn.commit()

    def get_session_trade_performance(self, symbol: str = "XAUUSD", session: Optional[str] = None, limit: int = 500) -> list[dict]:
        q = "SELECT * FROM session_trade_performance WHERE symbol=?"
        params = [symbol]
        if session:
            q += " AND entry_session=?"
            params.append(session)
        q += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        with self._lock:
            rows = self._conn.execute(q, params).fetchall()
        return [dict(r) for r in reversed(rows)]

    # -- opportunity capture / M15.32 opportunity history ----
    def opportunity_add(self, record: dict) -> None:
        rec = dict(record)
        now = datetime.now(timezone.utc).isoformat()
        rec.setdefault("timestamp", now)
        rec.setdefault("last_update", now)
        rec.setdefault("symbol", "XAUUSD")
        rec.setdefault("safely_executable", 0)
        rec.setdefault("executed", 0)
        rec.setdefault("stage", rec.get("decision", "DETECTED"))
        for k in ("details_json", "score_components_json", "stage_history_json"):
            v = rec.get(k)
            if isinstance(v, (dict, list)):
                rec[k] = json.dumps(v)
        # M15.32: dedupe/update by setup_id if provided
        setup_id = rec.get("setup_id")
        if setup_id:
            with self._lock:
                row = self._conn.execute("SELECT id, stage_history_json, stage FROM opportunity_capture WHERE setup_id=? ORDER BY id DESC LIMIT 1", (setup_id,)).fetchone()
                if row:
                    try:
                        hist = json.loads(row["stage_history_json"] or "[]")
                    except Exception:
                        hist = []
                    hist.append({"ts": now, "stage": rec.get("stage"), "decision": rec.get("decision"), "reason": rec.get("rejection_reason", "")})
                    rec["stage_history_json"] = json.dumps(hist[-50:])
                    cols = ["last_update","stage","decision","rejection_reason","safely_executable","executed","ticket","estimated_net_rr","estimated_net_expectancy","risk_capacity_usd","open_risk_usd","vidollar_score","proposed_volume","min_broker_volume","estimated_monetary_risk","permitted_monetary_risk","execution_result","stage_history_json","details_json"]
                    sets = ", ".join([f"{c}=?" for c in cols])
                    vals = [rec.get(c) for c in cols] + [row["id"]]
                    self._conn.execute(f"UPDATE opportunity_capture SET {sets} WHERE id=?", vals)
                    self._conn.commit()
                    return
                # new setup: seed history
                rec.setdefault("stage_history_json", json.dumps([{"ts": now, "stage": rec.get("stage"), "decision": rec.get("decision"), "reason": rec.get("rejection_reason", "")}]))
        cols = [
            "setup_id","timestamp","last_update","symbol","timeframe","strategy","direction","setup_type","market_regime",
            "expected_entry","stop_loss","take_profit","estimated_net_rr","estimated_net_expectancy",
            "risk_capacity_usd","open_risk_usd","decision","stage","rejection_reason","safely_executable","executed","ticket",
            "vidollar_score","score_components_json","proposed_volume","min_broker_volume","estimated_monetary_risk","permitted_monetary_risk","execution_result","stage_history_json","details_json"
        ]
        vals = [rec.get(c) for c in cols]
        with self._lock:
            self._conn.execute(
                f"INSERT INTO opportunity_capture ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})",
                vals,
            )
            self._conn.commit()

    def opportunities_recent(self, limit: int = 200, symbol: str | None = None) -> list[dict]:
        q = "SELECT * FROM opportunity_capture"
        params: list = []
        if symbol:
            q += " WHERE symbol=?"
            params.append(symbol)
        q += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        with self._lock:
            rows = self._conn.execute(q, params).fetchall()
        return [dict(r) for r in reversed(rows)]

    def opportunities_stats(self, symbol: str = "XAUUSD") -> dict:
        today = datetime.now(timezone.utc).date().isoformat()
        with self._lock:
            rows = self._conn.execute(
                "SELECT decision, stage, direction, rejection_reason, timestamp FROM opportunity_capture WHERE symbol=? AND substr(timestamp,1,10)=?",
                (symbol, today),
            ).fetchall()
        stats = {
            "date": today, "symbol": symbol, "detected": 0, "developing": 0, "confirmed": 0,
            "buy": 0, "sell": 0, "risk_approved": 0, "execution_approved": 0, "executed": 0,
            "rejected": 0, "rejection_reasons": {}, "last_detection": None,
        }
        for r in rows:
            d = (r["decision"] or "").upper(); st = (r["stage"] or d).upper(); direction = (r["direction"] or "").upper()
            if d == "DETECTED" or st == "DETECTED": stats["detected"] += 1
            if st == "DEVELOPING": stats["developing"] += 1
            if st == "CONFIRMED": stats["confirmed"] += 1
            if st == "RISK_APPROVED": stats["risk_approved"] += 1
            if st == "EXECUTION_APPROVED": stats["execution_approved"] += 1
            if d == "EXECUTED" or st == "EXECUTED": stats["executed"] += 1
            if d == "REJECTED" or st == "REJECTED":
                stats["rejected"] += 1
                reason = (r["rejection_reason"] or "unknown").split(":")[0]
                stats["rejection_reasons"][reason] = stats["rejection_reasons"].get(reason, 0) + 1
            if direction == "BUY": stats["buy"] += 1
            if direction == "SELL": stats["sell"] += 1
            ts = r["timestamp"]
            if ts and (stats["last_detection"] is None or ts > stats["last_detection"]):
                stats["last_detection"] = ts
        stats["top_rejection_reasons"] = sorted(stats["rejection_reasons"].items(), key=lambda x: -x[1])[:10]
        return stats


    # -- decision ledger (Trend Pullback Scalp) ----
    def decision_ledger_add(self, record: dict) -> None:
        rec = dict(record)
        rec.setdefault('timestamp', datetime.now(timezone.utc).isoformat())
        rec.setdefault('symbol', 'XAUUSD')
        if isinstance(rec.get('details_json'), (dict, list)):
            rec['details_json'] = json.dumps(rec['details_json'])
        cols=['timestamp','symbol','bar_time','bias','trigger','grade','size_multiplier','sl','tp','lots','gateway_result','reason_code','details_json']
        vals=[rec.get(c) for c in cols]
        with self._lock:
            self._conn.execute(f"INSERT INTO decision_ledger ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", vals)
            self._conn.commit()

    def decision_ledger_recent(self, limit: int = 500, symbol: str = 'XAUUSD') -> list[dict]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM decision_ledger WHERE symbol=? ORDER BY id DESC LIMIT ?", (symbol, limit)).fetchall()
        return [dict(r) for r in reversed(rows)]

    def decision_ledger_has_bar(self, symbol: str, bar_time: str) -> bool:
        if not bar_time:
            return False
        with self._lock:
            row = self._conn.execute("SELECT 1 FROM decision_ledger WHERE symbol=? AND bar_time=? LIMIT 1", (symbol, bar_time)).fetchone()
        return row is not None

    def decision_ledger_has_executed_bar(self, symbol: str, bar_time: str) -> bool:
        if not bar_time:
            return False
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM decision_ledger WHERE symbol=? AND bar_time=? AND reason_code='EXECUTED' LIMIT 1",
                (symbol, bar_time)
            ).fetchone()
        return row is not None

    def decision_ledger_has_executed_opposite(self, symbol: str, bar_time: str, direction: str) -> bool:
        if not bar_time or not direction:
            return False
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM decision_ledger WHERE symbol=? AND bar_time=? AND reason_code='EXECUTED' AND bias IS NOT NULL AND bias != ? LIMIT 1",
                (symbol, bar_time, direction)
            ).fetchone()
        return row is not None

    def decision_ledger_summary(self, hours: int = 24, symbol: str = 'XAUUSD') -> dict:
        cutoff = (datetime.now(timezone.utc) - __import__('datetime').timedelta(hours=max(1,int(hours)))).isoformat()
        with self._lock:
            rows = self._conn.execute(
                "SELECT reason_code, COUNT(*) c FROM decision_ledger WHERE symbol=? AND timestamp>=? GROUP BY reason_code ORDER BY c DESC",
                (symbol, cutoff)
            ).fetchall()
            total = self._conn.execute(
                "SELECT COUNT(*) c FROM decision_ledger WHERE symbol=? AND timestamp>=?",
                (symbol, cutoff)
            ).fetchone()
        return {'hours': hours, 'symbol': symbol, 'total': int(total['c'] if total else 0), 'counts': {r['reason_code']: int(r['c']) for r in rows}}



    # -- TPS position state ----
    def tps_state_upsert(self, rec: dict) -> None:
        rec=dict(rec); now=datetime.now(timezone.utc).isoformat()
        rec.setdefault('updated_at', now); rec.setdefault('created_at', now)
        rec.setdefault('symbol','XAUUSD')
        if isinstance(rec.get('details_json'), (dict,list)): rec['details_json']=json.dumps(rec['details_json'])
        cols=['ticket','symbol','direction','entry','initial_sl','r','tp1','tp2','volume','tp1_done','tp2_done','be_done','max_open_profit_r','bars_since_entry','runner_trail','created_at','updated_at','details_json']
        vals=[rec.get(c) for c in cols]
        placeholders=','.join(['?']*len(cols))
        updates=','.join([f"{c}=excluded.{c}" for c in cols if c!='ticket'])
        with self._lock:
            self._conn.execute(f"INSERT INTO tps_position_state ({','.join(cols)}) VALUES ({placeholders}) ON CONFLICT(ticket) DO UPDATE SET {updates}", vals)
            self._conn.commit()

    def tps_state_get(self, ticket: int) -> dict | None:
        with self._lock:
            row=self._conn.execute("SELECT * FROM tps_position_state WHERE ticket=?", (int(ticket),)).fetchone()
        return dict(row) if row else None

    def tps_state_all_open(self, symbol: str='XAUUSD') -> list[dict]:
        with self._lock:
            rows=self._conn.execute("SELECT * FROM tps_position_state WHERE symbol=? ORDER BY ticket", (symbol,)).fetchall()
        return [dict(r) for r in rows]

    def tps_state_delete(self, ticket: int) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM tps_position_state WHERE ticket=?", (int(ticket),))
            self._conn.commit()


    # -- TPS pending/delayed entry ----
    def tps_pending_upsert(self, rec: dict) -> None:
        rec=dict(rec); rec.setdefault('created_at', datetime.now(timezone.utc).isoformat())
        rec.setdefault('symbol','XAUUSD')
        if isinstance(rec.get('details_json'), (dict,list)): rec['details_json']=json.dumps(rec['details_json'])
        cols=['symbol','direction','trigger_bar_time','bars_waited','created_at','details_json']
        vals=[rec.get(c) for c in cols]
        with self._lock:
            self._conn.execute(f"INSERT INTO tps_pending_entry ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))}) ON CONFLICT(symbol) DO UPDATE SET direction=excluded.direction,trigger_bar_time=excluded.trigger_bar_time,bars_waited=excluded.bars_waited,created_at=excluded.created_at,details_json=excluded.details_json", vals)
            self._conn.commit()

    def tps_pending_get(self, symbol: str='XAUUSD') -> dict | None:
        with self._lock:
            row=self._conn.execute("SELECT * FROM tps_pending_entry WHERE symbol=?", (symbol,)).fetchone()
        return dict(row) if row else None

    def tps_pending_delete(self, symbol: str='XAUUSD') -> None:
        with self._lock:
            self._conn.execute("DELETE FROM tps_pending_entry WHERE symbol=?", (symbol,))
            self._conn.commit()

    def tps_slippage_add(self, rec: dict) -> None:
        rec=dict(rec); rec.setdefault('timestamp', datetime.now(timezone.utc).isoformat())
        rec.setdefault('symbol','XAUUSD')
        if isinstance(rec.get('details_json'), (dict,list)): rec['details_json']=json.dumps(rec['details_json'])
        cols=['timestamp','symbol','ticket','kind','expected','actual','slippage','details_json']
        vals=[rec.get(c) for c in cols]
        with self._lock:
            self._conn.execute(f"INSERT INTO tps_slippage_log ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", vals)
            self._conn.commit()


    def shadow_trade_add(self, rec: dict) -> None:
        rec=dict(rec); rec.setdefault('timestamp', datetime.now(timezone.utc).isoformat())
        rec.setdefault('symbol','XAUUSD')
        if isinstance(rec.get('details_json'), (dict,list)): rec['details_json']=json.dumps(rec['details_json'])
        cols=['timestamp','symbol','direction','variant_sl','variant_tp1','entry','exit','pnl_r','reason','details_json']
        vals=[rec.get(c) for c in cols]
        with self._lock:
            self._conn.execute(f"INSERT INTO shadow_trades ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", vals)
            self._conn.commit()

    def shadow_trade_recent(self, limit: int = 500, symbol: str='XAUUSD') -> list[dict]:
        with self._lock:
            rows=self._conn.execute("SELECT * FROM shadow_trades WHERE symbol=? ORDER BY id DESC LIMIT ?", (symbol,limit)).fetchall()
        return [dict(r) for r in reversed(rows)]

    def tps_daily_report(self, symbol: str='XAUUSD') -> dict:
        # simple report from decision ledger and tps_slippage_log and journal
        with self._lock:
            led = self._conn.execute("SELECT reason_code, COUNT(*) c FROM decision_ledger WHERE symbol=? AND timestamp>=date('now','-1 day') GROUP BY reason_code", (symbol,)).fetchall()
            slip = self._conn.execute("SELECT AVG(slippage) a, COUNT(*) c FROM tps_slippage_log WHERE symbol=? AND timestamp>=date('now','-1 day')", (symbol,)).fetchone()
        counts={r['reason_code']:int(r['c']) for r in led}
        return {'symbol':symbol,'reason_counts':counts,'avg_slippage': (float(slip['a']) if slip and slip['a'] is not None else None), 'slippage_samples': int(slip['c'] if slip else 0)}


    # -- bot desired state ----
    def bot_state_set(self, key: str, value: str, updated_by: str = 'system', reason: str = '') -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._conn.execute(
                "INSERT INTO bot_state(key,value,updated_at,updated_by,reason) VALUES(?,?,?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at,updated_by=excluded.updated_by,reason=excluded.reason",
                (key, str(value), now, updated_by, reason)
            )
            self._conn.commit()

    def bot_state_get(self, key: str, default: str | None = None) -> str | None:
        with self._lock:
            row = self._conn.execute("SELECT value FROM bot_state WHERE key=?", (key,)).fetchone()
        return str(row['value']) if row else default

    def bot_desired_state(self) -> str:
        # default RUNNING at startup
        return (self.bot_state_get('desired_state', 'RUNNING') or 'RUNNING').upper()

    def bot_set_desired_state(self, state: str, updated_by: str = 'user', reason: str = '') -> None:
        state = 'PAUSED' if str(state).upper() == 'PAUSED' else 'RUNNING'
        self.bot_state_set('desired_state', state, updated_by=updated_by, reason=reason)
        if state == 'PAUSED':
            self.bot_state_set('paused_at', datetime.now(timezone.utc).isoformat(), updated_by=updated_by, reason=reason)


    # -- entry claims / cooldowns (Task 1 stacking fix) ----
    def entry_claim_try(self, symbol: str, bar_time: str, direction: str, claim_key: str, details_json=None) -> tuple[bool, str]:
        now = datetime.now(timezone.utc).isoformat()
        if isinstance(details_json, (dict, list)):
            details_json = json.dumps(details_json)
        with self._lock:
            try:
                self._conn.execute(
                    "INSERT INTO entry_claims(symbol,bar_time,direction,claim_key,ticket,status,created_at,updated_at,details_json) VALUES (?,?,?,?,?,?,?,?,?)",
                    (symbol, bar_time, direction, claim_key, None, 'CLAIMED', now, now, details_json)
                )
                self._conn.commit()
                return True, 'CLAIMED'
            except sqlite3.IntegrityError:
                row = self._conn.execute(
                    "SELECT status,claim_key,ticket FROM entry_claims WHERE symbol=? AND bar_time=? AND direction=?",
                    (symbol, bar_time, direction)
                ).fetchone()
                if row:
                    return False, f"ALREADY_{row['status']}"
                return False, 'ALREADY_CLAIMED'

    def entry_claim_mark(self, symbol: str, bar_time: str, direction: str, status: str, ticket: int | None = None, details_json=None) -> None:
        now = datetime.now(timezone.utc).isoformat()
        if isinstance(details_json, (dict, list)):
            details_json = json.dumps(details_json)
        with self._lock:
            self._conn.execute(
                "UPDATE entry_claims SET status=?, ticket=?, updated_at=?, details_json=COALESCE(?,details_json) WHERE symbol=? AND bar_time=? AND direction=?",
                (status, ticket, now, details_json, symbol, bar_time, direction)
            )
            self._conn.commit()

    def entry_claim_get(self, symbol: str, bar_time: str, direction: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM entry_claims WHERE symbol=? AND bar_time=? AND direction=?",
                (symbol, bar_time, direction)
            ).fetchone()
        return dict(row) if row else None

    def entry_cooldown_set(self, symbol: str, direction: str, last_entry_bar_time: str, cooldown_bars: int = 3) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._conn.execute(
                "INSERT INTO entry_cooldowns(symbol,direction,last_entry_bar_time,cooldown_bars,updated_at) VALUES (?,?,?,?,?) "
                "ON CONFLICT(symbol,direction) DO UPDATE SET last_entry_bar_time=excluded.last_entry_bar_time,cooldown_bars=excluded.cooldown_bars,updated_at=excluded.updated_at",
                (symbol, direction, last_entry_bar_time, int(cooldown_bars), now)
            )
            self._conn.commit()

    def entry_cooldown_get(self, symbol: str, direction: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM entry_cooldowns WHERE symbol=? AND direction=?",
                (symbol, direction)
            ).fetchone()
        return dict(row) if row else None

    def entry_cooldown_barred(self, symbol: str, direction: str, current_bar_time: str, m1_bar_times: list[str], cooldown_bars: int = 3) -> bool:
        cd = self.entry_cooldown_get(symbol, direction)
        if not cd:
            return False
        last = cd.get('last_entry_bar_time')
        if not last or last not in m1_bar_times or current_bar_time not in m1_bar_times:
            # fallback: if same bar or unknown, be conservative only when equal
            return current_bar_time == last
        try:
            i_last = m1_bar_times.index(last)
            i_cur = m1_bar_times.index(current_bar_time)
            delta = i_cur - i_last
            # entry at bar 1 (delta 0) blocks bars 2,3 (delta 1,2), allows bar 4 (delta 3)
            return 0 < delta < int(cd.get('cooldown_bars', cooldown_bars) or cooldown_bars)
        except Exception:
            return False


def _direction(value: str):
    from vindex.models import Direction

    return Direction(value)
