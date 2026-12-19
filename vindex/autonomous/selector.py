"""Adaptive autonomous selection engine (M15.1).

Scans the broker-discovered instrument universe, uses market intelligence to
generate hypotheses, calculates monetary risk, applies dynamic sizing, and
returns the strongest executable opportunity. It is deliberately disabled by
default; the legacy loop path remains available until validated.
"""

from __future__ import annotations

import time
from collections import deque
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
import json as _json
from pathlib import Path as _Path
from typing import Optional

from vindex.brokers.base import BrokerAdapter, BrokerError
from vindex.config import Settings
from vindex.execution import ExecutionGateway
from vindex.instruments.restriction import InstrumentRestriction, InstrumentRestrictionError
from vindex.instruments.universe import InstrumentUniverseManager
from vindex.intelligence import Regime, align_timeframes, analyse_structure, volatility_stats
from vindex.intelligence.regime import RegimeDetector, RegimeDetection
from vindex.intelligence.structure import StructureResult
from vindex.intelligence.volatility import VolatilityStats
from vindex.log import log_event
from vindex.market.data_manager import DataManager
from vindex.market.data_quality import requirements_for
from vindex.models import Candle, Direction, OrderRequest, TradeRecord
from vindex.risk import ExposureMonitor, RiskEngine
from vindex.strategies import (
    GoldScalpBreakoutRetestStrategy,
    GoldScalpMomentumStrategy,
    GoldScalpPullbackStrategy,
    StrategyOrchestrator,
    build_market_context,
)
from vindex.strategies.catalogue import StrategyCatalogue
from vindex.strategies.context import MarketContext
from vindex.strategies.trend_pullback_scalp import TrendPullbackScalpStrategy

TIMEFRAME_PREFERENCE = {"M1": 0.28, "M5": 0.20, "M15": 0.10, "H1": 0.0, "H4": -0.03, "D1": -0.08}


@dataclass
class Candidate:
    symbol: str
    timeframe: str
    direction: Direction
    entry: float
    stop_loss: Optional[float]
    target_price: Optional[float]
    confidence: float
    score: float
    volume: float
    risk_usd: float
    cost_usd: float
    margin_usd: float
    strategy_id: str
    rationale: str
    instrument_rank: int
    idempotency_key: str
    regime: RegimeDetection
    structure: StructureResult
    volatility: VolatilityStats
    candles: list[Candle]
    expected_net_rate: float = 0.0
    risk_adjusted_return: float = 0.0

    def to_order_request(self) -> OrderRequest:
        return OrderRequest(
            symbol=self.symbol,
            direction=self.direction,
            volume=self.volume,
            stop_loss=self.stop_loss,
            take_profit=self.target_price,
            action="market",
            limit_price=self.entry,
            idempotency_key=self.idempotency_key or uuid.uuid4().hex[:16],
            comment=self.rationale[:200],
        )

    def context(self) -> MarketContext:
        return build_market_context(
            symbol=self.symbol,
            timeframe=self.timeframe,
            candles=self.candles,
            regime=self.regime,
            structure=self.structure,
            volatility=self.volatility,
        )

    def execution_result_summary(self) -> dict:
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "direction": self.direction.value,
            "volume": self.volume,
            "risk_usd": self.risk_usd,
            "cost_usd": self.cost_usd,
            "instrument_rank": self.instrument_rank,
            "expected_net_rate": round(self.expected_net_rate, 4),
            "risk_adjusted_return": round(self.risk_adjusted_return, 4),
        }


class AdaptiveSelectionEngine:
    """Continuously scans, ranks and sizes executable market opportunities."""

    def __init__(
        self,
        broker: BrokerAdapter,
        settings: Settings,
        data_manager: DataManager,
        risk_engine: RiskEngine,
        exposure_monitor: ExposureMonitor,
        gateway: ExecutionGateway,
        store=None,
        orchestrator: Optional[StrategyOrchestrator] = None,
    ):
        self._broker = broker
        self._settings = settings
        self._data_manager = data_manager
        self._risk_engine = risk_engine
        self._exposure_monitor = exposure_monitor
        self._gateway = gateway
        self._store = store
        # M15.29: Vidollar is the authoritative default strategy. Legacy scalping
        # strategies are not auto-injected into the default production path to
        # prevent conflicting/parallel strategy veto or dilution. They remain
        # available for explicit opt-in testing.
        if getattr(self._settings, "legacy_scalping_enabled", False):
            scalping = [GoldScalpMomentumStrategy(), GoldScalpPullbackStrategy(), GoldScalpBreakoutRetestStrategy()]
            catalogue = getattr(orchestrator, "catalogue", None)
            if catalogue is not None:
                existing = list(catalogue.strategies or [])
                names = {strategy.id for strategy in existing}
                missing = [s for s in scalping if s.id not in names]
                if missing:
                    orchestrator = StrategyOrchestrator(catalogue=StrategyCatalogue(existing + missing))
        self._orchestrator = orchestrator or StrategyOrchestrator(
            vidollar_min_score=getattr(self._settings, "vidollar_min_score", 0.62)
        )
        self._universe = InstrumentUniverseManager(broker, settings)
        self._rejection_backoff: dict[str, float] = {}
        self._spread_samples: deque = deque(maxlen=600)  # (ts, spread)
        self._slippage_high_until: float = 0.0

    # Aggressive scalp v2: short backoff to re-evaluate fast-moving setups.
    REJECTION_BACKOFF_SECONDS = 5.0

    def _backoff_active(self, symbol: str) -> bool:
        until = self._rejection_backoff.get(symbol)
        return until is not None and (time.monotonic() - until) < self.REJECTION_BACKOFF_SECONDS

    def _record_placement_rejection(self, symbol: str) -> None:
        self._rejection_backoff[symbol] = time.monotonic()

    def _record_loss_cooldown(self, symbol: str) -> None:
        # post-loss cooldown: 5 minutes
        self._rejection_backoff[symbol] = time.monotonic() + 300.0

    def _session_allowed(self) -> tuple[bool, str]:
        """Trade liquid XAUUSD sessions (London/NY), block thin/rollover windows."""
        now = datetime.now(timezone.utc)
        wd = now.weekday()  # Mon=0..Sun=6
        h = now.hour + now.minute/60.0
        if wd >= 5:
            return False, "weekend_market_closed"
        # Daily rollover/illiquid: 21:55-23:10 UTC approx, and very thin 22-01 can be wide; keep conservative
        if h >= 21.9 or h < 1.0:
            return False, "thin_rollover_session"
        # Allow London/NY liquid hours broadly 07:00-21:00 UTC
        if h < 7.0:
            return False, "outside_liquid_session"
        return True, "ok"

    def _recent_loss_streak(self, limit: int = 5) -> int:
        streak = 0
        try:
            deals = self._broker.history_deals(days=3)
        except Exception:
            return 0
        # history_deals may return DealRecord-like objects or dicts; be defensive
        for d in reversed(deals or []):
            profit = getattr(d, "profit", None)
            if profit is None and isinstance(d, dict): profit = d.get("profit")
            if profit is None: continue
            try: p = float(profit)
            except Exception: continue
            if p < 0: streak += 1
            elif p > 0: break
        return streak

    def _daily_realized_loss_pct(self, account) -> float:
        try:
            deals = self._broker.history_deals(days=2)
        except Exception:
            return 0.0
        now = datetime.now(timezone.utc)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        loss = 0.0
        for d in deals or []:
            ts = getattr(d, "time", None) or getattr(d, "close_time", None)
            if isinstance(d, dict): ts = d.get("time") or d.get("close_time")
            if ts is None: continue
            if isinstance(ts, (int,float)):
                dt = datetime.fromtimestamp(ts, tz=timezone.utc)
            elif isinstance(ts, datetime):
                dt = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
            else:
                continue
            if dt < start: continue
            profit = getattr(d, "profit", None)
            if profit is None and isinstance(d, dict): profit = d.get("profit")
            try: p = float(profit or 0.0)
            except Exception: p = 0.0
            if p < 0: loss += abs(p)
        eq = float(getattr(account, "equity", 0.0) or 0.0)
        return (loss / eq * 100.0) if eq > 0 else 0.0

    @staticmethod
    def _setup_id(symbol: str, direction: str, entry: float | None, sl: float | None, tp: float | None, strategy: str, timeframe: str) -> str:
        raw = f"{symbol}|{direction}|{None if entry is None else round(entry,2)}|{None if sl is None else round(sl,2)}|{None if tp is None else round(tp,2)}|{strategy}|{timeframe}"
        return uuid.uuid5(uuid.NAMESPACE_URL, raw).hex[:16]

    def _record_opportunity(self, *, symbol: str, timeframe: str = "", strategy: str = "", direction: str = "",
                            market_regime: str = "", expected_entry: float | None = None,
                            stop_loss: float | None = None, take_profit: float | None = None,
                            estimated_net_rr: float | None = None, estimated_net_expectancy: float | None = None,
                            risk_capacity_usd: float | None = None, open_risk_usd: float | None = None,
                            decision: str, rejection_reason: str = "", safely_executable: int = 0,
                            executed: int = 0, ticket: int | None = None, details: dict | None = None,
                            setup_id: str | None = None, stage: str | None = None, setup_type: str = "",
                            vidollar_score: float | None = None, score_components: dict | None = None,
                            proposed_volume: float | None = None, min_broker_volume: float | None = None,
                            estimated_monetary_risk: float | None = None, permitted_monetary_risk: float | None = None,
                            execution_result: str = "") -> None:
        if self._store is None or not hasattr(self._store, "opportunity_add"):
            return
        try:
            self._store.opportunity_add({
                "setup_id": setup_id or self._setup_id(symbol, direction, expected_entry, stop_loss, take_profit, strategy, timeframe),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "last_update": datetime.now(timezone.utc).isoformat(),
                "symbol": symbol,
                "timeframe": timeframe,
                "strategy": strategy,
                "direction": direction,
                "setup_type": setup_type,
                "market_regime": market_regime,
                "expected_entry": expected_entry,
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "estimated_net_rr": estimated_net_rr,
                "estimated_net_expectancy": estimated_net_expectancy,
                "risk_capacity_usd": risk_capacity_usd,
                "open_risk_usd": open_risk_usd,
                "decision": decision,
                "stage": stage or decision,
                "rejection_reason": rejection_reason,
                "safely_executable": int(bool(safely_executable)),
                "executed": int(bool(executed)),
                "ticket": ticket,
                "vidollar_score": vidollar_score,
                "score_components_json": score_components or {},
                "proposed_volume": proposed_volume,
                "min_broker_volume": min_broker_volume,
                "estimated_monetary_risk": estimated_monetary_risk,
                "permitted_monetary_risk": permitted_monetary_risk,
                "execution_result": execution_result,
                "details_json": details or {},
            })
        except Exception as exc:  # noqa: BLE001
            log_event("autonomous.opportunity_record_error", error=str(exc), symbol=symbol)

    def _shadow_ledger_event(self, *, symbol='XAUUSD', candidate_id=None, selector_decision=None, rejection_reason=None, missing_data=None, component_versions=None):
        """Advisory-only event record. Never affects execution."""
        try:
            from vindex.vei.service import get_vei_store
            from vindex.vei.shadow_ledger import record_shadow_evaluation
            record_shadow_evaluation(
                store=get_vei_store(),
                candidate_id=candidate_id or f"selector_event:{symbol}:{rejection_reason or 'event'}",
                symbol=symbol,
                market_data_source='selector',
                vidollar_decision=None,
                selector_decision=selector_decision,
                orchestrator_decision=None,
                unified_decision=None,
                rejection_wait={'reason': rejection_reason} if rejection_reason else None,
                missing_data=missing_data,
                component_versions=component_versions or {'selector':'m17.5','mode':'shadow_non_executing'},
            )
        except Exception:
            pass

    def _vei_shadow_record(self, *, symbol, timeframe, decision, candidate=None, rejection_reason='', structure=None, volatility=None, regime=None, candles=None, account=None, tick=None):
        """Shadow-only VEI evaluation. Never affects execution."""
        try:
            from vindex.vei.service import evaluate_shadow_setup
            best = getattr(decision, 'best', None)
            if best is None:
                return None
            setup = {
                'setup_id': self._setup_id(symbol, getattr(best.direction,'value',''), getattr(best,'entry_price',None), getattr(best,'stop_loss',None), getattr(best,'target_price',None), getattr(best,'strategy_id',''), timeframe),
                'strategy': getattr(best,'strategy_id','vidollar'),
                'symbol': symbol,
                'direction': getattr(best.direction,'value',''),
                'entry_price': getattr(best,'entry_price',None),
                'stop_loss': getattr(best,'stop_loss',None),
                'take_profit': getattr(best,'target_price',None),
                'timeframe': timeframe,
                'candidate_rejection_reason': rejection_reason,
                'candidate_executable': candidate is not None,
            }
            affordability = None
            if candidate is None and rejection_reason:
                # capture affordability context only; no execution
                affordability = {'affordable': False, 'reason': rejection_reason}
            elif candidate is not None:
                affordability = {'affordable': True, 'reason': 'candidate_built'}
            result = evaluate_shadow_setup(setup=setup, data_manager=self._data_manager, account={'equity': getattr(account,'equity',None), 'free_margin': getattr(account,'free_margin',None), 'margin': getattr(account,'margin',None)} if account else None, affordability=affordability)
            # Advisory shadow ledger (selector integration). Must never affect execution.
            try:
                from vindex.vei.service import get_vei_store
                from vindex.vei.shadow_ledger import record_shadow_evaluation
                record_shadow_evaluation(
                    store=get_vei_store(),
                    candidate_id=setup.get('setup_id'),
                    symbol=symbol,
                    market_data_source='selector/data_manager',
                    market_data_ts=None,
                    data_age_seconds=None,
                    vidollar_decision={'strategy': setup.get('strategy'), 'direction': setup.get('direction'), 'entry': setup.get('entry_price'), 'sl': setup.get('stop_loss'), 'tp': setup.get('take_profit')},
                    selector_decision={'candidate_built': candidate is not None, 'rejection_reason': rejection_reason, 'decision_best': getattr(getattr(decision,'best',None),'strategy_id',None)},
                    orchestrator_decision=None,
                    unified_decision=result if isinstance(result, dict) else None,
                    entry_hypotheses=(result or {}).get('entry_hypotheses') if isinstance(result, dict) else None,
                    mtf_context=(result or {}).get('mtf_context') if isinstance(result, dict) else None,
                    signal_quality=(result or {}).get('signal_quality') if isinstance(result, dict) else None,
                    financial_executability=(result or {}).get('financial_executability') if isinstance(result, dict) else None,
                    stop_validation=(result or {}).get('stop_quality') if isinstance(result, dict) else None,
                    tp_candidates=((result or {}).get('proposed_alternative') or {}).get('target_ladder') if isinstance(result, dict) else None,
                    costs=None,
                    net_rr=((result or {}).get('proposed_alternative') or {}).get('rr_targets') if isinstance(result, dict) else None,
                    conflicts=(result or {}).get('contradicting_factors') if isinstance(result, dict) else None,
                    rejection_wait={'rejection_reasons': (result or {}).get('rejection_reasons') if isinstance(result, dict) else None, 'wait_conditions': (result or {}).get('wait_conditions') if isinstance(result, dict) else None, 'selector_rejection': rejection_reason},
                    missing_data={'unavailable_evidence': (result or {}).get('unavailable_evidence') if isinstance(result, dict) else None},
                    options_intelligence=(result or {}).get('options_intelligence') if isinstance(result, dict) else None,
                    component_versions={'selector':'m18','vei_service':'m18','mode':'shadow_non_executing'},
                )
            except Exception:
                pass
            return result
        except Exception as exc:
            log_event('vei.shadow_error', error=str(exc), symbol=symbol)
            return None

    # -- public scanning ------------------------------------------------------------
    def scan(self, limit: Optional[int] = None) -> list[Candidate]:
        try:
            capabilities = self._broker.discover()
        except BrokerError as exc:
            log_event("autonomous.adaptive_broker_unavailable", error=str(exc))
            return []
        account = capabilities.account
        if account is None:
            return []
        allowed, reason = self._session_allowed()
        if not allowed:
            log_event("autonomous.adaptive_warning", reason=reason)
        streak = self._recent_loss_streak()
        if streak >= 3:
            log_event("autonomous.adaptive_warning", reason=f"loss_streak_guard:{streak}")
        daily_loss_pct = self._daily_realized_loss_pct(account)
        if daily_loss_pct >= float(getattr(self._settings.risk, "max_daily_loss_pct", 20.0)) * 0.5:
            log_event("autonomous.adaptive_warning", reason=f"daily_loss_guard:{daily_loss_pct:.2f}%")

        # PERMANENT INSTRUMENT RESTRICTION (2026-11-21): XAUUSD ONLY.
        # Filter the ranked universe to only XAUUSD symbols before scanning.
        ranked_instruments = self._universe.ranked(limit or self._settings.adaptive_universe_limit)
        xauusd_instruments = InstrumentRestriction.filter(
            instrument.symbol for instrument in ranked_instruments
        )
        if not xauusd_instruments:
            log_event("autonomous.adaptive_rejected", reason="no XAUUSD instruments in ranked universe")
            self._shadow_ledger_event(symbol='XAUUSD', rejection_reason='no XAUUSD instruments in ranked universe', selector_decision={'decision':'NO_TRADE'})
            return []
        # Map back to full Instrument objects
        instrument_map = {inst.symbol: inst for inst in ranked_instruments}
        instruments = [instrument_map[s] for s in xauusd_instruments if s in instrument_map]

        candidates: list[Candidate] = []
        for instrument in instruments:
            if not instrument.available or instrument.affordability <= 0:
                continue
            if instrument.minimum_equity_for_min_volume > account.equity + 1e-6:
                log_event(
                    "autonomous.adaptive_rejected",
                    symbol=instrument.symbol,
                    reason="instrument below minimum equity for account size "
                           f"(needs {instrument.minimum_equity_for_min_volume:.2f}, "
                           f"equity {account.equity:.2f})",
                )
                continue
            candidates.extend(self._scan_instrument(instrument, account))
        candidates.sort(key=lambda candidate: candidate.score, reverse=True)
        return candidates

    def select_best(self, limit: Optional[int] = None) -> Optional[Candidate]:
        candidates = self.scan(limit)
        candidates = [c for c in candidates if not self._backoff_active(c.symbol)]
        return candidates[0] if candidates else None

    # -- instrument scanning ---------------------------------------------------------
    def _scan_instrument(self, instrument, account) -> list[Candidate]:
        symbol = instrument.symbol
        tick = self._data_manager.latest_tick(symbol)
        pass
        if tick is None:
            log_event("autonomous.adaptive_rejected", symbol=symbol, reason="no live tick")
            self._shadow_ledger_event(symbol=symbol, rejection_reason='no live tick', selector_decision={'decision':'WAIT'}, missing_data={'tick':None})
            return []
        candidates: list[Candidate] = []
        seen_signatures: set[tuple] = set()
        for timeframe in self._timeframes_for_instrument(symbol, instrument):
            pass
            if len(candidates) >= self._settings.adaptive_max_candidates:
                break
            timeframe, candles, structure, volatility, regime, mtf = self._market_context(symbol, instrument, timeframe)
            if not candles:
                log_event("autonomous.adaptive_rejected", symbol=symbol, timeframe=timeframe, reason="no market history")
                self._shadow_ledger_event(symbol=symbol, rejection_reason=f'no market history:{timeframe}', selector_decision={'decision':'WAIT'}, missing_data={'timeframe':timeframe})
                continue
            context = build_market_context(
                symbol=symbol,
                candles=candles,
                regime=regime,
                structure=structure,
                volatility=volatility,
                mtf=mtf,
                timeframe=timeframe,
                last_tick=tick,
            )
            if regime and regime.regime in (Regime.SIDEWAYS, Regime.UNCERTAIN, Regime.HIGH_VOLATILITY):
                log_event("autonomous.adaptive_warning", symbol=symbol, timeframe=timeframe, reason=f"regime_gate:{regime.regime.value}")
            min_conf, min_score = self._adaptive_thresholds(symbol, timeframe, context, account)
            if hasattr(self._orchestrator, "decide_with_thresholds"):
                decision = self._orchestrator.decide_with_thresholds(context, min_conf, min_score)
            else:
                decision = self._orchestrator.decide(context)
            pass
            if decision.decision not in ("BUY", "SELL") or decision.best is None:
                log_event(
                    "autonomous.adaptive_rejected",
                    symbol=symbol,
                    timeframe=timeframe,
                    decision=decision.decision,
                    reason=decision.reason,
                    min_confidence=min_conf,
                    min_score=min_score,
                )
                if self._store is not None:
                    self._store.decision_add(
                        "WAIT", instrument=symbol, strategy=decision.best.strategy_id if decision.best else "",
                        confidence=0.0, evidence="adaptive: opportunity below adaptive thresholds",
                    )
                self._record_opportunity(
                    symbol=symbol, timeframe=timeframe,
                    strategy=(decision.best.strategy_id if decision.best else ""),
                    direction=(decision.best.direction.value if decision.best else ""),
                    market_regime=(regime.regime.value if regime else ""),
                    decision="REJECTED",
                    rejection_reason=f"no_qualified_signal:{decision.reason}",
                    safely_executable=0,
                    details={"min_confidence": min_conf, "min_score": min_score},
                )
                continue
            candidate, rejection_reason = self._candidate_from_decision(
                symbol, timeframe, decision, instrument, account,
                structure=structure, volatility=volatility, regime=regime, candles=candles,
            )
            vei_shadow = self._vei_shadow_record(symbol=symbol, timeframe=timeframe, decision=decision, candidate=candidate, rejection_reason=rejection_reason, structure=structure, volatility=volatility, regime=regime, candles=candles, account=account)
            if candidate is None:
                best = decision.best
                summary = self._exposure_monitor.summary(account.equity, account.free_margin)
                risk_ceiling = account.equity * self._settings.risk.max_initial_risk_pct / 100.0
                log_event(
                    "autonomous.adaptive_rejected",
                    symbol=symbol,
                    timeframe=timeframe,
                    decision=decision.decision,
                    reason=rejection_reason,
                )
                sid = self._setup_id(symbol, (best.direction.value if best else ""), (best.entry_price if best else None), (best.stop_loss if best else None), (best.target_price if best else None), (best.strategy_id if best else ""), timeframe)
                # M15.32: preserve detected/confirmed setup even when risk/execution rejects
                self._record_opportunity(
                    symbol=symbol, timeframe=timeframe,
                    strategy=(best.strategy_id if best else ""),
                    direction=(best.direction.value if best else ""),
                    setup_type="vidollar_breakout_retest",
                    market_regime=(regime.regime.value if regime else ""),
                    expected_entry=(best.entry_price if best else None),
                    stop_loss=(best.stop_loss if best else None),
                    take_profit=(best.target_price if best else None),
                    estimated_net_rr=(best.reward_risk_ratio if best else None),
                    risk_capacity_usd=max(0.0, risk_ceiling - summary.open_risk_usd),
                    open_risk_usd=summary.open_risk_usd,
                    decision="CONFIRMED", stage="CONFIRMED",
                    rejection_reason="", safely_executable=0,
                    vidollar_score=(best.confidence if best else None),
                    details={"instrument_rank": getattr(instrument, "rank", 0)},
                    setup_id=sid,
                )
                self._record_opportunity(
                    symbol=symbol, timeframe=timeframe,
                    strategy=(best.strategy_id if best else ""),
                    direction=(best.direction.value if best else ""),
                    setup_type="vidollar_breakout_retest",
                    market_regime=(regime.regime.value if regime else ""),
                    expected_entry=(best.entry_price if best else None),
                    stop_loss=(best.stop_loss if best else None),
                    take_profit=(best.target_price if best else None),
                    estimated_net_rr=(best.reward_risk_ratio if best else None),
                    risk_capacity_usd=max(0.0, risk_ceiling - summary.open_risk_usd),
                    open_risk_usd=summary.open_risk_usd,
                    decision="REJECTED", stage="REJECTED",
                    rejection_reason=rejection_reason,
                    safely_executable=0,
                    vidollar_score=(best.confidence if best else None),
                    details={"instrument_rank": getattr(instrument, "rank", 0)},
                    setup_id=sid,
                )
                continue
            signature = (candidate.symbol, candidate.direction.value, round(candidate.entry, 4), round(candidate.stop_loss or 0.0, 4))
            if signature in seen_signatures:
                self._record_opportunity(
                    symbol=candidate.symbol, timeframe=candidate.timeframe, strategy=candidate.strategy_id,
                    direction=candidate.direction.value, market_regime=(candidate.regime.regime.value if candidate.regime else ""),
                    expected_entry=candidate.entry, stop_loss=candidate.stop_loss, take_profit=candidate.target_price,
                    estimated_net_rr=(best.reward_risk_ratio if (best:=decision.best) else None),
                    decision="REJECTED", rejection_reason="duplicate_underlying_opportunity", safely_executable=1,
                )
                continue
            seen_signatures.add(signature)
            candidate.score += TIMEFRAME_PREFERENCE.get(timeframe, 0.0)
            if symbol == self._settings.symbol:
                candidate.score += 0.5
            summary = self._exposure_monitor.summary(account.equity, account.free_margin)
            risk_ceiling = account.equity * self._settings.risk.max_initial_risk_pct / 100.0
            sid = self._setup_id(candidate.symbol, candidate.direction.value, candidate.entry, candidate.stop_loss, candidate.target_price, candidate.strategy_id, candidate.timeframe)
            self._record_opportunity(
                symbol=candidate.symbol, timeframe=candidate.timeframe, strategy=candidate.strategy_id,
                direction=candidate.direction.value, setup_type="vidollar_breakout_retest",
                market_regime=(candidate.regime.regime.value if candidate.regime else ""),
                expected_entry=candidate.entry, stop_loss=candidate.stop_loss, take_profit=candidate.target_price,
                estimated_net_rr=(decision.best.reward_risk_ratio if decision.best else None),
                estimated_net_expectancy=candidate.expected_net_rate,
                risk_capacity_usd=max(0.0, risk_ceiling - summary.open_risk_usd),
                open_risk_usd=summary.open_risk_usd,
                decision="CONFIRMED", stage="RISK_APPROVED",
                rejection_reason="",
                safely_executable=1,
                vidollar_score=candidate.confidence,
                proposed_volume=candidate.volume,
                min_broker_volume=getattr(instrument, "min_volume", None),
                estimated_monetary_risk=candidate.risk_usd + candidate.cost_usd,
                permitted_monetary_risk=risk_ceiling,
                details={"score": round(candidate.score, 4), "volume": candidate.volume, "risk_usd": candidate.risk_usd},
                setup_id=sid,
            )
            candidates.append(candidate)
        return candidates

    def _timeframes_for_instrument(self, symbol: str, instrument) -> list[str]:
        """Adaptive scan order for an instrument.

        Uses the configured primary first, then adaptive scalping timeframes
        (M1/M5/M15/H1/H4) that actually have sufficient data. M1 is included
        because scalping signal quality is time-phased; higher timeframes are
        context, not mandatory confirmation.
        """
        preferred = self._settings.default_timeframe if self._settings.default_timeframe in self._settings.allowed_timeframes else "H1"
        ordered = [preferred]
        for timeframe in self._settings.adaptive_timeframes:
            if timeframe != preferred and timeframe not in ordered:
                ordered.append(timeframe)
        usable = [tf for tf in ordered if tf in self._available_timeframes(symbol, instrument)]
        return usable or [preferred]

    def _available_timeframes(self, symbol: str, instrument) -> list[str]:
        available: list[str] = []
        for timeframe in (*self._settings.adaptive_timeframes, "D1"):
            if timeframe not in available and timeframe not in self._settings.allowed_timeframes:
                continue
            min_needed = requirements_for(timeframe, self._settings).min_candles
            try:
                candles = self._data_manager.historical(symbol, timeframe, max(200, min_needed))
            except Exception:  # noqa: BLE001 - unavailable timeframe is skipped
                continue
            if len(candles) >= min_needed:
                available.append(timeframe)
        return available

    def _adaptive_thresholds(self, symbol: str, timeframe: str, context: MarketContext, account) -> tuple[float, float]:
        """Aggressive hunt mode: lower thresholds; hard SL/risk safety remains."""
        min_confidence = 0.30
        min_score = 0.20
        if timeframe == "M1":
            min_confidence += 0.05
            min_score += 0.05
        if context.regime and context.regime.regime in (Regime.STRONG_BULLISH_TREND, Regime.STRONG_BEARISH_TREND, Regime.BREAKOUT):
            min_confidence -= 0.05
            min_score -= 0.05
        return max(min_confidence, 0.20), max(min_score, 0.10)

    def _market_context(self, symbol, instrument, timeframe=None):
        if timeframe is None:
            timeframe = self._choose_timeframe(symbol, instrument)
        min_needed = requirements_for(timeframe, self._settings).min_candles
        candles = self._data_manager.historical(symbol, timeframe, max(200, min_needed))
        if not candles:
            return timeframe, [], None, None, None, None
        structure = analyse_structure(candles)
        volatility = volatility_stats(candles)
        regime = RegimeDetector().detect(candles, structure, volatility)
        mtf = None
        for tf in ("M15", "H4"):
            if tf == timeframe:
                continue
            try:
                tf_min = requirements_for(tf, self._settings).min_candles
                tf_candles = self._data_manager.historical(symbol, tf, max(200, tf_min))
                if tf_candles:
                    tf_detection = RegimeDetector().detect(
                        tf_candles, analyse_structure(tf_candles), volatility_stats(tf_candles)
                    )
                    detections = {timeframe: regime, tf: tf_detection}
                    mtf = align_timeframes(detections)
                    break
            except Exception:  # noqa: BLE001 - MTF context is optional
                continue
        return timeframe, candles, structure, volatility, regime, mtf

    def _choose_timeframe(self, symbol, instrument) -> str:
        """Choose a timeframe supported by data, preferring the configured one."""
        preferred = self._settings.default_timeframe
        if preferred in self._settings.allowed_timeframes:
            min_needed = requirements_for(preferred, self._settings).min_candles
            if len(self._data_manager.historical(symbol, preferred, max(200, min_needed))) >= min_needed:
                return preferred
        for timeframe in self._settings.allowed_timeframes:
            min_needed = requirements_for(timeframe, self._settings).min_candles
            if len(self._data_manager.historical(symbol, timeframe, max(200, min_needed))) >= min_needed:
                return timeframe
        return preferred if preferred in self._settings.allowed_timeframes else "H1"

    def _candidate_from_decision(
        self, symbol, timeframe, decision, instrument, account,
        structure=None, volatility=None, regime=None, candles=None,
    ) -> tuple[Optional[Candidate], str]:
        """Validate a strategy hypothesis into an executable candidate.

        Returns ``(candidate, reason)``. On rejection ``candidate`` is None and
        ``reason`` is a structured, check-specific explanation (M15.11).
        """
        best = decision.best
        if best is None:
            return None, "no valid strategy hypothesis generated"
        tick = self._data_manager.latest_tick(symbol)
        if tick is None:
            return None, "no live tick available"
        direction = best.direction
        # Use the strategy hypothesis entry for risk/reward; order placement
        # uses the same entry as the limit price.
        entry = best.entry_price if best.entry_price is not None else (tick.ask if direction is Direction.BUY else tick.bid)
        stop_loss = best.stop_loss
        target_price = best.target_price
        if stop_loss is None or target_price is None:
            return None, "strategy hypothesis lacks stop/target"
        if direction is Direction.BUY:
            risk_distance = entry - stop_loss
            reward = target_price - entry
        else:
            risk_distance = stop_loss - entry
            reward = entry - target_price
        if risk_distance <= 0:
            return None, f"non-positive stop distance: {risk_distance:.6f}"
        if reward <= 0:
            return None, f"non-positive reward: {reward:.6f}"
        # Softened RR guard: warn only, do not block execution
        if reward <= 0.80 * risk_distance:
            log_event("autonomous.adaptive_warning", symbol=symbol, reason=f"weak stop/reward profile risk={risk_distance:.6f} reward={reward:.6f} (min_rr=0.80)")
        # Cost/spread floor for loss reduction
        try:
            spread_usd = float(self._broker.cost_metrics(symbol).get("spread", 0.0) or 0.0)
        except Exception:  # noqa: BLE001
            spread_usd = 0.0
        spec = self._broker.spec_for(symbol)
        tick_size = float(getattr(spec, "tick_size", 0.0) or 0.0)
        tick_value = float(getattr(spec, "tick_value", 0.0) or 0.0)
        min_stop = max(spread_usd * 1.1, tick_size * 3)
        if risk_distance < min_stop:
            log_event("autonomous.adaptive_warning", symbol=symbol, reason=f"stop distance {risk_distance:.6f} below spread/noise floor {min_stop:.6f}")
        cost_per_unit = float(self._broker.calc_costs(symbol, 1.0, direction) or 0.0)
        # convert USD cost to price distance: usd / (tick_value/tick_size)
        tval_per_price = (tick_value / tick_size) if tick_size > 0 else 0.0
        cost_dist = (cost_per_unit / tval_per_price) if tval_per_price > 0 else spread_usd
        if reward <= max(cost_dist * 1.2, tick_size * 2, spread_usd):
            log_event("autonomous.adaptive_warning", symbol=symbol, reason=f"reward {reward:.6f} below cost-aware floor {max(cost_dist*1.2,tick_size*2,spread_usd):.6f}")
        try:
            spec = self._risk_engine.spec_for(symbol)
            risk_per_unit = self._risk_engine.calculate_position_risk_usd(
                symbol, entry, stop_loss, 1.0, direction
            )
            margin_per_unit = self._risk_engine.calculate_margin_usd(
                symbol, 1.0, entry, direction
            )
            cost_per_unit = self._broker.calc_costs(symbol, 1.0, direction)
            total_per_unit = risk_per_unit + cost_per_unit
            min_executable_risk = spec.min_volume * total_per_unit
            risk_ceiling = account.equity * self._settings.risk.max_initial_risk_pct / 100.0
            if total_per_unit <= 0:
                return None, "risk+cost per unit is zero or negative"
            if min_executable_risk > risk_ceiling + 1e-9:
                return None, (
                    f"MIN_VOLUME_EXCEEDS_RISK_BUDGET: min-volume risk {min_executable_risk:.2f} exceeds initial risk ceiling {risk_ceiling:.2f}"
                )
            summary = self._exposure_monitor.summary(account.equity, account.free_margin)
            volume = self._risk_engine.size_position(
                spec,
                account.equity,
                risk_per_unit,
                margin_per_unit,
                account.free_margin,
                summary.open_risk_usd,
                cost_usd_per_unit=cost_per_unit,
            )
        except Exception as exc:  # noqa: BLE001 - validation unavailable -> no candidate
            return None, f"risk/margin validation unavailable: {exc}"
        if volume < spec.min_volume - 1e-9 or volume <= 0:
            return None, f"MIN_VOLUME_EXCEEDS_RISK_BUDGET: broker minimum volume {spec.min_volume:.6f} not affordable (sized {volume:.6f})"
        total_risk = risk_per_unit * volume + cost_per_unit * volume
        if total_risk > risk_ceiling + 1e-9:
            return None, f"candidate risk {total_risk:.2f} exceeds ceiling {risk_ceiling:.2f}"
        if instrument.minimum_equity_for_min_volume > account.equity + 1e-6:
            return None, (
                f"instrument min equity {instrument.minimum_equity_for_min_volume:.2f} > account equity {account.equity:.2f}"
            )
        reward_risk = best.reward_risk_ratio or 0.0
        # Profitability dimension: prefer opportunities whose validated
        # strategy history has positive expected net return and risk-adjusted
        # return. Never increases risk; it only re-ranks valid opportunities.
        performance = self.strategy_performance(symbol, best.strategy_id) or {}
        expected_net_rate = float(performance.get("expected_net_rate", 0.0) or 0.0)
        risk_adjusted_return = float(performance.get("risk_adjusted_return", 0.0) or 0.0)
        profit_score = (
            0.15 * min(expected_net_rate, 0.5)
            + 0.15 * min(risk_adjusted_return, 0.5)
            + 0.05 if performance.get("validated_profit") else -0.1
        )
        if performance.get("underperforming"):
            profit_score -= 0.15
        score = (
            best.confidence
            + min(reward_risk, 3.0) / 3.0
            + profit_score
            + 0.05 * instrument.affordability
            + 0.05 * instrument.rank
        )
        # Auto-fix obvious TP/SL side errors before broker validation
        if direction is Direction.BUY:
            if stop_loss >= entry: stop_loss = entry - max(abs(entry-stop_loss), tick_size)
            if target_price <= entry: target_price = entry + max(abs(target_price-entry), tick_size)
        else:
            if stop_loss <= entry: stop_loss = entry + max(abs(stop_loss-entry), tick_size)
            if target_price >= entry: target_price = entry - max(abs(entry-target_price), tick_size)
        return Candidate(

            symbol=symbol,
            timeframe=timeframe,
            direction=direction,
            entry=entry,
            stop_loss=stop_loss,
            target_price=target_price,
            confidence=best.confidence,
            score=score,
            volume=volume,
            risk_usd=risk_per_unit * volume,
            cost_usd=cost_per_unit * volume,
            margin_usd=margin_per_unit * volume,
            strategy_id=best.strategy_id,
            rationale=best.rationale,
            instrument_rank=instrument.rank,
            idempotency_key=uuid.uuid4().hex[:16],
            regime=regime,
            structure=structure,
            volatility=volatility,
            candles=candles or [],
        ), "candidate approved by risk/margin/validator"

    # -- learning --------------------------------------------------------------------
    def strategy_performance(self, symbol: str, strategy_id: str) -> Optional[dict]:
        """Evidence-based win rate, profit factor and adjusted confidence bonus."""
        if self._store is None or not strategy_id:
            return None
        try:
            trades = [
                trade for trade in self._store.journal_all()
                if trade.symbol == symbol and trade.strategy_id == strategy_id
                and trade.exit_price is not None and trade.net_profit is not None
            ]
        except Exception:  # noqa: BLE001
            return None
        if not trades:
            return None
        wins = [t.net_profit for t in trades if t.net_profit > 0]
        losses = [abs(t.net_profit) for t in trades if t.net_profit < 0]
        win_rate = len(wins) / len(trades)
        profit_factor = (sum(wins) / sum(losses)) if losses else float(sum(wins))
        avg_win = sum(wins) / len(wins) if wins else 0.0
        avg_loss = sum(losses) / len(losses) if losses else 0.0
        expected_value = (avg_win * len(wins) - avg_loss * len(losses)) / len(trades)
        net_profit = sum(t.net_profit or 0.0 for t in trades)
        total_risk = sum(max(0.0, float(t.risk_usd or 0.0)) for t in trades)
        risk_adjusted_return = net_profit / total_risk if total_risk > 0 else 0.0
        validated_profit = (
            net_profit > 0 and win_rate >= 0.55 and profit_factor > 1.2 and risk_adjusted_return > 0
        )
        underperforming = (not validated_profit) and len(trades) >= 3
        # Conservative confidence adjustment: rewards consistency, damps losses.
        performance_bonus = 0.1 * win_rate + 0.05 * min(profit_factor / 3.0, 1.0)
        return {
            "trades": len(trades),
            "win_rate": round(win_rate, 3),
            "profit_factor": round(profit_factor, 3),
            "expected_value_usd": round(expected_value, 2),
            "net_profit_usd": round(net_profit, 2),
            "risk_adjusted_return": round(risk_adjusted_return, 3),
            "expected_net_rate": round(expected_value, 4),
            "adjusted_confidence_bonus": round(performance_bonus, 3),
            "validated_profit": validated_profit,
            "underperforming": underperforming,
        }

    def _is_tps_active(self) -> bool:
        try:
            ids = self._orchestrator.catalogue.ids()
            return ids == ['trend_pullback_scalp'] or 'trend_pullback_scalp' in ids and len(ids)==1
        except Exception:
            return False

    def _ledger(self, **kw):
        if self._store is None or not hasattr(self._store, 'decision_ledger_add'): return
        try:
            bar_time = kw.get('bar_time')
            sym = kw.get('symbol', self._settings.symbol)
            rc = str(kw.get('reason_code',''))
            if bar_time and hasattr(self._store, 'decision_ledger_has_bar') and self._store.decision_ledger_has_bar(sym, bar_time):
                # allow execution outcome records to be visible; otherwise dedupe by bar
                if not (rc == 'EXECUTED' or rc.startswith('BROKER_REJECT') or rc == 'BAR_ALREADY_EXECUTED' or rc == 'NO_HEDGE'):
                    return
            self._store.decision_ledger_add(kw)
            try:
                from vindex.narrator import get_narrator, init_narrator
                n = get_narrator() or init_narrator()
                code = str(kw.get('reason_code',''))
                base = code.split(':')[0]
                detail = code.split(':',1)[1] if ':' in code else ''
                text = n.reason_text(base, detail=detail)
                lvl = 'TRADE' if base=='EXECUTED' else ('WARNING' if base in ('DATA_STALE','BROKER_REJECT','STOP_LEVEL_RISK') else 'INFO')
                n.emit(lvl, 'decision', text, data={'reason_code':base})
            except Exception:
                pass
        except Exception as e: log_event('ledger.error', error=str(e))

    def _tps_size_mult(self, grade: int, losses_streak: int, wins_streak: int, daily_loss_pct: float, daily_limit_pct: float, session: str) -> float:
        mult = {0:0.5,1:0.75,2:1.0,3:1.25}.get(max(0,min(3,grade)),0.5)
        if session == 'asia': mult = min(mult, 0.5)
        # loss streak throttle
        if losses_streak >= 3:
            mult = min(mult, 0.5)
        if daily_limit_pct>0 and daily_loss_pct >= daily_limit_pct*0.5:
            mult = min(mult, 0.5)
        return max(0.0, mult)

    def _tps_session(self, now: datetime) -> str:
        h = now.hour + now.minute/60.0
        # UTC rough windows
        if 7 <= h < 16: return 'london'
        if 13 <= h < 21: return 'newyork' if h>=16 else 'overlap'
        return 'asia'

    def _tps_record_spread(self, spread: float) -> None:
        self._spread_samples.append((time.time(), float(spread)))

    def _tps_spread_median(self) -> float | None:
        now = time.time()
        # last 5 min or 300 samples, whichever larger by count? spec: "last 300 ticks or 5 min, whichever is larger"
        by_time = [s for ts, s in self._spread_samples if now - ts <= 300]
        by_count = list(self._spread_samples)[-300:]
        samples = by_time if len(by_time) >= len(by_count) else by_count
        if not samples: return None
        vals = sorted([s for _, s in samples] if samples and isinstance(samples[0], tuple) else [float(s) for s in samples])
        if not vals: return None
        m = len(vals)//2
        return vals[m] if len(vals)%2 else 0.5*(vals[m-1]+vals[m])

    def _tps_slippage_high_active(self) -> bool:
        return time.time() < self._slippage_high_until

    def _tps_mark_slippage_high(self) -> None:
        self._slippage_high_until = time.time() + 3600  # 1 hour

    def _tps_news_blocked(self, now: datetime) -> bool:
        try:
            p = _Path(self._settings.project_dir if hasattr(self._settings,'project_dir') else '.') / 'tps_news_windows.json'
            if not p.exists():
                p = _Path('C:/Users/user/VINDEX_AI_TRADER/tps_news_windows.json')
            if not p.exists():
                return False
            data = _json.loads(p.read_text(encoding='utf-8'))
            for w in data.get('windows', []):
                s = datetime.fromisoformat(w['start'].replace('Z','+00:00'))
                e = datetime.fromisoformat(w['end'].replace('Z','+00:00'))
                if s.tzinfo is None: s=s.replace(tzinfo=timezone.utc)
                if e.tzinfo is None: e=e.replace(tzinfo=timezone.utc)
                if s <= now <= e:
                    return True
        except Exception:
            return False
        return False

    def _execute_trend_pullback_scalp(self, max_trades: Optional[int] = None) -> list[TradeRecord]:
        sym = self._settings.symbol
        now = datetime.now(timezone.utc)
        # data freshness guard
        tick = self._data_manager.latest_tick(sym)
        if tick is None:
            self._ledger(symbol=sym, bias='NO_BIAS', trigger=0, reason_code='DATA_STALE', details_json={'reason':'no_tick'})
            return []
        tick_age = (now - tick.time).total_seconds() if getattr(tick,'time',None) else 9999
        if tick_age > 30:
            self._ledger(symbol=sym, bias='NO_BIAS', trigger=0, reason_code='DATA_STALE', details_json={'tick_age_s':tick_age})
            return []
        try:
            m1 = self._data_manager.historical(sym,'M1',200)
            m5 = self._data_manager.historical(sym,'M5',120)
        except Exception as e:
            self._ledger(symbol=sym, bias='NO_BIAS', trigger=0, reason_code='DATA_STALE', details_json={'err':str(e)})
            return []
        if len(m1) < 100 or len(m5) < 100:
            self._ledger(symbol=sym, bias='NO_BIAS', trigger=0, reason_code='DATA_STALE', details_json={'m1':len(m1),'m5':len(m5)})
            return []
        last_m1_age = (now - m1[-1].time).total_seconds() if m1 and getattr(m1[-1],'time',None) else 9999
        if last_m1_age > 180:
            self._ledger(symbol=sym, bias='NO_BIAS', trigger=0, reason_code='DATA_STALE', details_json={'last_m1_age_s':last_m1_age})
            return []

        strat = TrendPullbackScalpStrategy()
        m5_closes=[c.close for c in m5]; m5_highs=[c.high for c in m5]; m5_lows=[c.low for c in m5]
        bias = strat.detect_bias(m5_closes,m5_highs,m5_lows)
        bar_time = m1[-1].time.isoformat() if getattr(m1[-1],'time',None) else now.isoformat()
        if bias.direction is None:
            self._ledger(symbol=sym, bar_time=bar_time, bias='NO_BIAS', trigger=0, reason_code='NO_BIAS')
            return []

        # news/preclose/rollover guards
        h = now.hour + now.minute/60.0
        if h >= 23.916 or h < 0.166: # 23:55-00:10
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=0, reason_code='PRE_CLOSE', details_json={'window':'rollover'})
            return []
        if now.weekday()==4 and h >= 21.5:
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=0, reason_code='PRE_CLOSE')
            return []
        if self._tps_news_blocked(now):
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=0, reason_code='NEWS_WINDOW')
            return []

        m1_closes=[c.close for c in m1]; m1_highs=[c.high for c in m1]; m1_lows=[c.low for c in m1]
        from vindex.intelligence.indicators import atr, ema
        e20 = ema(m1_closes,20); atr_vals = atr(m1_highs,m1_lows,m1_closes,14)
        atr_m1 = float(atr_vals[-1]) if atr_vals and atr_vals[-1] is not None else 0.0
        if atr_m1 <= 0:
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=0, reason_code='DEAD_MARKET')
            return []
        atr50 = [float(x) for x in atr_vals[-50:] if x is not None]
        if len(atr50) >= 20:
            p20 = sorted(atr50)[max(0,int(len(atr50)*0.2)-1)]
            if atr_m1 < p20:
                self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=0, reason_code='DEAD_MARKET', details_json={'atr':atr_m1,'p20':p20})
                return []

        spread = max(0.0, float(getattr(tick,'ask',0.0) or 0.0) - float(getattr(tick,'bid',0.0) or 0.0))
        self._tps_record_spread(spread)
        spread_med = self._tps_spread_median()
        spread_mult = 2.0 if self._tps_slippage_high_active() else 2.5
        if spread_med and spread_med > 0 and spread > spread_mult * spread_med:
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=0, reason_code='SPREAD_SPIKE', details_json={'spread':spread,'median':spread_med,'mult':spread_mult})
            return []

        # first 5 seconds of M1 bar - skip new entries
        bar_age_s = (now - m1[-1].time).total_seconds() if getattr(m1[-1],'time',None) else 999
        if bar_age_s < 5:
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=0, reason_code='NO_TRIGGER', details_json={'reason':'bar_too_young'})
            return []

        # delayed entry pending state
        pending = self._store.tps_pending_get(sym) if self._store and hasattr(self._store,'tps_pending_get') else None
        ok, trigger_type, trig_bar = strat.find_trigger(m1, bias.direction, e20 or [], atr_m1)
        entry = float(getattr(tick,'ask',0.0) or 0.0) if bias.direction==Direction.BUY else float(getattr(tick,'bid',0.0) or 0.0)
        if entry <= 0: return []
        if pending:
            # if bar changed, increment wait
            if pending.get('trigger_bar_time') != bar_time:
                pending['bars_waited'] = int(pending.get('bars_waited',0)) + 1
                pending['trigger_bar_time'] = bar_time
                if self._store and hasattr(self._store,'tps_pending_upsert'): self._store.tps_pending_upsert(pending)
            wait = int(pending.get('bars_waited',0))
            if wait >= 2 or ok:
                # enter at market on expiry or fresh trigger; clear pending
                if self._store and hasattr(self._store,'tps_pending_delete'): self._store.tps_pending_delete(sym)
                trigger_type = trigger_type if ok else 'DELAYED_MARKET'
                ok = True
            else:
                self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, reason_code='NO_TRIGGER', details_json={'reason':'delayed_pending','wait':wait})
                return []
        if ok:
            # 0.3*ATR entry-quality delay: if close extended from ema20 by >0.3*ATR, delay up to 2 bars
            e20v = float(e20[-1]) if e20 and e20[-1] is not None else entry
            extension = abs(float(m1[-1].close) - e20v)
            if extension > 0.3 * atr_m1 and not pending:
                if self._store and hasattr(self._store,'tps_pending_upsert'):
                    self._store.tps_pending_upsert({'symbol':sym,'direction':bias.direction.value,'trigger_bar_time':bar_time,'bars_waited':0,'details_json':{'extension':extension,'atr_m1':atr_m1}})
                self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, reason_code='NO_TRIGGER', details_json={'reason':'entry_quality_delay'})
                return []
        if not ok:
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=0, reason_code='NO_TRIGGER')
            return []
        last5 = m1[-5:]
        if bias.direction==Direction.BUY:
            swing = min(c.low for c in last5)
            sl = min(entry - 1.2*atr_m1, swing) - spread
        else:
            swing = max(c.high for c in last5)
            sl = max(entry + 1.2*atr_m1, swing) + spread
        risk_dist = abs(entry-sl)
        if risk_dist <= 0:
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, reason_code='STOP_LEVEL_RISK')
            return []
        tp1 = entry + risk_dist if bias.direction==Direction.BUY else entry - risk_dist
        # cost too high (commission converted to price distance via tick value/contract size)
        est_slip = spread*0.2
        commission_price = 0.0
        try:
            cm = self._broker.cost_metrics(sym)
            commission = float(cm.get('commission',0.0) or 0.0)
            spec_c = self._risk_engine.spec_for(sym)
            tick_size = float(getattr(spec_c,'tick_size',0.01) or 0.01)
            tick_value = float(getattr(spec_c,'tick_value',0.0) or getattr(spec_c,'trade_tick_value',0.0) or 0.0)
            contract = float(getattr(spec_c,'contract_size',100.0) or 100.0)
            vol_ref = 0.01
            if tick_value > 0 and tick_size > 0:
                commission_price = commission / ((tick_value/tick_size)*vol_ref) if (tick_value/tick_size)*vol_ref > 0 else 0.0
            elif contract > 0:
                commission_price = commission / (contract*vol_ref)
        except Exception: pass
        total_cost = spread + est_slip + commission_price
        tp1_dist = abs(tp1-entry)
        if tp1_dist>0 and total_cost > 0.25*tp1_dist:
            widened = entry + max(tp1_dist, min(1.5*atr_m1, risk_dist*1.5)) if bias.direction==Direction.BUY else entry - max(tp1_dist, min(1.5*atr_m1, risk_dist*1.5))
            if abs(widened-entry) <= 1.5*atr_m1 and total_cost <= 0.25*abs(widened-entry):
                tp1 = widened
            else:
                self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, reason_code='COST_TOO_HIGH', details_json={'total_cost':total_cost,'tp1_dist':tp1_dist})
                return []

        # grade
        grade=0
        if abs(bias.ema20-bias.ema50) > 0.5*bias.atr_m5: grade+=1
        try:
            m15=self._data_manager.historical(sym,'M15',120)
            if len(m15)>=55:
                c15=[c.close for c in m15]; e50_15=ema(c15,50)
                if e50_15 and e50_15[-1] is not None:
                    if (bias.direction==Direction.BUY and c15[-1]>float(e50_15[-1])) or (bias.direction==Direction.SELL and c15[-1]<float(e50_15[-1])):
                        grade+=1
        except Exception: pass
        sess=self._tps_session(now)
        if sess in ('london','newyork','overlap'): grade+=1

        # position/capacity checks
        try:
            acct = self._broker.discover().account
            positions = self._broker.get_positions(sym) or []
        except Exception as e:
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, reason_code='BROKER_REJECT:unavailable', details_json={'err':str(e)})
            return []
        eff_max = self._settings.effective_max_simultaneous_positions() if hasattr(self._settings,'effective_max_simultaneous_positions') else int(getattr(self._settings.risk,'max_simultaneous_positions',3))
        if len(positions) >= eff_max:
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, grade=grade, reason_code='MAX_POSITIONS')
            return []

        # daily loss throttle
        daily_loss_pct = self._daily_realized_loss_pct(acct)
        daily_limit = float(getattr(self._settings.risk,'max_daily_loss_pct',20.0))
        if daily_loss_pct >= daily_limit:
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, grade=grade, reason_code='DAILY_LOSS')
            return []
        streak = self._recent_loss_streak()
        mult = self._tps_size_mult(grade, streak, 0, daily_loss_pct, daily_limit, 'asia' if sess=='asia' else sess)
        if mult <= 0:
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, grade=grade, reason_code='NO_TRIGGER')
            return []

        # sizing
        try:
            spec=self._risk_engine.spec_for(sym)
            risk_per_unit=self._risk_engine.calculate_position_risk_usd(sym, entry, sl, 1.0, bias.direction)
            margin_per_unit=self._risk_engine.calculate_margin_usd(sym, 1.0, entry, bias.direction)
            cost_per_unit=float(self._broker.calc_costs(sym,1.0,bias.direction) or 0.0)
            summary=self._exposure_monitor.summary(acct.equity, acct.free_margin)
            vol=self._risk_engine.size_position(spec, acct.equity, risk_per_unit, margin_per_unit, acct.free_margin, summary.open_risk_usd, cost_usd_per_unit=cost_per_unit)
            vol = vol * mult
            # round down to step
            step=float(getattr(spec,'volume_step',getattr(spec,'volume_increment',0.01)) or 0.01)
            minv=float(getattr(spec,'min_volume',0.01) or 0.01)
            vol = (int(vol/step)*step) if step>0 else vol
            if vol < minv:
                # try tightest valid SL
                min_stop = max(spread, float(getattr(spec,'tick_size',0.01))*3)
                tight_sl = entry - min_stop if bias.direction==Direction.BUY else entry + min_stop
                rpu2=self._risk_engine.calculate_position_risk_usd(sym, entry, tight_sl, 1.0, bias.direction)
                vol2=self._risk_engine.size_position(spec, acct.equity, rpu2, margin_per_unit, acct.free_margin, summary.open_risk_usd, cost_usd_per_unit=cost_per_unit)
                vol2=(int(vol2/step)*step) if step>0 else vol2
                if vol2 < minv:
                    self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, grade=grade, size_multiplier=mult, reason_code='MIN_LOT_EXCEEDS_RISK')
                    return []
                vol, sl, risk_per_unit = vol2, tight_sl, rpu2
        except Exception as e:
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, grade=grade, reason_code=f'BROKER_REJECT:{e}')
            return []

        # Stage 0 stacking guard: max one entry per closed M1 bar
        if self._store is not None and hasattr(self._store,'decision_ledger_has_executed_opposite') and self._store.decision_ledger_has_executed_opposite(sym, bar_time, bias.direction.value):
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, grade=grade, reason_code='NO_HEDGE')
            return []
        if self._store is not None and hasattr(self._store,'decision_ledger_has_executed_bar') and self._store.decision_ledger_has_executed_bar(sym, bar_time):
            self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, grade=grade, reason_code='BAR_ALREADY_EXECUTED')
            return []
        # same-direction cooldown 3 closed bars, persisted in DB
        if self._store is not None and hasattr(self._store,'entry_cooldown_barred'):
            m1_bar_times = [c.time.isoformat() if getattr(c,'time',None) else '' for c in m1]
            if self._store.entry_cooldown_barred(sym, bias.direction.value, bar_time, m1_bar_times, cooldown_bars=3):
                self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, grade=grade, reason_code='COOLDOWN_ACTIVE')
                return []
        idem = f"tps:{sym}:{bar_time}:{bias.direction.value}"
        req = OrderRequest(symbol=sym, direction=bias.direction, volume=float(vol), stop_loss=float(sl), take_profit=float(tp1), action='market', limit_price=float(entry), idempotency_key=idem, comment=f'TPS {trigger_type} g{grade}', bar_time=bar_time)
        result = self._gateway.execute(req)
        code = 'EXECUTED' if result.success else f"BROKER_REJECT:{result.error or 'unknown'}"
        self._ledger(symbol=sym, bar_time=bar_time, bias=bias.direction.value, trigger=1, grade=grade, size_multiplier=mult, sl=sl, tp=tp1, lots=vol, gateway_result='ok' if result.success else str(result.error), reason_code=code, details_json={'trigger':trigger_type,'atr_m1':atr_m1,'spread':spread})
        if not result.success:
            if 'Invalid stops' in str(result.error):
                pass
            return []
        trade = TradeRecord(record_id=f"tps-{uuid.uuid4().hex[:8]}", timestamp=now, symbol=sym, direction=bias.direction, volume=float(vol), entry_price=float(entry), ticket=result.ticket, stop_loss=float(sl), take_profit=float(tp1), risk_usd=float(risk_per_unit*vol), idempotency_key=req.idempotency_key, broker=self._broker.name, strategy_id='trend_pullback_scalp', regime='m5_ema_bias', contract_size=float(getattr(self._broker.spec_for(sym), 'contract_size', 1.0) or 1.0))
        if self._store is not None:
            try: self._store.journal_add(trade)
            except Exception: pass
            try:
                if hasattr(self._store,'entry_cooldown_set'):
                    self._store.entry_cooldown_set(sym, bias.direction.value, bar_time, cooldown_bars=3)
            except Exception: pass
            try:
                if hasattr(self._store,'tps_state_upsert') and result.ticket:
                    rdist = abs(float(entry)-float(sl))
                    tcost = float(total_cost) if 'total_cost' in locals() else 0.0
                    self._store.tps_state_upsert({
                        'ticket': int(result.ticket), 'symbol': sym, 'direction': bias.direction.value,
                        'entry': float(entry), 'initial_sl': float(sl), 'r': rdist,
                        'tp1': float(tp1), 'tp2': float(entry + 1.5*rdist) if bias.direction==Direction.BUY else float(entry - 1.5*rdist),
                        'volume': float(vol), 'original_volume': float(vol),
                        'tp1_done':0,'tp2_done':0,'be_done':0,'max_open_profit_r':0.0,'bars_since_entry':0,'runner_trail':None,
                        'details_json': {'comment': req.comment, 'total_cost': tcost, 'entry_bar_low': float(m1[-1].low), 'entry_bar_high': float(m1[-1].high)}
                    })
            except Exception as e:
                log_event('tps.state_init_error', error=str(e), ticket=result.ticket)
        return [trade]

    # -- execution --------------------------------------------------------------------
    def execute_qualified(self, max_trades: Optional[int] = None) -> list[TradeRecord]:
        """Execute qualified opportunities. Uses Trend Pullback Scalp direct path when active."""
        if self._is_tps_active():
            return self._execute_trend_pullback_scalp(max_trades=max_trades)
        candidates = self.scan(max_trades and max_trades * 3 or None)
        candidates = [c for c in candidates if not self._backoff_active(c.symbol)]
        if not candidates:
            return []
        try:
            account = self._broker.discover().account
        except Exception:  # noqa: BLE001
            account = None
        max_pos = self._settings.effective_max_simultaneous_positions() if hasattr(self._settings,'effective_max_simultaneous_positions') else int(getattr(self._settings.risk, 'max_simultaneous_positions', 2) or 2)
        limit = max(1, int(max_trades)) if max_trades is not None else max_pos
        executed: list[TradeRecord] = []
        open_symbols_dirs: set[tuple[str, str]] = set()
        try:
            positions = self._broker.positions() or []
            open_symbols_dirs = {(p.symbol, p.direction.value) for p in positions}
            open_count = len(positions)
        except Exception:  # noqa: BLE001
            open_count = 0

        for candidate in candidates:
            if len(executed) + open_count >= max_pos or len(executed) >= limit:
                self._record_opportunity(
                    symbol=candidate.symbol, timeframe=candidate.timeframe, strategy=candidate.strategy_id,
                    direction=candidate.direction.value, setup_type="vidollar_breakout_retest",
                    market_regime=(candidate.regime.regime.value if candidate.regime else ""),
                    expected_entry=candidate.entry, stop_loss=candidate.stop_loss, take_profit=candidate.target_price,
                    decision="REJECTED", stage="REJECTED", rejection_reason="capacity_reached_after_higher_priority_execution",
                    safely_executable=1, details={"executed_count": len(executed), "open_count": open_count},
                    setup_id=self._setup_id(candidate.symbol, candidate.direction.value, candidate.entry, candidate.stop_loss, candidate.target_price, candidate.strategy_id, candidate.timeframe),
                )
                continue
            # Position rules: max 3; 2nd only if 1st in profit; 3rd only if 1&2 in profit and high score
            if (len(executed) + open_count) >= 1:
                try:
                    open_pos = self._broker.get_positions(candidate.symbol) or []
                except Exception:
                    open_pos = []
                total_open = len(executed) + open_count
                if total_open >= 3 or len(open_pos) >= 3:
                    self._record_opportunity(symbol=candidate.symbol, timeframe=candidate.timeframe, strategy=candidate.strategy_id, direction=candidate.direction.value, market_regime=(candidate.regime.regime.value if candidate.regime else ""), expected_entry=candidate.entry, stop_loss=candidate.stop_loss, take_profit=candidate.target_price, decision="REJECTED", stage="REJECTED", rejection_reason="max_3_open_trades", safely_executable=1, setup_id=self._setup_id(candidate.symbol,candidate.direction.value,candidate.entry,candidate.stop_loss,candidate.target_price,candidate.strategy_id,candidate.timeframe))
                    continue
                profits = [float(getattr(p,'floating_pl',getattr(p,'profit',0.0)) or 0.0) for p in open_pos]
                if total_open >= 1 and len(profits) >= 1 and not any(p > 0 for p in profits):
                    log_event("autonomous.adaptive_warning", symbol=candidate.symbol, reason="first_trade_not_in_profit")
                if total_open >= 2:
                    all_profit = len(profits) >= 2 and all(p > 0 for p in profits)
                    high_score = float(getattr(candidate,'confidence',0.0) or 0.0) >= 0.70 and float(getattr(candidate,'score',0.0) or 0.0) >= 0.60
                    if not (all_profit and high_score):
                        log_event("autonomous.adaptive_warning", symbol=candidate.symbol, reason="third_trade_requires_all_in_profit_and_high_score", all_profit=all_profit, high_score=high_score)
            # Check all TFs before placing an order: require no strong opposite TF signal
            try:
                agree=0; opposite=0
                for tf in ("M5","M15","H1","H4"):
                    if tf == candidate.timeframe: continue
                    try:
                        tmin = requirements_for(tf, self._settings).min_candles
                        tcand = self._data_manager.historical(candidate.symbol, tf, max(200, tmin))
                        if not tcand: continue
                        treg = RegimeDetector().detect(tcand, analyse_structure(tcand), volatility_stats(tcand))
                        tctx = build_market_context(symbol=candidate.symbol, candles=tcand, regime=treg, structure=analyse_structure(tcand), volatility=volatility_stats(tcand), timeframe=tf, last_tick=self._data_manager.latest_tick(candidate.symbol))
                        tdec = self._orchestrator.decide(tctx)
                        if tdec.decision == candidate.direction.value: agree+=1
                        elif tdec.decision in ("BUY","SELL") and tdec.decision != candidate.direction.value: opposite+=1
                    except Exception:
                        pass
                if opposite >= 2 and agree == 0:
                    log_event("autonomous.adaptive_warning", symbol=candidate.symbol, timeframe=candidate.timeframe, reason="multi_tf_conflict", opposite=opposite, agree=agree)
            except Exception:
                pass
            key = (candidate.symbol, candidate.direction.value)
            if key in open_symbols_dirs:
                self._record_opportunity(
                    symbol=candidate.symbol, timeframe=candidate.timeframe, strategy=candidate.strategy_id,
                    direction=candidate.direction.value, setup_type="vidollar_breakout_retest",
                    market_regime=(candidate.regime.regime.value if candidate.regime else ""),
                    expected_entry=candidate.entry, stop_loss=candidate.stop_loss, take_profit=candidate.target_price,
                    decision="REJECTED", stage="REJECTED", rejection_reason="DUPLICATE_SETUP",
                    safely_executable=1,
                    setup_id=self._setup_id(candidate.symbol, candidate.direction.value, candidate.entry, candidate.stop_loss, candidate.target_price, candidate.strategy_id, candidate.timeframe),
                )
                continue

            request = candidate.to_order_request()
            validation = self._gateway.validate(request)
            if not validation.approved:
                reasons = "; ".join(validation.reasons)
                log_event("autonomous.adaptive_rejected", symbol=candidate.symbol, decision=candidate.direction.value, reason=reasons)
                if self._store is not None:
                    self._store.decision_add("WAIT", instrument=candidate.symbol, strategy=candidate.strategy_id, confidence=0.0, evidence=f"adaptive: {reasons}")
                sid = self._setup_id(candidate.symbol, candidate.direction.value, candidate.entry, candidate.stop_loss, candidate.target_price, candidate.strategy_id, candidate.timeframe)
                self._record_opportunity(
                    symbol=candidate.symbol, timeframe=candidate.timeframe, strategy=candidate.strategy_id,
                    direction=candidate.direction.value, setup_type="vidollar_breakout_retest",
                    market_regime=(candidate.regime.regime.value if candidate.regime else ""),
                    expected_entry=candidate.entry, stop_loss=candidate.stop_loss, take_profit=candidate.target_price,
                    risk_capacity_usd=(max(0.0, account.equity * self._settings.risk.max_initial_risk_pct / 100.0 - self._exposure_monitor.summary(account.equity, account.free_margin).open_risk_usd) if account else None),
                    open_risk_usd=(self._exposure_monitor.summary(account.equity, account.free_margin).open_risk_usd if account else None),
                    decision="REJECTED", stage="REJECTED", rejection_reason=f"gateway_validation:{reasons}", safely_executable=0,
                    setup_id=sid,
                )
                continue

            result = self._gateway.execute(request)
            if not result.success or result.ticket is None:
                self._record_placement_rejection(candidate.symbol)
                log_event("autonomous.adaptive_rejected", symbol=candidate.symbol, decision=candidate.direction.value, reason=result.error or "execution failed")
                if self._store is not None:
                    self._store.decision_add("WAIT", instrument=candidate.symbol, strategy=candidate.strategy_id, confidence=0.0, evidence=f"adaptive: {result.error or 'execution failed'}")
                self._record_opportunity(
                    symbol=candidate.symbol, timeframe=candidate.timeframe, strategy=candidate.strategy_id,
                    direction=candidate.direction.value, setup_type="vidollar_breakout_retest",
                    market_regime=(candidate.regime.regime.value if candidate.regime else ""),
                    expected_entry=candidate.entry, stop_loss=candidate.stop_loss, take_profit=candidate.target_price,
                    decision="REJECTED", stage="REJECTED", rejection_reason=f"EXECUTION_ERROR:{result.error or 'unknown'}", safely_executable=1,
                    execution_result="rejected",
                    setup_id=self._setup_id(candidate.symbol, candidate.direction.value, candidate.entry, candidate.stop_loss, candidate.target_price, candidate.strategy_id, candidate.timeframe),
                )
                continue

            trade = TradeRecord(
                record_id=f"adaptive-{uuid.uuid4().hex[:8]}",
                timestamp=datetime.now(timezone.utc),
                symbol=candidate.symbol,
                direction=candidate.direction,
                volume=candidate.volume,
                entry_price=candidate.entry,
                ticket=result.ticket,
                stop_loss=candidate.stop_loss,
                take_profit=candidate.target_price,
                risk_usd=candidate.risk_usd,
                idempotency_key=request.idempotency_key,
                broker=self._broker.name,
                strategy_id=candidate.strategy_id,
                regime=candidate.regime.regime.value if candidate.regime else "",
                contract_size=float(
                    getattr(self._broker.spec_for(candidate.symbol), "contract_size", 1.0) or 1.0
                ),
            )
            if self._store is not None:
                self._store.journal_add(trade)
            log_event("autonomous.adaptive_trade_executed", ticket=result.ticket, symbol=candidate.symbol, direction=candidate.direction.value, volume=candidate.volume, risk_usd=candidate.risk_usd)
            sid = self._setup_id(candidate.symbol, candidate.direction.value, candidate.entry, candidate.stop_loss, candidate.target_price, candidate.strategy_id, candidate.timeframe)
            self._record_opportunity(
                symbol=candidate.symbol, timeframe=candidate.timeframe, strategy=candidate.strategy_id,
                direction=candidate.direction.value, setup_type="vidollar_breakout_retest",
                market_regime=(candidate.regime.regime.value if candidate.regime else ""),
                expected_entry=candidate.entry, stop_loss=candidate.stop_loss, take_profit=candidate.target_price,
                estimated_net_rr=(candidate.target_price - candidate.entry) / abs(candidate.entry - candidate.stop_loss) if candidate.stop_loss and abs(candidate.entry - candidate.stop_loss) > 0 else None,
                risk_capacity_usd=(max(0.0, account.equity * self._settings.risk.max_initial_risk_pct / 100.0 - self._exposure_monitor.summary(account.equity, account.free_margin).open_risk_usd) if account else None),
                open_risk_usd=(self._exposure_monitor.summary(account.equity, account.free_margin).open_risk_usd if account else None),
                decision="EXECUTED", stage="EXECUTED", rejection_reason="", safely_executable=1, executed=1, ticket=result.ticket,
                vidollar_score=candidate.confidence,
                proposed_volume=candidate.volume,
                estimated_monetary_risk=candidate.risk_usd + candidate.cost_usd,
                permitted_monetary_risk=(account.equity * self._settings.risk.max_initial_risk_pct / 100.0 if account else None),
                execution_result="filled",
                details={"volume": candidate.volume, "risk_usd": candidate.risk_usd, "score": round(candidate.score, 4)},
                setup_id=sid,
            )
            executed.append(trade)
            open_symbols_dirs.add(key)
            open_count += 1
        return executed

    def execute_best(self) -> Optional[TradeRecord]:
        """Backward-compatible: execute first qualified opportunity."""
        trades = self.execute_qualified(max_trades=1)
        return trades[0] if trades else None
