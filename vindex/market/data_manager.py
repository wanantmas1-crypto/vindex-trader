"""Data manager (Milestones 4-5).

Orchestrates: broker tick subscription → validation → candle building →
dataset quality classification → historical backfill (via the broker adapter).
Feed health is recorded as structured log events (Section 14).
"""

from __future__ import annotations

import threading
from collections import deque
from datetime import datetime, timezone
from typing import Optional

from vindex.brokers.base import BrokerAdapter, BrokerUnavailable
from vindex.config.settings import Settings
from vindex.log import log_event, log_warning
from vindex.market.candle_builder import CandleBuilder
from vindex.market.data_quality import QualityReport, evaluate_quality, requirements_for
from vindex.market.tick_reconstruction import reconstruct_candles
from vindex.market.data_validation import (
    DatasetQuality,
    TickValidator,
    classify_dataset_quality,
    validate_candles,
    record_issues,
)
from vindex.market.tick_store import TickStore
from vindex.models import Candle, Tick

MAX_ISSUES_PER_FEED = 1000


class DataManager:
    """Owns market data per symbol: live validation, candles, quality (Section 11)."""

    def __init__(
        self,
        broker: BrokerAdapter,
        settings: Optional[Settings] = None,
        tick_capacity: int = 10000,
        history_capacity: int = 500,
    ):
        self._broker = broker
        self._settings = settings or Settings()
        self._tick_capacity = tick_capacity
        self._history_capacity = history_capacity
        self._stores: dict[str, TickStore] = {}
        self._validators: dict[str, TickValidator] = {}
        self._builders: dict[str, CandleBuilder] = {}
        self._histories: dict[tuple[str, str], deque[Candle]] = {}
        self._quality_reports: dict[tuple[str, str], QualityReport] = {}
        self._quality: dict[str, DatasetQuality] = {}
        self._quality_issues: dict[str, list] = {}
        self._stopped = threading.Event()

    # -- lifecycle ---------------------------------------------------------------

    def start(self) -> None:
        """Subscribe to tick feeds for every symbol the broker advertises.

        Adaptive selection (M15.1) evaluates the whole broker universe; tick
        feeds for unavailable/insufficient instruments are harmless but
        required for scanning. Legacy paths keep using the configured symbol.
        """
        self._stopped.clear()
        symbols: list[str] = []
        try:
            symbols = list(self._broker.available_symbols())
        except Exception:  # noqa: BLE001
            symbols = []
        if not symbols:
            try:
                symbols = list(self._broker.discover().specs.keys())
            except BrokerUnavailable:
                symbols = []
        if not symbols:
            symbols = [self._settings.symbol]
        for symbol in symbols:
            self._setup_symbol(symbol)
            self._broker.subscribe_ticks(symbol, self.on_tick)
        log_event("market.data_manager_started", symbols=symbols)

    def stop(self) -> None:
        self._stopped.set()
        try:
            self._broker.stop()
        except Exception as exc:  # noqa: BLE001
            log_warning("market.data_manager_stop_error", error=str(exc))

    def _setup_symbol(self, symbol: str) -> None:
        if symbol in self._stores:
            return
        self._stores[symbol] = TickStore(symbol, capacity=self._tick_capacity)
        self._validators[symbol] = TickValidator(symbol)
        self._builders[symbol] = CandleBuilder(symbol, self._settings.default_timeframe)
        self._quality[symbol] = DatasetQuality.PRISTINE
        self._quality_issues[symbol] = []

    # -- feed ---------------------------------------------------------------------

    def on_tick(self, tick: Optional[Tick]) -> None:
        """Callback for broker tick feeds (also used by tests with synthetic ticks)."""
        if tick is None or self._stopped.is_set():
            if tick is None and not self._stopped.is_set():
                log_event("market.feed_disconnected", symbols=sorted(self._stores.keys()))
            return
        symbol = tick.symbol
        if symbol not in self._stores:
            self._setup_symbol(symbol)
        store = self._stores[symbol]
        validator = self._validators[symbol]
        builder = self._builders[symbol]

        store.add(tick)
        new_issues = validator.add(tick)
        self._record_issues(symbol, new_issues)
        builder.add_tick(tick)
        # Update quality: new issues are additive to the stored set.
        self._quality[symbol] = classify_dataset_quality(self._quality_issues[symbol])

        # Record disconnection context when ticks are stale (Section 11).
        now = datetime.now(timezone.utc)
        if (now - tick.time).total_seconds() > validator.max_stale_seconds:
            log_event("market.feed_disconnected", symbol=symbol)

    def _record_issues(self, symbol: str, issues) -> None:
        for issue in issues:
            if len(self._quality_issues[symbol]) < MAX_ISSUES_PER_FEED:
                self._quality_issues[symbol].append(issue)
            record_issues([issue])

    # -- accessors -----------------------------------------------------------------

    def latest_tick(self, symbol: str) -> Optional[Tick]:
        store = self._stores.get(symbol)
        return store.latest() if store else None

    def latest_quote(self, symbol: str) -> tuple:
        tick = self.latest_tick(symbol)
        if tick is None:
            return (0.0, 0.0)
        return (tick.bid, tick.ask)

    def candles(self, symbol: str, timeframe: str, count: int) -> list[Candle]:
        """Stored candles for symbol/timeframe, oldest first."""
        key = (symbol, timeframe)
        history = self._histories.get(key)
        if history is None:
            return []
        return list(history)[-count:] if count > 0 else []

    def quality(self, symbol: str) -> DatasetQuality:
        return self._quality.get(symbol, DatasetQuality.PRISTINE)

    def quality_issues(self, symbol: str) -> list:
        return list(self._quality_issues.get(symbol, []))

    def symbols(self) -> list[str]:
        return list(self._stores.keys())

    # -- historical backfill ---------------------------------------------------------

    def historical(self, symbol: str, timeframe: str, count: int) -> list[Candle]:
        """Fetch validated candles from the broker adapter (Section 11 backfill).

        M14.3: after retrieval, evaluates the per-timeframe data-quality
        requirements (Section 5) and stores the ``QualityReport`` for
        ``data_quality()``. When broker candles are insufficient, the
        tick-to-candle fallback (Section 4) reconstructs candles from the
        live tick stream; those candles are marked ``source="ticks"`` and the
        fallback is activated only after independent accuracy tests pass.
        """
        if count <= 0:
            return []
        candles = self._broker.get_historical(symbol, timeframe, count)
        issues = validate_candles(candles)
        record_issues(issues)
        if issues:
            self._quality[symbol] = classify_dataset_quality(self._quality_issues[symbol] + issues)
            for issue in issues:
                if len(self._quality_issues[symbol]) < MAX_ISSUES_PER_FEED:
                    self._quality_issues[symbol].append(issue)

        key = (symbol, timeframe)
        history = self._histories.setdefault(key, deque(maxlen=self._history_capacity))
        history.extend(candles)

        # M14.3: per-timeframe data-quality evaluation (Section 5).
        # Evaluate on accumulated history so a small fetch (e.g. bar-close check)
        # does not poison the quality report for a timeframe that already has
        # sufficient history.
        requirements = requirements_for(timeframe, self._settings)
        eval_candles = list(history) if len(history) >= len(candles) else candles
        report = evaluate_quality(eval_candles, requirements)
        self._quality_reports[(symbol, timeframe)] = report
        if not report.ok:
            log_event(
                "market.data_quality_issue", symbol=symbol, timeframe=timeframe,
                reasons=report.reasons[:5],
            )

        # M14.3 Section 4: tick-to-candle fallback when broker candles are
        # insufficient. DISABLED by default: the fallback must not influence
        # analysis until its accuracy is independently validated against
        # genuine MT5 tick history (the MT5 tick API currently fails on this
        # terminal). Reconstructed candles are always marked source="ticks".
        if self._settings.tick_fallback_enabled and report.available < requirements.min_candles:
            store = self._stores.get(symbol)
            ticks = store.window(self._tick_capacity) if store is not None else []
            if ticks:
                recon = reconstruct_candles(ticks, timeframe)
                if recon.ok and recon.candles:
                    recon_candles = [rc.candle for rc in recon.candles]
                    history.extend(recon_candles)
                    log_event(
                        "market.data_reconstructed",
                        symbol=symbol, timeframe=timeframe,
                        count=len(recon_candles), source="ticks",
                    )
        return list(candles)

    def analysis_ready(self, symbol: str, timeframes: list[str]) -> tuple[bool, list[str]]:
        """M14.3 mandatory data-quality gate.

        Returns ``(ready, reasons)``. The gate is closed (ready=False) when a
        timeframe has no quality report (history never fetched) or its report
        failed. Strategies must keep the decision at WAIT while the gate is
        closed; this is the single place the gate is evaluated.
        """
        reasons: list[str] = []
        for timeframe in timeframes:
            report = self._quality_reports.get((symbol, timeframe))
            if report is None:
                reasons.append(f"{timeframe}: no quality report (history not fetched)")
                continue
            if not report.ok:
                reasons.extend(f"{timeframe}: {reason}" for reason in report.reasons)
        return (not reasons, reasons)

    def data_quality(self, symbol: str, timeframe: str) -> Optional[QualityReport]:
        """M14.3: the ``QualityReport`` recorded by ``historical()`` for a symbol/timeframe."""
        return self._quality_reports.get((symbol, timeframe))
