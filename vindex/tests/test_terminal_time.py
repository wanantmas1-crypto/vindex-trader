"""Tests for terminal clock normalization (M14.2 market timestamp validation)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from vindex.market.data_validation import IssueKind, TickValidator
from vindex.market.terminal_time import TerminalClock
from vindex.models import Tick

SYSTEM_EPOCH = 1795093834.0  # 2026-11-19T12:43:34Z (system clock, UTC)
TERMINAL_EPOCH = SYSTEM_EPOCH + 7200.0  # terminal timestamps ~2h ahead of the system clock


def _tick(epoch_seconds: float) -> Tick:
    return Tick(
        symbol="XAUUSD",
        time=datetime.fromtimestamp(epoch_seconds, tz=timezone.utc),
        bid=3711.62,
        ask=3711.85,
        spread=0.23,
    )


def test_measure_offset_is_terminal_minus_system():
    clock = TerminalClock.measure(TERMINAL_EPOCH, SYSTEM_EPOCH)
    assert clock.offset_seconds == pytest.approx(7200.0)


def test_normalize_terminal_epoch_to_system_domain():
    clock = TerminalClock.measure(TERMINAL_EPOCH, SYSTEM_EPOCH)
    assert clock.normalize(TERMINAL_EPOCH) == pytest.approx(SYSTEM_EPOCH)
    # The system epoch is 2h behind the terminal epoch; normalization maps back.
    assert clock.normalize(SYSTEM_EPOCH) == pytest.approx(SYSTEM_EPOCH - 7200.0)


def test_normalize_msc():
    clock = TerminalClock.measure(TERMINAL_EPOCH, SYSTEM_EPOCH)
    assert clock.normalize_msc(TERMINAL_EPOCH * 1000.0) == pytest.approx(SYSTEM_EPOCH)


def test_validator_accepts_normalized_ticks():
    now = datetime.fromtimestamp(SYSTEM_EPOCH, tz=timezone.utc)
    validator = TickValidator(symbol="XAUUSD")
    issues = validator.add(_tick(SYSTEM_EPOCH), now=now)
    assert issues == []


def test_validator_rejects_genuinely_future_ticks():
    now = datetime.fromtimestamp(SYSTEM_EPOCH, tz=timezone.utc)
    validator = TickValidator(symbol="XAUUSD")
    issues = validator.add(_tick(SYSTEM_EPOCH + 120.0), now=now)
    assert any(issue.kind == IssueKind.FUTURE_DATED for issue in issues)


def test_validator_rejects_stale_ticks():
    now = datetime.fromtimestamp(SYSTEM_EPOCH, tz=timezone.utc)
    validator = TickValidator(symbol="XAUUSD")
    issues = validator.add(_tick(SYSTEM_EPOCH - 400.0), now=now)
    assert any(issue.kind == IssueKind.STALE for issue in issues)


def test_normalize_candle_keeps_timeframe_alignment():
    """Candle normalization removes only the integer clock offset (M14.3).

    The measured offset includes sub-second latency; applying it blindly to
    whole-second candle epochs would misalign every bar from its boundary.
    """
    clock = TerminalClock(offset_seconds=7200.76)
    raw = 1795099500  # M15 boundary in terminal time (divisible by 900)
    normalized = clock.normalize_candle(raw)
    assert normalized == 1795092300
    assert normalized % 900 == 0
    # Tick normalization still uses the full measured offset.
    assert clock.normalize(raw) == pytest.approx(raw - 7200.76)


def test_normalize_candle_does_not_make_old_data_recent():
    """An old (1996) raw candle epoch stays old after normalization."""
    clock = TerminalClock(offset_seconds=7200.76)
    raw = 826588800  # 1996-03-12 terminal epoch
    normalized = clock.normalize_candle(raw)
    year = datetime.fromtimestamp(normalized, tz=timezone.utc).year
    assert year == 1996
