from __future__ import annotations

import ctypes, os, json, glob, sys
from pathlib import Path
from typing import Any, Optional, List, Dict, Tuple

# ── MT5 detection ────────────────────────────────────────────────────────────

_COMMON_PATHS = [
    r"C:\Program Files\MetaTrader 5\terminal64.exe",
    r"C:\Program Files (x86)\MetaTrader 5\terminal64.exe",
    r"D:\Program Files\MetaTrader 5\terminal64.exe",
    r"E:\Program Files\MetaTrader 5\terminal64.exe",
]

def _registry_terminals() -> List[Dict[str, Any]]:
    found = []
    if os.name != "nt":
        return found
    try:
        import winreg
        roots = [
            (winreg.HKEY_CURRENT_USER, r"Software\MetaQuotes\Terminal"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\MetaQuotes\Terminal"),
        ]
        for root, base in roots:
            try:
                key = winreg.OpenKey(root, base)
            except Exception:
                continue
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(key, i)
                    i += 1
                except OSError:
                    break
                try:
                    sk = winreg.OpenKey(key, sub)
                    try:
                        exe, _ = winreg.QueryValueEx(sk, "Path")
                    except Exception:
                        exe = None
                    if exe and os.path.exists(exe):
                        found.append({"path": exe, "source": "registry", "id": sub})
                except Exception:
                    pass
    except Exception:
        pass
    return found

def detect_mt5_installations() -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    seen: set = set()
    def add(path: str, source: str):
        if not path:
            return
        p = os.path.normpath(str(path))
        k = p.lower()
        if k in seen:
            return
        seen.add(k)
        try:
            exec_ok = os.path.exists(p) and os.access(p, os.X_OK)
        except Exception:
            exec_ok = True
        if exec_ok:
            results.append({"path": p, "source": source, "name": Path(p).parent.name})
    for p in _COMMON_PATHS:
        add(p, "common_path")
    for item in _registry_terminals():
        add(item.get("path"), item.get("source", "registry"))
    # scan ProgramFiles(x86) and ProgramFiles for MT5 folders
    _pf: List[str] = []
    _pf.append(os.environ.get("ProgramFiles", r"C:\Program Files"))
    _pf.append(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
    for pf in _pf:
        if not pf:
            continue
        for root, dirs, files in os.walk(pf):
            for d in dirs:
                if "MetaTrader" in d or "MT5" in d or "mt5" in d.lower():
                    mtx = os.path.join(root, d, "terminal64.exe")
                    add(mtx, "programfiles_scan")
    return results

def select_terminal(preferred: Optional[str] = None) -> Dict[str, Any]:
    found = detect_mt5_installations()
    if preferred:
        for t in found:
            if os.path.normcase(t["path"]) == os.path.normcase(preferred):
                return {"selected": t, "found": found}
    if found:
        return {"selected": found[0], "found": found}
    return {"selected": None, "found": found}

# ── MT5 utility functions ───────────────────────────────────────────────────

def needs_mt5_installation() -> bool:
    """Return True if no compatible MT5 installation is detected."""
    return len(detect_mt5_installations()) == 0

def mt5_terminal_path() -> Optional[str]:
    """Return the selected MT5 terminal executable path, or None."""
    r = detect_mt5_installations()
    return r[0]["path"] if r else None

# ── Broker XAUUSD validation ─────────────────────────────────────────────────

def validate_xauusr_symbol(symbol: str) -> Tuple[bool, str]:
    valid = symbol.upper() in ("XAUUSD", "XAU/USD", "GOLD", "GOLD/USD")
    return valid, symbol.upper()

# ── Legacy data detection ───────────────────────────────────────────────────

def legacy_data_dirs() -> List[Path]:
    """Return possible legacy Vindex data directories to detect for migration."""
    candidates: List[Path] = []
    repo_root = Path(__file__).resolve().parents[2]
    home_vindex = Path.home() / ".vindex"
    local_vindex = Path(os.environ.get("LOCALAPPDATA", "")) / "VindexTrader" if os.environ.get("LOCALAPPDATA") else None
    if local_vindex:
        candidates.append(local_vindex)
    if repo_root and repo_root.exists():
        candidates.append(repo_root)
    # Deduplicate while preserving order
    seen: set = set()
    unique: List[Path] = []
    for c in candidates:
        if c not in seen:
            seen.add(c)
            unique.append(c)
    return unique

def backup_data(src_dir: Path, backup_dir: Path) -> bool:
    """Create a backup of src_dir into backup_dir. Returns True on success."""
    try:
        backup_dir.mkdir(parents=True, exist_ok=True)
        copied = 0
        for item in src_dir.iterdir():
            if item.is_file():
                shutil.copy2(item, backup_dir / item.name)
                copied += 1
            elif item.is_dir():
                sub_backup = backup_dir / item.name
                if backup_data(item, sub_backup):
                    copied += 1
        return copied > 0 or backup_dir.exists()
    except Exception as e:
        print(f"[mt5_manager] Backup failed: {e}")
        return False

def restore_data(backup_dir: Path, dst_dir: Path) -> bool:
    """Restore from backup_dir into dst_dir. Returns True on success."""
    try:
        dst_dir.mkdir(parents=True, exist_ok=True)
        restored = 0
        for item in backup_dir.iterdir():
            if item.is_file():
                shutil.copy2(item, dst_dir / item.name)
                restored += 1
            elif item.is_dir():
                sub_dst = dst_dir / item.name
                if restore_data(item, sub_dst):
                    restored += 1
        return restored > 0 or dst_dir.exists()
    except Exception as e:
        print(f"[mt5_manager] Restore failed: {e}")
        return False

def check_db_integrity(db_path: Path) -> Tuple[bool, str]:
    """Check if a SQLite database is readable and has expected tables."""
    import sqlite3
    try:
        conn = sqlite3.connect(str(db_path))
        conn.execute("PRAGMA integrity_check")
        cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cur.fetchall()}
        expected = {"settings", "options_snapshots", "journal_executions", "journal_system"}
        has_expected = bool(tables & expected)
        conn.close()
        ok = has_expected and "integrity_check" not in str(
            conn.execute("PRAGMA integrity_check").fetchone())
        return ok, "OK" if ok else "integrity_or_schema_fail"
    except Exception as e:
        return False, str(e)[:120]

def migrate_data(src_dir: Path, dst_dir: Path) -> Dict[str, Any]:
    """Migrate data from src_dir to dst_dir. Returns status dict."""
    status: Dict[str, Any] = {
        "migrated": False,
        "backed_up": False,
        "integrity_ok": False,
        "records_transferred": 0,
        "error": None,
    }
    try:
        # 1. Backup src before any changes
        backup_dir = Path(os.environ.get("VINDEX_MIGRATION_BACKUP", "migration_backup"))
        backup_dir.mkdir(parents=True, exist_ok=True)
        if backup_data(src_dir, backup_dir):
            status["backed_up"] = True
        else:
            status["error"] = "backup_failed"
            return status
        # 2. Check integrity of backed-up DB
        db_path = backup_dir / "vindex.sqlite"
        if db_path.exists():
            ok, msg = check_db_integrity(db_path)
            status["integrity_ok"] = ok
            if not ok:
                status["error"] = f"integrity_fail:{msg}"
                return status
        # 3. Copy all files from src to dst
        dst_dir.mkdir(parents=True, exist_ok=True)
        records = 0
        for item in src_dir.iterdir():
            dst_item = dst_dir / item.name
            if item.is_file():
                shutil.copy2(item, dst_item)
                # count sqlite records as migrated
                if item.name == "vindex.sqlite":
                    try:
                        import sqlite3
                        conn = sqlite3.connect(str(dst_item))
                        cur = conn.execute("SELECT COUNT(*) FROM settings")
                        records += cur.fetchone()[0]
                        conn.close()
                    except Exception:
                        records += 1
                status["records_transferred"] = records
            elif item.is_dir():
                # recursive copy
                def copy_tree(src_p: Path, dst_p: Path):
                    dst_p.mkdir(parents=True, exist_ok=True)
                    for sub in src_p.iterdir():
                        if sub.is_file():
                            shutil.copy2(sub, dst_p / sub.name)
                        elif sub.is_dir():
                            copy_tree(sub, dst_p / sub.name)
                copy_tree(item, dst_item)
        status["migrated"] = True
        status["records_transferred"] = records
        return status
    except Exception as e:
        status["error"] = str(e)[:200]
        return status