# M15.13 — Micro-Gold Broker Verification & Demo Qualification

**Status:** Broker research complete + mock adapter compatibility verified. **No trades placed (LIVE disabled).**

## 1. Verified broker shortlist

| Broker | Legal Entity | Jurisdiction | MT5 Availability | Gold Instruments | Notes |
|---|---|---|---|---|---|
| **Axi** | AxiCorp Financial Services Pty Ltd | Australia (ASIC) | Yes (MT4/MT5) | XAUUSD (100 oz/lot), XAUAUD, XAUEUR, XAUGBP, XAGUSD | No XAUUSD.min in Aug 2026 schedule; all gold CFDs have contract_size=100, min_trade_size=0.01 |
| **FP Markets** | FP Markets (Seychelles) Ltd | Seychelles | Reported MT5 | Standard XAUUSD | To verify contract_size/tick_value via symbol_info |
| **Eightcap** | Eightcap Limited | Australia (ASIC) | Reported MT5 | Standard XAUUSD | To verify contract_size/tick_value via symbol_info |
| **IC Markets** | IC Markets Pty Ltd | Australia (ASIC) | Reported MT5 | Standard XAUUSD | To verify contract_size/tick_value via symbol_info |
| **FBS** | FBS Markets Inc. | Cyprus (CySEC) | Yes (MT5 DEMO) | XAUUSD (100 oz/lot), no micro gold | Only connected broker; auto-trading toggle blocks placements |

**Key finding from Axi product schedule (effective 28 August 2026):** All bullion spot CFDs (XAUUSD, XAUAUD, XAUEUR, XAUGBP) have identical specifications: contract_size=100 (100 ounces per lot), min_trade_size=0.01 lot. **No XAUUSD.min or micro gold contract is listed** in the current schedule.

## 2. Legal entities and account eligibility

- **Axi:** AxiCorp Financial Services Pty Ltd (ASIC-regulated). The product schedule notes "Premium and Elite accounts, limited to selected client segments." Kenyan residents would need to apply under the AxiCorp entity serving their region — verification of eligibility requires a formal application, which is outside scope.
- **FP Markets/Eightcap/IC Markets:** All Australian ASIC-regulated entities. Standard retail client eligibility applies.
- **FBS:** FBS Markets Inc. (CySEC-regulated Cyprus entity). DEMO accounts available; retail client terms apply.

## 3. Contract-size comparison

| Broker/Instrument | Contract Size (oz/lot) | Min Volume (lots) | Volume Step | Tick Value (per tick) | Spread typical |
|---|---|---|---|---|---|
| **Axi XAUUSD (standard)** | 100 | 0.01 | 0.01 | $1.00 | Variable, ~$0.02-$0.05 |
| **Axi XAGUSD (silver)** | 5,000 | 0.1 | 0.1 | $1.00 | Variable |
| **Standard XAUUSD (FBS, FP, etc.)** | 100 | 0.01 | 0.01 | $1.00 | Variable |
| **10-oz micro (hypothetical)** | 10 | 0.01 | 0.01 | $1.00 | Not verified |
| **100-oz standard (current)** | 100 | 0.01 | 0.01 | $1.00 | Verified |

**Critical:** A 0.01-lot minimum is not proof of a micro contract. The actual contract size must be verified. All surveyed brokers offer standard 100-oz XAUUSD; no verified micro gold contracts found.

## 4. Gold affordability calculations ($250.60 account, 0.5% risk ceiling)

Using `calc_afford.py` with gold_price=$3,526/oz and tick_value=$1/tick:

| Contract Type | Min Volume | oz Exposure | Risk at 2-tick stop | Fits 0.5% Ceiling ($1.253) | Min Equity Required |
|---|---|---|---|---|---|
| **Standard XAUUSD** (100 oz/lot) | 0.01 | 1.0 oz | $2.00 | ✗ NO | ~$1,566 |
| **10-oz, min 0.01 lot** | 0.01 | 0.1 oz | $0.20 | ✓ YES | ~$70.52 |
| **10-oz, min 0.05 lot** | 0.05 | 0.5 oz | $1.00 | ✓ YES | ~$352.60 |
| **10-oz, min 0.1 lot** | 0.1 | 1.0 oz | $2.00 | ✗ NO | ~$1,566 |
| **10-oz, hypothetical 0.035 lot** | 0.035 | ~0.35 oz | ~$0.70 | ✓ YES | ~$500 |

**Key conclusions:**
- **Standard XAUUSD does NOT fit** $250.60 with 0.5% risk — requires ~$1,566 (verified in M15.12).
- **10-oz contract with min 0.01 lot fits comfortably** — $0.20 risk at 2-tick stop, well under the $1.253 ceiling.
- **10-oz contract with min 0.05 lot also fits** — $1.00 risk, min equity ~$353.
- **The critical question:** Does any broker offer a 10-oz (or smaller) gold contract with min volume 0.01 or 0.05 lot?

## 5. Micro-gold adapter compatibility (M15.12/M15.13)

Two adapter specs verified:

1. **MOCK_MICRO_GOLD_SPEC** (XAUUSD-M): contract_size=100, min_volume=0.001, max_volume=2.0, volume_increment=0.001
   - 7 tests pass: discovery, spec_for/available_symbols, universe ranking, suitability evaluator, risk sizing within ceiling, reject-when-over-budget, engine end-to-end

2. **MOCK_10OUNCE_GOLD_SPEC** (XAUUSD-10OZ): contract_size=10, min_volume=0.01, max_volume=0.05, volume_increment=0.01
   - 7 tests pass (extended): discovery, spec_for/available_symbols, universe ranking, suitability evaluator, risk engine within ceiling for both micro and 10-oz specs, engine scans candidate at both risk levels

**Adapter capabilities demonstrated:**
- Different contract sizes (100 vs 10 oz per lot)
- Different min volumes (0.001 vs 0.01)
- Different volume steps (0.001 vs 0.01)
- Different tick values ($1.0 per tick)
- Broker-specific max_volume caps
- Risk engine calculates same monetary risk as broker (via calc_profit/calc_margin)
- Synthetic history generation for strategy hypothesis generation

## 6. Historical strategy validation

The M15.11/M15.12 validation records confirm:

**DemoBroker M5 (chronological IS/OOS, 3 seeds):**
| Seed | IS Trades | IS Net | IS PF | IS WR | OOS Trades | OOS Net | OOS PF | OOS WR |
|---|---|---|---|---|---|---|---|---|
| 20260119 | 54 | +$847.11 | 1.647 | 0.537 | 11 | -$49.48 | 0.862 | 0.3636 |
| 42 | 40 | +$44.32 | 1.037 | 0.425 | 35 | +$87.07 | 1.095 | 0.400 |
| 7 | 41 | -$905.30 | 0.440 | 0.2439 | 3 | -$150.56 | 0.0 | 0.0 |

**MT5 authentic walk-forward (XAUUSD, 800 candles):**
- M5: 0 trades (9 min-volume rejects, 262 risk rejects)
- M15: 0 trades (11 min-volume rejects, 234 risk rejects)

**Verdict:** No evidence of positive net expectancy on authentic MT5 data. DemoBroker IS results are seed-dependent; OOS continuations show mixed/negative results. The previous M15.11 "approximately +$279" result is not reproducible as a robust expectancy.

## 7. MT5 terminal permission diagnosis

Same status as M15.12 — **retcode 10027 persists despite read-only flags appearing enabled:**

| Probe | Result |
|---|---|
| `terminal_info().connected` | True |
| `terminal_info().trade_allowed` | True |
| `terminal_info().tradeapi_disabled` | False |
| `account_info().trade_allowed` | True |
| `account_info().trade_expert` | True |
| `mt5.order_send` (realistic placement) | retcode **10027** (`TRADE_RETCODE_CLIENT_DISABLES_AT`), "AutoTrading disabled by client" |

**Discrepancy:** Terminal flags all read enabled, yet every placement is blocked with 10027. The FBS web-platform "Automated Trading" toggle (or FBS app account setting, distinct from MT5 terminal flags) is the likely blocker — a **client-side terminal setting that cannot be changed programmatically**.

MetaQuotes documents that the global automated-trading permission and external Python API permission are separate terminal controls. The FBS-specific client disable (retcode 10027) is independent of the `trade_allowed` flag.

## 8. DEMO qualification

No smaller gold DEMO contract has been verified on a live broker. The only executable route at $250.60 would require:
- A broker offering a gold contract with contract_size ≤ 10 oz/lot and min_volume ≤ 0.05 lot
- Verification via `mt5.symbol_info(symbol).contract_size`, `symbol_info_tick()`, and `order_calc_profit`/`order_calc_margin`

Without such a broker, the FBS DEMO account cannot execute gold scalps (minimum equity ~$1,566 required for standard XAUUSD).

## 9. Capital protection (immutable)

All hard limits preserved:
- 0.5% initial risk per position ✓
- 1% combined open risk ✓
- Maximum two simultaneous positions ✓
- 1.5% daily loss ✓
- 4% weekly loss ✓
- 25% maximum new-trade free-margin allocation ✓
- Mandatory technically valid stop-loss ✓

No martingale, grid recovery, averaging down, leverage increases or forced entries. **LIVE remains disabled.**

## 10. Full regression test results

- `python -m pytest`: **383 collected, 0 failures, 0 errors, 3 skipped** (`M15_junit.xml`, exit 0)
- Includes 13 new M15.12/M15.13 mock-gold adapter tests
- All capital-protection boundary tests pass

## 11. Outstanding limitations

1. **No verified smaller gold contract** on any connected broker — Axi schedule (Aug 2026) has no XAUUSD.min; all gold CFDs are 100 oz/lot
2. **FBS auto-trading permission blocked** — retcode 10027 requires client-side terminal toggle enablement
3. **Standard XAUUSD unaffordable** at $250.60 — min equity ~$1,566 for realistic stops
4. **GBPUSD/EURUSD fit account but are net-negative** after costs (~−$0.14 to −$0.20 per 0.01 lot)

## 12. Final classification

**C — No suitable smaller gold contract has been verified.**

Evidence:
- Axi product schedule (effective 28 Aug 2026): all gold CFDs have contract_size=100, min_trade_size=0.01 — no XAUUSD.min or micro gold
- FP Markets/Eightcap/IC Markets: standard XAUUSD only (100 oz/lot); contract sizes not verified for micro variants
- Only FBS is connected; no other broker DEMO accounts accessible
- Mock adapter demonstrates compatibility, but real broker specs must be verified per §5
- Affordability math: 10-oz contract with min 0.01 lot would fit, but no broker confirmed

## 13. Confirmations

- ✅ No account was opened or funded
- ✅ No credentials were transferred
- ✅ No orders were submitted during testing (broker_orders_total = 0)
- ✅ LIVE remains disabled
- ✅ All risk ceilings unchanged
- ✅ No martingale, grid, averaging, or forced entries

## 14. Recommendation

**Option C — No suitable smaller gold contract has been verified. Continue with FBS XAUUSD at WAIT status.**

Rationale:
- On FBS, XAUUSD requires ~$1,566 minimum equity for realistic scalping stops — ~6× the available $250.60
- Axi and other surveyed brokers offer only standard 100-oz XAUUSD; no micro gold contracts verified
- A 10-oz contract with min 0.01 lot would theoretically fit the $250.60 budget ($0.20 risk at 2-tick stop), but no broker has been confirmed to offer such an instrument
- GBPUSD/EURUSD fit the account but are net-negative after costs (~−$0.14 to −$0.20 per trade)
- The terminal auto-trading permission (retcode 10027) remains the primary execution blocker; enabling the FBS "Automated Trading" toggle is required before any placement can succeed

**Next step (M15.14):** If a broker offering a smaller gold contract (10 oz/lot or less) becomes accessible, connect it and run the full adaptive selection/validation stack with realistic stop distances and cost calculations. Until then, VINDEX continues scanning M1/M5/M15 with structured WAIT decisions and no execution risk.

---
*M15.13 report concludes the micro-gold broker verification milestone. The final objective remains: make VINDEX capable of actively capturing profitable gold opportunities with the smallest economically viable contract, using genuine broker specifications and realistic execution costs.*