"""Autonomous trading loop (Milestone 11, Section 19).

Implements the final operating principle:
1. Understand the broker and account environment.
2. Verify the market data.
3. Understand current market conditions.
4. Identify the market regime.
5. Generate competing strategy hypotheses.
6. Evaluate independent evidence.
7. Compare opportunity quality.
8. Estimate execution costs.
9. Calculate monetary risk.
10. Verify all safety constraints.
11. Decide BUY, SELL or WAIT.
12. Execute only when authorised and valid.
13. Monitor the position.
14. Record the outcome.
15. Learn from the experience.
16. Preserve validated knowledge.
17. Improve through controlled experimentation.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from vindex.autonomous.selector import AdaptiveSelectionEngine, Candidate
from vindex.brokers.base import BrokerAdapter, BrokerError
from vindex.config.settings import Settings
from vindex.execution import ExecutionGateway, PositionManager
from vindex.execution.tps_exit_manager import TPSExitManager
from vindex.intelligence import align_timeframes, analyse_structure, volatility_stats
from vindex.intelligence.regime import RegimeDetector
from vindex.log import log_event
from vindex.learning.learning_engine import LearningEngine
from vindex.learning.records import SOURCE_SYSTEM, SOURCE_TRADE, LearningRecord
from vindex.learning.store import LearningStore
from vindex.market.data_manager import DataManager
from vindex.market.data_quality import requirements_for
from vindex.market.data_validation import DatasetQuality
from vindex.models import Direction, ExecutionResult, OrderRequest, TradeRecord
from vindex.monitoring.health import HealthMonitor
from vindex.risk import ExposureMonitor, RiskEngine, TruncatedRiskModel
from vindex.strategies import StrategyOrchestrator, build_market_context


@dataclass
class LoopResult:
    decision: str  # "BUY" | "SELL" | "WAIT"
    reason: str
    executed: bool = False
    ticket: Optional[int] = None
    error: str = ""
    regime: Optional[str] = None
    details: dict = field(default_factory=dict)


class TradingLoop:
    """The autonomous trading loop: one iteration of the operating principle."""

    def __init__(
        self,
        broker: BrokerAdapter,
        settings: Settings,
        data_manager: DataManager,
        strategy_orchestrator: StrategyOrchestrator,
        risk_engine: RiskEngine,
        exposure_monitor: ExposureMonitor,
        gateway: ExecutionGateway,
        store: Optional[LearningStore] = None,
        learning_engine: Optional[LearningEngine] = None,
        health_monitor: Optional[HealthMonitor] = None,
    ):
        self._broker = broker
        self._settings = settings
        self._data_manager = data_manager
        self._orchestrator = strategy_orchestrator
        self._risk_engine = risk_engine
        self._exposure_monitor = exposure_monitor
        self._gateway = gateway
        self._store = store
        self._learning_engine = learning_engine
        self._health_monitor = health_monitor
        self._truncated_risk = TruncatedRiskModel(settings)
        self._position_manager = PositionManager(broker, risk_engine, exposure_monitor, settings, store=store)
        self._adaptive_selector: Optional[AdaptiveSelectionEngine] = None
        self._stop_event = threading.Event()
        self._consecutive_waits = 0
        self._partial_tp_taken: set[int] = set()
        self._peak_profit: dict[int, float] = {}
        self._last_wait_reason = ""
        self._last_m1_bar_ts = None
        self._tps_exit_manager = TPSExitManager(broker, data_manager, store, settings, risk_engine)
        try:
            import subprocess, os
            root = str(getattr(settings,'project_root',r'C:\Users\user\VINDEX_AI_TRADER'))
            commit=''
            try: commit=subprocess.check_output(['git','rev-parse','--short','HEAD'], cwd=root, text=True, timeout=5, stderr=subprocess.DEVNULL).strip()
            except Exception: pass
            mt={}
            for f in ['vindex/strategies/trend_pullback_scalp.py','vindex/execution/tps_exit_manager.py','vindex/execution/normalizer.py']:
                fp=os.path.join(root,f)
                if os.path.exists(fp): mt[f]=os.path.getmtime(fp)
            log_event('tps.startup', commit=commit, active_strategy='trend_pullback_scalp', file_mtimes=mt)
        except Exception:
            pass

    @property
    def running(self) -> bool:
        """True while the loop is active (not stopped)."""
        return not self._stop_event.is_set()

    def _adaptive_engine(self) -> AdaptiveSelectionEngine:
        if self._adaptive_selector is None:
            self._adaptive_selector = AdaptiveSelectionEngine(
                self._broker,
                self._settings,
                self._data_manager,
                self._risk_engine,
                self._exposure_monitor,
                self._gateway,
                store=self._store,
                orchestrator=self._orchestrator,
            )
        return self._adaptive_selector

    def _run_adaptive_once(self, account) -> LoopResult:
        engine = self._adaptive_engine()
        try:
            perf = [
                engine.strategy_performance(symbol, strategy_id)
                for symbol, strategy_id in [
                    (record.symbol, record.strategy_id)
                    for record in (self._store.journal_all() if self._store else [])
                ]
            ]
            from vindex.micro import ProfitTargetManager
            profit_target = ProfitTargetManager().compute(account.equity, perf)
            log_event(
                "autonomous.profit_target",
                symbol=self._settings.symbol,
                target_percent=profit_target.target_percent,
                target_usd=round(profit_target.target_usd(account.equity), 2),
                basis=profit_target.basis,
            )
        except Exception as exc:  # noqa: BLE001 - informational only
            log_event("autonomous.profit_target_error", error=str(exc))

        trades = engine.execute_qualified()
        executed = bool(trades)
        primary = trades[0] if trades else None
        ticket = primary.ticket if primary else None
        if primary is None:
            details = {}
        elif hasattr(primary, "execution_result_summary"):
            details = primary.execution_result_summary()
        else:
            details = {"ticket": getattr(primary, "ticket", None), "symbol": getattr(primary, "symbol", None), "direction": getattr(getattr(primary, "direction", None), "value", None), "volume": getattr(primary, "volume", None)}
        details["executed_count"] = len(trades)
        details["tickets"] = [t.ticket for t in trades]
        reason = (
            f"adaptive: executed {len(trades)} qualified opportunity(ies)"
            if executed
            else "adaptive: no executable opportunity (unsuitable/unaffordable or validation rejected)"
        )

        if not executed:
            self._consecutive_waits += 1
            self._last_wait_reason = reason
            if self._consecutive_waits in (3, 5, 10) or self._consecutive_waits % 20 == 0:
                log_event(
                    "autonomous.opportunity_coverage_diagnostic",
                    symbol=self._settings.symbol,
                    consecutive_waits=self._consecutive_waits,
                    reason=reason,
                    note="Repeated WAITs - verify market/risk/data gates are justified; no forced trades",
                )
        else:
            self._consecutive_waits = 0
            self._last_wait_reason = ""

        log_event(
            "autonomous.decision",
            symbol=self._settings.symbol,
            decision=(primary.direction.value if primary else "WAIT"),
            reason=reason,
            regime=(details.get("timeframe") or "adaptive"),
            instrument_rank=(details.get("instrument_rank") or 0),
            executed_count=len(trades),
        )
        try:
            self._monitor_positions()
        except Exception as exc:  # noqa: BLE001 - monitoring must not break trading
            log_event("autonomous.monitoring_error", error=str(exc))
        try:
            on_m1_close = False
            try:
                m1 = self._data_manager.historical(self._settings.symbol, 'M1', 2)
                if m1 and getattr(m1[-1], 'time', None) is not None:
                    ts = m1[-1].time.isoformat()
                    if ts != self._last_m1_bar_ts:
                        on_m1_close = self._last_m1_bar_ts is not None
                        self._last_m1_bar_ts = ts
            except Exception:
                pass
            self._tps_exit_manager.manage(on_m1_close=on_m1_close)
        except Exception as exc:  # noqa: BLE001
            log_event("autonomous.tps_exit_error", error=str(exc))
        try:
            self._manage_aggressive_exits()
        except Exception as exc:  # noqa: BLE001
            log_event("autonomous.aggressive_manage_error", error=str(exc))
        if self._learning_engine is not None:
            try:
                self._learning_engine.run_cycle()
            except Exception as exc:  # noqa: BLE001
                log_event("autonomous.learning_cycle_error", error=str(exc))
        if self._health_monitor is not None:
            self._health_monitor.beat_loop()
        return LoopResult(
            decision=(primary.direction.value if primary else "WAIT"),
            reason=reason,
            executed=executed,
            ticket=ticket,
            regime=(details.get("timeframe") or None),
            details=details,
        )

    # -- the operating principle (Section 19) ---------------------------------------

    def _self_heal_broker(self) -> None:
        try:
            if hasattr(self._broker, "is_connected") and self._broker.is_connected():
                return
        except Exception:
            pass
        for action in ("reconnect", "initialize", "connect"):
            fn = getattr(self._broker, action, None)
            if callable(fn):
                try:
                    fn()
                    log_event("autonomous.self_heal_broker", action=action, ok=True)
                    return
                except Exception as exc:
                    log_event("autonomous.self_heal_broker", action=action, ok=False, error=str(exc))

    def run_once(self) -> LoopResult:
        # 1-2: environment + market data verification.
        try:
            capabilities = self._broker.discover()
        except BrokerError as exc:
            self._self_heal_broker()
            return LoopResult("WAIT", f"broker unavailable: {exc}")
        account = capabilities.account
        if account is None or not account.trading_allowed:
            return LoopResult("WAIT", "account trading not allowed")

        if getattr(self._settings, "adaptive_selection_enabled", False):
            return self._run_adaptive_once(account)

        symbol = self._settings.symbol
        if symbol not in capabilities.specs:
            return LoopResult("WAIT", f"instrument {symbol!r} not available at the broker")
        tick = self._data_manager.latest_tick(symbol)
        if tick is None:
            return LoopResult("WAIT", f"no market data for {symbol!r}")

        # 3a: health gate (Milestone 13, TASK 4): a critical health failure
        #     blocks new entries immediately; the loop stays alive for monitoring.
        if self._health_monitor is not None:
            self._health_monitor.heartbeat()
            if self._health_monitor.blocks_new_entries():
                return LoopResult(
                    "WAIT",
                    "critical health failure blocks new entries (Section 14); "
                    "recovery requires verification of the affected components",
                )
        # 3b: soft fail-safe. Informational broker-session gaps (e.g. H4
        #     weekends) make the aggregate feed class POOR, but that is not a
        #     trading blocker: the mandatory gate below uses the per-timeframe
        #     quality reports. Only POISON blocks new entries.
        if self._data_manager.quality(symbol) is DatasetQuality.POISONED:
            return LoopResult("WAIT", f"market data is poisoned for {symbol!r}")

        # 3-4: market conditions + regime; 5-6: competing hypotheses (Section 6).
        try:
            primary_tf = self._settings.default_timeframe
            min_needed = requirements_for(primary_tf, self._settings).min_candles
            candles = self._data_manager.historical(symbol, primary_tf, max(200, min_needed))
            if not candles:
                return LoopResult("WAIT", "no candles available")
            # M14.3: mandatory market-data quality gate. Unreliable history
            # (insufficient, stale, gapped, out-of-order, invalid OHLC) keeps
            # the decision at WAIT; no strategy may override it.
            ready_timeframes = [primary_tf]
            detections = {}
            structure = analyse_structure(candles)
            volatility = volatility_stats(candles)
            detections[primary_tf] = RegimeDetector().detect(candles, structure, volatility)
            # Multi-timeframe alignment (Section 6): evaluate M15/H4 alongside
            # the primary timeframe when the broker can supply them.
            for tf in ("M15", "H4"):
                if tf == primary_tf:
                    continue
                try:
                    tf_min = requirements_for(tf, self._settings).min_candles
                    tf_candles = self._data_manager.historical(symbol, tf, max(200, tf_min))
                    if not tf_candles:
                        continue
                    tf_structure = analyse_structure(tf_candles)
                    tf_volatility = volatility_stats(tf_candles)
                    detections[tf] = RegimeDetector().detect(
                        tf_candles, tf_structure, tf_volatility
                    )
                    ready_timeframes.append(tf)
                except Exception as exc:  # noqa: BLE001 - optional context must not break the loop
                    log_event(
                        "autonomous.mtf_unavailable",
                        symbol=symbol, timeframe=tf, error=str(exc),
                    )
            mtf = align_timeframes(detections) if len(detections) >= 2 else None
            ready, quality_reasons = self._data_manager.analysis_ready(symbol, ready_timeframes)
            if not ready:
                log_event(
                    "autonomous.data_quality_gate_closed",
                    symbol=symbol, timeframes=ready_timeframes, reasons=quality_reasons[:5],
                )
                return LoopResult(
                    "WAIT",
                    "market data quality gate closed: " + "; ".join(quality_reasons[:3]),
                )
            regime = detections[primary_tf]
            context = build_market_context(
                symbol=symbol, candles=candles, regime=regime, structure=structure,
                volatility=volatility, mtf=mtf,
            )
            decision = self._orchestrator.decide(context)
            log_event(
                "autonomous.decision",
                symbol=symbol,
                decision=decision.decision,
                reason=decision.reason,
                strategy_id=decision.best.strategy_id if decision.best else "",
                regime=regime.regime.value if regime else None,
                confidence=round(regime.confidence, 3) if regime else None,
            )
        except Exception as exc:  # noqa: BLE001 - strategy failure -> WAIT, never crash
            log_event("autonomous.decision_error", error=str(exc))
            self._record_system_failure(symbol, "decision error", str(exc))
            return LoopResult("WAIT", f"decision error: {exc}")
        strategy_id = decision.best.strategy_id if decision.best else ""

        # 7-10 + 12: size from monetary risk and costs, then validate and
        # execute only when authorised and valid (Section 19). Validation runs
        # on the sized request, never on a notional 1.0-lot request.
        executed = False
        ticket = None
        error = ""
        volume = 0.0
        try:
            if decision.decision in ("BUY", "SELL") and decision.best is not None:
                entry = tick.ask if decision.best.direction is Direction.BUY else tick.bid
                bar_time = ""
                try:
                    if context and getattr(context, 'candles', None):
                        bar_time = context.candles[-1].time.isoformat()
                except Exception:
                    bar_time = ""
                request = OrderRequest(
                    symbol=symbol,
                    direction=decision.best.direction,
                    volume=1.0,
                    stop_loss=decision.best.stop_loss,
                    take_profit=decision.best.target_price,
                    action="market",
                    limit_price=entry,
                    idempotency_key=uuid.uuid4().hex[:16],
                    comment=decision.best.rationale,
                    bar_time=bar_time,
                )
                spec = self._risk_engine.spec_for(symbol)
                risk_per_unit = self._risk_engine.calculate_position_risk_usd(
                    symbol, entry, request.stop_loss, 1.0, request.direction
                )
                margin_per_unit = self._risk_engine.calculate_margin_usd(
                    symbol, 1.0, entry, request.direction
                )
                cost_per_unit = float(
                    self._broker.calc_costs(symbol, 1.0, request.direction)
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
                # Milestone 13 (TASK 2): the truncated risk model caps the
                # position's risk at the remaining daily/weekly loss budget.
                volume = self._truncated_volume(
                    volume, risk_per_unit, summary, account.equity,
                    cost_usd_per_unit=cost_per_unit,
                )
                if volume > 0:
                    request.volume = volume
                    result = self._gateway.execute(request)
                    if result.success:
                        executed = True
                        ticket = result.ticket
                        total_risk = (risk_per_unit + cost_per_unit) * volume
                        self._record_trade(
                            symbol, request, entry, context, decision, volume,
                            total_risk, account, result.ticket,
                        )
                        if request.stop_loss is None and ticket is not None:
                            self._place_dynamic_stop(ticket, entry, request.direction)
                    else:
                        error = result.error
                        self._record_rejection(request, result)
                else:
                    error = "risk budget too small for broker minimum volume"
                    self._record_rejection(
                        request, ExecutionResult(False, None, 0.0, 0.0, 0.0, error)
                    )
        except Exception as exc:  # noqa: BLE001 - execution failure -> WAIT, never crash
            log_event("autonomous.execution_error", error=str(exc))
            self._record_system_failure(symbol, "execution error", str(exc))
            error = f"execution error: {exc}"

        # 13-14: monitor open positions and record the outcome; 15-16: learn + preserve.
        try:
            self._monitor_positions()
            self._record_outcome(symbol, decision, context, executed, ticket, error, strategy_id)
        except Exception as exc:  # noqa: BLE001 - monitoring must not break trading
            log_event("autonomous.monitoring_error", error=str(exc))

        # Milestone 12: continuous learning - one learning cycle per iteration
        # (documents, context records, experiments). Never lets trading break.
        if self._learning_engine is not None:
            try:
                self._learning_engine.run_cycle()
            except Exception as exc:  # noqa: BLE001 - learning must not break trading
                log_event("autonomous.learning_cycle_error", error=str(exc))

        if self._health_monitor is not None:
            self._health_monitor.beat_loop()

        return LoopResult(
            decision=decision.decision,
            reason=decision.reason,
            executed=executed,
            ticket=ticket,
            error=error,
            regime=regime.regime.value,
            details={"strategy_id": strategy_id, "volume": volume},
        )

    # -- recording ----------------------------------------------------------------------

    def _record_trade(
        self, symbol, request, entry, context, decision, volume, risk_usd, account, ticket
    ) -> None:
        trade = TradeRecord(
            record_id=f"auto-{uuid.uuid4().hex[:8]}",
            timestamp=datetime.now(timezone.utc),
            symbol=symbol,
            direction=request.direction,
            volume=float(volume),
            entry_price=entry,
            ticket=ticket,
            stop_loss=request.stop_loss,
            take_profit=request.take_profit,
            risk_usd=risk_usd,
            idempotency_key=request.idempotency_key,
            broker=self._broker.name,
            strategy_id=decision.best.strategy_id,
            regime=context.regime.regime.value,
            contract_size=float(
                getattr(self._broker.spec_for(symbol), "contract_size", 1.0) or 1.0
            ),
        )
        if self._store is not None:
            self._store.journal_add(trade)
        log_event(
            "autonomous.trade_executed",
            ticket=ticket,
            risk_usd=risk_usd,
            direction=request.direction.value,
        )

    def _record_rejection(self, request: OrderRequest, result) -> None:
        """Record an order rejection for monitoring (Section 14)."""
        if self._health_monitor is not None:
            self._health_monitor.record_order_rejection(
                request.symbol, getattr(result, "error", "") or "rejected"
            )

    # -- Milestone 13 helpers ---------------------------------------------------------------------------

    def _truncated_volume(
        self,
        volume: float,
        risk_per_unit: float,
        summary,
        equity: float,
        cost_usd_per_unit: float = 0.0,
    ) -> float:
        """Milestone 13 (TASK 2): truncate the position risk to the loss budget.

        The risk of a new position (price risk plus execution costs) is
        truncated to the remaining daily/weekly loss headroom (Section 10).
        The model never increases the risk the risk engine would have permitted;
        it only ever reduces it.
        """
        if volume <= 0 or risk_per_unit <= 0:
            return 0.0
        per_unit = risk_per_unit + max(float(cost_usd_per_unit), 0.0)
        estimate = self._truncated_risk.truncate_risk_usd(
            self._settings.symbol, per_unit * volume, summary, equity
        )
        return estimate.volume_for_risk(per_unit)

    def _place_dynamic_stop(self, ticket: Optional[int], entry_price: float, direction) -> None:
        """Place a default dynamic stop-loss for a position that has none (Section 10)."""
        if ticket is None or entry_price <= 0:
            return
        pct = 0.02
        stop_loss = round(entry_price * (1.0 - pct), 6) if direction is Direction.BUY else round(entry_price * (1.0 + pct), 6)
        result = self._position_manager.place_dynamic_stop(int(ticket), stop_loss)
        log_event(
            "autonomous.dynamic_stop_placed",
            ticket=ticket,
            stop_loss=stop_loss,
            accepted=result.success,
            error=result.error or "",
        )

    def _monitor_positions(self) -> None:
        """Position monitoring (Milestone 13, TASK 3/7).

        Journal records whose broker positions no longer exist are closed with
        a broker-authoritative profit, and the exposure monitor is updated so
        P&L and risk tracking stay consistent.
        """
        if self._store is None:
            return
        try:
            open_journal = self._store.journal_open()
        except Exception as exc:  # noqa: BLE001
            log_event("autonomous.journal_error", error=str(exc))
            return
        if not open_journal:
            return
        try:
            broker_positions = self._broker.get_positions(self._settings.symbol)
        except BrokerError as exc:
            log_event("autonomous.reconcile_error", error=str(exc))
            return
        broker_tickets = {p.ticket for p in broker_positions if p.ticket is not None}
        for trade in open_journal:
            ticket = trade.ticket
            if ticket is None or ticket in broker_tickets:
                continue
            try:
                tick = self._data_manager.latest_tick(self._settings.symbol)
                if tick is None:
                    continue
                exit_price = tick.bid if trade.direction is Direction.SELL else tick.ask

                accounting = None
                try:
                    from vindex.monitoring.accounting import resolve_closed_position_accounting
                    accounting = resolve_closed_position_accounting(
                        broker=self._broker,
                        store=self._store,
                        journal_ticket=int(ticket),
                        symbol=trade.symbol,
                        journal_net=None,
                        days_back=30,
                    )
                except Exception as _acct_err:
                    accounting = {'status': 'unresolved', 'note': f'accounting_error:{_acct_err}'}

                status = str((accounting or {}).get('status') or 'unresolved')
                has_broker_deals = status in ('matched', 'mismatch')
                if not has_broker_deals:
                    broker_name = str(getattr(getattr(self._broker, 'capabilities', None), 'name', '') or type(self._broker).__name__).lower()
                    can_fallback = ('mt5' not in broker_name)
                    if not can_fallback:
                        log_event("autonomous.close_pending_mt5_deals", symbol=trade.symbol, ticket=ticket, status=status, note=(accounting or {}).get('note'))
                        continue
                    try:
                        net_profit = float(
                            self._broker.calc_profit(
                                trade.symbol, trade.volume, trade.entry_price, exit_price, trade.direction
                            )
                        )
                    except BrokerError:
                        net_profit = 0.0
                    trade.close_record(exit_price, datetime.now(timezone.utc), cost=0.0, notes="monitored closure estimated")
                    trade.net_profit = net_profit
                    trade.accounting_source = 'estimated'
                    trade.reconciled_status = 'unresolved'
                    trade.reconciliation_note = str((accounting or {}).get('note') or 'no_broker_deals_non_mt5_fallback')
                    self._store.journal_add(trade)
                else:
                    broker_net = float((accounting or {}).get('broker_net') or 0.0)
                    trade.close_record(exit_price, datetime.now(timezone.utc), cost=0.0, notes="monitored closure mt5_deals")
                    trade.apply_broker_accounting(
                        net_profit=broker_net,
                        gross_profit=float((accounting or {}).get('broker_gross') or 0.0),
                        commission=float((accounting or {}).get('broker_commission') or 0.0),
                        swap=float((accounting or {}).get('broker_swap') or 0.0),
                        fee=float((accounting or {}).get('broker_fee') or 0.0),
                        source='mt5_deals',
                        position_id=int((accounting or {}).get('mt5_position_id') or int(ticket)),
                        reconciled_status=status,
                        reconciled_at_utc=(accounting or {}).get('reconciled_at_utc'),
                        note=str((accounting or {}).get('note') or ''),
                    )
                    self._store.journal_add(trade)
                    net_profit = broker_net

                self._exposure_monitor.record_closed_position(
                    trade.risk_usd, trade.idempotency_key, trade.ticket
                )
                self._exposure_monitor.record_pnl(float(getattr(trade, 'net_profit', 0.0) or 0.0))
                log_event("autonomous.position_closed", ticket=ticket, net_profit=float(getattr(trade, 'net_profit', 0.0) or 0.0), accounting_source=getattr(trade, 'accounting_source', None), reconciled_status=getattr(trade, 'reconciled_status', None))
            except Exception as exc:  # noqa: BLE001
                log_event("autonomous.position_monitor_error", ticket=ticket, error=str(exc))

    def _momentum_shift_against(self, symbol: str, direction: Direction) -> bool:
        """Lightweight MA+RSI momentum/trend shift check."""
        try:
            candles = self._data_manager.historical(symbol, "M5", 60)
            closes = [c.close for c in candles if c and c.close is not None]
            if len(closes) < 55:
                return False
            from vindex.intelligence.indicators import ema, rsi
            f = ema(closes, 20); s = ema(closes, 50); r = rsi(closes, 14)
            if not f or not s or not r or f[-1] is None or s[-1] is None or r[-1] is None:
                return False
            f_cur, s_cur, r_cur = float(f[-1]), float(s[-1]), float(r[-1])
            r_prev = float(r[-2]) if len(r) > 1 and r[-2] is not None else r_cur
            if direction == Direction.BUY:
                return (f_cur < s_cur) or (r_cur < 45 and r_cur < r_prev)
            return (f_cur > s_cur) or (r_cur > 55 and r_cur > r_prev)
        except Exception:
            return False

    def _manage_aggressive_exits(self) -> None:
        """Aggressive profit capture: protect profits, partial on momentum shift, breakeven.
        Broker SL remains mandatory backstop; bot avoids intentional loss closes."""
        try:
            positions = self._broker.get_positions(self._settings.symbol)
        except Exception as exc:  # noqa: BLE001
            log_event("autonomous.aggressive_manage_positions_error", error=str(exc))
            return
        for p in positions or []:
            try:
                ticket = int(getattr(p, "ticket", 0) or 0)
                if ticket <= 0:
                    continue
                # TPS positions are managed only by TPSExitManager
                try:
                    if self._store is not None and hasattr(self._store, 'tps_state_get') and self._store.tps_state_get(ticket):
                        continue
                    if 'TPS' in str(getattr(p, 'comment', '') or ''):
                        continue
                except Exception:
                    pass
                profit = float(getattr(p, "floating_pl", None) if getattr(p, "floating_pl", None) is not None else getattr(p, "profit", 0.0) or 0.0)
                direction = getattr(p, "direction", None)
                entry = float(getattr(p, "open_price", 0.0) or 0.0)
                sl = getattr(p, "stop_loss", None)
                tp = getattr(p, "take_profit", None)
                vol = float(getattr(p, "volume", 0.0) or 0.0)
                sym = getattr(p, "symbol", self._settings.symbol)
                peak = max(float(self._peak_profit.get(ticket, 0.0)), profit)
                self._peak_profit[ticket] = peak

                # Once profitable, never let it close at loss by bot logic: enforce breakeven floor early.
                if direction is not None and entry > 0 and (peak >= 0.20 or profit >= 0.15):
                    buf = 0.10
                    if direction == Direction.BUY:
                        be = round(entry + buf, 2)
                        if sl is None or be > float(sl):
                            res = self._position_manager.modify_managed(ticket, stop_loss=be, take_profit=tp)
                            sl = be if getattr(res, "accepted", False) else sl
                            log_event("autonomous.breakeven_protect", ticket=ticket, profit=profit, peak=peak, new_sl=be, accepted=getattr(res,"accepted",False), error=getattr(res,"error",""))
                    else:
                        be = round(entry - buf, 2)
                        if sl is None or be < float(sl):
                            res = self._position_manager.modify_managed(ticket, stop_loss=be, take_profit=tp)
                            sl = be if getattr(res, "accepted", False) else sl
                            log_event("autonomous.breakeven_protect", ticket=ticket, profit=profit, peak=peak, new_sl=be, accepted=getattr(res,"accepted",False), error=getattr(res,"error",""))

                # Profit lock: secure any meaningful profit before it returns to SL/breakeven.
                if peak >= 0.30:
                    giveback_ok = 0.15 if peak < 1.0 else max(0.20, peak * 0.35)
                    floor = max(0.10, peak - giveback_ok)
                    if profit <= floor and profit > -0.10:
                        res = self._position_manager.close_managed(ticket)
                        log_event("autonomous.profit_lock_close", ticket=ticket, profit=profit, peak=peak, floor=floor, accepted=getattr(res,"accepted",False), error=getattr(res,"error",""))
                        continue

                if direction is None or entry <= 0:
                    continue

                try:
                    spec = self._risk_engine.spec_for(sym)
                    min_vol = float(getattr(spec, "min_volume", 0.01) or 0.01)
                    step = float(getattr(spec, "volume_increment", 0.01) or 0.01)
                except Exception:
                    min_vol, step = 0.01, 0.01

                # Momentum/trend change: close partial; if not possible, breakeven is already enforced.
                if profit >= 0.10 and self._momentum_shift_against(sym, direction):
                    if vol > min_vol and ticket not in self._partial_tp_taken:
                        close_vol = max(min_vol, (vol / 2.0))
                        close_vol = (int(close_vol / step) * step) if step > 0 else close_vol
                        rem = round(vol - close_vol, 4)
                        if rem >= min_vol and close_vol >= min_vol:
                            res = self._position_manager.close_managed(ticket, volume=close_vol)
                            if getattr(res, "accepted", False):
                                self._partial_tp_taken.add(ticket)
                                log_event("autonomous.momentum_partial", ticket=ticket, profit=profit, peak=peak, closed_volume=close_vol, remaining=rem)
                                vol = rem
                    else:
                        # cannot partial: ensure breakeven (already attempted) and log
                        log_event("autonomous.momentum_breakeven_only", ticket=ticket, profit=profit, peak=peak, vol=vol)

                # Partial TP early: close 50% at +0.30 if splittable; else full close to secure profit
                if profit >= 0.30 and ticket not in self._partial_tp_taken:
                    if vol > min_vol:
                        close_vol = max(min_vol, (vol / 2.0))
                        close_vol = (int(close_vol / step) * step) if step > 0 else close_vol
                        rem = round(vol - close_vol, 4)
                        if rem >= min_vol and close_vol >= min_vol:
                            res = self._position_manager.close_managed(ticket, volume=close_vol)
                            if getattr(res, "accepted", False):
                                self._partial_tp_taken.add(ticket)
                                log_event("autonomous.partial_tp", ticket=ticket, profit=profit, closed_volume=close_vol, remaining=rem)
                                vol = rem
                        else:
                            res = self._position_manager.close_managed(ticket)
                            log_event("autonomous.profit_take_full", ticket=ticket, profit=profit, reason="not_splittable", accepted=getattr(res,"accepted",False), error=getattr(res,"error",""))
                            continue
                    else:
                        res = self._position_manager.close_managed(ticket)
                        log_event("autonomous.profit_take_full", ticket=ticket, profit=profit, reason="min_volume", accepted=getattr(res,"accepted",False), error=getattr(res,"error",""))
                        continue

                # Trailing SL (never widen SL) after breakeven already secured.
                if profit >= 0.60:
                    try:
                        tick = self._data_manager.latest_tick(sym)
                        bid = float(getattr(tick, "bid", 0.0) or 0.0)
                        ask = float(getattr(tick, "ask", 0.0) or 0.0)
                    except Exception:
                        bid = ask = 0.0
                    if direction == Direction.BUY:
                        new_sl = round(entry + 0.10, 2)
                        if bid > 0:
                            trail = round(bid - max(0.25, (bid - entry) * 0.30), 2)
                            new_sl = max(new_sl, trail)
                        if sl is None or new_sl > float(sl):
                            res = self._position_manager.modify_managed(ticket, stop_loss=new_sl, take_profit=tp)
                            log_event("autonomous.aggressive_breakeven", ticket=ticket, profit=profit, peak=peak, new_sl=new_sl, accepted=getattr(res,"accepted",False), error=getattr(res,"error",""))
                    else:
                        new_sl = round(entry - 0.10, 2)
                        if ask > 0:
                            trail = round(ask + max(0.25, (entry - ask) * 0.30), 2)
                            if sl is None or trail < float(sl):
                                new_sl = trail
                        if sl is None or new_sl < float(sl):
                            res = self._position_manager.modify_managed(ticket, stop_loss=new_sl, take_profit=tp)
                            log_event("autonomous.aggressive_breakeven", ticket=ticket, profit=profit, peak=peak, new_sl=new_sl, accepted=getattr(res,"accepted",False), error=getattr(res,"error",""))
            except Exception as exc:  # noqa: BLE001
                log_event("autonomous.aggressive_manage_error", ticket=getattr(p, "ticket", None), error=str(exc))

    def _record_system_failure(self, symbol: str, kind: str, detail: str) -> None:
        """Record a system-level failure as a learning/journal event (TASK 3/7)."""
        try:
            if self._store is not None:
                self._store.decision_add("WAIT", instrument=symbol, strategy="", confidence=0.0)
                self._store.add_learning_record(
                    LearningRecord(
                        source=SOURCE_SYSTEM,
                        instrument=symbol,
                        observation=f"{kind}: {detail}",
                        outcome=kind,
                        confidence=0.0,
                    )
                )
        except Exception as exc:  # noqa: BLE001
            log_event("autonomous.system_failure_record_error", error=str(exc))

    def _record_outcome(
        self, symbol, decision, context, executed, ticket, error, strategy_id
    ) -> None:
        regime_value = context.regime.regime.value
        evidence = "; ".join(e.name for e in context.regime.evidence[:3]) or ""
        observation = f"{decision.decision.lower()} decision"
        if executed:
            observation += f"; trade executed (ticket {ticket})"
        elif error:
            observation += f"; rejected: {error}"
        if self._store is not None:
            self._store.decision_add(
                decision.decision,
                regime=regime_value,
                instrument=symbol,
                strategy=strategy_id,
                confidence=round(context.regime.confidence, 3),
                evidence=evidence,
            )
            self._store.add_learning_record(
                LearningRecord(
                    source=SOURCE_TRADE if executed else SOURCE_SYSTEM,
                    instrument=symbol,
                    broker=self._broker.name,
                    market_regime=regime_value,
                    strategy=strategy_id,
                    observation=observation,
                    outcome="executed" if executed else ("rejected" if error else "wait"),
                    confidence=context.regime.confidence,
                    data_quality="PRISTINE" if context.regime.confidence > 0.5 else "",
                    evidence=evidence,
                )
            )
        # 16: preserve validated knowledge. The LearningEngine
        # (Milestone 12/13) regenerates the memory documents, throttled so we
        # do not rewrite docs on every iteration (TASK 9).
        if self._learning_engine is not None:
            try:
                self._learning_engine.refresh_documents()
            except Exception as exc:  # noqa: BLE001
                log_event("autonomous.doc_error", error=str(exc))

    # -- continuous run -------------------------------------------------------------------

    def _write_heartbeat(self, state: str = 'RUNNING', detail: str = '', last_bar_time: str = '', last_ledger_reason: str = '') -> None:
        try:
            import json, os
            hb = Path(self._settings.project_root) / 'logs' / 'heartbeat.json'
            hb.parent.mkdir(parents=True, exist_ok=True)
            if not last_ledger_reason and self._store is not None and hasattr(self._store, 'decision_ledger_recent'):
                try:
                    rows = self._store.decision_ledger_recent(limit=1, symbol=getattr(self._settings, 'symbol', 'XAUUSD'))
                    if rows:
                        last_ledger_reason = str(rows[0].get('reason_code') or '')
                        if not last_bar_time:
                            last_bar_time = str(rows[0].get('bar_time') or '')
                except Exception:
                    pass
            payload = {
                'ts': datetime.now(timezone.utc).isoformat(),
                'pid': os.getpid(),
                'state': state,
                'detail': detail,
                'loop_state': state,
                'last_bar_time': last_bar_time,
                'last_ledger_reason': last_ledger_reason,
                'db_path': str(getattr(self._settings, 'db_path', '') or ''),
            }
            hb.write_text(json.dumps(payload), encoding='utf-8')
        except Exception:
            pass

    def run(self, duration_seconds: Optional[float] = None) -> None:
        """Continuous loop (Section 14); exits after duration_seconds when set."""
        start = datetime.now(timezone.utc)
        while not self._stop_event.is_set():
            desired = 'RUNNING'
            try:
                if self._store is not None and hasattr(self._store, 'bot_desired_state'):
                    desired = self._store.bot_desired_state()
            except Exception:
                desired = 'RUNNING'
            if desired == 'PAUSED':
                self._write_heartbeat('PAUSED', 'Paused by user - will stay paused until resumed')
            else:
                self._write_heartbeat('RUNNING', 'loop active')
                try:
                    self.run_once()
                except Exception as exc:  # noqa: BLE001
                    log_event('autonomous.run_once_error', error=str(exc))
                    self._write_heartbeat('RUNNING', f'run_once_error:{exc}')
            # heartbeat every 5s while waiting (requirement)
            wait_total = self._settings.loop_interval_seconds
            if duration_seconds is not None:
                elapsed = (datetime.now(timezone.utc) - start).total_seconds()
                if elapsed >= duration_seconds:
                    break
                wait_total = max(0.0, min(self._settings.loop_interval_seconds, duration_seconds - elapsed))
            waited = 0.0
            while waited < wait_total and not self._stop_event.is_set():
                step = min(5.0, wait_total - waited)
                self._stop_event.wait(step)
                waited += step
                try:
                    hb_state = 'PAUSED' if desired == 'PAUSED' else 'RUNNING'
                    self._write_heartbeat(hb_state, 'heartbeat tick')
                except Exception:
                    pass

    def request_stop(self) -> None:
        self._stop_event.set()
