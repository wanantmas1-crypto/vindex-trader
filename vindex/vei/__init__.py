"""VINDEX Entry Intelligence (VEI) - shadow-mode entry evaluation layer."""
from .engine import VEIEngine
from .contracts import VEIDecision, EvidenceItem, EvidenceStatus
__all__ = ['VEIEngine', 'VEIDecision', 'EvidenceItem', 'EvidenceStatus']
