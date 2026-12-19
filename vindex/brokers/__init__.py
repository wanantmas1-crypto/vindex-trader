"""VINDEX broker package exports (Milestone 2).

Universal broker interface: `BrokerAdapter` is the common interface the
trading intelligence uses (Section 5). Adapters are selected by name from the
registry: the default is the FBS/MetaTrader 5 adapter; the deterministic demo
adapter (Milestone 3) is used for autonomous DEMO operation and testing.
"""

from vindex.brokers.base import (
    BrokerAccount,
    BrokerAdapter,
    BrokerCapabilities,
    BrokerError,
    BrokerSpec,
    BrokerUnavailable,
)
from vindex.brokers.demo_broker import DemoBrokerAdapter
from vindex.brokers.mt5_broker import Mt5BrokerAdapter
from vindex.brokers.registry import available_brokers, get_broker_adapter, select_broker

__all__ = [
    "BrokerAdapter",
    "BrokerAccount",
    "BrokerCapabilities",
    "BrokerError",
    "BrokerSpec",
    "BrokerUnavailable",
    "DemoBrokerAdapter",
    "Mt5BrokerAdapter",
    "available_brokers",
    "get_broker_adapter",
    "select_broker",
]
