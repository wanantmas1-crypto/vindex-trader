"""Terminal clock normalization (M14.2: market timestamp validation).

The FBS terminal stamps quote and candle timestamps ~2h ahead of the system
clock: the machine runs in E. Africa Standard Time (UTC+3) and the terminal's
`SymbolInfoTick.time` / `time_msc` read as UTC epochs that are ~7200s ahead of
`time.time()` (measured against the real FBS terminal on 2026-11-19:
`tick.time - time.time() ≈ +7200`; the terminal is reached through the
Johannesburg DC per the terminal log).

`TerminalClock` measures the terminal-vs-system offset once (on first use) and
normalizes terminal epochs into the system clock domain by subtracting it.
This is calibration, not a disable of validation: `TickValidator` (stale,
future-dated, duplicate and out-of-order checks) keeps running against the
normalized timestamps and still rejects genuinely stale, invalid or
future-dated data.
"""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class TerminalClock:
    """Measured terminal-vs-system time offset; normalizes terminal epochs to the system domain."""

    offset_seconds: float = 0.0

    @classmethod
    def measure(
        cls, terminal_epoch: float, system_epoch: float | None = None
    ) -> "TerminalClock":
        """Measure the offset between a terminal epoch and the system epoch (seconds)."""
        if system_epoch is None:
            system_epoch = time.time()
        return cls(offset_seconds=float(terminal_epoch) - float(system_epoch))

    def normalize(self, terminal_epoch: float) -> float:
        """Convert a terminal epoch to the system clock domain."""
        return float(terminal_epoch) - self.offset_seconds

    def normalize_msc(self, time_msc: float) -> float:
        """Convert a terminal epoch in milliseconds to the system clock domain."""
        return self.normalize(time_msc / 1000.0)

    def normalize_candle(self, terminal_epoch: float) -> float:
        """Normalize a whole-second candle epoch to the system clock domain.

        Candle timestamps are whole seconds and broker/server clock offsets are
        whole minutes (typically whole hours). The measured offset includes
        sub-second network latency, so applying it verbatim would shift every
        bar off its timeframe boundary. The offset is therefore rounded to the
        nearest minute before subtraction (M14.3); this keeps bars aligned
        instead of embedding measurement noise in historical timestamps.
        """
        offset = round(float(self.offset_seconds) / 60.0) * 60.0
        return float(terminal_epoch) - offset
