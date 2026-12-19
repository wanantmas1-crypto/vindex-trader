# Vindex Trader - Broker Capabilities (Milestone 1 initialisation)

Discovered broker/account/instrument specifications. Populated at runtime by the broker adapter (Milestones 2–3). Nothing in this document is invented: values come from the broker API (Section 4 of the specification). The FBS/MT5 adapter reads these from the MT5 API; the demo adapter declares simulated specs at runtime.

## Template (filled at Milestone 2/3)

| Field | Value | Source |
|---|---|---|
| Broker | | adapter registry name |
| Broker ID | | discover() |
| Account number | | discover() |
| Account type (demo/real) | | discover() |
| Account currency | | discover() |
| Account leverage | | discover() |
| Account server time | | discover() |
| Trading allowed | | discover() |
| Hedging/netting mode | | discover() |
| Instrument | XAUUSD | discover(symbol) |
| Contract size | | discover() |
| Tick size | | discover() |
| Tick value | | discover() |
| Min volume | | discover() |
| Max volume | | discover() |
| Volume increment | | discover() |
| Precision digits | | discover() |
| Order types | | discover() |
| Execution mode | | discover() |
| Spreads (est.) | | discover()/broker updates |
| Commissions | | discover() |
| Swaps long/short | | discover() |
| Trading sessions | | discover() |
| Market holidays | | discover() |
| Restrictions | | discover() |

## Current status

- **Milestones 1–4: DONE** (2026-11-19). See VINDEX_PROJECT_MEMORY.md and VINDEX_CHANGELOG.md for milestone records.
- **Market data (M4)**: `DataManager` (tested with the demo broker), `TickValidator`, `validate_candles`, `TickStore`, `CandleBuilder` — all exercised by `test_market.py` (31 passed).
- **FBS/MT5 adapter (M3)**: capability discovery implemented via MT5 API (`discover()`, `spec_for()`, positions, `calc_profit`, `calc_margin`); fails safe when the terminal is not connected (verified). Demo broker declared specs: contract_size 100, tick_size 0.1, tick_value 1.0, min_volume 0.01, max_volume 100, volume_increment 0.01, precision 4; simulated account (DEMO, USD, leverage 500, balance 100000).
- **MT5 module state**: installed; `mt5.terminal_info()` → `None` — trading through the FBS adapter is blocked until a terminal connects (fail-safe, Section 5).
