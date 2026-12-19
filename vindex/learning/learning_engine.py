"""Learning engine (Milestone 12, Sections 6, 8, 9, 11).

Continuous learning integrated with the autonomous trading loop and the
experiment manager (Section 9):

OBSERVE → RECORD → ANALYSE → EXPERIMENT → BACKTEST → VALIDATE → APPROVE → DEPLOY → MONITOR

The engine:
- refreshes memory documents (Section 15) from the store,
- records contextual learning records from the trade journal (Section 7;
  market regime, strategy, entry/exit quality, data quality, costs),
- analyses outcomes: strategy performance, recurring mistakes, strategy
  deterioration (Section 8, 11),
- creates controlled experiments for underperforming strategies (Section 9),
- validates approved experiments against current outcomes and rolls them back
  on deterioration.

Governance (Section 9, F): experimental activity never changes production
decisions automatically - no experiment is auto-deployed, and the hard risk
ceilings (Section 10) cannot be changed.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from vindex.learning.experiment import ExperimentManager, ExperimentResult
from vindex.learning.learner import Learner
from vindex.learning.records import SOURCE_MARKET, LearningRecord
from vindex.memory.project_memory import regenerate_project_memory


class LearningEngine:
    """Continuous learning + controlled self-improvement (Milestone 12)."""

    def __init__(
        self,
        store,
        learner: Optional[Learner] = None,
        experiment_manager: Optional[ExperimentManager] = None,
        project_root: Optional[Path] = None,
    ):
        self._store = store
        root = Path(project_root) if project_root is not None else Path.cwd()
        self._learner = learner or Learner(store, root)
        self._experiments = experiment_manager or ExperimentManager(store)
        self._last_doc_regen = 0.0

    # -- cycle --------------------------------------------------------------------------------------

    def run_cycle(self) -> dict:
        """One learning cycle: documents, context, proposals, reconciliation (Section 9, F)."""
        documents = self.refresh_documents()
        contexts = self.record_context()
        proposals = self.propose_experiments()
        deterioration = self.detect_deterioration()
        rolled_back = self.reconcile_experiments()
        return {
            "documents": documents,
            "context_records": contexts,
            "experiments_proposed": len(proposals),
            "deterioration": [note["strategy_id"] for note in deterioration],
            "experiments_rolled_back": rolled_back,
        }

    # -- memory regeneration --------------------------------------------------------------------------

    # -- memory regeneration (throttled, TASK 9) ------------------------------------------------------------------

    DOC_REGEN_INTERVAL_SECONDS = 300.0

    def refresh_documents(self, force: bool = False) -> dict:
        """Regenerate memory docs from the store (Section 15, Milestones 12/13).

        Throttled so the autonomous loop does not rewrite documents on every
        iteration (TASK 9): documents regenerate at most every
        DOC_REGEN_INTERVAL_SECONDS, or when forced.
        """
        now = datetime.now(timezone.utc).timestamp()
        if not force and now - self._last_doc_regen < self.DOC_REGEN_INTERVAL_SECONDS:
            return {
                "strategies": len(self._learner.summarise_strategy_performance()),
                "regenerated": False,
            }
        summaries = self._learner.summarise_strategy_performance()
        self._learner.update_strategy_performance_doc(summaries)
        self._learner.update_mistake_register_doc()
        self._learner.update_trading_lessons_doc()
        regenerate_project_memory(self._learner._project_root, store=self._store)
        self._last_doc_regen = now
        return {"strategies": len(summaries), "regenerated": True}

    # -- record ---------------------------------------------------------------------------------------------

    def record_context(self) -> int:
        """Record contextual learning records (observe/record, Section 7).

        Records carry market regime, strategy, data quality and execution
        context from the trade journal. Duplicate records are prevented:
        record ids are deterministic and the store enforces UNIQUE record_id.
        """
        added = 0
        fn = getattr(self._store, 'journal_reconciled_authoritative', None)
        trades = fn() if callable(fn) else []
        for trade in trades:
            record_id = f"engine-ctx-{trade.record_id}"
            outcome = "win" if trade.net_profit > 0 else ("loss" if trade.net_profit < 0 else "break_even")
            try:
                self._store.add_learning_record(
                    LearningRecord(
                        source=SOURCE_MARKET,
                        instrument=trade.symbol,
                        broker=trade.broker or "",
                        market_regime=trade.regime or "",
                        strategy=trade.strategy_id or "",
                        observation=(
                            f"{trade.direction.value} executed at {trade.entry_price:.4f}, "
                            f"initial risk {trade.risk_usd:.2f} USD, outcome {outcome}"
                        ),
                        outcome=outcome,
                        confidence=0.5,  # context only - not an inference
                        data_quality="PRISTINE",
                        evidence=(
                            f"strategy={trade.strategy_id or '-'}, regime={trade.regime or '-'}, "
                            f"cost={trade.cost:.2f}"
                        ),
                        record_id=record_id,
                    )
                )
                added += 1
            except (ValueError, sqlite3.IntegrityError):
                pass  # already recorded: prevent duplicate learning records
        return added

    # -- analyse -----------------------------------------------------------------------------------------------------

    def detect_deterioration(self, recent_n: int = 5) -> list[dict]:
        """Strategy deterioration detection (Section 8, 11).

        A strategy with a SUFFICIENT_SAMPLE (Section 11) whose recent window
        (last `recent_n` trades) dropped to a near-zero win rate while its
        historical win rate is above 0.5. Insufficient samples are ignored
        (Section 11: never conclude from few trades).
        """
        notes = []
        trades_by_strategy: dict[str, list] = {}
        fn = getattr(self._store, 'journal_reconciled_authoritative', None)
        auth_trades = fn() if callable(fn) else []
        for trade in auth_trades:
            if trade.strategy_id:
                trades_by_strategy.setdefault(trade.strategy_id, []).append(trade)
        for summary in self._learner.summarise_strategy_performance():
            if summary.verdict != "SUFFICIENT_SAMPLE" or summary.win_rate is None:
                continue
            trades = trades_by_strategy.get(summary.strategy_id, [])
            recent = trades[-recent_n:] if len(trades) > recent_n else []
            if len(recent) >= 2:
                recent_wins = sum(1 for t in recent if t.net_profit > 0)
                recent_wr = recent_wins / len(recent)
                if summary.win_rate > 0.5 and recent_wr < 0.2:
                    notes.append(
                        {
                            "strategy_id": summary.strategy_id,
                            "historical_win_rate": round(summary.win_rate, 3),
                            "recent_win_rate": round(recent_wr, 3),
                            "recent_trades": len(recent),
                        }
                    )
        return notes

    def strategy_regime_report(self) -> dict:
        """Strategy performance by regime and verdict (Section 5, D)."""
        report = {}
        for s in self._learner.summarise_strategy_performance():
            report[s.strategy_id] = {
                "trades": s.trades,
                "verdict": s.verdict,
                "per_regime_win_rate": dict(sorted(s.per_regime_win_rate.items())),
            }
        return report

    # -- experiments -------------------------------------------------------------------------------------------------------

    def propose_experiments(self) -> list[dict]:
        """Generate improvement hypotheses → controlled experiments (Section 9, F).

        Only strategies with a SUFFICIENT_SAMPLE (Section 11) and negative
        historical performance generate proposals; nothing is auto-deployed.
        """
        proposals = []
        for s in self._learner.summarise_strategy_performance():
            if s.verdict != "SUFFICIENT_SAMPLE":
                continue
            if s.win_rate is None or s.win_rate >= 0.5:
                continue
            if s.expectancy is not None and s.expectancy >= 0:
                continue
            experiment = self._experiments.propose(
                name=f"{s.strategy_id} risk-first variant",
                target=f"strategies.{s.strategy_id}",
                variant="win_rate=0.60",
            )
            proposals.append(experiment)
        return proposals

    def reconcile_experiments(self) -> int:
        """Validate approved experiments against current outcomes; roll back on deterioration."""
        stats = self._learner.summarise_trade_outcomes()
        metrics = {
            key: stats[key]
            for key in ("win_rate", "expectancy", "n")
            if isinstance(stats.get(key), (int, float))
        }
        if not metrics or metrics.get("n", 0) <= 0:
            return 0
        rolled_back = 0
        for experiment in self._experiments.experiments():
            if experiment["status"] != "approved":
                continue
            result = self._experiments.validate(experiment["experiment_id"], metrics)
            if not result.ok:
                self._experiments.rollback(experiment["experiment_id"], "deterioration detected")
                rolled_back += 1
        return rolled_back

    def approved_experiments(self) -> list[dict]:
        return [e for e in self._experiments.experiments() if e["status"] == "approved"]

    def never_auto_deploys(self) -> bool:
        """Governance: the LearningEngine never auto-deploys experimental changes."""
        return True

    # -- controlled experiment pipeline (Section 9/F, Milestone 13 TASK 5) ----------------------------------------------

    def backtest_metrics_dict(self, result) -> dict:
        """Metrics of a `BacktestResult` (or a plain metrics dict) (Section 11)."""
        if isinstance(result, dict):
            return dict(result)
        metrics = result.metrics
        return {
            "n_trades": metrics.n_trades,
            "win_rate": metrics.win_rate,
            "net_profit": metrics.net_profit,
            "expectancy": metrics.expectancy,
            "profit_factor": metrics.profit_factor,
            "avg_win": metrics.avg_win,
            "avg_loss": metrics.avg_loss,
            "trading_costs": metrics.trading_costs,
        }

    def evaluate_experiment(
        self,
        experiment_id: str,
        baseline_metrics: dict,
        experimental_metrics: dict,
        edge: float = 0.0,
    ) -> ExperimentResult:
        """Independent evaluation of an experiment against its baseline (Section 9/F).

        The experimental metrics must beat the baseline on net profit and win
        rate by the required edge. Journal performance alone is never treated
        as proof of improvement: experiments are evaluated against independent
        historical or simulated data (the backtest engine). Approved on
        success, rejected otherwise - experimental changes never deploy
        automatically.
        """
        failures: list[str] = []
        base_profit = float(baseline_metrics.get("net_profit") or 0.0)
        exp_profit = float(experimental_metrics.get("net_profit") or 0.0)
        if exp_profit < base_profit + edge - 1e-9:
            failures.append(
                f"experimental net profit {exp_profit:.2f} does not beat baseline {base_profit:.2f} by {edge:.2f}"
            )
        base_wr = baseline_metrics.get("win_rate")
        exp_wr = experimental_metrics.get("win_rate")
        if base_wr is not None and exp_wr is not None and exp_wr + 1e-9 < base_wr:
            failures.append(f"experimental win rate {exp_wr:.3f} below baseline {base_wr:.3f}")
        result = ExperimentResult(ok=not failures, metrics=dict(experimental_metrics), failures=failures)
        if result.ok:
            self._experiments.approve(
                experiment_id, backtest_metrics=json.dumps(dict(experimental_metrics), default=str)
            )
        else:
            self._experiments.reject(experiment_id, "; ".join(failures) or "no edge over baseline")
        return result

    def run_experiment_pipeline(
        self,
        experiment_id: str,
        baseline_runner,
        experimental_runner,
        edge: float = 0.0,
    ) -> ExperimentResult:
        """Controlled experiment pipeline (Section 9/F): baseline → experimental → compare → approve/reject.

        Runners are callables returning `BacktestResult` objects (independent
        historical or simulated data); the comparison requires an edge on net
        profit and win rate over the baseline.
        """
        baseline = baseline_runner()
        experimental = experimental_runner()
        return self.evaluate_experiment(
            experiment_id,
            self.backtest_metrics_dict(baseline),
            self.backtest_metrics_dict(experimental),
            edge=edge,
        )
