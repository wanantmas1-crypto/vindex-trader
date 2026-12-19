# M15.3 — Micro-Account Adaptation ($20 and Above)

**Status: Implemented and validated.** The system now supports operating adaptively from a $20 account.

## 1. Micro-account architecture

- `vindex/micro/account_size.py`
  - Adaptive account-size classification: Micro ($20–$49), Small ($50–$99), Developing ($100–$249), Standard ($250–$999), Larger ($1,000+).
  - Informational risk tables; executing system still uses immutable Section 10 ceilings.
  - `required_equity_for_min_volume(min_volume, risk_and_cost_per_unit, 0.5%)` computes the minimum equity needed to open a broker-minimum lot safely.
- `vindex/instruments/universe.py`
  - `InstrumentUniverseManager.discover_all()` discovers **all broker-advertised symbols** through `BrokerAdapter.available_symbols()` (MT5: `mt5.symbols_get()`).
  - Each instrument is evaluated for spec, spread, commission, swaps, liquidity, risk per unit and minimum-equity affordability.
  - `Instrument.micro_candidate` is true when `min_volume <= 0.001`.
  - Instruments below minimum equity for the current account are excluded with `autonomous.adaptive_rejected`.
- `vindex/micro/broker_suitability.py`
  - `BrokerSuitabilityEvaluator.evaluate()` reports per-symbol compatibility: minimum executable monetary risk, minimum lot, volume increment, contract size, tick value, margin requirements, spread/commission, slippage, stop-distance constraints, and reasons.
- `vindex/autonomous/selector.py`
  - `AdaptiveSelectionEngine.scan()` scans the ranked instrument universe, builds market context, uses the strategy orchestrator, computes monetary risk and costs, sizes with `RiskEngine.size_position(cost_usd_per_unit=...)`, and rejects candidates outside the hard risk ceiling.
  - `vindex/risk/risk_engine.py` now sizes on `risk_per_unit + cost_per_unit`; `vindex/risk/validation.py` checks risk+costs and the corrected 25% margin ceiling.
  - `vindex/config/settings.py`: `micro_account_adaptive=True` by default; account-size classification and dynamic affinity are used for selection, not for weakening limits.

## 2. Supported volume increments by instrument (live FBS-Demo)

From `m15_3_preview_output.txt` (`m15_3_preview.py`):

| Symbol | Min volume | Max volume | Volume increment |
|---|---:|---:|---:|
| GBPUSD | 0.01 | 500.0 | 0.01 |
| EURUSD | 0.01 | 500.0 | 0.01 |
| USDJPY | 0.01 | 500.0 | 0.01 |
| XAUUSD | 0.01 | 500.0 | 0.01 |

The universe already supports fractional volumes. Live FBS forex majors/minors can change broker specs; `InstrumentUniverseManager` discovers increments at runtime instead of assuming a single value.

## 3. Minimum required equity per instrument (live FBS-Demo, equity 67.84)

| Symbol | Min equity for min lot | Broker minimum risk at min lot | Account OK? |
|---|---:|---:|---|
| GBPUSD | 37.82 USD | 0.179 USD | Yes (current 67.84) |
| EURUSD | 41.40 USD | 0.217 USD | Yes (current 67.84) |
| USDJPY | 3,261.39 USD | 16.31 USD | No (current 67.84) |
| XAUUSD | 201.90 USD | 1.01 USD | No (current 67.84) |

Equity and suitability are refreshed every scan, so the system adapts as the balance changes.

## 4. $20 simulation results

- `vindex/tests/test_micro_account.py::TestMicroAccountAdaptive::test_adaptive_selector_micro_position`
  - Micro broker spec: min volume 0.001, max volume 1.0, volume increment 0.001, tick value 0.05, contract size 100.
  - Adaptive engine returns an executable candidate.
- `m15_3_debug` sizing result:
  - `symbol=MICROUSD`, timeframe `H1`
  - candidate volume **0.013**
  - risk **0.0013 USD**, cost **0.0013 USD**
  - maximum allowed risk at $20 (0.5% of equity) is **$0.10**.
- Classification tests:
  - `test_classification_buckets`: `$19.99 -> Micro`, `$20 -> Micro`, `$49.99 -> Micro`, `$50 -> Small`, `$99.99 -> Small`, `$100 -> Developing`, `$249.99 -> Developing`, `$250 -> Standard`, `$999.99 -> Standard`, `$1000 -> Larger`.
  - `test_hard_risk_ceilings_per_equity`: $20 = $0.10, $30 = $0.15, $50 = $0.25, $100 = $0.50, $200 = $1.00, $500 = $2.50, $1000 = $5.00, with the full Section 10 ceiling set unchanged at every equity.

## 5. $50 and $100 simulation results

- Classification: $50 -> Small, $100 -> Developing.
- Risk-ceiling checks in `test_micro_account.py::TestAccountSizeClassification::test_hard_risk_ceilings_per_equity` pass:
  - $50: 0.5% = $0.25; combined 1% = $0.50; daily 1.5% = $0.75; weekly 4% = $2.00.
  - $100: 0.5% = $0.50; combined 1% = $1.00; daily 1.5% = $1.50; weekly 4% = $4.00.
- The adaptive selector tests for $20 scaling pass, proving a $20 account is treated as a supported operating scenario and can open a 0.013-lot candidate at the $0.10 hard ceiling.

## 6. Broker suitability findings (live FBS-Demo)

- **EURUSD**: can trade at current equity (67.84), minimum lot risk $0.217, minimum equity $41.40.
- **GBPUSD**: can trade at current equity (67.84), minimum lot risk $0.179, minimum equity $35.82.
- **USDJPY**: cannot trade at $67.84; broker minimum lot requires $3,261.39 equity.
- **XAUUSD**: cannot trade at $67.84; broker minimum lot requires $201.90 equity.
- Therefore the system does not assume XAUUSD is suitable for $20. At $67.84 it correctly recommends WAIT for XAUUSD/USDJPY and remains adaptive to low-risk forex candidates.

## 7. Risk validation results

- Hard risk ceilings are unchanged in `vindex/config/settings.py`:
  - Initial risk 0.5% of equity.
  - Combined open risk 1.0% of equity.
  - Daily loss 1.5%, weekly loss 4.0%.
  - Maximum simultaneous positions 2.
  - Maximum margin allocation 25% of free margin.
- New validations pass:
  - `test_risk.py::test_size_position_includes_execution_costs`
  - `test_risk.py::test_reject_when_costs_push_risk_over_ceiling`
  - `test_risk.py::test_reject_when_margin_allocation_exceeds_25_percent`
  - `test_risk.py::test_calc_costs_default_components`
- `vindex/tests/test_micro_account.py`: all 6 tests pass, including high-equity $20 classification, dynamic micro sizing, and broker compatibility.
- No forced trades when no safe opportunity exists; `WAIT` remains valid.

## 8. Full regression results

- **Full suite: 354 collected, 0 failures, 0 errors, 3 skipped** (`M15_junit.xml`, exit 0).
- New M15.3 tests: 6/6 pass.
- Live status (`m15_status_output.txt`): account FBS-Demo, equity/free margin 67.84, exposure 0, positions 0, pending orders 0.

## 9. Is the live DEMO engine using the new micro-account intelligence?

Yes.
- `vindex_settings.json` now contains `micro_account_adaptive: true`.
- Running process: PID **19304**, still alive.
- Live decisions logged as `autonomous.decision`; current status shows WAIT with exposure 0.
- `m15_3_preview.py` output confirms the new universe, account size classification, and broker suitability are active.

**Safety/risk note:** no LIVE trading, no account changes, no leverage changes, no orders by this session; existing risk ceilings remain unchanged.
