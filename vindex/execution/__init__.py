"""VINDEX execution package (Milestone 10).

Execution: central execution gateway, position reconciliation and position
management (Sections 12, 13). Strategies never submit orders directly — the
gateway is the single execution path; the risk engine is never bypassed.
"""

from vindex.execution.execution_gateway import ExecutionGateway, ExecutionApproval
from vindex.execution.position_manager import PositionManager
from vindex.execution.reconciler import Reconciler

__all__ = [
    "ExecutionGateway",
    "ExecutionApproval",
    "PositionManager",
    "Reconciler",
]
