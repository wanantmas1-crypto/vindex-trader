# M15.10 — Gold Executability, Minimum Capital Analysis & Scalping Activation

**Status:** Live audit complete. XAUUSD is the only discovered gold instrument. 0.01-lot minimum exec risk ≈ $0.97, so a $250.6 account is theoretically capable, but live signals still validate as WAIT.

## 1. Live account/broker audit (`m15_10_audit_output.txt`)

| Item | Value |
|---|---:|
| Login / server | 106729590 / FBS-Demo |
| Account type | DEMO |
| Trade mode | 0 |
| Balance / equity / free margin | $250.6 |
| Margin used | $0.0 |
| Leverage | 200 |
| XAUUSD contract size | 100 |
| Min volume | 0.01 |
| Volume step | 0.01 |
| Tick size | 0.01 |
| Tick value | 1.0 |
| Spread | $0.23 |
| Swap long/short | ~$0.70 / ~$0.25 (sign-dependent) |
| Margin per 0.01 lot | $7.11 |

Discovered gold instruments: **XAUUSD only** (`gold_symbols_discovered`). No smaller/micro gold contract was available through MT5 in this terminal/account.

## 2. Minimum-capital analysis

Using broker calculations (`Mt5BrokerAdapter.calc_profit`, `calc_costs`):

- Absolute risk at 2-tick stop for 0.01 lot: **$0.02**
- Execution cost for 0.01 lot: **$0.9495**
- Total risk+cost for 0.01 lot: **$0.9695**
- Minimum equity for a 0.01-lot entry under 0.5% initial risk ceiling: **~$193.9**
- Current account equity: **$250.6** → theoretical minimum lot fits; actual live candidates are rejected by other technical/risk gates, not by pure affordability arithmetic.

## 3. Rejected-opportunity diagnosis

From `m15_autonomous.err` and M15.8/M15.9 reports:
- XAUUSD, GBPUSD, EURUSD are evaluated on H1/M5/M15/H4.
- Rejections are traceable:
  - no hypotheses generated;
  - minimum volume exceeds risk budget/validation unavailable;
  - invalid stop/reward;
  - market uncertainty;
  - no executable scalping setups on live MT5.
- No generic “illiquid” or “expensive” bucket is used.

## 4. Risk calculation audit

- Theoretical BUY risk uses `calc_profit(entry=3554.20, stop=3554.18, volume=0.01)` = **$0.02 absolute** (negative signed = loss direction).
- Broker-calculated `calc_profit` matches theoretical: **$0.02**.
- Costs: spread + slippage + swap ≈ **$0.9495 per 0.01 lot**.
- Margin per 0.01 lot: **$7.11**.
- No duplicate spread/commission in theoretical/broker math; system uses broker authoritative functions.

## 5. DemoBroker M1 discrepancy audit (`m15_10_audit_output.txt`)

DemoBroker rerun:
- 54–59 simulated M1 trades; net profit ≈ **+$596–$847** depending run; win rate ≈ 49–54%; profit factor ≈ 1.4–1.65; max drawdown ≈ 0.53%; costs ≈ $125.
- No VINDEX real trades have been executed. The discrepancy is due to simulated market data/strategy parameters/risk calcs, not real MT5 evidence.

## 6. Adaptive daily target audit

- Current target: **0.45% of equity = ~$1.13**.
- Why below normal range: base conservative setting (`ProfitTargetManager` base), plus account/loss conditions not validated as consistently profitable. Target is informational and does not force trades.

## 7. Improvement result and readiness

- Broker specs/costs read live; risk math independently verified; minimum capital ~$194.
- Live engine remains active: PID **19396**, decisions WAIT/SELL rejected due minimum-volume/risk budget, exposure 0.
- Latest rejections: GBPUSD/EURUSD/XAUUSD across H1/M5/H4: `minimum volume exceeds risk budget, invalid stop/reward, or validation unavailable`; no forced trades.
- Live scanner/debug now returns GBPUSD/EURUSD/XAUUSD candidates on H1/M5/H4; current decisions remain WAIT.
- No forced trades; LIVE disabled; risk limits unchanged.

- Full regression: **370 collected, 0 failures, 0 errors, 3 skipped** (`M15_junit.xml`, exit 0).
- Running engine: PID **19396**, active.
- Account exposure: 0; positions/orders 0; LIVE disabled.

**Final decision:** Not yet activating real XAUUSD scalping; WAIT is correct. Investigate live signals/risk gates further; no manufactured trades.

**Report:** `M15_10_REPORT.md`
