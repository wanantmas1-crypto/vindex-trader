"""Trade journal service — persistent storage for decisions, executions, and system events.

Uses SQLite for persistent storage. Records survive application restarts.
Provides search, filtering, and export capabilities.
"""

from __future__ import annotations

import csv
import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from vindex.models import Direction, TradeRecord


class JournalEntry:
    """Base class for journal entries."""

    def to_dict(self) -> dict:
        raise NotImplementedError


class DecisionJournalEntry:
    """Strategy decision journal entry."""

    def __init__(
        self,
        timestamp: datetime,
        symbol: str,
        timeframe: str,
        regime: str,
        strategy_name: str,
        decision: str,
        entry_price: Optional[float] = None,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
        risk_reward_ratio: Optional[float] = None,
        strategy_score: float = 0.0,
        confidence: float = 0.0,
        rationale: str = "",
        rejection_reason: str = "",
    ):
        self.timestamp = timestamp
        self.symbol = symbol
        self.timeframe = timeframe
        self.regime = regime
        self.strategy_name = strategy_name
        self.decision = decision
        self.entry_price = entry_price
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.risk_reward_ratio = risk_reward_ratio
        self.strategy_score = strategy_score
        self.confidence = confidence
        self.rationale = rationale
        self.rejection_reason = rejection_reason

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "regime": self.regime,
            "strategy": self.strategy_name,
            "decision": self.decision,
            "entry_price": self.entry_price,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "risk_reward_ratio": self.risk_reward_ratio,
            "score": self.strategy_score,
            "confidence": self.confidence,
            "rationale": self.rationale,
            "rejection_reason": self.rejection_reason,
        }


class ExecutionJournalEntry:
    """Execution journal entry (order submission, position open/close)."""

    def __init__(
        self,
        timestamp: datetime,
        event_type: str,
        ticket: Optional[int] = None,
        symbol: str = "",
        direction: Optional[Direction] = None,
        volume: Optional[float] = None,
        entry_price: Optional[float] = None,
        exit_price: Optional[float] = None,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
        broker_response_code: str = "",
        broker_response_description: str = "",
        error_message: str = "",
        net_profit: float = 0.0,
        commission: float = 0.0,
        swap: float = 0.0,
        notes: str = "",
    ):
        self.timestamp = timestamp
        self.event_type = event_type  # "order_submitted", "position_opened", "position_closed", "error", etc.
        self.ticket = ticket
        self.symbol = symbol
        self.direction = direction
        self.volume = volume
        self.entry_price = entry_price
        self.exit_price = exit_price
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.broker_response_code = broker_response_code
        self.broker_response_description = broker_response_description
        self.error_message = error_message
        self.net_profit = net_profit
        self.commission = commission
        self.swap = swap
        self.notes = notes

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "event_type": self.event_type,
            "ticket": self.ticket,
            "symbol": self.symbol,
            "direction": self.direction.name if self.direction else None,
            "volume": self.volume,
            "entry_price": self.entry_price,
            "exit_price": self.exit_price,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "broker_response_code": self.broker_response_code,
            "broker_response_description": self.broker_response_description,
            "error_message": self.error_message,
            "net_profit": self.net_profit,
            "commission": self.commission,
            "swap": self.swap,
            "notes": self.notes,
        }


class SystemJournalEntry:
    """System journal entry (connection, errors, recovery, etc.)."""

    def __init__(
        self,
        timestamp: datetime,
        event_type: str,
        message: str,
        severity: str = "info",  # "info", "warning", "error", "critical"
        component: str = "",
        details: str = "",
    ):
        self.timestamp = timestamp
        self.event_type = event_type
        self.message = message
        self.severity = severity
        self.component = component
        self.details = details

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "event_type": self.event_type,
            "severity": self.severity,
            "message": self.message,
            "component": self.component,
            "details": self.details,
        }


class TradeJournal:
    """Persistent trade journal using SQLite."""

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            db_path = "C:\\Users\\user\\VINDEX_AI_TRADER\\journal.db"
        self._db_path = db_path
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self):
        """Initialize the SQLite database and create tables."""
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._db_path)
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS decision_journal (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    regime TEXT,
                    strategy TEXT,
                    decision TEXT NOT NULL,
                    entry_price REAL,
                    stop_loss REAL,
                    take_profit REAL,
                    risk_reward_ratio REAL,
                    score REAL,
                    confidence REAL,
                    rationale TEXT,
                    rejection_reason TEXT
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS execution_journal (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    ticket INTEGER,
                    symbol TEXT,
                    direction TEXT,
                    volume REAL,
                    entry_price REAL,
                    exit_price REAL,
                    stop_loss REAL,
                    take_profit REAL,
                    broker_response_code TEXT,
                    broker_response_description TEXT,
                    error_message TEXT,
                    net_profit REAL,
                    commission REAL,
                    swap REAL,
                    notes TEXT
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_journal (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    severity TEXT,
                    message TEXT NOT NULL,
                    component TEXT,
                    details TEXT
                )
            """)

            # Create index on timestamp for faster queries
            conn.execute("CREATE INDEX IF NOT EXISTS idx_decision_timestamp ON decision_journal(timestamp)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_execution_timestamp ON execution_journal(timestamp)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_system_timestamp ON system_journal(timestamp)")

            conn.commit()
        finally:
            conn.close()

    def add_decision(self, entry: DecisionJournalEntry) -> int:
        """Add a decision journal entry. Returns the new ID."""
        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.execute(
                    """INSERT INTO decision_journal
                       (timestamp, symbol, timeframe, regime, strategy, decision, entry_price,
                        stop_loss, take_profit, risk_reward_ratio, score, confidence,
                        rationale, rejection_reason)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        entry.timestamp.isoformat() if entry.timestamp else None,
                        entry.symbol, entry.timeframe, entry.regime, entry.strategy_name,
                        entry.decision, entry.entry_price, entry.stop_loss,
                        entry.take_profit, entry.risk_reward_ratio, entry.strategy_score,
                        entry.confidence, entry.rationale, entry.rejection_reason,
                    ),
                )
                conn.commit()
                return cursor.lastrowid
            finally:
                conn.close()

    def add_execution(self, entry: ExecutionJournalEntry) -> int:
        """Add an execution journal entry. Returns the new ID."""
        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.execute(
                    """INSERT INTO execution_journal
                       (timestamp, event_type, ticket, symbol, direction, volume, entry_price,
                        exit_price, stop_loss, take_profit, broker_response_code,
                        broker_response_description, error_message, net_profit,
                        commission, swap, notes)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        entry.timestamp.isoformat() if entry.timestamp else None,
                        entry.event_type, entry.ticket, entry.symbol,
                        entry.direction.name if entry.direction else None,
                        entry.volume, entry.entry_price, entry.exit_price,
                        entry.stop_loss, entry.take_profit,
                        entry.broker_response_code, entry.broker_response_description,
                        entry.error_message, entry.net_profit,
                        entry.commission, entry.swap, entry.notes,
                    ),
                )
                conn.commit()
                return cursor.lastrowid
            finally:
                conn.close()

    def add_system(self, entry: SystemJournalEntry) -> int:
        """Add a system journal entry. Returns the new ID."""
        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.execute(
                    """INSERT INTO system_journal
                       (timestamp, event_type, severity, message, component, details)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        entry.timestamp.isoformat() if entry.timestamp else None,
                        entry.event_type, entry.severity, entry.message,
                        entry.component, entry.details,
                    ),
                )
                conn.commit()
                return cursor.lastrowid
            finally:
                conn.close()

    def get_decisions(
        self,
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
        symbol: Optional[str] = None,
        decision: Optional[str] = None,
        limit: int = 1000,
    ) -> list[dict]:
        """Get decision journal entries with filtering."""
        query = "SELECT * FROM decision_journal WHERE 1=1"
        params = []

        if from_time:
            query += " AND timestamp >= ?"
            params.append(from_time.isoformat())
        if to_time:
            query += " AND timestamp <= ?"
            params.append(to_time.isoformat())
        if symbol:
            query += " AND symbol = ?"
            params.append(symbol)
        if decision:
            query += " AND decision = ?"
            params.append(decision.upper())

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute(query, params)
                return [dict(row) for row in cursor.fetchall()]
            finally:
                conn.close()

    def get_executions(
        self,
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
        symbol: Optional[str] = None,
        event_type: Optional[str] = None,
        limit: int = 1000,
    ) -> list[dict]:
        """Get execution journal entries with filtering."""
        query = "SELECT * FROM execution_journal WHERE 1=1"
        params = []

        if from_time:
            query += " AND timestamp >= ?"
            params.append(from_time.isoformat())
        if to_time:
            query += " AND timestamp <= ?"
            params.append(to_time.isoformat())
        if symbol:
            query += " AND symbol = ?"
            params.append(symbol)
        if event_type:
            query += " AND event_type = ?"
            params.append(event_type)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute(query, params)
                return [dict(row) for row in cursor.fetchall()]
            finally:
                conn.close()

    def get_system_log(
        self,
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
        severity: Optional[str] = None,
        component: Optional[str] = None,
        limit: int = 1000,
    ) -> list[dict]:
        """Get system journal entries with filtering."""
        query = "SELECT * FROM system_journal WHERE 1=1"
        params = []

        if from_time:
            query += " AND timestamp >= ?"
            params.append(from_time.isoformat())
        if to_time:
            query += " AND timestamp <= ?"
            params.append(to_time.isoformat())
        if severity:
            query += " AND severity = ?"
            params.append(severity)
        if component:
            query += " AND component = ?"
            params.append(component)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute(query, params)
                return [dict(row) for row in cursor.fetchall()]
            finally:
                conn.close()

    def search(
        self,
        query: str,
        journal_type: str = "decisions",  # "decisions", "executions", "system"
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
        symbol: Optional[str] = None,
        event_type: Optional[str] = None,
        limit: int = 1000,
    ) -> list[dict]:
        """Search journal entries by text query.

        Args:
            query: Text search term.
            journal_type: Which journal to search.
            from_time: Filter by start time.
            to_time: Filter by end time.
            symbol: Filter by symbol (if supported).
            event_type: Filter by event type (if supported).
            limit: Max results.

        Returns:
            Matching journal entries as list of dicts.
        """
        # Escape wildcards in user input
        query = query.replace('%', '\\%').replace('_', '\\_')

        if journal_type == "decisions":
            query_str = """
                SELECT * FROM decision_journal
                WHERE (rationale LIKE ? OR rejection_reason LIKE ? OR rationale LIKE ? OR rejection_reason LIKE ?)
            """
            params = [f"%{query}%", f"%{query}%", f"%{query}%", f"%{query}%"]
            if symbol:
                query_str += " AND symbol = ?"
                params.append(symbol)
            query_str += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)

        elif journal_type == "executions":
            query_str = "SELECT * FROM execution_journal WHERE (error_message LIKE ? OR notes LIKE ?) ORDER BY timestamp DESC LIMIT ?"
            params = [f"%{query}%", f"%{query}%", limit]

        elif journal_type == "system":
            query_str = "SELECT * FROM system_journal WHERE message LIKE ? ORDER BY timestamp DESC LIMIT ?"
            params = [f"%{query}%", limit]

        else:
            return []

        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute(query_str, params)
                return [dict(row) for row in cursor.fetchall()]
            finally:
                conn.close()

    def export_to_csv(
        self,
        journal_type: str = "decisions",
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
        output_path: Optional[str] = None,
    ) -> str:
        """Export journal to CSV format.

        Args:
            journal_type: "decisions", "executions", or "system".
            from_time: Filter by start time.
            to_time: Filter by end time.
            output_path: File path for CSV export.

        Returns:
            Path to the exported CSV file.
        """
        if output_path is None:
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"C:\\Users\\user\\VINDEX_AI_TRADER\\journal_{journal_type}_{timestamp}.csv"

        # Get data
        if journal_type == "decisions":
            data = self.get_decisions(from_time=from_time, to_time=to_time)
            fieldnames = ["timestamp", "symbol", "timeframe", "regime", "strategy",
                         "decision", "entry_price", "stop_loss", "take_profit",
                         "risk_reward_ratio", "score", "confidence", "rationale", "rejection_reason"]
        elif journal_type == "executions":
            data = self.get_executions(from_time=from_time, to_time=to_time)
            fieldnames = ["timestamp", "event_type", "ticket", "symbol", "direction",
                         "volume", "entry_price", "exit_price", "stop_loss",
                         "take_profit", "broker_response_code", "broker_response_description",
                         "error_message", "net_profit", "commission", "swap", "notes"]
        else:  # system
            data = self.get_system_log(from_time=from_time, to_time=to_time)
            fieldnames = ["timestamp", "event_type", "severity", "message", "component", "details"]

        # Write to CSV
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(data)

        return output_path

    def clear(self, journal_type: str) -> int:
        """Clear all entries of a specific journal type.

        Returns:
            Number of entries deleted.
        """
        table = {
            "decisions": "decision_journal",
            "executions": "execution_journal",
            "system": "system_journal",
        }.get(journal_type, "")

        if not table:
            return 0

        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.execute(f"DELETE FROM {table}")
                conn.commit()
                return cursor.rowcount
            finally:
                conn.close()


# Global singleton
_journal: Optional[TradeJournal] = None


def get_journal() -> TradeJournal:
    """Get or create the global TradeJournal singleton."""
    global _journal
    if _journal is None:
        _journal = TradeJournal()
    return _journal
