from __future__ import annotations
import os, sys
from pathlib import Path

APP_NAME = "Vindex_Trader_v1"

def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))

def bundle_dir() -> Path:
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parents[1]

def default_data_dir() -> Path:
    # Portable mode: VINDEX_PORTABLE=1 or portable.flag next to exe
    exe_dir = Path(sys.executable).resolve().parent if is_frozen() else bundle_dir()
    portable_flag = exe_dir / "portable.flag"
    if os.environ.get("VINDEX_PORTABLE") == "1" or portable_flag.exists():
        base = Path(os.environ.get("VINDEX_DATA_DIR") or (exe_dir / "Vindex_Trader_v1Data"))
        return base
    if os.environ.get("VINDEX_DATA_DIR"):
        return Path(os.environ["VINDEX_DATA_DIR"]).expanduser()
    local = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if local:
        return Path(local) / APP_NAME
    return Path.home() / ".vindex"

def ensure_data_layout(data_dir: Path | None = None) -> dict[str, Path]:
    d = (data_dir or default_data_dir()).expanduser().resolve()
    paths = {
        "data_dir": d,
        "config_dir": d / "config",
        "logs_dir": d / "logs",
        "db_dir": d / "db",
        "backups_dir": d / "backups",
        "reports_dir": d / "reports",
        "cache_dir": d / "cache",
        "runtime_dir": d / "runtime",
    }
    for p in paths.values():
        p.mkdir(parents=True, exist_ok=True)
    return paths

def settings_file(data_dir: Path | None = None) -> Path:
    # Keep compatibility: prefer config/settings.json in data dir, fallback to legacy names.
    layout = ensure_data_layout(data_dir)
    p = layout["config_dir"] / "vindex_settings.json"
    return p
