"""Strategy orchestrator (Milestone 7, Section 6).

Central orchestrator: 1) identify market conditions, 2) determine applicable
strategies, 3) generate independent trade hypotheses, 4) evaluate
confirmation, 5) rank qualified opportunities, 6) recommend BUY, SELL or WAIT.
WAIT remains a valid decision; the system never forces trades (Section 6).
"""

from __future__ import annotations

from typing import Optional

from vindex.intelligence import Regime
from vindex.strategies.base import Hypothesis
from vindex.strategies.catalogue import StrategyCatalogue
from vindex.strategies.context import MarketContext


class TradeDecision:
    """The orchestrator's decision: BUY / SELL / WAIT plus reasoning."""

    def __init__(
        self,
        decision: str,
        reason: str,
        hypotheses: Optional[list[Hypothesis]] = None,
        best: Optional[Hypothesis] = None,
    ):
        assert decision in ("BUY", "SELL", "WAIT", "NO_TRADE")
        self.decision = decision
        self.reason = reason
        self.hypotheses = hypotheses or []
        self.best = best

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"TradeDecision(decision={self.decision!r}, reason={self.reason!r})"


class StrategyOrchestrator:
    """Ranks opportunities and recommends a decision (Section 6)."""

    def __init__(
        self,
        catalogue: Optional[StrategyCatalogue] = None,
        min_confidence: float = 0.45,
        min_score: float = 0.35,
        vidollar_min_score: float = 0.62,
    ):
        self.catalogue = catalogue or StrategyCatalogue(vidollar_min_score=vidollar_min_score)
        self.min_confidence = min_confidence
        self.min_score = min_score

    # -- helpers ------------------------------------------------------------------

    def strategies_for(self, context: MarketContext) -> list:
        return [strategy for strategy in self.catalogue.strategies if strategy.applicable(context)]

    def _strategy_for(self, strategy_id: str):
        return self.catalogue.by_id(strategy_id)

    @staticmethod
    def _hypothesis_key(hypothesis: Hypothesis) -> tuple:
        entry = round(hypothesis.entry_price, 6) if hypothesis.entry_price is not None else 0.0
        return (hypothesis.strategy_id, hypothesis.direction, entry)

    @staticmethod
    def _score(hypothesis: Hypothesis) -> float:
        """Opportunity score: confidence × reward-to-risk (bounded, documented)."""
        base = min(max(hypothesis.confidence, 0.0), 1.0)
        reward_risk = hypothesis.reward_risk_ratio
        if reward_risk is not None and reward_risk > 0:
            return base * min(reward_risk, 3.0) / 3.0
        return base

    # -- decision -------------------------------------------------------------------

    def decide(self, context: MarketContext) -> TradeDecision:
        """Produce the central BUY / SELL / WAIT decision (Section 6).

        Step order (Section 19): conditions → applicable strategies →
        independent hypotheses → confirmation → ranking → BUY/SELL/WAIT.
        """
        result = self._decide_inner(context)
        self._shadow_record(context, result)
        return result

    def _shadow_record(self, context: MarketContext, result: TradeDecision) -> None:
        """Advisory-only shadow ledger record. Never affects execution."""
        try:
            from vindex.vei.service import get_vei_store
            from vindex.vei.shadow_ledger import record_shadow_evaluation
            best = result.best
            record_shadow_evaluation(
                store=get_vei_store(),
                candidate_id=f"orch:{getattr(context,'symbol','XAUUSD')}:{getattr(best,'strategy_id','none')}:{getattr(best,'direction','none')}",
                symbol=str(getattr(context,'symbol','XAUUSD')),
                market_data_source='orchestrator/context',
                market_data_ts=str(getattr(context,'timestamp',None)) if getattr(context,'timestamp',None) is not None else None,
                data_age_seconds=None,
                vidollar_decision={'decision': result.decision, 'reason': result.reason},
                selector_decision=None,
                orchestrator_decision={'decision': result.decision, 'reason': result.reason, 'hypotheses': len(result.hypotheses)},
                unified_decision={'decision': result.decision, 'reason': result.reason, 'best': getattr(best,'strategy_id',None)},
                entry_hypotheses=[{'strategy_id':h.strategy_id,'direction':getattr(h.direction,'value',str(h.direction)),'entry':h.entry_price,'sl':h.stop_loss,'tp':h.target_price,'confidence':h.confidence} for h in (result.hypotheses or [])[:10]],
                mtf_context=None,
                signal_quality={'best_confidence': getattr(best,'confidence',None), 'basis':'orchestrator_confidence_not_probability'},
                financial_executability=None,
                stop_validation=None,
                tp_candidates=None,
                costs=None,
                net_rr=None,
                conflicts=None,
                rejection_wait={'reason': result.reason},
                missing_data=None,
                component_versions={'orchestrator':'m17.4','mode':'shadow_non_executing'},
            )
        except Exception:
            pass

    def _decide_inner(self, context: MarketContext) -> TradeDecision:
        """Internal decision logic (original decide body)."""
        # M15.29: regime uncertainty is not an absolute veto; strategies may still
        # produce a valid structure-based setup. Only block if regime is missing.
        if context.regime is None:
            return TradeDecision("WAIT", "regime not established")
        applicable = self.strategies_for(context)
        if not applicable:
            return TradeDecision("NO_TRADE", "no strategy applicable to the current regime")

        # Independent hypotheses: deduped so no strategy double-counts.
        hypotheses: list[Hypothesis] = []
        seen = set()
        for strategy in applicable:
            for hypothesis in strategy.generate_hypotheses(context):
                key = self._hypothesis_key(hypothesis)
                if key in seen:
                    continue
                seen.add(key)
                hypotheses.append(hypothesis)
        if not hypotheses:
            # M15.29: get rich strategy decision if available (BUY/SELL/WAIT/NO_TRADE)
            for strategy in applicable:
                ev = getattr(strategy, "evaluate", None)
                if callable(ev):
                    try:
                        detail = ev(context) or {}
                        d = str(detail.get("decision", "WAIT")).upper()
                        if d in ("WAIT", "NO_TRADE"):
                            reason = f"{strategy.id}: {detail.get('reason','no_setup')}"
                            return TradeDecision(d, reason)
                    except Exception:
                        pass
            return TradeDecision("WAIT", "no hypotheses generated by applicable strategies")

        # Confirmation by the owning strategy.
        confirmed = []
        for hypothesis in hypotheses:
            strategy = self._strategy_for(hypothesis.strategy_id)
            if strategy is None:
                continue
            confirmation = strategy.confirm(context, hypothesis)
            if not confirmation.confirmed:
                continue
            hypothesis.confidence = max(hypothesis.confidence, confirmation.score)
            confirmed.append(hypothesis)
        if not confirmed:
            return TradeDecision("WAIT", "no confirmed hypotheses")

        # Rank: opportunity score (confidence × reward/risk), descending.
        ranked = sorted(confirmed, key=self._score, reverse=True)
        best = ranked[0]
        best_score = self._score(best)
        if best.confidence < self.min_confidence or best_score < self.min_score:
            return TradeDecision(
                "WAIT",
                f"best opportunity below thresholds (confidence {best.confidence:.2f}, score {best_score:.2f})",
                ranked,
                best,
            )
        return TradeDecision(best.direction.value, best.rationale, ranked, best)

    def decide_with_thresholds(
        self,
        context: MarketContext,
        min_confidence: Optional[float] = None,
        min_score: Optional[float] = None,
    ) -> TradeDecision:
        """Like decide(), but uses caller-supplied adaptive thresholds."""
        if min_confidence is None and min_score is None:
            return self.decide(context)
        previous_confidence, previous_score = self.min_confidence, self.min_score
        if min_confidence is not None:
            self.min_confidence = min_confidence
        if min_score is not None:
            self.min_score = min_score
        try:
            return self.decide(context)
        finally:
            self.min_confidence, self.min_score = previous_confidence, previous_score
