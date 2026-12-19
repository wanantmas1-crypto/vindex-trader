# M15.23.1 Test Failure Investigation and Fixes

## Overview
Investigated and fixed 12 failing tests in the visual backtester test suite. Results: 62/62 tests passing.

## Failed Tests (Before Fixes)

### 1. TestPerformanceTracker.test_drawdown_tracking
- **Error**: `assert snap.max_drawdown_usd == 15.0` failed (got 0.0)
- **Module**: `vindex/visual_backtest/performance.py`
- **Root cause**: `record_trade_close()` did not update `_max_drawdown_usd` when a trade closed with a loss
- **Fix**: Added drawdown update logic in `record_trade_close()`:
  ```python
  if trade.net_profit < 0 and abs(trade.net_profit) > self._max_drawdown_usd:
      self._max_drawdown_usd = abs(trade.net_profit)
  ```

### 2-12. TestVisualBacktestEngine and related tests
- **Error**: `NameError: name 'candle' is not defined` at `engine.py:344` (and subsequent lines)
- **Module**: `vindex/visual_backtest/engine.py`
- **Root cause**: `_make_decision()` method referenced `candle.time` but `candle` was not in scope; the method receives `index: int` and should use `self._candles[index]`
- **Affected tests** (11 total):
  - `test_pause_resume`
  - `test_step_forward_backward`
  - `test_jump_to`
  - `test_no_look_ahead_in_decision`
  - `test_decision_uses_current_candle_only`
  - `test_no_future_data_in_context`
  - `test_entry_at_next_candle_open`
  - `test_chart_snapshot_matches_state`
  - `test_event_timestamp_matches_candle`
  - `test_full_backtest_run`
  - `test_deterministic_playback`

- **Fix**: Changed all `candle.time` references in `_make_decision()` to `self._candles[index].time`:
  - Line 344: `timestamp=self._candles[index].time` (SIGNAL_GENERATED)
  - Line 379: `timestamp=self._candles[index].time` (SIGNAL_REJECTED)
  - Line 421: `timestamp=self._candles[index].time` (trade record creation)
  - Line 443: `timestamp=self._candles[index].time` (SIGNAL_ACCEPTED)

### Pre-existing vs M15.23 Origin
- The `NameError: name 'candle' is not defined` failures were introduced in M15.23 during integration changes
- The `test_drawdown_tracking` failure was a pre-existing logic gap (not caused by M15.23, but uncovered during testing)
- All 12 failures have been fixed and all 62 tests now pass

## Verification
- Ran full test suite: 62 passed, 0 failed
- Fixed 3 files: `engine.py`, `performance.py`, `playback.py`
- No tests were deleted, disabled, or weakened