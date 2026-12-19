"""Central pre-trade validation (Milestone 8, Sections 10, 12, 13).

Every execution passes through this gate: it enforces all validation checks
listed in Section 12, the hard risk ceilings of Section 10, and the
authority chain (the strategy engine never bypasses it; it is never bypassed
by configuration).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from vindex.brokers.base import BrokerAdapter, BrokerError, BrokerUnavailable
from vindex.config.settings import Settings
from vindex.instruments.restriction import InstrumentRestriction, InstrumentRestrictionError
from vindex.market.data_manager import DataManager
from vindex.models import Direction, OrderRequest, VINDEX_BOT_MAGIC
from vindex.risk.exposure_monitor import ExposureMonitor
from vindex.risk.risk_engine import RiskEngine

MAX_DATA_AGE_SECONDS = 300.0


@dataclass
class PreTradeValidation:
    approved: bool
    reasons: list[str] = field(default_factory=list)
    risk_usd: float = 0.0
    margin_usd: float = 0.0
    cost_usd: float = 0.0


def _is_close(a: float, b: float, tol: float = 1e-9) -> bool:
    return abs(a - b) <= tol


class PreTradeValidator:
    """Central pre-trade validation: atomic risk approval + execution (Section 12/10)."""

    def __init__(
        self,
        risk_engine: RiskEngine,
        exposure_monitor: ExposureMonitor,
        broker: BrokerAdapter,
        settings: Optional[Settings] = None,
        data_manager: Optional[DataManager] = None,
        store=None,
    ):
        self._risk_engine = risk_engine
        self._exposure_monitor = exposure_monitor
        self._broker = broker
        self._settings = settings or Settings()
        self._data_manager = data_manager
        self._store = store

    def _is_bot_owned(self, position) -> bool:
        if int(getattr(position, 'magic', 0) or 0) == int(VINDEX_BOT_MAGIC):
            return True
        comment = str(getattr(position, 'comment', '') or '')
        if 'TPS' not in comment:
            return False
        store = self._store
        if store is None:
            return False
        try:
            ticket = int(getattr(position, 'ticket', 0) or 0)
            row = store.tps_state_get(ticket) if hasattr(store, 'tps_state_get') else None
            return row is not None
        except Exception:
            return False

    def validate(self, request: OrderRequest) -> PreTradeValidation:
        reasons: list[str] = []
        ceilings = self._settings.risk

        # 1. Emergency stop blocks new entries (Section 10, 14).
        stop = self._risk_engine.emergency_stop()
        if stop.is_engaged():
            details = stop.check()
            reasons.append("emergency stop engaged" + (f": {details}" if details else ""))
            return PreTradeValidation(False, reasons)

        # 2. Broker/account identity and instrument availability (Section 12).
        try:
            capabilities = self._broker.discover()
        except BrokerUnavailable as exc:
            reasons.append(f"broker unavailable: {exc}")
            return PreTradeValidation(False, reasons)
        account = capabilities.account
        if account is None:
            reasons.append("account information unavailable from broker")
            return PreTradeValidation(False, reasons)
        if not account.trading_allowed:
            reasons.append("account trading is not allowed")
            return PreTradeValidation(False, reasons)
        # LIVE/DEMO safety: LIVE requires explicit authorization; non-demo accounts rejected.
        if str(getattr(self._settings, 'trading_mode', 'DEMO') or 'DEMO').upper() == 'LIVE' and not bool(getattr(self._settings, 'live_authorized', False)):
            reasons.append('LIVE_NOT_AUTHORIZED')
            return PreTradeValidation(False, reasons)
        if (account.account_type or '') != 'DEMO':
            reasons.append('LIVE_NOT_AUTHORIZED')
            return PreTradeValidation(False, reasons)
        # PERMANENT INSTRUMENT RESTRICTION (2026-11-21): XAUUSD ONLY.
        # No other instruments may be traded, ever. The system must WAIT
        # instead of switching instruments.
        try:
            InstrumentRestriction.enforce(request.symbol)
        except InstrumentRestrictionError as exc:
            reasons.append(str(exc))
            return PreTradeValidation(False, reasons)
        # Adaptive selection may validate any live broker-advertised symbol;
        # some universal adapters place only the configured symbol in
        # capabilities.specs. Authoritative availability and specs come from
        # the broker adapter itself (Mt5BrokerAdapter.available_symbols).
        try:
            spec = self._risk_engine.spec_for(request.symbol)
        except BrokerUnavailable as exc:
            reasons.append(f"instrument {request.symbol!r} not available at the broker: {exc}")
            return PreTradeValidation(False, reasons)

        # 3. Market data freshness (Section 10: validate market data freshness).
        if self._data_manager is not None:
            tick = self._data_manager.latest_tick(request.symbol)
            if tick is None:
                reasons.append("no market data available for symbol")
                return PreTradeValidation(False, reasons)
            if (datetime.now(timezone.utc) - tick.time).total_seconds() > MAX_DATA_AGE_SECONDS:
                reasons.append("stale market data; blocking trade (Section 11)")
                return PreTradeValidation(False, reasons)

        # 4. Volume validation against broker specifications.
        if request.volume <= 0:
            reasons.append("volume must be positive")
            return PreTradeValidation(False, reasons)
        if spec.max_volume > 0 and request.volume > spec.max_volume + 1e-9:
            reasons.append(f"volume {request.volume} exceeds maximum {spec.max_volume}")
            return PreTradeValidation(False, reasons)
        if request.volume < spec.min_volume and not _is_close(request.volume, spec.min_volume):
            reasons.append(f"volume {request.volume} below minimum {spec.min_volume}")
            return PreTradeValidation(False, reasons)

        # 5. Stop-loss presence (Section 10: every new position must have one).
        if request.stop_loss is None and request.action in ("market", "pending"):
            reasons.append("market order without a valid stop-loss (Section 10)")
            return PreTradeValidation(False, reasons)

        # 6. Entry price: from the limit price or the latest quote (Section 10).
        entry_price = request.limit_price
        if entry_price is None and self._data_manager is not None:
            bid, ask = self._data_manager.latest_quote(request.symbol)
            entry_price = ask if request.direction is Direction.BUY else bid
        if entry_price is None or entry_price <= 0:
            reasons.append("no reliable entry price; reject if exposure cannot be established")
            return PreTradeValidation(False, reasons)

        # 7. Monetary risk via the authoritative broker calculation (Section 10),
        #    plus spread, commission, slippage and one-day financing costs.
        try:
            risk_usd = self._risk_engine.calculate_position_risk_usd(
                request.symbol, entry_price, request.stop_loss, request.volume, request.direction
            )
        except ValueError as exc:
            reasons.append(str(exc))
            return PreTradeValidation(False, reasons)
        try:
            cost_usd = float(
                self._broker.calc_costs(request.symbol, request.volume, request.direction)
            )
        except BrokerError as exc:
            reasons.append(f"execution cost calculation unavailable: {exc}")
            return PreTradeValidation(False, reasons, risk_usd, 0.0, 0.0)
        total_risk_usd = risk_usd + cost_usd

        # 8. Initial risk ceiling (Section 10: maximum initial risk per position).
        initial_ceiling = account.equity * ceilings.max_initial_risk_pct / 100.0
        if total_risk_usd > initial_ceiling + 1e-9:
            reasons.append(
                f"initial risk {risk_usd:.2f} + costs {cost_usd:.2f} = "
                f"{total_risk_usd:.2f} exceeds ceiling {initial_ceiling:.2f}"
            )
            return PreTradeValidation(False, reasons, risk_usd, 0.0, cost_usd)

        # 9. Margin validation (Section 10).
        try:
            margin_usd = self._risk_engine.calculate_margin_usd(
                request.symbol, request.volume, entry_price, request.direction
            )
        except BrokerUnavailable as exc:
            reasons.append(f"margin calculation unavailable: {exc}")
            return PreTradeValidation(False, reasons, risk_usd, 0.0)
        margin_ceiling = account.free_margin * ceilings.max_margin_allocation_pct / 100.0
        if margin_usd > margin_ceiling + 1e-9:
            reasons.append(
                f"margin allocation {margin_usd:.2f} exceeds 25% of free margin "
                f"({margin_ceiling:.2f}, Section 10)"
            )
            return PreTradeValidation(False, reasons, risk_usd, margin_usd, cost_usd)

        # 10. Exposure ceilings: combined open risk, simultaneous positions (Section 10).
        summary = self._exposure_monitor.summary(account.equity, account.free_margin)
        try:
            broker_positions = self._broker.get_positions(request.symbol)
        except BrokerError as exc:
            reasons.append(f"position reconciliation unavailable: {exc}")
            return PreTradeValidation(False, reasons, risk_usd, margin_usd, cost_usd)

        foreign_positions = [p for p in broker_positions if not self._is_bot_owned(p)]
        foreign_risk_usd = 0.0
        foreign_no_stop = False
        for fp in foreign_positions:
            sl = getattr(fp, 'stop_loss', None)
            fp_entry = float(getattr(fp, 'open_price', 0.0) or 0.0)
            fp_dir = getattr(fp, 'direction', None)
            fp_vol = float(getattr(fp, 'volume', 0.0) or 0.0)
            if sl is not None and fp_entry > 0 and fp_dir is not None and fp_vol > 0:
                try:
                    foreign_risk_usd += float(self._risk_engine.calculate_position_risk_usd(request.symbol, fp_entry, float(sl), fp_vol, fp_dir))
                except Exception:
                    foreign_risk_usd += account.equity * ceilings.max_initial_risk_pct / 100.0
            else:
                # Dangerous case: foreign/manual position with no SL blocks new entries.
                foreign_no_stop = True
                foreign_risk_usd += account.equity * ceilings.max_initial_risk_pct / 100.0
        if foreign_no_stop:
            reasons.append('FOREIGN_NO_STOP')

        combined_risk = summary.open_risk_usd + foreign_risk_usd + total_risk_usd
        if combined_risk > account.equity * ceilings.max_combined_open_risk_pct / 100.0 + 1e-9:
            reasons.append(
                f"combined open risk {combined_risk:.2f} exceeds ceiling "
                f"{account.equity * ceilings.max_combined_open_risk_pct / 100.0:.2f}"
            )
        eff_max_pos = self._settings.effective_max_simultaneous_positions() if hasattr(self._settings, 'effective_max_simultaneous_positions') else ceilings.max_simultaneous_positions
        total_open_positions = max(int(summary.open_positions), len(broker_positions))
        if total_open_positions + 1 > eff_max_pos:
            reasons.append(f"maximum simultaneous positions ({eff_max_pos}) exceeded")

        # 11. Loss ceilings (Section 10).
        if summary.daily_loss_exceeded:
            reasons.append("daily loss limit exceeded (Section 10)")
        if summary.weekly_loss_exceeded:
            reasons.append("weekly loss limit exceeded (Section 10)")

        # 12. Duplicate-order prevention (Section 12/13).
        if request.idempotency_key and self._exposure_monitor.has_open_key(request.idempotency_key):
            reasons.append(f"duplicate order key {request.idempotency_key!r}")

        # 13. Foreign/manual positions: counted toward limits, never touched.
        return PreTradeValidation(not reasons, reasons, risk_usd, margin_usd, cost_usd)
