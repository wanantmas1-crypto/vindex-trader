import json, os, shutil
from pathlib import Path
from typing import Any, Optional, List, Dict, Tuple

# ── Legacy Data Detection ───────────────────────────────────────────────────

def legacy_data_dirs() -> List[Path]:
    """Return possible legacy Vindex data directories to detect for migration."""
    candidates: List[Path] = []
    # Developer repo root (should not be used, but detect for migration)
    repo_root = Path(__file__).resolve().parents[2]
    # User home .vindex
    home_vindex = Path.home() / ".vindex"
    # LOCALAPPDATA\VindexTrader (current standard)
    local_vindex = Path(os.environ.get("LOCALAPPDATA", "")) / "VindexTrader" if os.environ.get("LOCALAPPDATA") else None
    if local_vindex:
        candidates.append(local_vindex)
    # Also check the repo path for any leftover data (should not be standard, but detect)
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

# ── Safe Backup ───────────────────────────────────────────────────────────────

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
                # recursive copy of subdirs
                sub_backup = backup_dir / item.name
                if backup_data(item, sub_backup):
                    copied += 1
        return copied > 0 or backup_dir.exists()
    except Exception as e:
        print(f"[mt5_manager] Backup failed: {e}")
        return False

# ── Safe Restore ──────────────────────────────────────────────────────────────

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

# ── Database Integrity Check ──────────────────────────────────────────────────

def check_db_integrity(db_path: Path) -> Tuple[bool, str]:
    """Check if a SQLite database is readable and has expected tables."""
    import sqlite3
    try:
        conn = sqlite3.connect(str(db_path))
        conn.execute("PRAGMA integrity_check")
        # Check for expected tables
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cur.fetchall()}
        expected = {"settings", "options_snapshots", "journal_executions", "journal_system"}
        has_expected = bool(tables & expected)
        conn.close()
        ok = has_expected and "integrity_check" not in str(
            conn.execute("PRAGMA integrity_check").fetchone())
        return ok, "OK" if ok else "integrity_or_schema_fail"
    except Exception as e:
        return False, str(e)[:120]

# ── Migration ────────────────────────────────────────────────────────────────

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
        backup_dir = Path(os.environ.get("VINDEX_MIGRATION_BACKUP", "")) if os.environ.get("VINDEX_MIGRATION_BACKUP") else Path(
            "migration_backup")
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
PYEOF
