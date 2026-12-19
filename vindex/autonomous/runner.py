"""Runner (Milestone 11, Section 14).

Starts the autonomous loop: broker adapter, data manager, market intelligence,
strategy orchestrator, risk engine, execution gateway and learning store.
Registers signal handlers for graceful shutdown (Section 14).
"""

from __future__ import annotations

import signal
from pathlib import Path
from typing import Optional

from vindex.autonomous.loop import TradingLoop
from vindex.config.settings import Settings
from vindex.execution import ExecutionGateway
from vindex.learning.learning_engine import LearningEngine
from vindex.learning.store import LearningStore
from vindex.log import configure_logging
from vindex.brokers import select_broker
from vindex.market.data_manager import DataManager
from vindex.monitoring.health import HealthMonitor
from vindex.risk import ExposureMonitor, RiskEngine
from vindex.strategies import StrategyOrchestrator


class AutonomousRunner:
    """Builds and runs the autonomous loop (Section 14, 19)."""

    def __init__(self, settings: Optional[Settings] = None):
        self._settings = settings or Settings()

    def build_components(self) -> dict:
        """Instantiate and verify the system components (fail-safe, Section 14)."""
        broker = select_broker(self._settings)
        data_manager = DataManager(broker, self._settings)
        risk_engine = RiskEngine(self._settings, broker)
        exposure_monitor = ExposureMonitor(self._settings)
        store = LearningStore(self._settings.db_path)
        store.init_schema()
        try:
            if hasattr(store,'bot_state_get') and store.bot_state_get('desired_state') is None:
                store.bot_set_desired_state('RUNNING', updated_by='system', reason='default_startup')
        except Exception:
            pass
        gateway = ExecutionGateway(
            broker, risk_engine, exposure_monitor, data_manager=data_manager, settings=self._settings, store=store
        )
        # Milestone 12: continuous learning engine (experiment-integrated) +
        # system health monitor; both wired into the loop.
        learning_engine = LearningEngine(store, project_root=self._settings.project_root)
        strategy_orchestrator = StrategyOrchestrator(
            vidollar_min_score=getattr(self._settings, "vidollar_min_score", 0.62),
        )
        health_monitor = HealthMonitor(
            settings=self._settings,
            broker=broker,
            data_manager=data_manager,
            strategy_orchestrator=strategy_orchestrator,
            risk_engine=risk_engine,
            exposure_monitor=exposure_monitor,
            execution_gateway=gateway,
            learning_store=store,
        )
        loop = TradingLoop(
            broker,
            self._settings,
            data_manager,
            strategy_orchestrator,
            risk_engine,
            exposure_monitor,
            gateway,
            store,
            learning_engine=learning_engine,
            health_monitor=health_monitor,
        )
        return {
            "broker": broker,
            "data_manager": data_manager,
            "gateway": gateway,
            "loop": loop,
            "learning_engine": learning_engine,
            "health_monitor": health_monitor,
        }

    def run(self, duration_seconds: Optional[float] = None) -> int:
        """Run the autonomous loop; blocks until stopped or duration elapses."""
        configure_logging(level="INFO", log_file=self._settings.log_file)
        from vindex.core.single_instance import SingleInstanceLock
        lock = SingleInstanceLock(Path(self._settings.project_root) / 'logs' / 'vindex_autonomous.lock')
        if not lock.acquire():
            log_event('autonomous.single_instance_blocked', reason='another autonomous process holds lock')
            print('Another autonomous VINDEX process is already running (single-instance lock).')
            return 2
        try:
            components = self.build_components()
            data_manager = components["data_manager"]
            loop = components["loop"]
            self._install_signal_handlers(loop)
            data_manager.start()
            # Milestone 13: reconcile broker positions after (re)start (Section 13/19).
            try:
                components["gateway"].reconcile()
            except Exception as exc:  # noqa: BLE001 - fail safe: the loop blocks on unknown exposure
                log_event("runner.reconcile_error", error=str(exc))
            loop.run(duration_seconds)
            return 0
        finally:
            lock.release()

    @staticmethod
    def _install_signal_handlers(loop: TradingLoop) -> None:
        try:
            def _handle(signum, frame):
                loop.request_stop()

            signal.signal(signal.SIGTERM, _handle)
            signal.signal(signal.SIGINT, _handle)
        except (ValueError, OSError):
            # Signal handlers require the main thread (e.g., in tests).
            pass


def run_autonomous(settings: Optional[Settings] = None, duration_seconds: Optional[float] = None) -> int:
    """Run the autonomous loop with the given settings (Section 19)."""
    return AutonomousRunner(settings).run(duration_seconds)
