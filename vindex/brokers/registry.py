"""Broker adapter registry and selection (Milestone 2).

Adapters are named and lazy-imported. `select_broker` fails safe: it raises
`BrokerUnavailable` when the configured broker cannot provide its essential
information (Section 5: do not fabricate broker information; block affected
trading operations safely).
"""

from __future__ import annotations

from importlib import import_module
from typing import Optional

from vindex.brokers.base import BrokerAdapter, BrokerUnavailable
from vindex.config.settings import Settings

_ADAPTERS = {
    "fbs_mt5": "vindex.brokers.mt5_broker:Mt5BrokerAdapter",
    "demo": "vindex.brokers.demo_broker:DemoBrokerAdapter",
}


def get_broker_adapter(name: Optional[str] = None) -> BrokerAdapter:
    """Create a broker adapter by name (default: fbs_mt5, the FBS/MT5 broker)."""
    name = name or "fbs_mt5"
    if name not in _ADAPTERS:
        raise BrokerUnavailable(
            f"unknown broker adapter: {name!r} (known: {sorted(_ADAPTERS)})"
        )
    module_path, class_name = _ADAPTERS[name].split(":")
    cls = getattr(import_module(module_path), class_name)
    return cls()


def available_brokers() -> dict:
    """Availability check per adapter name (safe: never raises)."""
    result = {}
    for name in _ADAPTERS:
        try:
            adapter = get_broker_adapter(name)
            result[name] = bool(adapter.is_available())
        except Exception:
            result[name] = False
    return result


def select_broker(settings: Settings) -> BrokerAdapter:
    """Select and verify the configured broker adapter.

    Fails safe: raises `BrokerUnavailable` when the configured broker cannot
    provide essential information. Trading is blocked rather than guessed.
    """
    adapter = get_broker_adapter(settings.broker_name)
    if hasattr(adapter, "initialize"):
        adapter.initialize()
    adapter.discover()  # raises BrokerUnavailable when unusable
    return adapter
