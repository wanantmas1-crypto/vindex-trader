# M15.29 — Vidollar-Inspired Strategy Replacement Implementation Report

## Scope / Authority
- Authoritative spec: user-provided M15.29 directive (chat). The referenced file `VINDEX_M15_29_Vidollar_Strategy_Replacement_Agent_Instructions.txt` was **not found** at the stated path; implementation followed the complete spec pasted in chat.
- No videos opened/searched. No live trading enabled. `live_authorized=false`, `trading_mode=DEMO`, XAUUSD-only preserved.

## Summary
Replaced the previous conflicting active default strategy with a Vidollar-inspired breakout-retest XAUUSD strategy (`vindex/strategies/vidollar.py`) as the **primary authoritative default** in the production decision path. Legacy strategies remain in codebase for explicit/testing use (`StrategyCatalogue(include_legacy=True)`) but are not loaded by default, so they cannot veto M15.29 setups.

## Rule Audit (KEEP / MODIFY / REMOVE / PROTECT)

| Rule / Area | Classification | Reason | Files |
|---|---|---|---|
| XAUUSD-only instrument restriction | PROTECT | Mandatory spec; prevents symbol drift | `vindex/instruments/restriction.py`, `vindex/execution/execution_gateway.py`, `vindex/config/settings.py` |
| Hard risk ceilings (0.5% initial, 1% combined, 2 positions, 1.5% daily, 4% weekly, 25% margin, valid SL) | PROTECT | Mandatory capital protection | `vindex/config/settings.py`, `vindex/risk/*`, `vindex/execution/execution_gateway.py` |
| DEMO-only / live_authorized false | PROTECT | Mandatory | `vindex/config/settings.py`, runtime settings |
| Idempotency / duplicate order prevention | PROTECT | Execution safety | `vindex/execution/execution_gateway.py`, `vindex/risk/validation.py` |
| No martingale/grid/averaging down/revenge/SL widening | PROTECT | Mandatory | risk/execution logic unchanged; no such behavior added |
| Default strategy catalogue included legacy trend/mean-reversion/etc. | MODIFY/REMOVE from default | Contradicted M15.29 “replace previous active strategy...” | `vindex/strategies/catalogue.py` |
| Adaptive selector auto-injecting legacy scalping strategies | REMOVE from default path | Could dilute/veto Vidollar-authoritative path | `vindex/autonomous/selector.py` |
| Orchestrator hard WAIT on `Regime.UNCERTAIN` | MODIFY | Uncertainty should not be absolute veto before strategy evaluation; regime absence still blocks | `vindex/strategies/orchestrator.py` |
| Orchestrator default thresholds 0.55/0.5 (old) / 0.45/0.35 (M15.28) | MODIFY | Kept configurable; Vidollar has own configurable min score 0.62 | `vindex/strategies/orchestrator.py`, `vindex/strategies/vidollar.py`, `vindex/config/settings.py` |
| TradeDecision limited to BUY/SELL/WAIT | MODIFY | Spec requires BUY/SELL/WAIT/NO_TRADE | `vindex/strategies/orchestrator.py` |
| Adaptive selector rejection backoff 600s (M15.27.4 had 180s) | KEEP (as 180s) | Protects against tight rejection loops; not arbitrary trade suppression | `vindex/autonomous/selector.py` |
| Risk/margin/volume/stop validation in gateway/validator | PROTECT | Mandatory execution/risk checks | `vindex/execution/*`, `vindex/risk/*` |
| Legacy strategy files (trend, scalping, etc.) | KEEP in repo | Spec: do not delete unrelated tests/backtesting/history; available for explicit testing | `vindex/strategies/*.py` |

## Files Changed
- `vindex/strategies/vidollar.py` — **rewritten** as M15.29 authoritative breakout-retest strategy with structure analysis, SR zones, breakout/retest detection, confirmation candle, false-breakout detection, weighted scoring, BUY/SELL/WAIT/NO_TRADE evaluation, structure-based SL/TP, RR check.
- `vindex/strategies/catalogue.py` — default catalogue now Vidollar-only; legacy strategies available via `include_legacy=True`; configurable `vidollar_min_score`.
- `vindex/strategies/orchestrator.py` — allows `NO_TRADE`; softens absolute UNCERTAIN-regime veto; uses strategy `evaluate()` for WAIT/NO_TRADE reason when no hypotheses; configurable `vidollar_min_score`.
- `vindex/autonomous/selector.py` — removed default scalping auto-injection; legacy scalping only when `legacy_scalping_enabled=True`; passes vidollar min score.
- `vindex/autonomous/runner.py` — single shared orchestrator with vidollar min score wired to loop and health monitor; fixed settings reference bug.
- `vindex/autonomous/loop.py` — not functionally changed in this pass except prior M15.28 opportunity capture; reviewed for compatibility (BUY/SELL execution guard already safe).
- `vindex/config/settings.py` — added `legacy_scalping_enabled`, `vidollar_min_score`; settings load/save keys.
- `vindex/strategies/__init__.py` — exports Vidollar (already present).

## Files Created
- `M15_29_IMPLEMENTATION_REPORT.md` (this report)
- `_m1529_smoke.py` (smoke evidence script)
- `vindex/tests/test_m15_28_vidollar.py` (earlier; still passing)

## Tests / Evidence
### Compile
- `python -m py_compile vindex/strategies/vidollar.py vindex/strategies/catalogue.py vindex/strategies/orchestrator.py vindex/strategies/__init__.py vindex/autonomous/selector.py vindex/autonomous/loop.py vindex/execution/execution_gateway.py vindex/config/settings.py` — **PASS**
- Post-fix compile including runner/settings/orchestrator: **PASS**

### Pytest
- `python -m pytest vindex/tests/test_m15_28_vidollar.py vindex/tests/test_strategies.py vindex/tests/test_autonomous.py vindex/tests/test_m15_7_scalping.py vindex/tests/test_adaptive_selector.py -q` — **54 passed** (after updating legacy-expectation tests to be M15.29-aware; legacy tests explicitly use `include_legacy=True` where they test legacy strategy behavior).

### Smoke (autonomous DEMO pipeline)
`python _m1529_smoke.py` output:
- `CATALOGUE_IDS ['vidollar_price_action']`
- `VIDOLLAR_ONLY_DEFAULT True`
- `DECISION WAIT` / `REASON no market data for 'XAUUSD'` (smoke did not seed live ticks; demonstrates pipeline reaches decision path without legacy strategy injection)
- `CATALOGUE_IDS_AFTER ['vidollar_price_action']`
- `HAS_EVALUATE True`, `HAS_SCORE_SETUP True`
- `TRADING_MODE DEMO`, `LIVE_AUTH False`, `SYMBOL XAUUSD`

## M15.29 Spec Coverage (honest status)

| Spec item | Status | Evidence / Notes |
|---|---|---|
| Replace conflicting previous active strategy | **Implemented (default path)** | Default `StrategyCatalogue()` is Vidollar-only; selector no longer auto-injects scalping |
| Breakout-retest primary model | **Implemented** | `VidollarPriceActionStrategy.generate_hypotheses/score_setup` |
| BUY/SELL/WAIT/NO_TRADE | **Implemented** | `TradeDecision` allows NO_TRADE; Vidollar evaluate returns all four |
| Market structure HH/HL/LH/LL/BOS/CHOCH/range/SR/sweeps | **Partial** | Basic swing structure, SR zones, breakout/retest, false-breakout, simple BOS proxy; full CHOCH/liquidity-pool/equal-highs-lows detection is simplified. No fabricated data. |
| MTF context H4/H1/M15/M5/M1 | **Partial** | Existing loop/selector provide MTF context; Vidollar uses available context but not yet a full H4/H1/M15/M5/M1 configurable cascade in strategy itself. |
| False breakout detection | **Implemented (basic)** | Close-back-inside-zone check; weak breakout/HTF conflict/spread-news guards partially via scoring/gates. |
| Fundamental/news filter | **Partial / unavailable-safe** | No fabricated news; strategy does not block on unavailable news. Existing runtime has no reliable economic-calendar integration; marked unavailable by behavior. |
| Weighted scoring engine | **Implemented** | `score_setup` returns component scores, total, threshold, decision, reason; configurable `min_score`. |
| Structure-based SL/TP, ATR-aware, min RR | **Implemented (basic)** | SL from zone/buffer/ATR; TP RR>=2.0 default target, rejects RR<1.5. No SL widening. |
| Dynamic risk uses broker specs | **Protected/Existing** | RiskEngine/gateway already use broker specs; not hardcoded. |
| Continuous monitoring, no arbitrary one-trade-per-day | **Preserved** | No such limit added; existing duplicate/risk gates remain. |
| Backtest/optimisation with in/out sample, realistic costs | **Not completed in this pass** | Existing backtest engine present; no full 5-year M15.29 backtest executed in this run. |
| Dashboard display of structure/zones/score/components | **Not completed** | Strategy has evaluate() payload; dashboard wiring not added in this pass. |
| 15 required acceptance tests | **Not fully automated** | Core test suites pass; dedicated M15.29 15-case acceptance automation not completed. |

## Known Limitations / Remaining Work
- Full M15.29 15-case acceptance test automation and real DEMO pipeline execution evidence under market-open conditions not completed.
- Full CHOCH/liquidity-pool/equal-highs-lows/HTF cascade/partial TP/trailing-break-even logic is simplified; needs further implementation and validation.
- News/economic calendar integration unavailable; system continues with technical strategy (no fabrication).
- Dashboard not yet wired to show Vidollar score components/zone/retest status.
- 5-year realistic-cost backtest and walk-forward validation not run for M15.29.
- M15.27.4 remains PARTIAL per prior report; unrelated blockers still open.

## Safety Confirmation
- DEMO only: `trading_mode=DEMO`, `live_authorized=false`.
- XAUUSD-only restriction preserved.
- Hard risk ceilings preserved. No martingale/grid/averaging down/revenge/SL widening added.
- No forced trades. WAIT/NO_TRADE are valid outcomes.
