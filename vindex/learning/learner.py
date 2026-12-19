"""Learner (Milestone 6, Section 8).

Analyses learning records and trade journal into:

- strategy performance summaries (VINDEX_STRATEGY_PERFORMANCE.md),
- recurring mistake patterns (VINDEX_MISTAKE_REGISTER.md),
- trading lesson candidates (VINDEX_TRADING_LESSONS.md),
- broker experience summaries (VINDEX_BROKER_CAPABILITIES.md).

Statistical discipline (Section 8/11): an insufficient sample is classified
INCONCLUSIVE, never "successful".
"""

from __future__ import annotations

import statistics
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from vindex.learning.records import SOURCE_MISTAKE
from vindex.learning.store import LearningStore
from vindex.memory.project_memory import update_mistake_register, update_strategy_performance, update_trading_lessons

MINIMUM_SAMPLE_FOR_SUFFICIENT = 10  # Section 11: insufficient samples are INCONCLUSIVE


@dataclass
class StrategySummary:
    strategy_id: str
    trades: int
    win_rate: Optional[float]
    net_profit: Optional[float]
    expectancy: Optional[float]
    profit_factor: Optional[float]
    max_drawdown: Optional[float]
    avg_reward_to_risk: Optional[float]
    max_losing_streak: int
    sample_size: int
    verdict: str  # "SUFFICIENT_SAMPLE" | "INCONCLUSIVE" | "NONE"
    per_regime_win_rate: dict = field(default_factory=dict)


def _trade_stats(trades) -> dict:
    """Honest trade statistics from a journal slice (Section 11 metrics)."""
    wins = [t for t in trades if t.net_profit > 0]
    losses = [t for t in trades if t.net_profit <= 0]
    n = len(trades)
    win_rate = len(wins) / n if n else None
    avg_win = statistics.fmean([t.net_profit for t in wins]) if wins else None
    avg_loss = statistics.fmean([-t.net_profit for t in losses]) if losses else None
    gross_profit = sum(max(t.net_profit, 0.0) for t in trades)
    gross_loss = sum(max(-t.net_profit, 0.0) for t in trades)
    profit_factor = (gross_profit / gross_loss) if (gross_loss and gross_profit) else None
    expectancy = None
    if win_rate is not None and avg_win is not None and avg_loss is not None and avg_loss > 0:
        expectancy = win_rate * avg_win - (1 - win_rate) * avg_loss
    max_drawdown = None
    equity = 0.0
    peak = 0.0
    drawdown = 0.0
    for t in trades:
        equity += t.net_profit
        peak = max(peak, equity)
        drawdown = max(drawdown, peak - equity)
    if trades:
        max_drawdown = drawdown
    losing_streak = 0
    max_losing_streak = 0
    for t in trades:
        if t.net_profit <= 0:
            losing_streak += 1
            max_losing_streak = max(max_losing_streak, losing_streak)
        else:
            losing_streak = 0
    avg_r = None
    r_values = [t.net_profit / t.risk_usd for t in trades if t.risk_usd and t.risk_usd > 0 and t.net_profit != 0]
    if r_values:
        avg_r = statistics.fmean(r_values)
    return {
        "n": n,
        "win_rate": win_rate,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "profit_factor": profit_factor,
        "expectancy": expectancy,
        "max_drawdown": max_drawdown,
        "max_losing_streak": max_losing_streak,
        "avg_reward_to_risk": avg_r,
    }


class Learner:
    """Reads the learning store and updates the readable memory documents."""

    def __init__(self, store: LearningStore, project_root: Path):
        self._store = store
        self._project_root = Path(project_root)

    # -- summaries ----------------------------------------------------------------

    def summarise_strategy_performance(self) -> list[StrategySummary]:
        """Per-strategy performance from MT5-authoritative reconciled journal rows only."""
        fn = getattr(self._store, 'journal_reconciled_authoritative', None)
        trades = fn() if callable(fn) else []
        by_strategy: dict[str, list] = {}
        for trade in trades:
            if trade.strategy_id:
                by_strategy.setdefault(trade.strategy_id, []).append(trade)
        summaries = []
        for strategy_id in sorted(by_strategy):
            strategy_trades = by_strategy[strategy_id]
            stats = _trade_stats(strategy_trades)
            per_regime: dict[str, float] = {}
            regime_wins: dict[str, int] = {}
            regime_total: dict[str, int] = {}
            for trade in strategy_trades:
                if trade.regime:
                    regime_total[trade.regime] = regime_total.get(trade.regime, 0) + 1
                    if trade.net_profit > 0:
                        regime_wins[trade.regime] = regime_wins.get(trade.regime, 0) + 1
            for regime, total in regime_total.items():
                per_regime[regime] = regime_wins.get(regime, 0) / total if total else 0.0
            if stats["n"] == 0:
                verdict = "NONE"
            elif stats["n"] >= MINIMUM_SAMPLE_FOR_SUFFICIENT:
                verdict = "SUFFICIENT_SAMPLE"
            else:
                verdict = "INCONCLUSIVE"
            summaries.append(
                StrategySummary(
                    strategy_id=strategy_id,
                    trades=stats["n"],
                    win_rate=stats["win_rate"],
                    net_profit=statistics.fmean([t.net_profit for t in strategy_trades]) if strategy_trades else 0.0,
                    expectancy=stats["expectancy"],
                    profit_factor=stats["profit_factor"],
                    max_drawdown=stats["max_drawdown"],
                    avg_reward_to_risk=stats["avg_reward_to_risk"],
                    max_losing_streak=stats["max_losing_streak"],
                    sample_size=stats["n"],
                    verdict=verdict,
                    per_regime_win_rate=per_regime,
                )
            )
        return summaries

    def summarise_trade_outcomes(self) -> dict:
        fn = getattr(self._store, 'journal_reconciled_authoritative', None)
        trades = fn() if callable(fn) else []
        stats = _trade_stats(trades)
        stats["symbol"] = None
        stats["cost_total"] = sum(t.cost for t in trades)
        stats["authoritative_only"] = True
        stats["excluded_unreconciled"] = True
        return stats

    def summarise_market_experience(self) -> dict:
        """Market experience by regime from learning records (Section 7)."""
        records = self._store.records(source="market", limit=5000)
        by_regime: dict[str, dict] = {}
        for record in records:
            regime = record.market_regime or "unknown"
            entry = by_regime.setdefault(regime, {"observations": 0, "confidence_sum": 0.0})
            entry["observations"] += 1
            entry["confidence_sum"] += record.confidence
        for entry in by_regime.values():
            if entry["observations"]:
                entry["avg_confidence"] = entry["confidence_sum"] / entry["observations"]
        return by_regime

    def summarise_broker_experience(self) -> dict:
        """Broker experience from learning records (Section 8)."""
        records = self._store.records(source="broker", limit=5000)
        summary: dict[str, dict] = {}
        for record in records:
            broker = record.broker or "unknown"
            entry = summary.setdefault(broker, {"observations": 0, "errors": 0})
            entry["observations"] += 1
            if record.outcome and record.outcome.lower() in ("error", "rejected", "failed", "slippage_high"):
                entry["errors"] += 1
        return summary

    def detect_recurring_mistakes(self, min_occurrences: int = 2) -> list[dict]:
        """Recurring mistake patterns from mistake records (Section 7, 8)."""
        records = self._store.records(source=SOURCE_MISTAKE, limit=5000)
        patterns = Counter(record.observation for record in records if record.observation)
        result = []
        for pattern, count in patterns.items():
            if count >= min_occurrences:
                result.append({"pattern": pattern, "occurrences": count, "instruments": sorted({r.instrument for r in records if r.observation == pattern})})
        return sorted(result, key=lambda item: -item["occurrences"])

    # -- memory document updates ----------------------------------------------------

    def update_strategy_performance_doc(self, summaries: Optional[list[StrategySummary]] = None) -> None:
        if summaries is None:
            summaries = self.summarise_strategy_performance()
        update_strategy_performance(self._project_root, summaries)

    def update_mistake_register_doc(self, mistakes: Optional[list[dict]] = None) -> None:
        if mistakes is None:
            mistakes = self.detect_recurring_mistakes()
        entries = []
        for mistake in mistakes:
            entries.append(
                f"- **{mistake['pattern']}** ({mistake['occurrences']} occurrences; instruments: {', '.join(mistake['instruments'])})"
            )
        if entries:
            update_mistake_register(self._project_root, entries)

    def update_trading_lessons_doc(self) -> None:
        trades = self._store.journal_all()
        if len(trades) < 20:
            return
        stats = _trade_stats(trades)
        entries = []
        if stats["win_rate"] is not None and stats["win_rate"] < 0.5 and stats["n"] > 20:
            entries.append(
                f"Current sample: win rate {stats['win_rate']*100:.1f}% over {stats['n']} trades — risk-first sizing requires re-examining entry quality."
            )
        if stats["max_drawdown"]:
            entries.append(f"Observed maximum drawdown: {stats['max_drawdown']:.1f} of account equity; circuit breakers engage before 1.5% daily loss.")
        if stats["avg_reward_to_risk"]:
            entries.append(f"Average reward-to-risk over the sample: {stats['avg_reward_to_risk']:.2f}.")
        if entries:
            update_trading_lessons(self._project_root, entries)
