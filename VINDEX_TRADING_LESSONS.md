# Vindex Trader — Trading Lessons (Milestone 1 initialisation)

Trading principles and lessons validated so far. Updated by the learning engine (Milestone 6) and after every meaningful trade (Milestones 9–11). These are distilled from the master specification plus validated trading knowledge; each entry is timestamped when it becomes validated.

## Validated principles (from the specification)

- **Risk first.** Initial risk per position must be within 0.5% equity (hard ceiling). A trade that risks more is structurally different from one that risks less — it has different psychology, different sizing, different sample behaviour. Trades with risk > ceiling are blocked.
- **WAIT is a strategy.** The best strategy is to do nothing when conditions are unclear. Forcing a trade to increase frequency breaks every other rule.
- **Costs are part of the opportunity.** Spread + commission + swap + slippage are part of the cost of a trade (Section 10). A setup whose expected profit doesn't cover costs is not a trade.
- **Anti-systemic thinking.** Martingale, grid recovery, averaging down to recover losses, revenge trading, and uncontrolled escalation are forbidden because they create correlated losses during drawdowns, the exact times they hurt most.
- **Know the structure before deciding.** Higher highs/lower lows, liquidity sweeps, and change of character are not decorative analysis — they define the probabilities of entries.
- **Guardrails, not data boundaries.** The browser-style guardrail principle (from the browse specification, in the previous context): "Guardrails, not a data boundary" — features that keep an agent from wandering. Same principle applies here: circuit breakers contain damage, but they must not silently disable safety checks ("Never allow a failed component to silently disable a safety restriction", Section 14).

## Lessons to be added (planned, from the specification's spirit)

1. **Stale-entry lesson (planned):** entering after a move already happened — check that the entry price still has the intended probability. Planned mitigation: confirm entry against the latest closed candle before sending an order (Milestone 5/11).
2. **Late-entry lesson (planned):** chasing moves; planned mitigation: multi-timeframe confirmation requires alignment before entry (Milestone 7).
3. **Execution slippage lesson (planned):** stop-loss executes worse than the screen suggested — planned mitigation: slippage allowance in the risk engine and journal slippage on every record (Milestone 9).
4. **False breakout lesson (planned):** breakouts without volume/liquidity confirmation; planned mitigation: breakout-and-retest strategy with retest confirmation before entry (Milestone 7).

## Update policy

New lessons are appended as timestamped entries after backtesting or live (demo) evidence. Entries are never erased; contradicted lessons are archived with the new evidence that replaces them.

## Recent validated observations (appended by the learner)

- `2026-11-25 23:32 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-25 23:32 UTC` - Average reward-to-risk over the sample: 0.57.

## Recent validated observations (appended by the learner)

- `2026-11-25 23:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-25 23:38 UTC` - Average reward-to-risk over the sample: 0.52.

## Recent validated observations (appended by the learner)

- `2026-11-25 23:41 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-25 23:41 UTC` - Average reward-to-risk over the sample: 0.55.

## Recent validated observations (appended by the learner)

- `2026-11-25 23:46 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-25 23:46 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-25 23:47 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-25 23:47 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-25 23:52 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-25 23:52 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-25 23:57 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-25 23:57 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:02 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:02 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:07 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:07 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:12 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:12 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:17 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:17 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:22 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:22 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:27 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:27 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:32 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:32 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:37 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:37 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:42 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:42 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:47 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:47 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:52 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:52 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 00:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 00:58 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:03 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:08 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:08 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:13 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:13 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:18 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:18 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:23 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:23 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:28 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:33 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:38 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:43 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:48 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:48 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:53 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:53 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 01:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 01:58 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:03 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:08 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:08 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:13 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:13 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:18 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:18 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:23 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:23 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:28 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:33 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:38 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:43 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:48 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:48 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:53 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:53 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 02:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 02:58 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:03 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:08 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:08 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:13 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:13 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:18 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:18 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:23 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:23 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:28 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:33 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:38 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:43 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:48 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:48 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:53 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:53 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 03:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 03:58 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:03 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:08 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:08 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:13 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:13 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:18 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:18 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:23 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:23 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:28 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:33 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:38 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:43 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:48 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:48 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:53 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:53 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 04:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 04:58 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:03 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:08 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:08 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:13 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:13 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:18 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:18 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:23 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:23 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:28 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:33 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:38 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:43 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:48 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:48 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:53 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:53 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 05:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 05:58 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:03 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:08 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:08 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:13 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:13 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:18 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:18 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:23 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:23 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:28 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:33 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:38 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:43 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:48 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:48 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:53 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:53 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 06:59 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 06:59 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:04 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:04 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:06 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:06 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:11 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:11 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:19 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:19 UTC` - Average reward-to-risk over the sample: 0.78.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:21 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:21 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:27 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:27 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:27 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:27 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:33 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:38 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:43 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:48 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:48 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:54 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:54 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-26 07:59 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 07:59 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:02 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:02 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:04 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:04 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:10 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:10 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:12 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:12 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:17 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:17 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:22 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:22 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:28 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:32 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:32 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:37 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:37 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:43 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:47 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:47 UTC` - Average reward-to-risk over the sample: 0.61.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:52 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:52 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-26 08:56 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 08:56 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:01 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:01 UTC` - Average reward-to-risk over the sample: 0.66.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:03 UTC` - Average reward-to-risk over the sample: 0.66.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:04 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:04 UTC` - Average reward-to-risk over the sample: 0.66.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:09 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:09 UTC` - Average reward-to-risk over the sample: 0.66.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:14 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:14 UTC` - Average reward-to-risk over the sample: 0.60.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:18 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:18 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:23 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:23 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:28 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:33 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:39 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:39 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:44 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:44 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:50 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:50 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:55 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:55 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:56 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:56 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 09:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 09:58 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:03 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:08 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:08 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:13 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:13 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:18 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:18 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:23 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:23 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:28 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:33 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:39 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:39 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:44 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:44 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:49 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:49 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:54 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:54 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 10:59 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 10:59 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:04 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:04 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:09 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:09 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:14 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:14 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:19 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:19 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:24 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:24 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:29 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:29 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:34 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:34 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:39 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:39 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:44 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:44 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:49 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:49 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:54 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:54 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 11:59 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 11:59 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 12:04 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 12:04 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 12:10 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 12:10 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 12:15 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 12:15 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 12:20 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 12:20 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 12:25 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 12:25 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 12:30 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 12:30 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 12:35 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 12:35 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 12:40 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 12:40 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 12:45 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 12:45 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 12:50 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 12:50 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 12:55 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 12:55 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:00 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:00 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:05 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:05 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:10 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:10 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:15 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:15 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:20 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:20 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:25 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:25 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:30 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:30 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:33 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:38 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:43 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:47 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:47 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:52 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:52 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 13:56 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 13:56 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:01 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:01 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:06 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:06 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:11 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:11 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:16 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:16 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:21 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:21 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:26 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:26 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:31 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:31 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:36 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:36 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:40 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:40 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:45 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:45 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:50 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:50 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 14:55 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 14:55 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:00 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:00 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:05 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:05 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:10 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:10 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:15 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:15 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:20 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:20 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:26 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:26 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:27 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:27 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:32 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:32 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:37 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:37 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:42 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:42 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:47 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:47 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:52 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:52 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 15:57 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 15:57 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:02 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:02 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:08 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:08 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:13 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:13 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:18 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:18 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:23 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:23 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:28 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:33 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:38 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:43 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:48 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:48 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:53 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:53 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 16:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 16:58 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:03 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:08 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:08 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:14 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:14 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:16 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:16 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:21 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:21 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:25 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:25 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:30 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:30 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:35 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:35 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:41 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:41 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:46 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:46 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:51 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:51 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 17:56 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 17:56 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:01 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:01 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:06 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:06 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:07 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:07 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:10 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:10 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:14 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:14 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:19 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:19 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:24 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:24 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:29 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:29 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:32 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:32 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:37 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:37 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:42 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:42 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:47 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:47 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:53 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:53 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 18:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 18:58 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:03 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:08 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:08 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:13 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:13 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:18 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:18 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:23 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:23 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:28 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:33 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:38 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:43 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:48 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:48 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:54 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:54 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 19:59 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 19:59 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:04 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:04 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:09 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:09 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:14 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:14 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:19 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:19 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:24 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:24 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:29 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:29 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:34 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:34 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:39 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:39 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:44 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:44 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:49 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:49 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:54 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:54 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 20:59 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 20:59 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 21:04 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 21:04 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 21:10 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 21:10 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 21:15 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 21:15 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 21:20 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 21:20 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 21:25 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 21:25 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 21:30 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 21:30 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 21:35 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 21:35 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 21:40 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 21:40 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 21:45 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 21:45 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 21:50 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 21:50 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 21:55 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 21:55 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 22:00 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 22:00 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 22:05 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 22:05 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 22:10 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 22:10 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 22:15 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 22:15 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 22:20 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 22:20 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 22:25 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 22:25 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 22:30 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 22:30 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 22:35 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 22:35 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 22:40 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 22:40 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-26 22:45 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-26 22:45 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 05:56 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 05:56 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:01 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:01 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:06 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:06 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:11 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:11 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:16 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:16 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:21 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:21 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:26 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:26 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:32 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:32 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:37 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:37 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:40 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:40 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:40 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:40 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:45 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:45 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:46 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:46 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:50 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:50 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:51 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:51 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 06:57 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 06:57 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:02 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:02 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:07 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:07 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:12 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:12 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:17 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:17 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:22 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:22 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:27 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:27 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:33 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:38 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:43 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:48 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:48 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:53 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:53 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 07:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 07:58 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:04 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:04 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:09 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:09 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:14 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:14 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:19 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:19 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:24 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:24 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:29 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:29 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:30 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:30 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:35 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:35 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:41 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:41 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:43 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:45 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:45 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:47 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:47 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:52 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:52 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:54 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:54 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:56 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:56 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 08:56 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 08:56 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:01 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:01 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:01 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:01 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:06 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:06 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:06 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:06 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:11 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:11 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:12 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:12 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:16 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:16 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:17 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:17 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:22 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:22 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:22 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:22 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:27 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:27 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:27 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:27 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:32 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:32 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:33 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:33 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:37 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:37 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:38 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:38 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:42 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:42 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:43 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:43 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:47 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:47 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:48 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:48 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:52 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:52 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:53 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:53 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:58 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 09:58 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 09:58 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:03 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:03 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:03 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:08 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:08 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:09 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:09 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:13 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:13 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:14 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:14 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:16 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:16 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:22 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:22 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:27 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:27 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:32 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:32 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:37 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:37 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:42 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:42 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:47 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:47 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:52 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:52 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 10:57 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 10:57 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:02 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:02 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:07 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:07 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:12 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:12 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:18 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:18 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:23 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:23 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:28 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:28 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:34 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:34 UTC` - Average reward-to-risk over the sample: 0.58.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:39 UTC` - Observed maximum drawdown: 23.4 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:39 UTC` - Average reward-to-risk over the sample: 0.57.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:44 UTC` - Observed maximum drawdown: 29.9 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:44 UTC` - Average reward-to-risk over the sample: 0.52.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:49 UTC` - Observed maximum drawdown: 29.9 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:49 UTC` - Average reward-to-risk over the sample: 0.52.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:54 UTC` - Observed maximum drawdown: 29.9 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:54 UTC` - Average reward-to-risk over the sample: 0.52.

## Recent validated observations (appended by the learner)

- `2026-11-27 11:59 UTC` - Observed maximum drawdown: 29.9 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 11:59 UTC` - Average reward-to-risk over the sample: 0.52.

## Recent validated observations (appended by the learner)

- `2026-11-27 12:05 UTC` - Observed maximum drawdown: 29.9 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 12:05 UTC` - Average reward-to-risk over the sample: 0.52.

## Recent validated observations (appended by the learner)

- `2026-11-27 12:10 UTC` - Observed maximum drawdown: 44.8 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 12:10 UTC` - Average reward-to-risk over the sample: 0.46.

## Recent validated observations (appended by the learner)

- `2026-11-27 12:15 UTC` - Observed maximum drawdown: 44.8 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 12:15 UTC` - Average reward-to-risk over the sample: 0.46.

## Recent validated observations (appended by the learner)

- `2026-11-27 12:20 UTC` - Observed maximum drawdown: 44.8 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 12:20 UTC` - Average reward-to-risk over the sample: 0.46.

## Recent validated observations (appended by the learner)

- `2026-11-27 12:25 UTC` - Observed maximum drawdown: 44.8 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 12:25 UTC` - Average reward-to-risk over the sample: 0.46.

## Recent validated observations (appended by the learner)

- `2026-11-27 13:24 UTC` - Observed maximum drawdown: 44.8 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 13:24 UTC` - Average reward-to-risk over the sample: 0.46.

## Recent validated observations (appended by the learner)

- `2026-11-27 13:28 UTC` - Observed maximum drawdown: 44.8 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 13:28 UTC` - Average reward-to-risk over the sample: 0.46.

## Recent validated observations (appended by the learner)

- `2026-11-27 13:29 UTC` - Observed maximum drawdown: 44.8 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 13:29 UTC` - Average reward-to-risk over the sample: 0.46.

## Recent validated observations (appended by the learner)

- `2026-11-27 13:30 UTC` - Observed maximum drawdown: 44.8 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 13:30 UTC` - Average reward-to-risk over the sample: 0.46.

## Recent validated observations (appended by the learner)

- `2026-11-27 13:35 UTC` - Observed maximum drawdown: 44.8 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 13:35 UTC` - Average reward-to-risk over the sample: 0.46.

## Recent validated observations (appended by the learner)

- `2026-11-27 13:37 UTC` - Observed maximum drawdown: 44.8 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 13:37 UTC` - Average reward-to-risk over the sample: 0.46.

## Recent validated observations (appended by the learner)

- `2026-11-27 13:42 UTC` - Observed maximum drawdown: 44.8 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 13:42 UTC` - Average reward-to-risk over the sample: 0.46.

## Recent validated observations (appended by the learner)

- `2026-11-27 13:47 UTC` - Observed maximum drawdown: 57.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 13:47 UTC` - Average reward-to-risk over the sample: 0.42.

## Recent validated observations (appended by the learner)

- `2026-11-27 13:52 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 13:52 UTC` - Average reward-to-risk over the sample: 0.40.

## Recent validated observations (appended by the learner)

- `2026-11-27 13:57 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 13:57 UTC` - Average reward-to-risk over the sample: 0.40.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:02 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:02 UTC` - Average reward-to-risk over the sample: 0.40.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:07 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:07 UTC` - Average reward-to-risk over the sample: 0.41.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:12 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:12 UTC` - Average reward-to-risk over the sample: 0.43.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:17 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:17 UTC` - Average reward-to-risk over the sample: 0.43.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:22 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:22 UTC` - Average reward-to-risk over the sample: 0.37.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:27 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:27 UTC` - Average reward-to-risk over the sample: 0.37.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:33 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:33 UTC` - Average reward-to-risk over the sample: 0.37.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:38 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:38 UTC` - Average reward-to-risk over the sample: 0.40.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:43 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:43 UTC` - Average reward-to-risk over the sample: 0.42.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:48 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:48 UTC` - Average reward-to-risk over the sample: 0.42.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:53 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:53 UTC` - Average reward-to-risk over the sample: 0.37.

## Recent validated observations (appended by the learner)

- `2026-11-27 14:58 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 14:58 UTC` - Average reward-to-risk over the sample: 0.37.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:03 UTC` - Average reward-to-risk over the sample: 0.32.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:08 UTC` - Average reward-to-risk over the sample: 0.32.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:13 UTC` - Average reward-to-risk over the sample: 0.35.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:18 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:18 UTC` - Average reward-to-risk over the sample: 0.35.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:23 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:23 UTC` - Average reward-to-risk over the sample: 0.37.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:28 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:28 UTC` - Average reward-to-risk over the sample: 0.37.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:33 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:33 UTC` - Average reward-to-risk over the sample: 0.37.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:39 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:39 UTC` - Average reward-to-risk over the sample: 0.35.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:44 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:44 UTC` - Average reward-to-risk over the sample: 0.35.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:49 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:49 UTC` - Average reward-to-risk over the sample: 0.36.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:54 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:54 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 15:59 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 15:59 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 16:04 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 16:04 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 16:09 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 16:09 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 16:14 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 16:14 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 16:19 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 16:19 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 16:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 16:24 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 16:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 16:29 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 16:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 16:34 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 16:39 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 16:39 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 16:44 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 16:44 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 16:49 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 16:49 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 16:54 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 16:54 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:00 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:05 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:10 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:15 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:15 UTC` - Average reward-to-risk over the sample: 0.39.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:20 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:20 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:25 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:25 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:30 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:30 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:35 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:35 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:40 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:45 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:50 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 17:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 17:55 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:00 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:05 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:10 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:15 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:15 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:21 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:21 UTC` - Average reward-to-risk over the sample: 0.38.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:26 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:31 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:31 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:36 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:41 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:41 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:46 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:46 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:51 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:51 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 18:56 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 18:56 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:01 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:01 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:06 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:06 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:11 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:17 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:17 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:22 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:22 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:27 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:27 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:32 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:32 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:37 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:37 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:42 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:42 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:47 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:47 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:52 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:52 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 19:57 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 19:57 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 20:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 20:03 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 20:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 20:08 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 20:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 20:13 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 20:20 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 20:20 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 20:25 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 20:25 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 20:30 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 20:30 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 20:35 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 20:35 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 20:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 20:40 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 20:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 20:45 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 20:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 20:50 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 20:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 20:55 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:00 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:05 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:10 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:15 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:15 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:20 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:20 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:26 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:31 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:31 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:36 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:41 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:41 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:46 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:46 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:51 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:51 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 21:56 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 21:56 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 22:01 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 22:01 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 22:06 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 22:06 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 22:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 22:11 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-27 22:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-27 22:16 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 00:07 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 00:07 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 00:12 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 00:12 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 00:17 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 00:17 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 00:22 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 00:22 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 00:27 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 00:27 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 00:32 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 00:32 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 00:37 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 00:37 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 00:43 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 00:43 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 00:48 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 00:48 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 00:53 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 00:53 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 00:58 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 00:58 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:03 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:08 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:13 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:18 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:18 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:23 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:23 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:28 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:28 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:33 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:33 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:38 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:38 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:43 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:43 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:48 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:48 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:53 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:53 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 01:58 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 01:58 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:03 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:08 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:13 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:18 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:18 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:24 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:29 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:34 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:39 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:39 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:44 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:44 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:49 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:49 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:54 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:54 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 02:59 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 02:59 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 03:04 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 03:04 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 03:09 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 03:09 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 03:14 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 03:14 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 03:19 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 03:19 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 03:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 03:24 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 03:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 03:29 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 03:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 03:34 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 03:39 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 03:39 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 03:44 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 03:44 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 03:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 03:50 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 03:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 03:55 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 04:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 04:00 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 04:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 04:05 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 04:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 04:10 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 04:15 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 04:15 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 04:20 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 04:20 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 04:25 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 04:25 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 04:30 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 04:30 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 04:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 04:40 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 04:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 04:45 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 04:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 04:50 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 04:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 04:55 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:00 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:05 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:10 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:15 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:15 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:20 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:20 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:25 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:25 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:30 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:30 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:35 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:35 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:40 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:45 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:50 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 05:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 05:55 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:00 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:05 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:10 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:15 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:15 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:20 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:20 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:26 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:31 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:31 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:36 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:41 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:41 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:46 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:46 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:51 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:51 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 06:56 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 06:56 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:01 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:01 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:07 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:07 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:12 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:12 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:17 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:17 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:22 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:22 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:27 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:27 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:32 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:32 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:37 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:37 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:42 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:42 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:47 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:47 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:52 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:52 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 07:57 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 07:57 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 08:02 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 08:02 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 08:07 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 08:07 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 08:12 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 08:12 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 08:17 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 08:17 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 08:22 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 08:22 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 08:27 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 08:27 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 08:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 08:34 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 08:39 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 08:39 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 08:44 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 08:44 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 08:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 08:50 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 08:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 08:55 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:00 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:05 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:10 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:15 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:15 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:20 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:20 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:25 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:25 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:30 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:30 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:35 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:35 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:40 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:45 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:50 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 09:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 09:55 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:00 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:05 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:11 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:16 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:21 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:21 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:26 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:31 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:31 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:36 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:42 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:42 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:47 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:47 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:53 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:53 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 10:58 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 10:58 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:03 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:08 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:13 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:18 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:18 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:23 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:23 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:28 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:28 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:33 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:33 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:38 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:38 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:43 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:43 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:48 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:48 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:53 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:53 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 11:58 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 11:58 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:03 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:08 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:13 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:18 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:18 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:24 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:29 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:34 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:39 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:39 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:44 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:44 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:49 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:49 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:54 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:54 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 12:59 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 12:59 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 13:04 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 13:04 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 13:09 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 13:09 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 13:18 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 13:18 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 13:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 13:24 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 13:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 13:29 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 13:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 13:34 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 13:39 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 13:39 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 13:44 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 13:44 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 13:49 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 13:49 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 13:54 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 13:54 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 13:59 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 13:59 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 14:04 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 14:04 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 14:09 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 14:09 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 14:14 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 14:14 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 14:19 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 14:19 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 14:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 14:24 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 14:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 14:29 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 14:35 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 14:35 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 14:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 14:40 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 14:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 14:45 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 14:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 14:50 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 14:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 14:55 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:00 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:05 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:10 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:15 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:15 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:20 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:20 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:25 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:25 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:30 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:30 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:35 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:35 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:40 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:45 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:50 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 15:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 15:55 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:00 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:05 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:11 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:16 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:21 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:21 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:26 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:31 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:31 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:36 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:41 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:41 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:46 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:46 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:51 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:51 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 16:56 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 16:56 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:01 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:01 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:06 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:06 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:11 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:16 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:21 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:21 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:26 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:31 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:31 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:36 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:41 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:41 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:46 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:46 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:51 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:51 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 17:56 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 17:56 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:01 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:01 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:06 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:06 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:11 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:16 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:22 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:22 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:27 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:27 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:32 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:32 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:37 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:37 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:42 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:42 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:47 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:47 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:52 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:52 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 18:57 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 18:57 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:02 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:02 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:07 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:07 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:12 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:12 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:17 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:17 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:22 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:22 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:27 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:27 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:32 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:32 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:37 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:37 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:42 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:42 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:47 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:47 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:53 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:53 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 19:58 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 19:58 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 20:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 20:03 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 20:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 20:08 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-28 20:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-28 20:13 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 16:32 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 16:32 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 16:38 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 16:38 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 16:43 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 16:43 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 16:48 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 16:48 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 16:53 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 16:53 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 16:58 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 16:58 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:03 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:08 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:13 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:18 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:18 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:23 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:23 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:28 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:28 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:33 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:33 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:38 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:38 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:43 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:43 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:48 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:48 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:54 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:54 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 17:59 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 17:59 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 18:04 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 18:04 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 18:09 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 18:09 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 18:14 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 18:14 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 18:19 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 18:19 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 18:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 18:24 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 18:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 18:29 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 18:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 18:34 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 18:39 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 18:39 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 18:44 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 18:44 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 18:54 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 18:54 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 19:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 19:05 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 19:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 19:10 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 19:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 19:16 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 19:21 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 19:21 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 19:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 19:26 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 19:31 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 19:31 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 19:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 19:36 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 22:04 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 22:04 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 22:09 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 22:09 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 22:14 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 22:14 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 22:19 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 22:19 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 22:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 22:24 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 22:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 22:29 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 22:35 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 22:35 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 22:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 22:40 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 22:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 22:45 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 22:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 22:50 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 22:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 22:55 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:00 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:05 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:10 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:11 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:13 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:16 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:21 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:21 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:26 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:31 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:31 UTC` - Average reward-to-risk over the sample: 0.34.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:36 UTC` - Average reward-to-risk over the sample: 0.31.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:41 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:41 UTC` - Average reward-to-risk over the sample: 0.31.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:46 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:46 UTC` - Average reward-to-risk over the sample: 0.31.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:51 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:51 UTC` - Average reward-to-risk over the sample: 0.31.

## Recent validated observations (appended by the learner)

- `2026-11-29 23:56 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-29 23:56 UTC` - Average reward-to-risk over the sample: 0.31.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:01 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:01 UTC` - Average reward-to-risk over the sample: 0.31.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:06 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:06 UTC` - Average reward-to-risk over the sample: 0.31.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:11 UTC` - Average reward-to-risk over the sample: 0.31.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:16 UTC` - Average reward-to-risk over the sample: 0.30.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:22 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:22 UTC` - Average reward-to-risk over the sample: 0.30.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:27 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:27 UTC` - Average reward-to-risk over the sample: 0.30.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:32 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:32 UTC` - Average reward-to-risk over the sample: 0.30.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:37 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:37 UTC` - Average reward-to-risk over the sample: 0.30.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:42 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:42 UTC` - Average reward-to-risk over the sample: 0.30.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:47 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:47 UTC` - Average reward-to-risk over the sample: 0.30.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:52 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:52 UTC` - Average reward-to-risk over the sample: 0.30.

## Recent validated observations (appended by the learner)

- `2026-11-30 00:57 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 00:57 UTC` - Average reward-to-risk over the sample: 0.30.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:02 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:02 UTC` - Average reward-to-risk over the sample: 0.75.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:07 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:07 UTC` - Average reward-to-risk over the sample: 0.75.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:12 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:12 UTC` - Average reward-to-risk over the sample: 0.75.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:17 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:17 UTC` - Average reward-to-risk over the sample: 0.76.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:22 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:22 UTC` - Average reward-to-risk over the sample: 0.75.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:27 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:27 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:32 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:32 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:37 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:37 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:42 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:42 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:47 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:47 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:52 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:52 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 01:57 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 01:57 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:03 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:08 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:13 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:18 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:18 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:23 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:23 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:28 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:28 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:33 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:33 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:38 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:38 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:43 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:43 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:48 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:48 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:53 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:53 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 02:58 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 02:58 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:03 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:08 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:13 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:18 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:18 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:23 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:23 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:28 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:28 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:33 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:33 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:38 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:38 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:43 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:43 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:48 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:48 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:53 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:53 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 03:58 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 03:58 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:03 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:08 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:14 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:14 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:19 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:19 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:24 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:29 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:34 UTC` - Average reward-to-risk over the sample: 0.71.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:39 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:39 UTC` - Average reward-to-risk over the sample: 0.71.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:44 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:44 UTC` - Average reward-to-risk over the sample: 0.71.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:49 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:49 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:54 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:54 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-30 04:59 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 04:59 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-30 05:04 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 05:04 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-30 05:09 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 05:09 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-30 05:14 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 05:14 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-30 05:19 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 05:19 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-30 05:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 05:24 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-30 05:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 05:29 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-30 05:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 05:34 UTC` - Average reward-to-risk over the sample: 0.69.

## Recent validated observations (appended by the learner)

- `2026-11-30 05:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 05:40 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 05:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 05:45 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 05:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 05:50 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 05:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 05:55 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:00 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:05 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:10 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:15 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:15 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:20 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:20 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:25 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:25 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:30 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:30 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:35 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:35 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:40 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:45 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:50 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 06:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 06:55 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:00 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:05 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:10 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:15 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:15 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:20 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:20 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:25 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:25 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:30 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:30 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:35 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:35 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:41 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:41 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:46 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:46 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:51 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:51 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 07:56 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 07:56 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:01 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:01 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:06 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:06 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:11 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:16 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:21 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:21 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:26 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:31 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:31 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:36 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:41 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:41 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:46 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:46 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:51 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:51 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 08:56 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 08:56 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:01 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:01 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:06 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:06 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:11 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:16 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:21 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:21 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:26 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:32 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:32 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:37 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:37 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:42 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:42 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:47 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:47 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:52 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:52 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 09:57 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 09:57 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:02 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:02 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:07 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:07 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:12 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:12 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:17 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:17 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:22 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:22 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:27 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:27 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:32 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:32 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:37 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:37 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:42 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:42 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:47 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:47 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:52 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:52 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 10:57 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 10:57 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:02 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:02 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:08 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:13 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:18 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:18 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:23 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:23 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:28 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:28 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:33 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:33 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:38 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:38 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:43 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:43 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:48 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:48 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:53 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:53 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 11:58 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 11:58 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:03 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:08 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:14 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:14 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:19 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:19 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:24 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:29 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:34 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:39 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:39 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:44 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:44 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:49 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:49 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:54 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:54 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 12:59 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 12:59 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 13:04 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 13:04 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 13:09 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 13:09 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 13:14 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 13:14 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 13:19 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 13:19 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 13:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 13:24 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 13:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 13:29 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 13:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 13:34 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 13:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 13:40 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 13:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 13:45 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 13:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 13:50 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 13:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 13:55 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:00 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:05 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:10 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:15 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:15 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:20 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:20 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:25 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:25 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:30 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:30 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:35 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:35 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:40 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:40 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:45 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:45 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:50 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:50 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 14:55 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 14:55 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:00 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:00 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:05 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:05 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:10 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:10 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:16 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:21 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:21 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:26 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:31 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:31 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:36 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:41 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:41 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:46 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:46 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:51 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:51 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 15:56 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 15:56 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:01 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:01 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:06 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:06 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:11 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:16 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:16 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:21 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:21 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:26 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:26 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:31 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:31 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:36 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:41 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:41 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:47 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:47 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:52 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:52 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 16:57 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 16:57 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:02 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:02 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:07 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:07 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:12 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:12 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:17 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:17 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:22 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:22 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:27 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:27 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:32 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:32 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:37 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:37 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:42 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:42 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:47 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:47 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:52 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:52 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 17:58 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 17:58 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 18:03 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 18:03 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 18:08 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 18:08 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 18:13 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 18:13 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 18:18 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 18:18 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 18:23 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 18:23 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-11-30 18:28 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-11-30 18:28 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 13:28 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 13:28 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 13:33 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 13:33 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 13:38 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 13:38 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 13:43 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 13:43 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 13:49 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 13:49 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 13:54 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 13:54 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 13:59 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 13:59 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 14:04 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 14:04 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 14:09 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 14:09 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 14:14 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 14:14 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 14:19 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 14:19 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 14:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 14:24 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 14:29 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 14:29 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-04 14:34 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-04 14:34 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-07 11:14 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 11:14 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-07 11:19 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 11:19 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-07 11:24 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 11:24 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-07 11:30 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 11:30 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-07 11:36 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 11:36 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-07 11:41 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 11:41 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-07 11:46 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 11:46 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-07 11:51 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 11:51 UTC` - Average reward-to-risk over the sample: 0.74.

## Recent validated observations (appended by the learner)

- `2026-12-07 11:56 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 11:56 UTC` - Average reward-to-risk over the sample: 0.74.

## Recent validated observations (appended by the learner)

- `2026-12-07 12:01 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 12:01 UTC` - Average reward-to-risk over the sample: 0.73.

## Recent validated observations (appended by the learner)

- `2026-12-07 12:06 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 12:06 UTC` - Average reward-to-risk over the sample: 0.80.

## Recent validated observations (appended by the learner)

- `2026-12-07 12:11 UTC` - Observed maximum drawdown: 61.3 of account equity; circuit breakers engage before 1.5% daily loss.

- `2026-12-07 12:11 UTC` - Average reward-to-risk over the sample: 0.80.
