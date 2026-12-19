"""VINDEX market package (Milestones 4-5).

Market data: validation, tick store, candle building, data manager.
"""

from vindex.market.candle_builder import CandleBuilder, timeframe_step_seconds
from vindex.market.data_manager import DataManager
from vindex.market.data_validation import (
    Candle,
    DatasetQuality,
    DataIssue,
    IssueKind,
    TickValidator,
    classify_dataset_quality,
    record_issues,
    validate_candles,
)
from vindex.market.tick_store import TickStore

__all__ = [
    "CandleBuilder",
    "timeframe_step_seconds",
    "DataManager",
    "DatasetQuality",
    "DataIssue",
    "IssueKind",
    "TickValidator",
    "classify_dataset_quality",
    "record_issues",
    "validate_candles",
    "TickStore",
]
