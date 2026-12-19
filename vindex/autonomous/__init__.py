"""VINDEX autonomous package (Milestones 11-12).

Autonomous operation: the TradingLoop runs the operating principle
continuously (Section 19); the AutonomousRunner wires up all components and
handles lifecycle.
"""

from vindex.autonomous.loop import LoopResult, TradingLoop
from vindex.autonomous.runner import AutonomousRunner, run_autonomous
from vindex.autonomous.selector import AdaptiveSelectionEngine, Candidate

__all__ = [
    "LoopResult",
    "TradingLoop",
    "AutonomousRunner",
    "run_autonomous",
    "AdaptiveSelectionEngine",
    "Candidate",
]
