"""Read-only reconciliation of the VINDEX journal against MT5 deals.

The journal stores signal/expected prices and, in older rows, an understated
P&L. MT5 deals are authoritative for realised results. This module groups
deals by ``position_id`` (one position can produce partial-close deals) and
compares the broker's net result (profit + commission + swap) with the journal
row for the same ticket.

Read-only by construction: it never sends orders, modifies positions or writes
to the database. Callers may inject journal rows/deals for tests; otherwise it
reads the local SQLite journal and MT5 history.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Optional

try:
    import MetaTrader5 as mt5  # type: ignore
except Exception:  # pragma: no cover - MT5 is Windows-only
    mt5 = None

DEFAULT_DB_PATH = os.path.expanduser("~/.vindex/vindex.sqlite")
CENT_TOLERANCE = 0.01


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _as_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _direction_value(value: Any) -> str:
    if value is None:
        return ""
    return str(getattr(value, "value", value)).upper()


def load_journal_rows(db_path: str = DEFAULT_DB_PATH, limit: int = 1000) -> list[dict]:
    """Read closed journal rows (read-only SQLite connection)."""
    if not os.path.exists(db_path):
        return []
    uri = f"file:{db_path}?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT ticket, symbol, direction, volume, entry_price, exit_price,"
            " exit_time, gross_profit, cost, net_profit, risk_usd, created_at"
            " FROM trade_journal WHERE ticket IS NOT NULL AND exit_price IS NOT NULL"
            " ORDER BY created_at DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        con.close()


def load_mt5_deals(from_time: datetime, to_time: datetime, symbol: Optional[str] = None):
    """Read MT5 deal history. Returns [] when MT5 is unavailable.

    The MT5 build used here rejects the `group` argument for history queries
    ("Invalid arguments"), so query without it and filter by symbol locally.
    """
    if mt5 is None:
        return []
    try:
        if not mt5.terminal_info():
            return []
        deals = mt5.history_deals_get(from_time, to_time)
        result = list(deals or [])
        if symbol:
            wanted = symbol.upper()
            result = [d for d in result if str(_get(d, "symbol", "") or "").upper() == wanted]
        return result
    except Exception:
        return []


def group_deals_by_position(deals: Iterable[Any]) -> dict[int, dict]:
    """Aggregate deals into per-position broker net results."""
    grouped: dict[int, dict] = {}
    for deal in deals:
        position_id = int(_get(deal, "position_id", 0) or 0)
        if position_id <= 0:
            continue
        symbol = str(_get(deal, "symbol", "") or "")
        if symbol and symbol.upper() != "XAUUSD":
            continue
        deal_type = _get(deal, "type", _get(deal, "deal_type"))
        # Skip balance/credit/other non-trade deals where the API exposes them.
        # Accept both MT5 numeric constants and normalized string/int codes.
        if deal_type is not None:
            buy = getattr(mt5, "DEAL_TYPE_BUY", 0) if mt5 is not None else 0
            sell = getattr(mt5, "DEAL_TYPE_SELL", 1) if mt5 is not None else 1
            allowed = {buy, sell, 0, 1, '0', '1', str(buy), str(sell), 'DEAL_TYPE_BUY', 'DEAL_TYPE_SELL'}
            if deal_type not in allowed:
                # Some providers use different enums; if it carries profit/commission it's likely a trade deal.
                has_money = any(_as_float(_get(deal, k, 0.0)) != 0.0 for k in ('profit', 'commission', 'swap', 'fee'))
                if not has_money:
                    continue
        entry = grouped.setdefault(
            position_id,
            {
                "ticket": position_id,
                "symbol": symbol,
                "volume": 0.0,
                "profit": 0.0,
                "commission": 0.0,
                "swap": 0.0,
                "net_profit": 0.0,
                "magic": int(_get(deal, "magic", 0) or 0),
                "deals": 0,
                "first_time": None,
                "last_time": None,
            },
        )
        entry["volume"] += _as_float(_get(deal, "volume", 0.0))
        entry["profit"] += _as_float(_get(deal, "profit", 0.0))
        entry["commission"] += _as_float(_get(deal, "commission", 0.0))
        entry["swap"] += _as_float(_get(deal, "swap", 0.0))
        entry["fee"] = entry.get("fee", 0.0) + _as_float(_get(deal, "fee", 0.0))
        entry["deals"] += 1
        magic = int(_get(deal, "magic", 0) or 0)
        if magic:
            entry["magic"] = magic
        when = _get(deal, "time", None)
        if when is not None:
            stamp = float(when)
            if entry["first_time"] is None or stamp < entry["first_time"]:
                entry["first_time"] = stamp
            if entry["last_time"] is None or stamp > entry["last_time"]:
                entry["last_time"] = stamp
    for entry in grouped.values():
        entry["net_profit"] = entry["profit"] + entry["commission"] + entry["swap"] + _as_float(entry.get("fee", 0.0))
    return grouped


def reconcile(
    journal_rows: Iterable[dict],
    deals: Iterable[Any],
    *,
    tolerance: float = CENT_TOLERANCE,
    now: Optional[datetime] = None,
) -> dict:
    """Compare journal rows with broker deals grouped by position ticket."""
    grouped = group_deals_by_position(deals)
    rows: list[dict] = []
    matched_ids: set[int] = set()

    for jrow in journal_rows:
        ticket = int(_as_float(jrow.get("ticket")))
        if ticket <= 0:
            continue
        journal_net = _as_float(jrow.get("net_profit"))
        if journal_net == 0.0:
            journal_net = _as_float(jrow.get("gross_profit")) - _as_float(jrow.get("cost"))
        deal = grouped.get(ticket)
        risk_usd = _as_float(jrow.get("risk_usd"))
        item = {
            "ticket": ticket,
            "symbol": jrow.get("symbol") or "",
            "direction": _direction_value(jrow.get("direction")),
            "volume": _as_float(jrow.get("volume")),
            "journal_net": round(journal_net, 2),
            "risk_usd": round(risk_usd, 2),
            "matched": deal is not None,
        }
        if deal is None:
            item.update(
                {
                    "mt5_net": None,
                    "difference": None,
                    "mt5_profit": None,
                    "mt5_commission": None,
                    "mt5_swap": None,
                }
            )
        else:
            matched_ids.add(ticket)
            mt5_net = float(deal["net_profit"])
            difference = journal_net - mt5_net
            item.update(
                {
                    "mt5_net": round(mt5_net, 2),
                    "difference": round(difference, 2),
                    "within_tolerance": abs(difference) <= tolerance,
                    "mt5_profit": round(float(deal["profit"]), 2),
                    "mt5_commission": round(float(deal["commission"]), 2),
                    "mt5_swap": round(float(deal["swap"]), 2),
                    "mt5_deals": int(deal["deals"]),
                    "mt5_magic": int(deal["magic"]),
                }
            )
            if risk_usd > 0:
                item["r_multiple"] = round(mt5_net / risk_usd, 4)
        rows.append(item)

    unmatched = [d for pid, d in grouped.items() if pid not in matched_ids]
    matched_rows = [r for r in rows if r.get("matched")]
    mismatches = [r for r in matched_rows if not r.get("within_tolerance", False)]
    journal_total = sum(float(r["journal_net"]) for r in rows)
    journal_matched_total = sum(float(r["journal_net"]) for r in matched_rows)
    mt5_matched_total = sum(float(r["mt5_net"] or 0.0) for r in matched_rows)
    unmatched_bot = [d for d in unmatched if int(d.get("magic") or 0) == 20261201]
    all_matched = bool(rows) and len(matched_rows) == len(rows)
    return {
        "generated_at": (now or datetime.now(timezone.utc)).isoformat(),
        "source": "mt5_deals+journal",
        "data_status": "OK" if grouped else "NO_MT5_DEALS",
        "read_only": True,
        "journal_rows": len(rows),
        "matched_rows": len(matched_rows),
        "unmatched_journal_rows": len(rows) - len(matched_rows),
        "mt5_positions_seen": len(grouped),
        "unmatched_mt5_positions": len(unmatched),
        "unmatched_bot_mt5_positions": len(unmatched_bot),
        "journal_net_total": round(journal_total, 2),
        "journal_net_matched": round(journal_matched_total, 2),
        "mt5_net_matched": round(mt5_matched_total, 2),
        "difference_net": round(journal_matched_total - mt5_matched_total, 2),
        "mismatch_count": len(mismatches),
        "tolerance": tolerance,
        # Only claim reconciliation when every journal row matched a broker
        # position and every matched row agreed within tolerance.
        "reconciled": all_matched and not mismatches,
        "note": (
            "MT5 deals are authoritative. Journal entries are not evidence until "
            "they match the broker net result (profit + commission + swap)."
        ),
        "rows": rows,
        "mismatches": mismatches,
        "unmatched_mt5": [
            {
                "ticket": int(d["ticket"]),
                "net_profit": round(float(d["net_profit"]), 2),
                "magic": int(d["magic"]),
                "deals": int(d["deals"]),
            }
            for d in unmatched[:50]
        ],
    }


def reconcile_journal_with_mt5(
    *,
    db_path: str = DEFAULT_DB_PATH,
    days: int = 90,
    symbol: str = "XAUUSD",
    journal_rows: Optional[Iterable[dict]] = None,
    deals: Optional[Iterable[Any]] = None,
    now: Optional[datetime] = None,
) -> dict:
    """Convenience wrapper: read the journal and MT5 history, then reconcile."""
    now = now or datetime.now(timezone.utc)
    rows = list(journal_rows) if journal_rows is not None else load_journal_rows(db_path)
    if deals is None:
        deals = load_mt5_deals(now - timedelta(days=int(days)), now, symbol=symbol)
    result = reconcile(rows, deals, now=now)
    result["window_days"] = int(days)
    result["symbol"] = symbol
    return result
