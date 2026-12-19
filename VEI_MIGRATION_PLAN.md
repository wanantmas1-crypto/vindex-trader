# VINDEX Entry Intelligence (VEI) — Migration & Implementation Plan

**Status:** PLANNING ONLY (no implementation authorized).  
**Date:** 2026-12-18  
**Repository:** `C:\Users\user\VINDEX_AI_TRADER` (not a git repo)  
**Prepared by:** read-only architecture audit + design pass.

## 0. Authorisation / constraints (binding)

**User-approved risk/config (retain exactly; do NOT replace):**
- `max_initial_risk_pct = 3.0`
- `max_combined_open_risk_pct = 4.0`
- `max_simultaneous_positions = 2`
- `max_daily_loss_pct = 5.0`
- `max_weekly_loss_pct = 10.0`
- `max_margin_allocation_pct = 25.0`
- `trading_mode = DEMO`
- `live_authorized = false`
- permitted instrument = `XAUUSD` only

**No-change restrictions observed:** no source/config/DB/runtime changes; no bot start/stop; no orders; no service restart; no live trading; no migrations applied. This document is the only new file created.

---

## 1. What was inspected (read-only)

| Area | Files inspected (evidence) |
|---|---|
| Entry/control | `vindex/main.py` (54), `vindex/autonomous/loop.py` (873), `vindex/autonomous/selector.py` (1279), `vindex/visual_backtest/server.py` (handlers/routes) |
| Strategy | `vindex/strategies/vidollar.py` (323), `orchestrator.py` (160), `catalogue.py` (510), `context.py`, `base.py`, `__init__.py`, `trend_pullback_scalp.py` (178), `gold_scalp_*`, `ma_scalp.py`, `smart_scalp_v3.py` |
| Intelligence | `vindex/intelligence/{indicators,multi_timeframe,regime,structure,volatility,__init__}.py` |
| Execution/risk | `vindex/execution/{execution_gateway.py,normalizer.py,reconciler.py,entry_claims.py,position_manager.py,tps_exit_manager.py,__init__}.py`, `vindex/risk/{risk_engine.py,exposure_monitor.py,validation.py,emergency_stop.py,portfolio_manager.py,truncated_risk.py,__init__}.py` |
| Data/monitoring | `vindex/monitoring/{mt5_data_engine.py,runtime_snapshot.py}`, `vindex/market/data_manager.py` |
| Broker/models | `vindex/brokers/*`, `vindex/models.py` |
| Analysis/news | `vindex/analysis/pro_analyst.py` (359), `vindex/news/{models.py,service.py,__init__.py}` (560) |
| Config/storage | `vindex/config/settings.py` (265), `vindex_settings.json` (risk block), `vindex/storage/sqlite_store.py` schema (tables incl. `decision_ledger`, `trade_journal`, `shadow_trades`, `tps_position_state`, `entry_claims`, `entry_cooldowns`, `bot_state`) |
| Tests | `tests/` + `vindex/tests/` (583 passed, 0 fail, 0 err, 3 skipped baseline; 2026-12-10 run) |
| Runtime state (read-only) | `logs/heartbeat.json` stale (2026-12-07, PID 7036 dead), DB `bot_state`/`decision_ledger` counts, no autonomous process; 8097 PID 15228 / 8098 PID 7564 old code running |

---

## 2. Existing architecture & dependency map

```text
[MT5 Terminal] -> Mt5BrokerAdapter -> (spec/margin/profit/costs/orders/deals)
                                   -> Mt5DataEngine -> RuntimeSnapshotService -> /api/* (8097)

DataManager (candles/ticks) <- broker/data engine
    -> intelligence (indicators/regime/structure/volatility/multi_timeframe)
    -> strategies (Vidollar primary; TPS; legacy scalpers)
    -> StrategyOrchestrator.decide()  [Vidollar hypothesis/confirm/score]
    -> AutonomousSelector.scan()/execute()  [ALSO has direct TPS path]
    -> AutonomousLoop.run_once()
          -> ExecutionGateway.execute(request)
                -> InstrumentRestriction (XAUUSD only)
                -> DEMO/live_authorized gate
                -> normalizer + RiskEngine/PreTradeValidator + ExposureMonitor
                -> idempotency + reconciler + entry_claims
                -> broker.place_order()
                -> SQLiteStore (trade_journal/decision_ledger/...)
          -> TPS exit manager / position manager
```

**Actual integration points (by code):**
- Strategy authority: `strategies/catalogue.py` registers `VidollarPriceActionStrategy` + legacy strategies; `orchestrator.py` decides.
- Selector uses orchestrator (`_orchestrator.decide*`) for scan path and records Vidollar metadata (`setup_type="vidollar_breakout_retest"`).
- Selector also contains `_is_tps_active()` / `_execute_trend_pullback_scalp()` direct path (TPS-specific guards/cooldowns/slippage/news-window/claims). This is an independent execution path risk.
- Execution authority: `ExecutionGateway.execute()` is the single order-placement path (with risk/normalization/idempotency/reconcile). `ExecutionGateway` must remain authoritative.
- Risk authority: `RiskEngine` + `PreTradeValidator` + `ExposureMonitor`; ceilings from `Settings.risk` / `RiskCeilings` (hard max = constants in `settings.py`).

---

## 3. Current-state vs target-state

| Dimension | Current state | Target state |
|---|---|---|
| Setup generation | Vidollar primary in orchestrator; TPS direct path in selector; legacy strategies registered | Vidollar remains sole primary setup generator; TPS/legacy cannot bypass VEI/gateway |
| Entry decision | Strategy confidence/score + selector gates | VEI evaluates Vidollar setup -> traceable `BUY/SELL/WAIT/REJECT/EXPIRED` with evidence/provenance |
| Risk config | 3.0/4.0/2/5.0/10.0/25% (approved) but docstring/comments drift | Same approved values everywhere (code/docs/runtime) with consistency checks |
| Accounting | MT5 reconciliation overlay exists; historical journal unreliable; future close accounting needs MT5-deal authority | Future closes/journal net from MT5 deal facts; auditable overlay for history; unreconciled excluded from learning |
| Data | MT5 ticks/candles; no real order flow/options/GEX/cross-market feeds | MT5 + optional external adapters with provenance/freshness/reliability; missing optional data degrades, not fabricates |
| Learning | learning records + shadow_trades table exists; not VEI-calibrated | VEI decisions/outcomes/shadow calibrated against reconciled MT5 outcomes only |
| Dashboard | 8097/8098 old code running; Pro Analyst/news foundation partial | VEI panel: data status, evidence, decision, affordability, performance; all values sourced/timestamped |
| Safety | DEMO/live_authorized=false/XAUUSD/gateway/preflight present | Same, plus VEI cannot bypass gateway/risk/affordability; critical-data-unreliable => no execution |

---

## 4. Risk configuration consistency report (no changes made)

| Location | Observed | Status |
|---|---:|---|
| `vindex_settings.json` risk block | 3.0/4.0/2/5.0/10.0/25.0 | **Matches approved** |
| `vindex/config/settings.py` constants `MAX_*` | 3.0/4.0/2/5.0/10.0/25.0 | **Matches approved** (code ceiling max) |
| `RiskCeilings` defaults | same 3.0/4.0/2/5.0/10.0/25.0 | **Matches approved** |
| `vindex/risk/risk_engine.py` module docstring | says 0.5/1.0/1.5/4.0 | **INCONSISTENT (documentation drift)** |
| older docs/comments in repo (various) | mixed 0.5% baseline references | **INCONSISTENT (historical docs)** |
| Runtime bot behavior | preflight uses settings values; $64 demo min-lot still hard-fails | **Operationally safe but unaffordable** |

**Consistency plan (planning only, apply later only with explicit approval):**
1. Inventory all `MAX_INITIAL_RISK_PCT`/risk-number references (`rg` audit) and classify: authoritative code, config, tests, docs, historical reports.
2. Update docstrings/comments/docs to state the approved DEMO config (3.0/4.0/2/5.0/10.0/25%) and explicitly note “approved by user; lower baseline not active”.
3. Add a regression test that asserts `Settings().risk` defaults == approved values and that `vindex_settings.json` (if present) is either absent or matches approved ceiling schema.
4. Add startup/preflight “risk config consistency” check (report-only, non-weakening): compares settings file, defaults, and runtime ceilings; flags mismatch.
5. Do **not** lower/raise values. No migration of risk limits.

---

## 5. Accounting & reconciliation migration design (auditable, MT5-deal-authoritative)

### Rules
- **Authoritative source:** MT5 deals/positions history (`position_id` deal group). Net realized = `sum(profit) + sum(commission) + sum(swap) + sum(fee)` (fee if exposed).
- **Never rewrite historical journal rows silently.** Existing `trade_journal` rows remain immutable historical records.
- **Overlay, not overwrite:** add reconciliation records linking `journal_ticket` <-> `mt5_position_id` <-> deal IDs with computed broker net, costs, volume, open/close times, confidence.
- **Learning/evaluation rule:** only `reconciled=true` rows may enter EV/expectancy/calibration/strategy promotion metrics. Unreconciled -> `withheld`.
- **Future closes:** on position close, capture MT5 deal(s) by position ticket before/at journal write; store broker net/cost components; mark `accounting_source='mt5_deals'`.
- **Partial closes/multi-fills:** aggregate by position_id; track per-deal sequence, volume-weighted entry/exit, remaining volume.
- **Duplicates/missing deals:** idempotent by `(provider, deal_id)`; missing deal => unresolved, not guessed.

### Proposed schema additions (additive, no destructive migration)
- `broker_deals` (deal_id PK, position_id, order_id, symbol, side, volume, price, profit, commission, swap, fee, time_utc, magic, comment, provider, raw_json, retrieved_at_utc)
- `trade_reconciliation` (id PK, journal_ticket, mt5_position_id, status[pending/matched/mismatch/unresolved], broker_net, journal_net, diff, broker_volume, journal_volume, open_time_utc, close_time_utc, deal_ids_json, cost_breakdown_json, reconciled_at_utc)
- `trade_journal` additive columns (nullable): `accounting_source`, `broker_net_profit`, `broker_commission`, `broker_swap`, `broker_fee`, `reconciled_status`, `reconciled_at_utc`.

### Migration/rollback
- Migration: additive `CREATE TABLE IF NOT EXISTS` + `ALTER TABLE ADD COLUMN` guarded; backfill reconciliation overlay only (new table). No UPDATE/DELETE on historical journal rows.
- Rollback: stop using new columns/tables; retain them (no data loss). Feature flag `accounting.mt5_authoritative=true/false`.

---

## 6. Strategy authority migration design

### Current reality
- Vidollar is primary in catalogue/orchestrator and selector scan path.
- Selector has a direct TPS path (`_is_tps_active`/`_execute_trend_pullback_scalp`) which can execute independently of the Vidollar->VEI path.
- Legacy scalpers remain registered.

### Controlled transition
1. **Authority rule:** `VidollarPriceActionStrategy` is the only setup generator for autonomous XAUUSD entries.
2. **VEI gate:** every Vidollar candidate becomes a `VEICandidate` evaluated by VEI before order request creation.
3. **TPS handling:** do not delete TPS code. Move TPS behind explicit mode flag (`strategy_mode=tps_legacy|vidollar_vei_shadow|vidollar_vei_active`). Default remains current behavior until migration phase approved.
4. **No bypass invariant:** selector/gateway accept execution only from `strategy_id='vidollar'` (or explicitly allowlisted mode) and a VEI decision record (`BUY` only). Direct TPS path cannot call gateway in VEI-active mode.
5. **Legacy strategies:** keep in code for research/backtest; remove from autonomous default catalogue or mark `research_only`.
6. **Interface:**
   - `Strategy.generate_setup(context) -> SetupCandidate|None` (Vidollar).
   - `VEIEngine.evaluate(setup, evidence_bundle, risk/execution_state) -> VEIDecision`.
   - `ExecutionGateway.execute(request, vei_decision_id=...)` requires decision id in VEI-active mode.

---

## 7. VEI package architecture (proposed)

```text
vindex/vei/
  __init__.py
  contracts.py            # dataclasses/enums: EvidenceItem, SetupCandidate, VEIDecision, Reliability
  engine.py               # orchestrates modules, produces VEIDecision
  fusion.py               # deterministic evidence fusion + contradiction rules
  calibration.py          # confidence calibration from reconciled outcomes
  store.py                # persist decisions/evidence/outcomes (SQLite)
  modules/
    __init__.py
    market_structure.py   # MTF structure/BOS/CHoCH/SR context (wrap existing intelligence)
    liquidity.py          # sweeps/stop runs/equal highs-lows/displacement
    volatility_session.py # ATR regime/session/spread volatility windows
    order_flow.py         # delta/CVD/absorption/imbalance adapter interface
    volume_profile.py     # POC/VAH/VAL/HVN/LVN adapter interface
    options_intel.py      # GEX/gamma flip/OI/IV/skew adapter interface
    entry_timing.py       # trigger confirmation, zone/expiry timing
    execution_quality.py  # spread/slippage/margin/affordability/cost gates
  adapters/
    __init__.py
    base.py               # DataAdapter protocol
    mt5_market.py         # MT5 ticks/candles (real)
    futures_volume.py     # external futures/order-flow provider (config)
    options_provider.py   # external options/GEX provider (config)
    macro_calendar.py     # existing news/calendar service adapter
```

### Module contracts (all modules)

Common evidence contract:
- `name`, `category`, `value`, `direction_bias` (`bullish/bearish/neutral/unknown`), `quality` (0-1 or enum), `available` (bool), `reliability` (`high/medium/low/unavailable`), `source`, `timestamp_utc`, `age_s`, `provenance` (provider/symbol/transform), `notes`.

| Module | Responsibility | Inputs | Outputs | Dependencies | Tests |
|---|---|---|---|---|---|
| `market_structure` | MTF bias/structure/BOS/CHoCH/SR/premium-discount | MT5 candles H4/H1/M15/M5/M1 | structure evidence + invalidation | existing `intelligence.*`, `analysis/pro_analyst` logic reuse | no-lookahead, closed-candle, conflicting TFs |
| `liquidity` | sweeps, stop runs, equal highs/lows, displacement | M15/M5/M1 candles | liquidity evidence + sweep confirmation | indicators/structure | false-sweep cases, timestamped events |
| `volatility_session` | regime/session/ATR/spread/abnormal volatility | candles, tick spread, clock | volatility/session evidence, trade window state | runtime snapshot/market data | stale spread, session boundaries UTC |
| `order_flow` | delta/CVD/absorption/imbalance/footprint | external real volume/prints (if configured) | order-flow evidence or unavailable | futures adapter | unavailable=>degraded, no fabrication, symbol/timestamp alignment |
| `volume_profile` | POC/VAH/VAL/HVN/LVN | real volume bars/profile source | profile levels evidence | adapter | missing source handling, level correctness |
| `options_intel` | GEX/gamma flip/strikes/OI/IV/skew | licensed options provider | options evidence or unavailable | adapter | unavailable handling, stale data, mapping XAUUSD proxy |
| `entry_timing` | confirmation/wait/expire, zone entry, chase prevention | setup + evidence + latest price | timing decision, expiry, ideal entry | market_structure/liquidity | missed/expired/chase tests |
| `execution_quality` | spread/slippage/margin/affordability/costs/idempotency readiness | broker spec/tick/account/risk engine | executable bool + reasons | risk engine/gateway normalizer | min-lot fail, stale tick, spread too wide |

`fusion.py`: deterministic weighted evidence by category; hard gates first (data reliability critical, risk/affordability, invalidation). Contradictions produce `WAIT/REJECT`, never forced trade. No arbitrary indicator voting.
`calibration.py`: maps raw scores to calibrated buckets using reconciled outcomes only; outputs “insufficient sample” when not enough data.
`store.py`: persists VEI decision JSON + evidence refs + outcome linkage.

---

## 8. Intelligence data & provenance spec

| Data | Required for | Possible real sources (must be licensed/verified) | Required fields | Missing-data handling |
|---|---|---|---|---|
| XAUUSD ticks/candles/bid/ask/spread | all execution + timing | MT5 (existing) | symbol, bid/ask, ts_utc, age_s, candle OHLCV, TF | critical if stale/missing => `NO_TRADE`/no execution |
| Real XAUUSD volume/order flow | order_flow/volume_profile | futures/exchange feed (e.g. COMEX GC via licensed vendor) — **not selected/connected** | contract symbol map, trade/agg volume, delta, ts_utc | optional; mark unavailable, no proxy-as-real |
| Footprint/imbalance | order_flow | licensed depth/print provider | bid/ask traded vol, levels, ts | unavailable => module unavailable |
| Volume profile POC/VAH/VAL/HVN/LVN | volume_profile | computed from real volume bars or vendor | session/range, value area, ts | compute only from real volume source |
| Options GEX/gamma/OI/IV/skew | options_intel | licensed options analytics provider; map XAUUSD->gold options/futures options carefully | underlying/map, expiry, strikes, OI, IV, skew, GEX, ts | unavailable/mapping uncertain => unavailable |
| Economic calendar/news | macro context/risk | configured licensed API + official BLS/BEA/Fed/Treasury (not configured) | event_id, actual/forecast/prev/rev, release/available ts, source URL | `DATA_PROVIDER_NOT_CONFIGURED`/unavailable |
| DXY/US2Y/US10Y/real yields | cross-market | licensed market data feed (not configured) | symbol, value, ts_utc, source | disabled/unavailable |

**Provenance rule (mandatory per evidence item):** `source_id, provider, symbol_used, mapped_from_symbol, timestamp_utc, received_utc, age_s, freshness_state, reliability, transform, raw_ref/hash`. No fabricated values.

---

## 9. Decision architecture

```text
Vidollar setup (BUY/SELL candidate + structure/SL/TP rationale)
  -> build EvidenceBundle (all modules)
  -> VEI fusion + hard gates
  -> VEIDecision: BUY|SELL|WAIT|REJECT|EXPIRED
  -> (if BUY and all hard gates pass) Gateway pre-trade + execution
```

**VEIDecision fields:** `decision`, `reason_codes[]`, `setup_id`, `strategy_id='vidollar'`, `symbol`, `direction`, `created_utc`, `expires_utc`, `current_price`, `entry_zone{low,high}`, `ideal_entry`, `distance_to_entry`, `timing_state`, `stop_loss_structural`, `invalidation`, `tp1/tp2/tp3`, `rr_projected`, `cost_estimate{spread,slippage,commission,total}`, `execution_affordable`, `evidence[]`, `contradictions[]`, `missing_optional[]`, `critical_data_ok`, `quality_score_raw`, `confidence_calibrated` (null until calibrated), `notes`.

**Hard gates (any fail => no BUY/SELL execution):** DEMO/live auth, XAUUSD restriction, data freshness critical (tick/candles), broker/account available, spread/slippage/cost known enough, SL mandatory/valid, affordability/min-lot risk, margin, risk ceilings, daily/weekly loss, max positions/exposure, idempotency/claim, no emergency stop.
**Soft/optional evidence missing:** reduce quality/confidence, may return WAIT; never fabricate; never auto-reject solely because optional external intel unavailable if Vidollar setup and critical execution data are valid.

---

## 10. Execution integration (gateway remains authoritative)

1. Selector/loop obtains Vidollar setup.
2. VEI evaluates and stores decision.
3. Only `BUY/SELL` with `critical_data_ok=true` and `execution_affordable=true` creates `OrderRequest`.
4. `ExecutionGateway.execute()` revalidates everything (existing behavior) — gateway is final authority.
5. Add optional `vei_decision_id`/`setup_id` to request/comment/audit trail (additive).
6. TPS direct path disabled in VEI-active mode; in shadow mode it runs only as legacy comparator, not as independent live executor.

**Safety invariants (tests required):** no path places order without gateway; gateway rejects non-DEMO/non-authorized; XAUUSD-only; mandatory SL; risk ceilings; affordability; idempotency.

---

## 11. Learning & validation

- **Backtest:** extend existing backtest/replay for Vidollar+VEI; module ablation (each intel module on/off); realistic spread/commission/slippage/latency/stop/freeze constraints.
- **OOS:** chronological train/validate/untouched OOS; walk-forward; parameter sensitivity; 2x cost stress; Monte Carlo.
- **Metrics:** expectancy (R and $), profit factor, win rate, avg win/loss, max DD, MAE/MFE, fill quality/slippage, performance by regime/session/setup score/news-risk state.
- **Data hygiene:** reconciled MT5 deals only for realized performance; unreconciled withheld; shadow trades labeled hypothetical.
- **Shadow/forward:** VEI shadow logs decisions against live market without orders; forward DEMO only after acceptance gates pass.
- **No promotion** without explicit approval and reconciled evidence.

---

## 12. Dashboard VEI design (read-only)

Add VEI panel/tab section (no removed UI reintroduced):
- Data-source status table: source, symbol, freshness, age, reliability, last timestamp, error.
- Current Vidollar setup (if any) + VEI decision (`BUY/SELL/WAIT/REJECT/EXPIRED`).
- Evidence list with provenance/timestamp/age/reliability and contradictions.
- Entry zone/ideal entry/invalidation/SL/TP/cost/RR/affordability.
- Reason codes for accept/delay/reject/expire.
- Shadow/historical performance (labeled “reconciled” vs “hypothetical/unreconciled withheld”).
- All values from real API responses; unavailable shown explicitly.

APIs (proposed): `/api/vei/status`, `/api/vei/latest`, `/api/vei/decisions?limit=`, `/api/vei/performance` (all read-only JSON).

---

## 13. Database schema & migration proposal

**Additive only (no destructive change):**
- `vei_decisions` (decision_id PK, setup_id, symbol, strategy_id, direction, decision, created_utc, expires_utc, entry_zone_json, ideal_entry, sl, tps_json, rr, quality_raw, confidence_calibrated, critical_data_ok, affordable, reason_codes_json, contradictions_json, evidence_json, provenance_json)
- `vei_evidence` (optional normalized rows; or JSON in decisions for phase 1)
- `vei_outcomes` (decision_id FK, reconciled bool, mt5_position_id, broker_net, r_multiple, mae, mfe, evaluated_at_utc)
- `broker_deals` / `trade_reconciliation` as in §5.

**Migration:** versioned SQL in `vindex/storage/migrations/` (new), apply via explicit admin command; backup DB before apply; dry-run mode.  
**Rollback:** feature flags off; keep tables; no column drops.

---

## 14. Test & acceptance matrix

| Phase | Tests | Acceptance |
|---|---|---|
| P0 consistency | settings/risk default tests, doc/config consistency check | approved 3.0/4.0/2/5.0/10.0/25% consistent; no code behavior change except tests/docs plan |
| Accounting | deal aggregation, partial/multi-fill, commission/swap/fee, reconciliation overlay | reconciled net matches MT5; historical rows unchanged; EV withheld when unreconciled |
| VEI contracts | schema/serialization/provenance/freshness validation | every evidence has source+ts+age+reliability; missing optional handled |
| Modules | unit per module | deterministic outputs; no lookahead; unavailable external data => unavailable state |
| Fusion/gates | hard-gate tests | no execution when critical data unreliable/affordability fails/risk fails |
| Integration | Vidollar->VEI->Gateway mock DEMO | no bypass path; idempotent; XAUUSD-only; mandatory SL |
| Regression | full `pytest tests vindex/tests -q` | 0 fail/0 err (or documented pre-existing with evidence) |
| Backtest/shadow | OOS/walk-forward/cost stress | report generated; reconciled only; no promotion |

PASS/PARTIAL/FAIL only with executed evidence.

---

## 15. Dependency-ordered implementation roadmap

1. **P0a Audit closure (done)** — this plan.
2. **P0b Risk consistency docs/tests** (approval: use approved values already; no limit change) — low risk.
3. **P0c MT5-deal authoritative accounting for future closes + reconciliation overlay** — medium, touches execution/store; additive schema.
4. **P0d Restart/deploy plan for 8097/8098** — operational approval needed.
5. **VEI-1 Contracts/store/engine skeleton (shadow only)** — medium.
6. **VEI-2 Market structure/liquidity/volatility/session/execution-quality modules** using existing MT5 data — medium/high.
7. **VEI-3 Vidollar->VEI shadow wiring; TPS path fenced behind mode flag** — high (selector complexity).
8. **VEI-4 External adapters (futures volume/order flow, options/GEX, macro/cross-market)** — blocked by credentials/data subscriptions/licensing.
9. **VEI-5 Calibration + reconciled outcome loop** — depends P0c + VEI-3.
10. **VEI-6 Dashboard/API** — medium.
11. **VEI-7 Backtest/OOS/walk-forward/cost stress** — medium.
12. **VEI-8 Controlled DEMO forward shadow/active** — after acceptance.

---

## 16. Rollback & recovery

- Feature flags: `vei.enabled`, `vei.mode=off|shadow|active`, `accounting.mt5_authoritative`, `strategy_mode`.
- Rollback = set flags to legacy/shadow/off; no schema drops; no historical data deletion.
- DB backup before any migration; migrations additive and idempotent.
- Service restart only via approved procedure; keep previous launch command/logs.
- Emergency stop and preflight remain active regardless of VEI.

---

## 17. Complexity & external dependencies

**Complexity (rough):** P0b low; P0c medium; VEI-1/2 medium; VEI-3 high (selector refactor risk); VEI-4 high/external-blocked; VEI-5/7 medium; VEI-6 medium.

**External dependencies/credentials (blocking for full VEI):**
- Licensed futures/exchange volume+order-flow feed for XAUUSD/GC mapping (order flow, footprint, real volume profile).
- Licensed options analytics (GEX/gamma/OI/IV/skew) with XAUUSD/gold mapping.
- Licensed economic calendar/news provider + official BLS/BEA/Fed/Treasury access where applicable.
- Licensed DXY/US yields/real-yields market data.
- Historical point-in-time datasets for OOS news/reaction validation.
- Operational permission to restart 8097/8098.

---

## 18. Final report

- **Inspected:** real repo components listed in §1 (strategies, selector/loop, gateway/risk, MT5 data, analysis/news, store schema, config/settings, runtime state).
- **Designed:** VEI package, contracts, data provenance, decision/gating, accounting reconciliation overlay, strategy-authority migration, DB/API/dashboard/test/rollback/roadmap.
- **Unresolved:** risk docstring drift (plan only), MT5-deal-authoritative future close accounting, selector TPS/legacy bypass fencing, no real external intel/news/cross-market providers, no point-in-time historical dataset, 8097/8098 old-code restart blocked by permissions, $64 demo min-lot affordability.
- **External credentials/subscriptions needed:** futures/order-flow, options/GEX, licensed calendar/news, DXY/yields/real yields, point-in-time history; plus restart permission.
- **Files/runtime modified:** **NO** (only this new planning document `VEI_MIGRATION_PLAN.md` created).
- **Exact recommended first implementation milestone:** **P0c — MT5-deal-authoritative close accounting + reconciliation overlay (additive schema, no historical rewrites), with feature flag and full regression tests.** (After explicit implementation authorization.) 

*No implementation begun. No code/config/DB/runtime changed.*

---

## 19. Addendum — Editable Risk Settings Interface (design only, not implemented)

**Status:** requirement captured; implementation NOT authorized in this session.

### Goal
Add a dedicated dashboard **Risk Management / Risk Settings** panel for the 6 approved parameters only:
`max_initial_risk_pct` (3.0), `max_combined_open_risk_pct` (4.0), `max_simultaneous_positions` (2), `max_daily_loss_pct` (5.0), `max_weekly_loss_pct` (10.0), `max_margin_allocation_pct` (25.0).

### Safety/validation rules
- Read effective values from authoritative runtime config (`Settings`/settings store), not hardcoded UI defaults.
- Editable numeric inputs with units/ranges; cross-field validation (combined >= initial; positions integer >=1; percent bounds >0 and <= approved/hard ceiling semantics as defined by product decision).
- No silent correction; invalid => field-level errors; no partial apply.
- No change to `trading_mode`, `live_authorized`, symbol restriction, or any execution/broker/affordability/SL/margin/gateway rules.
- Any increase requires explicit confirmation dialog showing old->new and risk warning; decreases also confirmed (simple single confirmation flow acceptable).
- Save is atomic: validate full payload -> persist -> controlled runtime apply -> read-back verify -> return effective config + status.
- If apply requires restart, return `restart_required=true` and do not auto-restart.
- Failed save leaves previous effective config unchanged.
- Audit log record for every successful/failed attempt: timestamp UTC, actor/source (dashboard user/API), old values, new values, validation result, apply result, effective values after.

### Architecture (no browser-direct file/DB edits)
- Backend endpoints (authenticated/localhost-controlled per existing dashboard model):
  - `GET /api/risk/settings` -> effective values, source, last_updated_utc, schema/ranges, restart_required flag.
  - `PUT /api/risk/settings` (or POST) -> full proposed config + `confirm_increase=true` when needed; returns applied/effective config or validation errors.
  - `GET /api/risk/settings/history` -> audit records.
- Storage: append-only audit table (`risk_settings_audit`) + authoritative settings persistence (existing `vindex_settings.json`/settings store) written atomically (temp file + fsync + rename).
- Runtime apply: controlled in-process reload hook only for safe fields; if not safe, mark restart required. Never bypass gateway/risk engine.
- UI: current values, pending-changes state, Save/Discard, confirmation modal, last update/source, per-field errors, stale/unavailable banners.

### Tests/acceptance
- Load shows real effective values.
- Valid save persists + becomes effective (read-back verified).
- Invalid/cross-field invalid rejected; no partial apply.
- Discard restores pending UI state.
- Increase prompts confirmation; missing confirmation rejected.
- Audit row contains old/new/timestamp/source/result.
- Restart-required surfaced explicitly.
- Existing risk/affordability/execution safeguards unchanged (regression suite).

**Implementation note:** this requires explicit user authorization before any code/config/DB/runtime change.
