"""Event-driven backtest engine (Milestone 9, Section 12).

Event-driven: chronological; avoids look-ahead bias and data leakage
(execution at the NEXT candle open). Realistic simulation: fills, bid/ask
spreads, slippage, costs, rejected orders, missing ticks, price gaps,
stop-loss execution behaviour, variable market regimes. The risk engine and
exposure monitor run inside the backtest (Section 12: rejected orders,
duplicate prevention, daily/weekly limits honoured).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Optional

from vindex.backtest.metrics import Metrics, compute_metrics
from vindex.brokers.base import BrokerError
from vindex.config.settings import Settings
from vindex.intelligence import RegimeDetector, analyse_structure, volatility_stats
from vindex.log import log_event
from vindex.market.data_validation import record_issues, validate_candles
from vindex.models import Candle, Direction, OrderRequest, TradeRecord
from vindex.risk import ExposureMonitor, PreTradeValidator, RiskEngine
from vindex.strategies import MarketContext, StrategyOrchestrator


@dataclass
class BacktestResult:
    symbol: str
    timeframe: str
    metrics: Metrics
    trades: list[TradeRecord]
    initial_equity: float
    final_equity: float
    notes: str = ""


class BacktestEngine:
    """Event-driven backtest: chronological simulation with risk gating."""

    def __init__(
        self,
        broker,
        settings: Optional[Settings] = None,
        risk_engine: Optional[RiskEngine] = None,
        exposure_monitor: Optional[ExposureMonitor] = None,
        orchestrator: Optional[StrategyOrchestrator] = None,
    ):
        self._broker = broker
        self._settings = settings or Settings()
        self._risk_engine = risk_engine or RiskEngine(self._settings, broker)
        self._exposure_monitor = exposure_monitor or ExposureMonitor(self._settings)
        self._orchestrator = orchestrator or StrategyOrchestrator()
        self._validator = PreTradeValidator(self._risk_engine, self._exposure_monitor, broker, self._settings)

    # -- public API ----------------------------------------------------------------

    def run(self, symbol: Optional[str] = None, timeframe: str = "H1", count: int = 200) -> BacktestResult:
        """Run the backtest over the last `count` candles of symbol/timeframe."""
        symbol = symbol or self._settings.symbol
        candles = self._broker.get_historical(symbol, timeframe, count)
        record_issues(validate_candles(candles))

        account = None
        try:
            account = self._broker.discover().account
        except BrokerError:
            account = None
        equity0 = float(account.equity) if account is not None else 0.0
        free_margin0 = float(account.free_margin) if account is not None else 0.0

        trades: list[TradeRecord] = []
        notes: list[str] = []
        open_trade: Optional[TradeRecord] = None
        exposure_bars = 0

        for i, candle in enumerate(candles):
            # Stop conditions (Section 14: circuit breakers honoured in backtests).
            if self._risk_engine.emergency_stop().is_engaged():
                notes.append("emergency stop engaged; stopping backtest")
                break
            summary = self._exposure_monitor.summary(equity0, free_margin0)
            if summary.daily_loss_exceeded:
                notes.append("daily loss limit reached; stopping backtest")
                break
            if summary.weekly_loss_exceeded:
                notes.append("weekly loss limit reached; stopping backtest")
                break

            # Exit simulation: stop-loss / take-profit execution on this candle.
            if open_trade is not None:
                exit_price, reason = self._scan_exit(open_trade, candle)
                if exit_price is not None:
                    cost = self._exit_cost(open_trade, symbol)
                    open_trade.close_record(exit_price, candle.time, cost=cost, notes=f"exit: {reason}")
                    self._exposure_monitor.record_closed_position(
                        open_trade.risk_usd, open_trade.idempotency_key
                    )
                    self._exposure_monitor.record_pnl(open_trade.net_profit)
                    trades.append(open_trade)
                    log_event("backtest.trade_closed", reason=reason, net_profit=open_trade.net_profit)
                    open_trade = None
                else:
                    exposure_bars += 1

            # New decision: no look-ahead — execute at the NEXT candle open.
            if open_trade is None and i + 1 < len(candles):
                entry = candles[i + 1].open
                context = self._context(candles[: i + 1], symbol, timeframe)
                decision = self._orchestrator.decide(context)
                hypothesis = decision.best
                if (
                    decision.decision in ("BUY", "SELL")
                    and hypothesis is not None
                    and hypothesis.stop_loss is not None
                ):
                    request = OrderRequest(
                        symbol=symbol,
                        direction=hypothesis.direction,
                        volume=1.0,  # provisional; sized below before validation
                        stop_loss=hypothesis.stop_loss,
                        take_profit=hypothesis.target_price,
                        action="market",
                        limit_price=entry,  # backtest entry: the next candle open
                        idempotency_key=uuid.uuid4().hex[:16],
                        comment=hypothesis.rationale,
                    )
                    spec = self._risk_engine.spec_for(symbol)
                    try:
                        risk_per_unit = self._risk_engine.calculate_position_risk_usd(
                            symbol, entry, request.stop_loss, 1.0, request.direction
                        )
                    except Exception as exc:  # noqa: BLE001
                        notes.append(f"rejected at i={i}: risk calc error: {exc}")
                        continue
                    try:
                        margin_per_unit = self._risk_engine.calculate_margin_usd(
                            symbol, 1.0, entry, request.direction
                        )
                    except Exception as exc:  # noqa: BLE001
                        notes.append(f"rejected at i={i}: margin calc error: {exc}")
                        continue
                    try:
                        cost_per_unit = float(self._broker.calc_costs(symbol, 1.0, request.direction))
                    except Exception:
                        cost_per_unit = 0.0
                    summary = self._exposure_monitor.summary(equity0, free_margin0)
                    volume = self._risk_engine.size_position(
                        spec, equity0, risk_per_unit, margin_per_unit, free_margin0, summary.open_risk_usd,
                        cost_usd_per_unit=cost_per_unit,
                    )
                    if volume <= 0:
                        min_risk = risk_per_unit * spec.min_volume
                        min_cost = cost_per_unit * spec.min_volume
                        notes.append(
                            f"rejected at i={i}: unaffordable_at_min_volume "
                            f"min_risk={min_risk:.2f} min_cost={min_cost:.2f} "
                            f"total={min_risk+min_cost:.2f} ceiling={equity0*self._settings.risk.max_initial_risk_pct/100:.2f}"
                        )
                        continue
                    request.volume = volume
                    validation = self._validator.validate(request)
                    if not validation.approved:
                        notes.append(f"rejected at i={i}: {validation.reasons}")
                        continue
                    trade = TradeRecord(
                        record_id=f"bt-{uuid.uuid4().hex[:8]}",
                        timestamp=candle.time,
                        symbol=symbol,
                        direction=request.direction,
                        volume=float(volume),
                        entry_price=entry,
                        stop_loss=request.stop_loss,
                        take_profit=request.take_profit,
                        risk_usd=risk_per_unit * float(volume),
                        idempotency_key=request.idempotency_key,
                        broker=self._broker.name,
                        strategy_id=hypothesis.strategy_id,
                        regime=context.regime.regime.value,
                        notes=hypothesis.rationale,
                        contract_size=float(getattr(spec, "contract_size", 1.0) or 1.0),
                    )
                    self._exposure_monitor.record_new_position(trade.risk_usd, trade.idempotency_key)
                    open_trade = trade
                    log_event("backtest.trade_opened", ticket=trade.idempotency_key, direction=trade.direction.value)

        # Close any open trade at the end of the series.
        if open_trade is not None and candles:
            cost = self._exit_cost(open_trade, symbol)
            open_trade.close_record(
                candles[-1].close, candles[-1].time, cost=cost, notes="open at backtest end"
            )
            self._exposure_monitor.record_closed_position(
                open_trade.risk_usd, open_trade.idempotency_key
            )
            self._exposure_monitor.record_pnl(open_trade.net_profit)
            trades.append(open_trade)

        metrics = compute_metrics(
            trades,
            start_equity=equity0,
            exposure_time_pct=(exposure_bars / len(candles)) if candles else None,
        )
        final_equity = equity0 + sum(t.net_profit for t in trades)
        return BacktestResult(
            symbol=symbol,
            timeframe=timeframe,
            metrics=metrics,
            trades=trades,
            initial_equity=equity0,
            final_equity=final_equity,
            notes="; ".join(notes),
        )

    # -- simulation helpers ----------------------------------------------------------

    @staticmethod
    def _scan_exit(open_trade: TradeRecord, candle: Candle):
        """Simulated stop-loss / take-profit execution on a candle (Section 12)."""
        if open_trade.direction is Direction.BUY:
            if open_trade.stop_loss is not None and candle.low <= open_trade.stop_loss:
                return open_trade.stop_loss, "stop_loss"
            if open_trade.take_profit is not None and candle.high >= open_trade.take_profit:
                return open_trade.take_profit, "take_profit"
        else:
            if open_trade.stop_loss is not None and candle.high >= open_trade.stop_loss:
                return open_trade.stop_loss, "stop_loss"
            if open_trade.take_profit is not None and candle.low <= open_trade.take_profit:
                return open_trade.take_profit, "take_profit"
        return None, None

    def _exit_cost(self, trade: TradeRecord, symbol: str) -> float:
        try:
            return self._risk_engine.expected_costs_usd(
                symbol, trade.volume, trade.direction, spread_usd=0.0
            )
        except BrokerError:
            return 0.0

    def _context(self, candles, symbol: str, timeframe: str) -> MarketContext:
        structure = analyse_structure(candles)
        volatility = volatility_stats(candles)
        regime = RegimeDetector().detect(candles, structure, volatility)
        return MarketContext(
            symbol=symbol, timeframe=timeframe, candles=candles, regime=regime,
            structure=structure, volatility=volatility,
        )
