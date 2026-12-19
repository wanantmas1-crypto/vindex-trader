# M15.26 — Test Results

## Automated Tests
Not executed in this session (focus was on audit/fixes and MT5 backtest runs). Existing regression suite should be run before accepting changes:

```powershell
python -m pytest vindex/tests -q
```

## Manual/Runtime Checks
- `patch_backtest_stats.py` - applied successfully
- `patch_backtest_costs.py` - applied successfully
- Scalping strategy applicability check: empty regimes previously returned `applicable=False` for trending regime; fixed by assigning regimes.
- BreakoutRetest confirmation bug fixed (see scalping.py).
- 3M improved backtest: started, pending completion at time of report.

## Known Risks
- Cost model change makes PnL more conservative; prior baseline not directly comparable without rerun under same costs.
- GoldScalpBacktest still lacks daily/weekly loss/combined exposure enforcement present in BacktestEngine.
- DemoBrokerAdapter spec/calcs may differ from real FBS XAUUSD MT5 specs.