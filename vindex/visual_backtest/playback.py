"""Playback controller for visual backtesting (M15.21.1).

Deterministic, frame-accurate playback with speed controls and
step-forward/step-backward functionality.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Callable, Optional

from .config import PlaybackSpeed, VisualBacktestConfig, VisualBacktestState


class PlaybackState(str, Enum):
    """Playback state."""
    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED = "paused"
    STEPPING = "stepping"


@dataclass
class PlaybackController:
    """Controls deterministic candle-by-candle playback."""

    config: VisualBacktestConfig
    state: VisualBacktestState
    on_tick: Callable[[int], None]  # called with current index
    on_state_change: Callable[[PlaybackState], None]
    on_complete: Callable[[], None]

    _thread: Optional[threading.Thread] = None
    _stop_event: threading.Event = None
    _pause_event: threading.Event = None
    _current_speed: PlaybackSpeed = PlaybackSpeed.X1
    _state: PlaybackState = PlaybackState.STOPPED

    def __post_init__(self):
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # Not paused initially
        self._current_speed = self.config.playback_speed

    @property
    def current_state(self) -> PlaybackState:
        return self._state

    @property
    def current_speed(self) -> PlaybackSpeed:
        return self._current_speed

    def set_speed(self, speed: PlaybackSpeed) -> None:
        """Change playback speed (takes effect on next tick)."""
        self._current_speed = speed

    def play(self) -> None:
        """Start or resume playback."""
        if self._state == PlaybackState.PLAYING:
            return
        if self._state == PlaybackState.STOPPED:
            self.state.current_index = 0
            self.state.is_running = True
        self._state = PlaybackState.PLAYING
        self._stop_event.clear()
        self._pause_event.set()
        self.state.is_paused = False
        self.on_state_change(self._state)

        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._run_loop, daemon=True)
            self._thread.start()

    def pause(self) -> None:
        """Pause playback."""
        if self._state == PlaybackState.PAUSED:
            return
        self._state = PlaybackState.PAUSED
        self.state.is_paused = True
        self.on_state_change(self._state)
        self._pause_event.clear()
        self.state.is_paused = True
        self.on_state_change(self._state)

    def stop(self) -> None:
        """Stop playback and reset to beginning."""
        self._state = PlaybackState.STOPPED
        self._stop_event.set()
        self._pause_event.set()
        self.state.is_running = False
        self.state.is_paused = False
        self.state.current_index = 0
        self.on_state_change(self._state)

    def step_forward(self) -> bool:
        """Step forward one candle. Returns True if successful."""
        if self.state.current_index >= self.state.total_candles - 1:
            return False
        self._state = PlaybackState.STEPPING
        self.on_state_change(self._state)
        self.state.current_index += 1
        self._update_state_from_index()
        self.on_tick(self.state.current_index)
        self._state = PlaybackState.PAUSED if self._state == PlaybackState.PLAYING else PlaybackState.STOPPED
        self.on_state_change(self._state)
        return True

    def step_backward(self) -> bool:
        """Step backward one candle (for review only). Returns True if successful."""
        if self.state.current_index <= 0:
            return False
        self._state = PlaybackState.STEPPING
        self.on_state_change(self._state)
        self.state.current_index -= 1
        self._update_state_from_index()
        self.on_tick(self.state.current_index)
        self._state = PlaybackState.PAUSED if self._state == PlaybackState.PLAYING else PlaybackState.STOPPED
        self.on_state_change(self._state)
        return True

    def jump_to(self, index: int) -> bool:
        """Jump to a specific candle index."""
        if index < 0 or index >= self.state.total_candles:
            return False
        self.state.current_index = index
        self._update_state_from_index()
        self.on_tick(self.state.current_index)
        return True

    def _run_loop(self) -> None:
        """Main playback loop running in background thread."""
        while not self._stop_event.is_set():
            # Wait if paused
            self._pause_event.wait()

            if self._stop_event.is_set():
                break

            if self.state.current_index >= self.state.total_candles - 1:
                # End of data
                self._state = PlaybackState.STOPPED
                self.state.is_running = False
                self.on_state_change(self._state)
                self.on_complete()
                break

            # Calculate delay based on speed
            base_delay = 1.0 / self._current_speed.multiplier  # seconds per candle at 1x
            start = time.perf_counter()

            # Advance one candle
            self.state.current_index += 1
            self._update_state_from_index()
            self.on_tick(self.state.current_index)

            # Sleep for remaining time
            elapsed = time.perf_counter() - start
            sleep_time = max(0.0, base_delay - elapsed)
            if sleep_time > 0:
                time.sleep(sleep_time)

    def _update_state_from_index(self) -> None:
        """Update state fields from current index (to be overridden with candle data)."""
        pass

    def cleanup(self) -> None:
        """Clean up resources."""
        self.stop()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)