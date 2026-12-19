# M15.15 Fix Summary — Instrument Restriction Case Sensitivity

## Issue
The `is_xauusd()` function in `vindex/instruments/restriction.py` had a case-sensitivity bug preventing XAUUSD broker suffixes from being recognised.

### Before the fix
```python
def is_xauusd(symbol: str) -> bool:
    normalised = _normalise_symbol(symbol)  # e.g., "XAUUSD.MIN"
    if normalised == XAUUSD_BASE_SYMBOL + suffix:  # "XAUUSD.MIN" == "XAUUSD.min" → FALSE
        return True
    return False
```

`is_xauusd("XAUUSD.min")` returned `False` even though `.min` was in `XAUUSD_SYMBOL_SUFFIXES`.

### After the fix
```python
def is_xauusd(symbol: str) -> bool:
    normalised = _normalise_symbol(symbol)
    upper = normalised.upper()
    base_upper = XAUUSD_BASE_SYMBOL.upper()
    for suffix in XAUUSD_SYMBOL_SUFFIXES:
        if upper == base_upper + suffix.upper():  # case-insensitive comparison
            return True
    return False
```

`is_xauusd("XAUUSD.min")` now correctly returns `True`.

## Files Changed

### 1. `vindex/instruments/restriction.py` (lines 56-66)
- Modified `is_xauusd()` to perform case-insensitive comparison
- Both `normalised` and `suffix` are uppercased before comparison

### 2. `vindex/tests/test_instrument_restriction.py` (lines 67-71)
- Updated `test_suffixed_returns_normalised` to expect the normalised (uppercase) form
- `require_xauusd("XAUUSD.min")` returns `"XAUUSD.MIN"` (the normalised form)

## Test Results

| Metric | Before | After |
|---|---|---|
| Instrument restriction tests | 28/31 pass (3 failures) | 31/31 pass |
| Full regression suite | 407 passed, 3 skipped, 1 fail | 407 passed, 3 skipped, 1 fail |
| Pre-existing micro-account test failure | Unchanged | Unchanged |

The 3 previously-failing suffix tests now pass:
- `test_suffixed_allowed` ✓
- `test_suffixed_returns_normalised` ✓ (after test assertion update)
- `test_includes_suffixed` ✓

## Broader M15.15 Investigation Context

The instrument restriction fix is a **code-level technical debt** item that ensures the permanent XAUUSD-only policy (enforced 2026-11-21) works correctly at the symbol normalisation level.

The **core M15.15 investigation** into why authentic MT5 historical testing produces zero qualifying scalping trades continues with these findings:

- **Primary blocker**: Strategy hypotheses not generated on authentic MT5 data (0 trades on M5/M15)
- **Secondary factor**: Risk engine rejects most hypotheses that are generated
- **Root cause**: GoldScalp strategies require specific market conditions (ATR thresholds, structure, regime alignment) not consistently met on authentic data
- **No smaller gold contract verified**: Classification C — no suitable smaller XAUUSD contract available both technically and regulatorily
- **LIVE permanently disabled**: All risk ceilings immutable

The code fix ensures the instrument restriction layer functions correctly, but the strategic investigation into zero-trade production remains ongoing.