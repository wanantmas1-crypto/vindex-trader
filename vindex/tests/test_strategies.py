"""Tests for the adaptive strategy engine (Milestone 7)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from vindex.intelligence import (
    MTFAlignment,
    Regime,
    RegimeDetection,
    StructureResult,
    BreakOfStructure,
    VolatilityStats,
)
from vindex.intelligence.structure import LiquiditySweep
from vindex.models import Candle, Direction
from vindex.strategies import (
    AdaptiveHybridStrategy,
    Confirmation,
    Evidence,
    Hypothesis,
    MarketContext,
    MeanReversionStrategy,
    MomentumContinuationStrategy,
    MultiTimeframeConfirmationStrategy,
    SessionOpportunityStrategy,
    StrategyCatalogue,
    StrategyOrchestrator,
    SupportResistanceReactionStrategy,
    TrendContinuationStrategy,
    VolatilityExpansionStrategy,
    LiquiditySweepReversalStrategy,
)
from vindex.intelligence import Evidence as IntelEvidence


def _candle(i: int, close: float) -> Candle:
    t = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(hours=i)
    return Candle("XAUUSD", "H1", t, close, close + 0.5, close - 0.5, close)


def _structure(
    bos=None,
    sweeps=None,
    support_levels=None,
    resistance_levels=None,
) -> StructureResult:
    return StructureResult(
        swings=[],
        break_of_structure=bos,
        change_of_character=None,
        liquidity_sweeps=sweeps or [],
        support_levels=support_levels or [],
        resistance_levels=resistance_levels or [],
        supply_zones=[],
        demand_zones=[],
        fair_value_gaps=[],
    )


def _bos(direction: str, level: float) -> BreakOfStructure:
    return BreakOfStructure(direction, level, 0)


def _context(
    regime: Regime = Regime.STRONG_BULLISH_TREND,
    structure: StructureResult = None,
    candles=None,
    mtf=None,
    trend: str = "bullish",
    volatility=None,
):
    if structure is None:
        structure = _structure()
    if candles is None:
        candles = [_candle(0, 100.0), _candle(1, 101.0), _candle(2, 102.0)]
    if volatility is None:
        volatility = VolatilityStats([], None, None, None, None, False)
    regime_detection = RegimeDetection(
        regime, 0.8, [IntelEvidence("regime", trend, 1.0)], {"trend_direction": trend}
    )
    return MarketContext("XAUUSD", "H1", candles, regime_detection, structure, volatility, mtf)


class TestHypothesis:
    def test_reward_risk_ratio_buy(self):
        hyp = Hypothesis("s", Direction.BUY, entry_price=100.0, stop_loss=90.0, target_price=110.0)
        assert hyp.reward_risk_ratio == pytest.approx(1.0)

    def test_reward_risk_ratio_sell(self):
        hyp = Hypothesis("s", Direction.SELL, entry_price=100.0, stop_loss=110.0, target_price=90.0)
        assert hyp.reward_risk_ratio == pytest.approx(1.0)

    def test_reward_risk_ratio_none_when_missing(self):
        hyp = Hypothesis("s", Direction.BUY, entry_price=100.0)
        assert hyp.reward_risk_ratio is None

    def test_reward_risk_ratio_none_when_nonpositive_risk(self):
        hyp = Hypothesis("s", Direction.BUY, entry_price=100.0, stop_loss=100.0, target_price=110.0)
        assert hyp.reward_risk_ratio is None


class TestTrendContinuation:
    def test_generates_buy_on_bullish_bos(self):
        context = _context(structure=_structure(bos=_bos("bullish", 100.0)))
        strategy = TrendContinuationStrategy()
        assert strategy.applicable(context)
        hyps = strategy.generate_hypotheses(context)
        assert len(hyps) == 1
        assert hyps[0].direction is Direction.BUY
        assert hyps[0].entry_price == pytest.approx(context.current_price)
        assert hyps[0].stop_loss is not None and hyps[0].target_price is not None
        assert hyps[0].confidence > 0
        assert hyps[0].rationale

    def test_generates_none_without_bos(self):
        assert TrendContinuationStrategy().generate_hypotheses(_context()) == []

    def test_confirm_disagrees_with_direction(self):
        context = _context(structure=_structure(bos=_bos("bullish", 100.0)))
        hyp = Hypothesis("trend_continuation", Direction.SELL, entry_price=100.0, stop_loss=110.0, target_price=90.0)
        confirmation = TrendContinuationStrategy().confirm(context, hyp)
        assert confirmation.confirmed is False
        assert confirmation.score <= 0.2

    def test_confirm_agrees_with_direction(self):
        context = _context(structure=_structure(bos=_bos("bullish", 100.0)))
        hyp = Hypothesis("trend_continuation", Direction.BUY, entry_price=100.0, stop_loss=98.0, target_price=104.0)
        confirmation = TrendContinuationStrategy().confirm(context, hyp)
        assert confirmation.confirmed is True
        assert confirmation.score > 0.5


class TestLiquiditySweepReversal:
    def test_short_sweep_generates_buy(self):
        structure = _structure(sweeps=[LiquiditySweep("short", 3, 95.0)])
        context = _context(structure=structure)
        hyps = LiquiditySweepReversalStrategy().generate_hypotheses(context)
        assert len(hyps) == 1
        assert hyps[0].direction is Direction.BUY

    def test_long_sweep_generates_sell(self):
        structure = _structure(sweeps=[LiquiditySweep("long", 3, 105.0)])
        context = _context(structure=structure)
        hyps = LiquiditySweepReversalStrategy().generate_hypotheses(context)
        assert len(hyps) == 1
        assert hyps[0].direction is Direction.SELL

    def test_confirm_requires_matching_sweep(self):
        context = _context(structure=_structure(sweeps=[LiquiditySweep("short", 3, 95.0)]))
        confirmation = LiquiditySweepReversalStrategy().confirm(context, Hypothesis("liquidity_sweep_reversal", Direction.BUY))
        assert confirmation.confirmed is True
        confirmation = LiquiditySweepReversalStrategy().confirm(context, Hypothesis("liquidity_sweep_reversal", Direction.SELL))
        assert confirmation.confirmed is False


class TestMomentumContinuation:
    def test_generates_sell_on_declining_rsi(self):
        closes = [110.0, 109.5, 109.0, 108.5, 108.0, 107.5, 107.0, 106.5, 106.0, 105.5, 105.0, 104.5, 104.0, 103.5, 103.0, 102.5, 102.0, 101.5, 101.0, 100.5]
        candles = [_candle(i, close) for i, close in enumerate(closes)]
        context = _context(regime=Regime.STRONG_BEARISH_TREND, candles=candles)
        strategy = MomentumContinuationStrategy()
        assert strategy.applicable(context)
        hyps = strategy.generate_hypotheses(context)
        assert hyps and hyps[0].direction is Direction.SELL

    def test_confirm_direction(self):
        closes = [110.0, 109.5, 109.0, 108.5, 108.0, 107.5, 107.0, 106.5, 106.0, 105.5, 105.0, 104.5, 104.0, 103.5, 103.0, 102.5, 102.0, 101.5, 101.0, 100.5]
        context = _context(regime=Regime.STRONG_BEARISH_TREND, candles=[_candle(i, c) for i, c in enumerate(closes)])
        hyp = Hypothesis("momentum_continuation", Direction.SELL, entry_price=closes[-1])
        confirmation = MomentumContinuationStrategy().confirm(context, hyp)
        assert 0.0 <= confirmation.score <= 1.0


class TestVolatilityExpansion:
    def test_generates_buy_on_expansion_breakout(self):
        structure = _structure(resistance_levels=[101.0])
        context = _context(
            regime=Regime.STRONG_BULLISH_TREND,
            structure=structure,
            candles=[_candle(0, 105.0), _candle(1, 105.5)],
            volatility=VolatilityStats([], None, None, None, 2.0, False),
        )
        strategy = VolatilityExpansionStrategy()
        assert strategy.applicable(context)
        hyps = strategy.generate_hypotheses(context)
        assert len(hyps) == 1
        assert hyps[0].direction is Direction.BUY

    def test_no_hypotheses_without_compression(self):
        context = _context(regime=Regime.STRONG_BULLISH_TREND)
        assert VolatilityExpansionStrategy().generate_hypotheses(context) == []


class TestMeanReversion:
    def test_generates_at_support_and_resistance(self):
        structure = _structure(support_levels=[99.0], resistance_levels=[101.0])
        context = _context(regime=Regime.SIDEWAYS, structure=structure, candles=[_candle(0, 100.0), _candle(1, 100.0)])
        strategy = MeanReversionStrategy()
        assert strategy.applicable(context)
        hyps = strategy.generate_hypotheses(context)
        assert any(hyp.direction is Direction.BUY for hyp in hyps)
        assert any(hyp.direction is Direction.SELL for hyp in hyps)


class TestSupportResistanceReaction:
    def test_generates_buy_on_resistance_break(self):
        structure = _structure(resistance_levels=[101.0])
        context = _context(regime=Regime.STRONG_BULLISH_TREND, structure=structure, candles=[_candle(0, 102.0), _candle(1, 103.0)])
        hyps = SupportResistanceReactionStrategy().generate_hypotheses(context)
        assert any(hyp.direction is Direction.BUY for hyp in hyps)


class TestSessionOpportunity:
    def test_generates_hypothesis_in_session_window(self):
        t = datetime(2026, 1, 1, 8, 30, tzinfo=timezone.utc)
        candles = [Candle("XAUUSD", "H1", t, 100.0, 101.0, 99.0, 100.0)]
        context = _context(regime=Regime.WEAK_TREND, candles=candles)
        strategy = SessionOpportunityStrategy()
        assert strategy.applicable(context)
        hyps = strategy.generate_hypotheses(context)
        assert len(hyps) == 1
        assert hyps[0].direction is Direction.BUY

    def test_not_applicable_outside_windows(self):
        t = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)  # 12:00 UTC — no window covers it
        context = _context(candles=[Candle("XAUUSD", "H1", t, 100.0, 101.0, 99.0, 100.0)])
        assert SessionOpportunityStrategy().applicable(context) is False


class TestMultiTimeframeConfirmation:
    def test_generates_when_aligned(self):
        mtf = MTFAlignment(True, {"H1": "bullish", "H4": "bullish"})
        context = _context(mtf=mtf)
        strategy = MultiTimeframeConfirmationStrategy()
        assert strategy.applicable(context)
        hyps = strategy.generate_hypotheses(context)
        assert len(hyps) == 1
        assert hyps[0].direction is Direction.BUY

    def test_not_applicable_when_misaligned(self):
        mtf = MTFAlignment(False, {"H1": "bullish", "H4": "bearish"})
        context = _context(mtf=mtf)
        assert MultiTimeframeConfirmationStrategy().applicable(context) is False


class TestAdaptiveHybrid:
    def test_combines_child_hypotheses(self):
        catalogue = StrategyCatalogue(include_legacy=True)
        hybrid = next(s for s in catalogue.strategies if s.id == "adaptive_hybrid")
        assert hybrid.children
        context = _context(structure=_structure(bos=_bos("bullish", 100.0)))
        assert hybrid.applicable(context)
        hyps = hybrid.generate_hypotheses(context)
        assert any(hyp.direction is Direction.BUY for hyp in hyps)


class TestStrategyCatalogue:
    def test_ids(self):
        ids = StrategyCatalogue().ids()
        assert ids == ["trend_pullback_scalp"]  # TPS default (approved 2026-12-01)
        legacy_ids = StrategyCatalogue(include_legacy=True).ids()
        assert "trend_pullback_scalp" in legacy_ids
        assert len(legacy_ids) == len(set(legacy_ids))

    def test_by_id(self):
        assert StrategyCatalogue().by_id("trend_pullback_scalp").id == "trend_pullback_scalp"
        assert StrategyCatalogue().by_id("nope") is None


class TestStrategyOrchestrator:
    def test_waits_on_uncertain_regime(self):
        context = _context(regime=Regime.UNCERTAIN)
        decision = StrategyOrchestrator().decide(context)
        assert decision.decision in ("WAIT", "NO_TRADE")

    def test_waits_when_no_strategy_applicable(self):
        # No applicable strategies -> NO_TRADE (M15.29: unsuitable conditions)
        context = _context(regime=Regime.HIGH_VOLATILITY)
        decision = StrategyOrchestrator(catalogue=StrategyCatalogue(strategies=[])).decide(context)
        assert decision.decision == "NO_TRADE"

    def test_waits_when_no_hypotheses(self):
        context = _context(structure=_structure())
        decision = StrategyOrchestrator().decide(context)
        assert decision.decision in ("WAIT", "NO_TRADE")

    def test_buys_on_confirmed_bos(self):
        context = _context(structure=_structure(bos=_bos("bullish", 100.0)))
        decision = StrategyOrchestrator(catalogue=StrategyCatalogue(include_legacy=True)).decide(context)
        assert decision.decision == "BUY"
        assert decision.best is not None
        assert decision.best.direction is Direction.BUY
        assert decision.reason

    def test_sells_on_bearish_bos(self):
        context = _context(structure=_structure(bos=_bos("bearish", 100.0)))
        decision = StrategyOrchestrator(catalogue=StrategyCatalogue(include_legacy=True)).decide(context)
        assert decision.decision == "SELL"

    def test_ranked_hypotheses_present(self):
        context = _context(structure=_structure(bos=_bos("bullish", 100.0)))
        decision = StrategyOrchestrator(catalogue=StrategyCatalogue(include_legacy=True)).decide(context)
        assert decision.hypotheses
        assert decision.best in decision.hypotheses


import pytest  # noqa: E402  (kept at bottom to avoid import-order churn in this file)
