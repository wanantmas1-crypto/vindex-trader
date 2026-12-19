"""Experiment manager (Section 9: controlled self-improvement, Milestone 6).

The lifecycle: OBSERVE → RECORD → ANALYSE → LEARN → EXPERIMENT → BACKTEST →
VALIDATE → APPROVE → DEPLOY → MONITOR. Experimental changes stay separate
from validated production components: experimental deployments are recorded
as EXPERIMENTAL in VINDEX_MODEL_REGISTRY.md; production versions are never
replaced without validated evidence (Section 9).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from vindex.learning.store import LearningStore


@dataclass
class ExperimentResult:
    ok: bool
    metrics: dict
    failures: list[str]


class ExperimentManager:
    """Proposes, validates, approves, deploys and rolls back experiments."""

    def __init__(self, store: LearningStore):
        self._store = store

    def propose(
        self,
        name: str,
        target: str,
        variant: str = "",
        metrics_thresholds: Optional[dict] = None,
    ) -> dict:
        """Record an experimental change proposal (Section 9, stage: EXPERIMENT)."""
        experiment = self._store.experiment_create(uuid.uuid4().hex[:12], name, target, variant)
        if metrics_thresholds:
            experiment["metrics_thresholds"] = metrics_thresholds
        return experiment

    def validate(self, experiment_id: str, metrics: dict) -> ExperimentResult:
        """Validate backtest metrics against the experiment's thresholds."""
        experiments = {e["experiment_id"]: e for e in self._store.experiments()}
        experiment = experiments.get(experiment_id)
        if experiment is None:
            return ExperimentResult(False, metrics, [f"experiment {experiment_id} not found"])
        # Recompute thresholds from the experiment's stored variant note if present.
        thresholds = {}
        if experiment.get("variant"):
            for part in experiment["variant"].split(","):
                if "=" in part:
                    key, value = part.split("=", 1)
                    try:
                        thresholds[key.strip()] = float(value.strip())
                    except ValueError:
                        continue
        failures = []
        for key, threshold in thresholds.items():
            if key not in metrics:
                failures.append(f"metric {key!r} missing")
                continue
            if metrics[key] < threshold:
                failures.append(f"{key}: {metrics[key]} < required {threshold}")
        self._store.experiment_update(experiment_id, backtest_metrics=_metrics_json(metrics))
        return ExperimentResult(ok=not failures, metrics=metrics, failures=failures)

    def approve(self, experiment_id: str, backtest_metrics: Optional[dict] = None) -> None:
        if backtest_metrics:
            self._store.experiment_update(experiment_id, backtest_metrics=_metrics_json(backtest_metrics))
        self._store.experiment_update(experiment_id, status="approved")

    def deploy_as_experimental(self, experiment_id: str, note: str = "") -> None:
        """Deploy as EXPERIMENTAL: production versions are never replaced
        without validated evidence (Section 9)."""
        self._store.experiment_update(experiment_id, status="deployed_experimental", notes=note)

    def reject(self, experiment_id: str, reason: str) -> None:
        self._store.experiment_update(experiment_id, status="rejected", notes=reason)

    def rollback(self, experiment_id: str, reason: str = "deterioration detected") -> None:
        self._store.experiment_update(experiment_id, status="rolled_back", notes=reason)

    def experiments(self) -> list[dict]:
        return self._store.experiments()


def _metrics_json(metrics: dict) -> str:
    import json

    return json.dumps(metrics, default=str)
