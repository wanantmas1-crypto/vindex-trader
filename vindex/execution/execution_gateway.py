"""Execution gateway (Milestone 10, Sections 12-13).

Central order execution gateway. Validates everything before sending (account
identity, instrument specs, market data freshness, market availability,
position size, margin, stop-loss, exposure, execution permissions,
duplicate prevention — Section 12), then executes atomically through the
broker adapter (Sections 12-13). Strategies never bypass this gateway, and the
gateway is never bypassed by configuration.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Optional

from vindex.brokers.base import BrokerAdapter, BrokerError
from vindex.config.settings import Settings
from vindex.execution.normalizer import normalize_order_geometry
from vindex.execution.reconciler import Reconciler
from vindex.instruments.restriction import InstrumentRestriction, InstrumentRestrictionError
from vindex.log import log_event
from vindex.market.data_manager import DataManager
from vindex.models import Direction, ExecutionResult, OrderRequest
from vindex.risk import ExposureMonitor, PreTradeValidation, PreTradeValidator, RiskEngine


@dataclass
class ExecutionApproval:
    """Approval result from the gateway's validation."""

    approved: bool
    reasons: list[str]
    validation: Optional[PreTradeValidation] = None


class ExecutionGateway:
    """Atomic risk approval + execution (Section 13): the single execution path."""

    def __init__(
        self,
        broker: BrokerAdapter,
        risk_engine: RiskEngine,
        exposure_monitor: ExposureMonitor,
        data_manager: Optional[DataManager] = None,
        settings: Optional[Settings] = None,
        store=None,
    ):
        self._broker = broker
        self._risk_engine = risk_engine
        self._exposure_monitor = exposure_monitor
        self._data_manager = data_manager
        self._settings = settings or Settings()
        self._store = store
        self._validator = PreTradeValidator(
            risk_engine, exposure_monitor, broker, self._settings, data_manager
        )
        self._reconciler = Reconciler(broker, exposure_monitor)
        self._lock = threading.RLock()
        from vindex.execution.entry_claims import EntryClaimRegistry
        self._claims = EntryClaimRegistry(store=store)

    def validate(self, request: OrderRequest) -> PreTradeValidation:
        """Full pre-execution validation (Section 12, 13)."""
        return self._validator.validate(request)

    def reconcile(self) -> dict:
        """Reconcile broker positions with internal records (Section 13)."""
        return self._reconciler.reconcile()

    def execute(self, request: OrderRequest) -> ExecutionResult:
        """Atomic validation + execution: normalize, validate, dedupe-check, reconcile, send, record."""
        # LIVE/DEMO safety gate (authoritative, fail-closed)
        trading_mode = str(getattr(self._settings, 'trading_mode', 'DEMO') or 'DEMO').upper()
        settings_live_auth = bool(getattr(self._settings, 'live_authorized', False))
        authoritative = False
        try:
            from vindex.config.live_trading import authoritative_live_authorized
            authoritative = bool(authoritative_live_authorized())
        except Exception:
            authoritative = False
        live_authorized = settings_live_auth and authoritative
        if trading_mode == 'LIVE' and not live_authorized:
            log_event('execution.rejected', reasons=['LIVE_NOT_AUTHORIZED'], ticket=request.ticket)
            return ExecutionResult(False, None, 0.0, 0.0, 0.0, 'LIVE_NOT_AUTHORIZED')
        try:
            caps = self._broker.discover()
            acct = caps.account
            # DEMO safety: block any non-DEMO account unless LIVE mode is explicitly authorized.
            if (getattr(acct, 'account_type', '') or '') != 'DEMO' and not (trading_mode == 'LIVE' and live_authorized):
                log_event('execution.rejected', reasons=['LIVE_NOT_AUTHORIZED'], ticket=request.ticket)
                return ExecutionResult(False, None, 0.0, 0.0, 0.0, 'LIVE_NOT_AUTHORIZED')
        except BrokerUnavailable as exc:
            log_event('execution.rejected', reasons=[f'broker unavailable: {exc}'], ticket=request.ticket)
            return ExecutionResult(False, None, 0.0, 0.0, 0.0, f'broker unavailable: {exc}')
        # PERMANENT INSTRUMENT RESTRICTION (2026-11-21): XAUUSD ONLY.
        try:
            InstrumentRestriction.enforce(request.symbol)
        except InstrumentRestrictionError as exc:
            log_event("execution.rejected_instrument", symbol=request.symbol, error=str(exc))
            return ExecutionResult(False, None, 0.0, 0.0, 0.0, str(exc))

        with self._lock:  # Serialize executions through the gateway.
            # Geometry normalizer (single path) before validation
            try:
                tick = self._data_manager.latest_tick(request.symbol) if self._data_manager else None
                bid = float(getattr(tick, 'bid', 0.0) or 0.0) if tick else 0.0
                ask = float(getattr(tick, 'ask', 0.0) or 0.0) if tick else 0.0
                spec = self._risk_engine.spec_for(request.symbol)
                spread = max(0.0, ask-bid) if ask and bid else float(self._broker.cost_metrics(request.symbol).get('spread',0.0) or 0.0)
                risk_per_price = 0.0
                if request.stop_loss is not None and request.volume > 0:
                    entry = ask if request.direction is Direction.BUY else bid
                    try:
                        rpu = self._risk_engine.calculate_position_risk_usd(request.symbol, entry, request.stop_loss, 1.0, request.direction)
                        dist = abs(entry - float(request.stop_loss))
                        risk_per_price = (rpu / dist) if dist > 0 else 0.0
                    except Exception:
                        risk_per_price = 0.0
                max_risk = None
                try:
                    caps = self._broker.discover()
                    acct = caps.account
                    if acct:
                        max_risk = acct.equity * self._settings.risk.max_initial_risk_pct / 100.0
                except Exception:
                    pass
                norm = normalize_order_geometry(request, bid=bid, ask=ask, tick_size=float(getattr(spec,'tick_size',0.01) or 0.01), digits=int(getattr(spec,'digits',2) or 2), stops_level_points=float(getattr(spec,'stops_level',0) or 0), freeze_level_points=float(getattr(spec,'freeze_level',0) or 0), point=float(getattr(spec,'point',getattr(spec,'tick_size',0.01)) or 0.01), spread=spread, max_risk_usd=max_risk, risk_usd_per_price=risk_per_price)
                if not norm.ok:
                    log_event('execution.rejected', reasons=[norm.reason], ticket=request.ticket)
                    return ExecutionResult(False, None, 0.0, 0.0, 0.0, norm.reason)
                request = norm.request
            except Exception as exc:
                log_event('execution.rejected', reasons=[f'normalizer_error:{exc}'], ticket=request.ticket)
                return ExecutionResult(False, None, 0.0, 0.0, 0.0, f'normalizer_error:{exc}')
            validation = self._validator.validate(request)
            if not validation.approved:
                log_event("execution.rejected", reasons=validation.reasons, ticket=request.ticket)
                return ExecutionResult(False, None, 0.0, 0.0, 0.0, "; ".join(validation.reasons))
            if request.idempotency_key and self._exposure_monitor.has_open_key(request.idempotency_key):
                return ExecutionResult(
                    False, None, 0.0, 0.0, 0.0, f"duplicate order key {request.idempotency_key!r}"
                )
            try:
                self._reconciler.reconcile()
            except BrokerError as exc:
                return ExecutionResult(False, None, 0.0, 0.0, 0.0, f"reconciliation failed: {exc}")

            claim = None
            if request.action == 'market':
                bar_time = str(getattr(request,'bar_time','') or '')
                if not bar_time:
                    return ExecutionResult(False, None, 0.0, 0.0, 0.0, 'missing bar_time for entry claim')
                try:
                    open_positions = len(self._broker.get_positions(request.symbol) or [])
                except Exception:
                    open_positions = int(getattr(self._exposure_monitor,'open_positions',0) or 0)
                max_pos = self._settings.effective_max_simultaneous_positions() if hasattr(self._settings,'effective_max_simultaneous_positions') else int(getattr(self._settings.risk,'max_simultaneous_positions',2))
                pending = int(getattr(request,'pending_orders',0) or 0)
                claim = self._claims.claim(symbol=request.symbol, bar_time=bar_time, direction=request.direction.value, open_positions=open_positions, max_positions=max_pos, pending_orders=pending)
                if not claim.ok:
                    return ExecutionResult(False, None, 0.0, 0.0, 0.0, claim.reason)

            result = self._broker.place_order(request)
            if request.action == 'market' and claim is not None:
                if result.accepted:
                    self._claims.mark_filled(request.symbol, request.bar_time, request.direction.value, ticket=result.ticket)
                else:
                    self._claims.release(request.symbol, request.bar_time, request.direction.value, status='REJECTED')
            if result.accepted:
                # Record execution outcome: risk registered as open (Section 12).
                # Register both the idempotency key and the broker ticket so
                # reconciliation can match positions after reconnection.
                self._exposure_monitor.record_new_position(
                    validation.risk_usd + validation.cost_usd,
                    request.idempotency_key,
                    ticket=result.ticket,
                )
                log_event(
                    "execution.accepted",
                    ticket=result.ticket,
                    risk_usd=validation.risk_usd,
                    cost_usd=validation.cost_usd,
                    symbol=request.symbol,
                )
                try:
                    if self._store and hasattr(self._store, 'tps_slippage_add'):
                        expected = float(getattr(request, 'limit_price', 0.0) or 0.0)
                        actual = float(getattr(result, 'price', 0.0) or getattr(result, 'filled_price', 0.0) or 0.0)
                        if expected and actual:
                            slip = (actual - expected) if request.direction == Direction.BUY else (expected - actual)
                            self._store.tps_slippage_add({'symbol': request.symbol, 'ticket': result.ticket, 'kind': 'entry', 'expected': expected, 'actual': actual, 'slippage': slip})
                except Exception:
                    pass
            else:
                log_event("execution.rejected_by_broker", ticket=request.ticket, error=result.error)
            return ExecutionResult(
                result.accepted, result.ticket, 0.0, 0.0, 0.0, result.error
            )
