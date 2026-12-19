"""Realistic multi-timeframe gold scalping backtest (M15.8).

Simulates scalping decisions on broker-historical data with realistic fills,
stop/target simulation, stop-first ordering, transaction costs and risk sizing.
No live orders are placed; broker history is read-only.
"""

from __future__ import annotations

from typing import Optional

from vindex.brokers.base import BrokerAdapter
from vindex.config import Settings
from vindex.intelligence import RegimeDetector, analyse_structure, volatility_stats
from vindex.models import Candle, Direction, TradeRecord
from vindex.risk import RiskEngine
from vindex.strategies import StrategyOrchestrator
from vindex.strategies.catalogue import StrategyCatalogue
from vindex.strategies.context import MarketContext
from vindex.strategies.scalping import (
    GoldScalpBreakoutRetestStrategy,
    GoldScalpMomentumStrategy,
    GoldScalpPullbackStrategy,
)


def _scalping_catalogue() -> StrategyCatalogue:
    return StrategyCatalogue(
        StrategyCatalogue().strategies
        + [
            GoldScalpMomentumStrategy(),
            GoldScalpPullbackStrategy(),
            GoldScalpBreakoutRetestStrategy(),
        ]
    )


def _scalping_orchestrator() -> StrategyOrchestrator:
    # Scalping opportunities: calibrated thresholds. Score=confidence*min(RR,3)/3,
    # so RR 1.33 with confidence 0.65 => 0.288; min_score 0.25 allows valid 1.2+ RR scalps.
    return StrategyOrchestrator(
        catalogue=_scalping_catalogue(),
        min_confidence=0.40,
        min_score=0.25,
    )


class GoldScalpBacktest:
    """Backtest engine for scalping strategies across available historical data."""

    def __init__(
        self,
        broker: BrokerAdapter,
        settings: Optional[Settings] = None,
        risk_engine: Optional[RiskEngine] = None,
        orchestrator: Optional[StrategyOrchestrator] = None,
    ):
        self._broker = broker
        self._settings = settings or Settings()
        self._risk_engine = risk_engine or RiskEngine(self._settings, broker)
        self._orchestrator = orchestrator or _scalping_orchestrator()

    def run(self, timeframe: str, count: int, symbol: Optional[str] = None) -> tuple[list[TradeRecord], dict]:
        symbol = symbol or self._settings.symbol
        candles = self._broker.get_historical(symbol, timeframe, count)
        account = self._broker.discover().account
        equity = account.equity
        free_margin = account.free_margin
        spec = self._risk_engine.spec_for(symbol)
        trades: list[TradeRecord] = []
        stats = {
            "symbol": symbol,
            "timeframe": timeframe,
            "candles": len(candles),
            "entries": 0,
            "stops": 0,
            "targets": 0,
            "rejects_insufficient_data": 0,
            "rejects_min_volume": 0,
            "rejects_risk": 0,
            "rejects_orchestrator_wait": 0,
            "rejects_missing_levels": 0,
            "rejects_sizing": 0,
        }

        for i in range(len(candles)):
            context = self._context(candles[: i + 1], symbol, timeframe)
            decision = self._orchestrator.decide(context)
            best = decision.best
            if decision.decision not in ("BUY", "SELL") or best is None or i + 1 >= len(candles):
                if decision.decision not in ("BUY", "SELL") and best is not None:
                    stats["rejects_risk"] += 1
                    stats["rejects_orchestrator_wait"] += 1
                continue
            entry = candles[i + 1].open
            stop_loss = best.stop_loss
            target_price = best.target_price
            if stop_loss is None or target_price is None:
                stats["rejects_risk"] += 1
                stats["rejects_missing_levels"] += 1
                continue
            risk_per_unit = self._risk_engine.calculate_position_risk_usd(symbol, entry, stop_loss, 1.0, best.direction)
            margin_per_unit = self._risk_engine.calculate_margin_usd(symbol, 1.0, entry, best.direction)
            cost_per_unit = self._risk_engine.expected_costs_usd(symbol, 1.0, best.direction, spread_usd=30.0, commission_usd=0.0)
            volume = self._risk_engine.size_position(
                spec, equity, risk_per_unit, margin_per_unit, free_margin, 0.0, cost_usd_per_unit=cost_per_unit,
            )
            if volume < spec.min_volume - 1e-9:
                # classify: min volume vs risk/margin budget
                if risk_per_unit > 0 and (equity * self._settings.risk.max_initial_risk_pct / 100.0) / max(risk_per_unit + cost_per_unit, 1e-9) < spec.min_volume - 1e-9:
                    stats["rejects_min_volume"] += 1
                else:
                    stats["rejects_sizing"] += 1
                continue
            stats["entries"] += 1
            trade = self._simulate(
                candles[i + 1:], entry, stop_loss, target_price, best.direction, symbol, volume, stats
            )
            if trade:
                trades.append(trade)
        return trades, stats

    def _context(self, candles: list[Candle], symbol: str, timeframe: str) -> MarketContext:
        structure = analyse_structure(candles)
        volatility = volatility_stats(candles)
        regime = RegimeDetector().detect(candles, structure, volatility)
        return MarketContext(symbol=symbol, timeframe=timeframe, candles=candles, regime=regime, structure=structure, volatility=volatility)

    def _simulate(
        self,
        candles: list[Candle],
        entry: float,
        stop_loss: float,
        target_price: float,
        direction: Direction,
        symbol: str,
        volume: float,
        stats: dict,
    ) -> Optional[TradeRecord]:
        risk_usd = self._risk_engine.calculate_position_risk_usd(symbol, entry, stop_loss, volume, direction)
        cost_usd = self._risk_engine.expected_costs_usd(symbol, volume, direction, spread_usd=30.0, commission_usd=0.0)
        if direction is Direction.BUY:
            exit_price, reason = self._exit_buy(candles, entry, stop_loss, target_price)
        else:
            exit_price, reason = self._exit_sell(candles, entry, stop_loss, target_price)
        if exit_price is None:
            exit_price = candles[-1].close
            reason = "hold_to_end"
        if reason == "stop_loss":
            stats["stops"] += 1
        elif reason == "take_profit":
            stats["targets"] += 1
        contract_size = float(
            getattr(self._risk_engine.spec_for(symbol), "contract_size", 1.0) or 1.0
        )
        net_profit = (
            (exit_price - entry) * volume * contract_size if direction is Direction.BUY
            else (entry - exit_price) * volume * contract_size
        ) - cost_usd
        return TradeRecord(
            record_id=f"gold-{id(candles)}-{entry:.4f}",
            timestamp=candles[0].time,
            symbol=symbol,
            direction=direction,
            volume=volume,
            entry_price=entry,
            stop_loss=stop_loss,
            take_profit=target_price,
            risk_usd=risk_usd,
            cost=cost_usd,
            net_profit=net_profit,
            strategy_id="gold_scalping",
            contract_size=contract_size,
        )

    @staticmethod
    def _exit_buy(candles: list[Candle], entry: float, stop_loss: float, target: float):
        for i, c in enumerate(candles):
            if c.low <= stop_loss:
                return stop_loss, "stop_loss"
            if c.high >= target:
                return target, "take_profit"
            if i == len(candles) - 1:
                return c.close, "hold_to_end"
        return None, None

    @staticmethod
    def _exit_sell(candles: list[Candle], entry: float, stop_loss: float, target: float):
        for i, c in enumerate(candles):
            if c.high >= stop_loss:
                return stop_loss, "stop_loss"
            if c.low <= target:
                return target, "take_profit"
            if i == len(candles) - 1:
                return c.close, "hold_to_end"
        return None, None
