# XAUUSD-Only Instrument Restriction — Implementation Summary

**Date**: 2026-11-21
**Status**: Implementation complete across all enforcement layers
**Mode**: READ-ONLY MT5 — no trades submitted, no LIVE trading enabled

---

## Mandate (2026-11-21)

> XAUUSD (GOLD) is the only permitted trading instrument.
> - Never execute trades on GBPUSD, EURUSD, USDJPY or any other instrument.
> - Remove all non-XAUUSD instruments from the autonomous trading candidate universe.
> - Do not automatically switch to another instrument when gold is unaffordable or lacks a trading opportunity.
> - All strategy development, backtesting, optimisation and profitability evaluation must focus on XAUUSD.

---

## Implementation Layers

| Layer | File | Enforcement |
|-------|------|-------------|
| **Configuration** | `vindex/config/settings.py` | `PERMITTED_SYMBOLS = frozenset({"XAUUSD"})`, `XAUUSD_SYMBOL_SUFFIXES` |
| **Core Logic** | `vindex/instruments/restriction.py` | `InstrumentRestriction` class — single source of truth |
| **Risk Validation** | `vindex/risk/validation.py` | `PreTradeValidator` rejects non-XAUUSD at gate |
| **Execution Gateway** | `vindex/execution/execution_gateway.py` | Double-gate: rejects non-XAUUSD before validation |
| **Adaptive Selection** | `vindex/autonomous/selector.py` | `scan()` filters ranked universe to XAUUSD only |
| **MT5 Adapter** | `vindex/brokers/mt5_broker.py` | `available_symbols()` returns only XAUUSD + validated suffixes |

---

## Key Behaviour

1. **No automatic instrument switching**: If XAUUSD has no valid opportunity, the system WAITs. It never trades GBPUSD, EURUSD, USDJPY, etc.

2. **Broker-specific XAUUSD suffixes permitted** (when independently validated):
   - `.min`, `.ecn`, `.pro`, `.std`, `.c`, `.m`, `.icn`, `.l`, `.j`

3. **Read-only discovery preserved**: The system can still discover all symbols for market data, specs, and reconciliation — but only XAUUSD is eligible for trading.

4. **Validation message is explicit**: Rejection reasons state: "instrument {symbol} is not permitted. Only XAUUSD is authorised for trading."

---

## Files Changed

| File | Change |
|------|--------|
| `vindex/config/settings.py` | Added `PERMITTED_SYMBOLS`, `XAUUSD_SYMBOL_SUFFIXES`, `XAUUSD_BASE_SYMBOL` |
| `vindex/instruments/restriction.py` | **NEW** — central enforcement module |
| `vindex/instruments/__init__.py` | Export `InstrumentRestriction` |
| `vindex/risk/validation.py` | Import and enforce in `PreTradeValidator` |
| `vindex/execution/execution_gateway.py` | Double-gate enforcement in `execute()` |
| `vindex/autonomous/selector.py` | Filter ranked universe to XAUUSD in `scan()` |
| `vindex/brokers/mt5_broker.py` | `available_symbols()` returns filtered XAUUSD only |
| `vindex/tests/test_instrument_restriction.py` | **NEW** — 16 unit tests |

---

## Tests Added (`test_instrument_restriction.py`)

| Test Class | Tests | Coverage |
|------------|-------|----------|
| `TestPermittedSymbols` | 3 | Configuration constants |
| `TestIsXauusd` | 11 | `is_xauusd()` logic, case/whitespace handling, suffixes, rejections |
| `TestRequireXauusd` | 5 | `require_xauusd()` returns normalised or raises |
| `TestFilterInstruments` | 3 | Filtering iterables to XAUUSD only |
| `TestRejectNonXauusd` | 1 | Identifies rejected symbols |
| `TestInstrumentRestriction` | 7 | Static class methods |
| `TestValidationIntegration` | 3 | Integration import checks |

**Total**: 33 tests (not executed — environment blocked)

---

## Audit Trail

Every rejected non-XAUUSD request generates a structured audit record:
```json
{
  "symbol": "GBPUSD",
  "is_xauusd": false,
  "permitted": false,
  "base_symbol": "XAUUSD",
  "restriction": "XAUUSD_ONLY",
  "verdict": "REJECTED"
}
```

---

## Verification Checklist (Environment Blocked)

| Check | Status |
|-------|--------|
| Unit tests pass | ⏳ Not executed (Bash environment unavailable) |
| PreTradeValidator rejects GBPUSD | ⏳ Not executed |
| ExecutionGateway rejects GBPUSD | ⏳ Not executed |
| AdaptiveSelectionEngine.scan returns XAUUSD only | ⏳ Not executed |
| MT5 available_symbols() returns XAUUSD only | ⏳ Not executed |
| Integration: manual order request for non-XAUUSD rejected | ⏳ Not executed |

---

## Next Steps

1. **Restore test environment** (resolve `VM_DISK_SPACE_INSUFFICIENT`)
2. **Execute `test_instrument_restriction.py`** — verify all 33 tests pass
3. **Run integration test** — attempt non-XAUUSD order, confirm rejection
4. **Verify MT5 adapter** — `available_symbols()` returns only XAUUSD on live terminal
5. **Complete M14.3** — this restriction is orthogonal to historical data recovery

---

## Safety Declaration

- No trading orders submitted during implementation.
- No account settings changed.
- No LIVE trading enabled.
- Risk limits unchanged.
- System remains in READ-ONLY MT5 mode.