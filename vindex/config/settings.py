"""VINDEX settings and hard risk ceilings (Milestone 1).

Hard risk ceilings are constants in this module. The rest of the system must
preserve them and must never silently weaken them beyond configured limits:

- MAX_INITIAL_RISK_PCT: 3.0% of equity per position (user-authorized 2026-12-01, lowered).
- MAX_SIMULTANEOUS_POSITIONS: 2 (user-authorized 2026-12-01, lowered).
- MAX_COMBINED_OPEN_RISK_PCT: 4.0% of equity total open risk (user-authorized 2026-12-01, lowered).
- MAX_DAILY_LOSS_PCT: 5.0% (user-authorized 2026-12-01, lowered).
- MAX_WEEKLY_LOSS_PCT: 10.0% (user-authorized 2026-12-01, lowered).
- MAX_MARGIN_ALLOCATION_PCT: 25% of free margin per new trade.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

TRADING_MODES = ("DEMO", "LIVE")
DEFAULT_BROKER = "fbs_mt5"

# --- Hard risk ceilings (Section 10: not optimisation parameters) ----------------

MAX_INITIAL_RISK_PCT = 3.0        # maximum initial risk per position (equity %) - user authorized 2026-12-01 (lowered)
MAX_SIMULTANEOUS_POSITIONS = 2    # maximum simultaneous positions - user authorized 2026-12-01 (lowered)
MAX_COMBINED_OPEN_RISK_PCT = 4.0  # maximum combined open risk (equity %) - user authorized 2026-12-01 (lowered)
MAX_DAILY_LOSS_PCT = 5.0           # maximum daily loss (equity %) - user authorized 2026-12-01 (lowered)
MAX_WEEKLY_LOSS_PCT = 10.0         # maximum weekly loss (equity %) - user authorized 2026-12-01 (lowered)
MAX_MARGIN_ALLOCATION_PCT = 25.0  # per new trade, of free margin

# --- PERMANENT INSTRUMENT RESTRICTION: XAUUSD only (2026-11-21) -----------------
# This is a mandatory, system-wide trading requirement. It is enforced at the
# configuration, risk, execution, selection and monitoring layers.
#
# XAUUSD (gold priced in USD) is the ONLY permitted trading instrument.
# - No other instruments may be traded, ever.
# - The system must NOT automatically switch to another instrument when gold
#   is unaffordable or lacks a trading opportunity. It must WAIT.
# - Broker-specific gold symbol suffixes (XAUUSD.min, XAUUSD.ecn, etc.) are
#   permitted ONLY when independently validated as genuine gold priced in USD.
# - Different contract sizes are permitted for the same underlying instrument.
#
# This constant is read-only at runtime. It must never be widened.
PERMITTED_SYMBOLS = frozenset({"XAUUSD"})

# Symbol suffixes that may identify additional XAUUSD contracts on a broker.
# Each must be independently validated before use.
XAUUSD_SYMBOL_SUFFIXES = (".min", ".ecn", ".pro", ".std", ".c", ".m", ".icn", ".l", ".j")

# Tolerance for normalising suffixes when checking whether a symbol is XAUUSD.
XAUUSD_BASE_SYMBOL = "XAUUSD"


# --- M14.3: configurable market-data quality requirements per timeframe ---------
# Defaults are the acceptance targets from M14.3 (M14_3_REPORT.md); each
# timeframe has its own minimum history and maximum permitted candle age so
# different indicators get different history lengths (not one universal
# threshold).
MARKET_DATA_MIN_CANDLES: dict = {
    "M1": 100,
    "M5": 100,
    "M15": 500,
    "M30": 100,
    "H1": 300,
    "H4": 150,
    "D1": 60,
}
MARKET_DATA_MAX_CANDLE_AGE_SECONDS: dict = {
    "M1": 10 * 60,      # 10m
    "M5": 3 * 3600,     # 3h
    "M15": 24 * 3600,   # 1d
    "M30": 6 * 3600,    # 6h
    "H1": 7 * 86400,    # 1 week
    "H4": 30 * 86400,   # 30 days
    "D1": 180 * 86400,  # ~6 months
}


@dataclass(frozen=True)
class RiskCeilings:
    """The hard risk limits. Defaults are the Section 10 values.

    Raising any of these is an explicit, audited decision; RiskEngine refuses
    any ceiling above the documented hard limits.
    """

    max_initial_risk_pct: float = MAX_INITIAL_RISK_PCT
    max_simultaneous_positions: int = MAX_SIMULTANEOUS_POSITIONS
    max_combined_open_risk_pct: float = MAX_COMBINED_OPEN_RISK_PCT
    max_daily_loss_pct: float = MAX_DAILY_LOSS_PCT
    max_weekly_loss_pct: float = MAX_WEEKLY_LOSS_PCT
    max_margin_allocation_pct: float = MAX_MARGIN_ALLOCATION_PCT

    def __post_init__(self) -> None:
        # Never allow the system to silently raise the hard lines.
        if self.max_initial_risk_pct > MAX_INITIAL_RISK_PCT:
            raise ValueError(f"max_initial_risk_pct cannot exceed {MAX_INITIAL_RISK_PCT}% (hard limit)")
        if self.max_combined_open_risk_pct > MAX_COMBINED_OPEN_RISK_PCT:
            raise ValueError(f"max_combined_open_risk_pct cannot exceed {MAX_COMBINED_OPEN_RISK_PCT}% (hard limit)")
        if self.max_daily_loss_pct > MAX_DAILY_LOSS_PCT:
            raise ValueError(f"max_daily_loss_pct cannot exceed {MAX_DAILY_LOSS_PCT}% (hard limit)")
        if self.max_weekly_loss_pct > MAX_WEEKLY_LOSS_PCT:
            raise ValueError(f"max_weekly_loss_pct cannot exceed {MAX_WEEKLY_LOSS_PCT}% (hard limit)")
        if self.max_margin_allocation_pct > MAX_MARGIN_ALLOCATION_PCT:
            raise ValueError(f"max_margin_allocation_pct cannot exceed {MAX_MARGIN_ALLOCATION_PCT}% (hard limit)")
        if self.max_simultaneous_positions > MAX_SIMULTANEOUS_POSITIONS:
            raise ValueError(f"max_simultaneous_positions cannot exceed {MAX_SIMULTANEOUS_POSITIONS} (hard limit)")


def _default_data_dir() -> Path:
    return Path.home() / ".vindex"


@dataclass
class Settings:
    """System settings for VINDEX.

    Trading mode defaults to DEMO (Section 19: LIVE stays disabled unless
    explicitly authorised separately).
    """

    broker_name: str = DEFAULT_BROKER
    trading_mode: str = "DEMO"
    live_authorized: bool = False  # separate LIVE authorisation (Section 19)
    symbol: str = "XAUUSD"
    default_timeframe: str = "H1"
    allowed_timeframes: tuple = ("M1", "M5", "M15", "M30", "H1", "H4", "D1")
    adaptive_selection_enabled: bool = False
    adaptive_universe_limit: int = 20
    micro_account_adaptive: bool = True
    adaptive_scalping_enabled: bool = True  # legacy flag; default path does not auto-inject scalping
    legacy_scalping_enabled: bool = False
    adaptive_timeframes: tuple = ("M1", "M5", "M15", "H1", "H4")
    adaptive_max_candidates: int = 2
    vidollar_min_score: float = 0.62  # M15.37 configurable minimum setup score
    risk: RiskCeilings = field(default_factory=RiskCeilings)
    market_data_min_candles: dict = field(
        default_factory=lambda: dict(MARKET_DATA_MIN_CANDLES)
    )
    market_data_max_candle_age_seconds: dict = field(
        default_factory=lambda: dict(MARKET_DATA_MAX_CANDLE_AGE_SECONDS)
    )
    # M14.3 Section 4: tick-to-candle reconstruction stays disabled until its
    # accuracy is independently validated against genuine MT5 tick history.
    tick_fallback_enabled: bool = False
    project_root: Path = field(default_factory=Path.cwd)
    data_dir: Path = field(default_factory=_default_data_dir)
    log_file: Optional[Path] = None
    db_path: Optional[Path] = None
    loop_interval_seconds: float = 5.0
    emergency_stop_file: Optional[Path] = None
    # Pass 4+/6 flags - defaults safe/off
    slot2_enabled: bool = True
    slot3_enabled: bool = False
    extension_sizing_enabled: bool = False
    exit_learner_mode: str = "shadow"  # off | shadow | live
    pullback_variant: str = "V0"
    exit_profile: str = "current"  # current | risk_reduce
    small_account_mode: str = "auto"  # auto | on | off
    small_account_equity_threshold: float = 500.0
    small_account_max_trades_per_day: int = 8
    # User-configurable limits/targets (safety: cannot exceed hard ceilings)
    per_trade_risk_pct: float = 1.0
    daily_profit_target_usd: float = 0.0
    weekly_profit_target_usd: float = 0.0
    monthly_profit_target_usd: float = 0.0
    max_daily_drawdown_pct: float = MAX_DAILY_LOSS_PCT
    max_weekly_drawdown_pct: float = MAX_WEEKLY_LOSS_PCT
    max_monthly_drawdown_pct: float = 60.0

    def __post_init__(self) -> None:
        if self.trading_mode not in TRADING_MODES:
            raise ValueError(f"trading_mode must be one of {TRADING_MODES}, got {self.trading_mode!r}")
        if self.project_root is not None:
            self.project_root = Path(self.project_root)
        if self.data_dir is not None:
            self.data_dir = Path(self.data_dir)
        if self.db_path is None:
            self.db_path = (self.data_dir or Path.cwd()) / "vindex.sqlite"
        if self.emergency_stop_file is None:
            self.emergency_stop_file = self.data_dir / "emergency_stop.json"
        # Clamp user limits to hard safety ceilings (never raise)
        self.per_trade_risk_pct = max(0.01, min(float(self.per_trade_risk_pct), float(MAX_INITIAL_RISK_PCT)))
        self.max_daily_drawdown_pct = max(0.1, min(float(self.max_daily_drawdown_pct), float(MAX_DAILY_LOSS_PCT)))
        self.max_weekly_drawdown_pct = max(0.1, min(float(self.max_weekly_drawdown_pct), float(MAX_WEEKLY_LOSS_PCT)))
        self.max_monthly_drawdown_pct = max(0.1, min(float(self.max_monthly_drawdown_pct), 100.0))
        self.daily_profit_target_usd = max(0.0, float(self.daily_profit_target_usd))
        self.weekly_profit_target_usd = max(0.0, float(self.weekly_profit_target_usd))
        self.monthly_profit_target_usd = max(0.0, float(self.monthly_profit_target_usd))

    def live_enabled(self) -> bool:
        """True only when LIVE mode AND the separate authorisation are both present."""
        return self.trading_mode == "LIVE" and self.live_authorized

    def demo_enabled(self) -> bool:
        """True unless live trading is explicitly authorised and activated (Section 19)."""
        return not self.live_enabled()

    def effective_max_simultaneous_positions(self) -> int:
        # Pass 6: cap of 3 is original ceiling; slot3_enabled defaults FALSE.
        cap = 3 if bool(getattr(self, "slot3_enabled", False)) else 2
        configured = int(getattr(self.risk, "max_simultaneous_positions", cap))
        return max(1, min(configured, cap, 3))

    def to_dict(self) -> dict:
        d = asdict(self)
        d["project_root"] = str(self.project_root)
        d["data_dir"] = str(self.data_dir)
        d["db_path"] = str(self.db_path)
        d["emergency_stop_file"] = str(self.emergency_stop_file) if self.emergency_stop_file else None
        d["log_file"] = str(self.log_file) if self.log_file else None
        return d


def _env_override(settings: Settings) -> Settings:
    """Apply documented environment overrides."""
    if os.environ.get("VINDEX_BROKER"):
        settings.broker_name = os.environ["VINDEX_BROKER"]
    if os.environ.get("VINDEX_SYMBOL"):
        settings.symbol = os.environ["VINDEX_SYMBOL"]
    if os.environ.get("VINDEX_TRADING_MODE"):
        settings.trading_mode = os.environ["VINDEX_TRADING_MODE"].upper()
    if os.environ.get("VINDEX_LIVE_AUTHORIZED") == "1":
        settings.live_authorized = True
    return settings


def _resolve_settings_path(path: Optional[Path] = None) -> Path:
    if path:
        return Path(path)
    env = os.environ.get("VINDEX_SETTINGS_PATH")
    if env:
        return Path(env).expanduser()
    try:
        from vindex.app_paths import settings_file
        p = settings_file()
        if p.exists():
            return p
    except Exception:
        pass
    cwd = Path.cwd() / "vindex_settings.json"
    if cwd.exists():
        return cwd
    try:
        from vindex.app_paths import settings_file
        return settings_file()
    except Exception:
        return cwd


def load_settings(path: Optional[Path] = None) -> Settings:
    """Load settings from vindex_settings.json if present; fail safe to defaults."""
    path = _resolve_settings_path(path)
    settings = Settings()
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                if "risk" in data and isinstance(data["risk"], dict):
                    settings.risk = RiskCeilings(**data["risk"])
                for key in ("broker_name", "trading_mode", "symbol", "live_authorized",
                            "adaptive_selection_enabled", "adaptive_universe_limit",
                            "micro_account_adaptive", "adaptive_scalping_enabled",
                            "legacy_scalping_enabled", "vidollar_min_score",
                            "adaptive_timeframes", "adaptive_max_candidates",
                            "slot2_enabled", "slot3_enabled", "extension_sizing_enabled",
                            "exit_learner_mode", "pullback_variant", "exit_profile", "small_account_mode", "small_account_equity_threshold", "small_account_max_trades_per_day",
                            "per_trade_risk_pct", "daily_profit_target_usd", "weekly_profit_target_usd", "monthly_profit_target_usd",
                            "max_daily_drawdown_pct", "max_weekly_drawdown_pct", "max_monthly_drawdown_pct"):
                    if key in data:
                        setattr(settings, key, data[key])
        except (json.JSONDecodeError, TypeError, ValueError):
            # Fail safe: keep defaults rather than half-applying a corrupt file.
            pass
    settings = _env_override(settings)
    # If packaged/user-data layout is active and paths are unset/default, prefer app-data dirs.
    try:
        from vindex.app_paths import ensure_data_layout
        layout = ensure_data_layout()
        if os.environ.get("VINDEX_DATA_DIR") or os.environ.get("VINDEX_PORTABLE") == "1" or getattr(__import__('sys'), 'frozen', False):
            settings.data_dir = layout["data_dir"]
            if settings.db_path is None or str(settings.db_path).endswith("vindex.sqlite"):
                settings.db_path = layout["db_dir"] / "vindex.sqlite"
            if settings.log_file is None:
                settings.log_file = layout["logs_dir"] / "vindex.log"
    except Exception:
        pass
    return settings


def save_settings(settings: Settings, path: Optional[Path] = None) -> Path:
    path = _resolve_settings_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings.to_dict(), indent=2) + "\n", encoding="utf-8")
    return path

VINDEX_BOT_MAGIC = 20261201
VINDEX_BOT_TAG = 'VINDEX_TPS'

