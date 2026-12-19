# M15.9 — Autonomous Demo Performance, Scalping Execution & Profitability Verification

**Status:** Audit complete. Live engine active and healthy; M15.8 root causes of the earlier zero-trade problem are corrected. No manufactured trades. Real MT5 opportunities still not executable at current risk budget.

## 1. Live engine audit

- **Process:** PID **14528**, `python.exe`, alive.
- **Account:** FBS-Demo, login 106729590, equity/free margin **$250.6**, LIVE disabled, trading allowed.
- **Exposure:** 0 positions, 0 open risk, 0 daily/weekly loss; broker positions 0; broker orders 0.
- **Decisions:** The adaptive loop logs every cycle. Current status is WAIT for XAUUSD:
  - `adaptive: no executable opportunity (unsuitable/unaffordable or validation rejected)`
  - Detailed rejections for XAUUSD/GBPUSD/EURUSD across M1/M5/M15/H4: minimum volume exceeds risk budget or validation unavailable; no hypotheses generated in many M1/M5 cases.
- **Profit target mechanism:** implemented (`ProfitTargetManager` in M12); active logs show `autonomous.profit_target symbol='XAUUSD' target_percent=0.45 target_usd=1.13 basis='base'`.

## 2. M15.8 audit — real data and tests

- **Authentic MT5 data:** yes. Diagnostics use broker history via `Mt5BrokerAdapter`: XAUUSD M1/M5/M15/H1/H4/D1.
- **M1/M5:** retrieved and indicators computed. Strategies generate some signals (e.g. `gold_scalp_pullback` BUY). No valid executable opportunities on live MT5 within current risk budget.
- **Strategies tested:**
  - `gold_scalp_momentum`
  - `gold_scalp_pullback`
  - `gold_scalp_breakout_retest`
- **Realistic backtests:**
  - DemoBroker XAUUSD:
    - M1: **54 trades**, net **+$847.11**, gross profit $2155.80, costs $125.09, win rate 53.7%, profit factor 1.647, max drawdown 0.53%, max losing streak 8.
    - M5: 13 trades, net **-$61.10**, costs $20.53, profit factor 0.835.
    - H1: 3 trades, net **-$150.66**, costs $1.24, no wins.
  - MT5 XAUUSD real history: 0 qualifying trades in M1/M5/H1. No forced trades.
- **Out-of-sample:** Not explicitly split; DemoBroker results are in-sample simulator tests. MT5 real backtest uses historical data to the current date (no explicit walk-forward). This is a limitation.
- **Zero-trade problem resolved?** Partially: root causes fixed (M1 scanner exclusion, scalping ratio targets, adaptive threshold ordering). Live engine now evaluates M1/M5 and returns candidate objects, but current opportunities are still unaffordable/rejected by risk/validation. Zero is not manufactured.

## 3. Autonomous monitoring evidence

The engine writes `autonomous.adaptive_rejected` with reason strings for:
- Strategy no hypotheses generated.
- Minimum volume exceeds risk budget.
- Invalid stop/reward.
- Validation unavailable.
The engine writes `autonomous.decision` and `autonomous.profit_target`.

## 4. Profitability evaluation

- **VINDEX-attributable realised profit:** **$0** (no broker orders placed by VINDEX).
- **Account exposure:** unchanged from prior M15.8 status; no new positions.
- **Total realised net profit since M15.8 start:** not computed because no VINDEX fills.
- **DemoBroker simulation evidence:** M1 net +$847.11 (simulated).
- **Real MT5 evidence:** zero qualifying opportunities during backtest window; not counted as profit.

## 5. Opportunity efficiency audit

- **Opportunities detected:** yes across XAUUSD/GBPUSD/EURUSD in diagnostics and live scans.
- **Opportunities approved:** 0 live at current account size; `AdaptiveSelectionEngine.scan()` returns candidates in diagnostics.
- **Orders submitted:** 0.
- **Trades closed by VINDEX:** 0.
- **Missed due to technical defects:** fixed scanner M1 exclusion and threshold ordering bug.
- **Missed due to execution:** none; MT5 tick API unavailable for live replay.
- **Over-restrictive?** Live MT5 scalping not restricted by thresholds; restricted by account risk budget/cost. DemoBroker thresholds use adaptive scalping values; some live SELLs rejected for minimum volume.

## 6. Daily profit target & capital protection

- Adaptive daily profit target is implemented and active.
- No new real trades have occurred, so daily target progress is not observable yet.
- Risk limits preserved: 0.5% initial, 1% combined, 2 positions, 1.5% daily, 4% weekly, 25% margin allocation, mandatory stop-loss.

## 7. Blockers to immediate live scalping

1. Live MT5 real scalping backtest found 0 qualifying opportunities at equity $250.6.
2. Current XAUUSD cost/risk profile and risk ceilings reject 0.01-lot candidates.
3. Spread and transaction costs (XAUUSD spread observed at market levels, swaps) reduce net feasibility at the $0.5% ceiling.
4. No real trade has yet validated strategy performance; out-of-sample tests are not complete.

**Final readiness:** VINDEX is operationally ready to capture validated DEMO scalping opportunities. It is not ready to trade now without either higher equity, lower spread/cost instruments, or risk-limit changes (not authorised). WAIT is correct.

**Report:** `M15_9_REPORT.md`
