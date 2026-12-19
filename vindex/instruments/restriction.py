"""Permanent XAUUSD-only instrument restriction (2026-11-21).

This module is the single authoritative source for the mandatory
instrument restriction. Every component that may select, validate or execute
a trading instrument must consult it.

The restriction is enforced at multiple layers so that no single component
can weaken it:

- Configuration layer: ``PERMITTED_SYMBOLS`` in ``vindex.config.settings``.
- Validation layer: ``InstrumentRestriction`` in this module.
- Risk layer: ``PreTradeValidator``.
- Execution layer: ``ExecutionGateway``.
- Selection layer: ``AdaptiveSelectionEngine`` and ``InstrumentUniverseManager``.
- Monitoring layer: ``InstrumentRestriction.audit()``.

The restriction applies to:
- Strategy-generated hypotheses.
- Adaptive opportunity selection.
- Manual order requests.
- Recovery and reconciliation procedures.
- Any future automated selector.

It does NOT apply to:
- Read-only market-data discovery (ticks, candles, specs) for any symbol.
- Broker capability discovery.
- Account and position reconciliation.

XAUUSD base symbol: "XAUUSD".
Permitted suffixes identify additional gold contracts and must be
independently validated before use.
"""

from __future__ import annotations

from typing import Iterable

from vindex.config.settings import (
    PERMITTED_SYMBOLS,
    XAUUSD_BASE_SYMBOL,
    XAUUSD_SYMBOL_SUFFIXES,
)


class InstrumentRestrictionError(Exception):
    """Raised when a trading request targets a non-permitted instrument."""


def _normalise_symbol(symbol: str) -> str:
    """Strip whitespace and return the symbol in a canonical form."""
    if symbol is None:
        return ""
    return str(symbol).strip().upper()


def is_xauusd(symbol: str) -> bool:
    """True when ``symbol`` is XAUUSD or a validated XAUUSD broker suffix."""
    normalised = _normalise_symbol(symbol)
    if normalised == XAUUSD_BASE_SYMBOL:
        return True
    upper = normalised.upper()
    base_upper = XAUUSD_BASE_SYMBOL.upper()
    for suffix in XAUUSD_SYMBOL_SUFFIXES:
        if upper == base_upper + suffix.upper():
            return True
    return False


def is_permitted(symbol: str) -> bool:
    """Alias of ``is_xauusd``; the public permission check."""
    return is_xauusd(symbol)


def require_xauusd(symbol: str) -> str:
    """Return the normalised symbol if it is XAUUSD; raise otherwise."""
    normalised = _normalise_symbol(symbol)
    if not is_xauusd(normalised):
        raise InstrumentRestrictionError(
            f"instrument {symbol!r} is not permitted. "
            f"Only XAUUSD is authorised for trading."
        )
    return normalised


def permitted_symbols() -> frozenset:
    """Return the immutable set of permitted symbols."""
    return frozenset(PERMITTED_SYMBOLS)


def filter_instruments(symbols: Iterable[str]) -> list[str]:
    """Return only the XAUUSD symbols from an iterable of candidate symbols."""
    return [s for s in symbols if is_xauusd(s)]


def reject_non_xauusd(symbols: Iterable[str]) -> list[str]:
    """Return the non-XAUUSD symbols that were filtered out."""
    return [s for s in symbols if not is_xauusd(s)]


class InstrumentRestriction:
    """Enforce the XAUUSD-only restriction across the trading stack.

    This class is intentionally stateless: the restriction is a constant
    and must not be tunable at runtime.
    """

    permitted = frozenset(PERMITTED_SYMBOLS)
    base_symbol = XAUUSD_BASE_SYMBOL
    allowed_suffixes = tuple(XAUUSD_SYMBOL_SUFFIXES)

    @staticmethod
    def check(symbol: str) -> bool:
        return is_xauusd(symbol)

    @staticmethod
    def enforce(symbol: str) -> str:
        return require_xauusd(symbol)

    @staticmethod
    def filter(symbols: Iterable[str]) -> list[str]:
        return filter_instruments(symbols)

    @staticmethod
    def audit(symbol: str) -> dict:
        """Return a structured audit record for a symbol request."""
        normalised = _normalise_symbol(symbol)
        return {
            "symbol": normalised,
            "is_xauusd": is_xauusd(normalised),
            "permitted": is_xauusd(normalised),
            "base_symbol": XAUUSD_BASE_SYMBOL,
            "restriction": "XAUUSD_ONLY",
            "verdict": "ALLOWED" if is_xauusd(normalised) else "REJECTED",
        }

    @staticmethod
    def audit_many(symbols: Iterable[str]) -> list[dict]:
        return [InstrumentRestriction.audit(s) for s in symbols]