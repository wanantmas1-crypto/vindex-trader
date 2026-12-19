"""Session detection and intelligence for XAUUSD (M15.29).

This package provides timezone/DST-aware session classification based on
actual timestamps. It does not hardcode fixed UTC session boundaries into
strategy logic; boundaries are derived from Europe/London and America/New_York
local session definitions using zoneinfo.
"""

from .engine import SessionEngine, SessionInfo, SessionName

__all__ = ["SessionEngine", "SessionInfo", "SessionName"]
