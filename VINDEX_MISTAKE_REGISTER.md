# Vindex Trader — Mistake Register

Mistakes and repeated failure patterns are recorded here as validated findings. Each entry includes the context, why it was a mistake, and the corrective action taken or planned. Knowledge is preserved forever — previous validated findings are never erased (Section 15).

## M0 — Environment and process (from the previous development attempt)

1. **Assumed the project directory was writable.** The previous project was targeted at `C:\Users\user\Documents\Default Project`, which sits inside a ReadOnly directory. Verified 2026-11-19: `Get-Item -LiteralPath "C:\Users\user\Documents"` reports `Attributes: ReadOnly`; `New-Item -Type File` into `Documents\Default Project\...` raises `FileNotFoundException`; the write tool and shell could not create files there. **Corrective action:** created the new project at `C:\Users\user\VINDEX_AI_TRADER` (verified writable: probe file created and removed).

2. **Assumed previous development reports accurately represented the current code.** Verified the previous project: it was empty (no source, no entry point, no tests, no VINDEX_*.md files, no git history). **Corrective action:** new project built from scratch; nothing carried over except the recorded lessons below.

3. **Disclosed remote code without reviewing it before execution** (previous attempt): piping `irm ... | iex` executes whatever the server returns with the user's permissions. **Corrective action:** read and reviewed the install script (opencode.ai/browse/install.ps1) and the Anomaly release manifest + GitHub repo before making any decision; the script was never executed from this environment.

## M1 — New project foundation (2026-11-19)

4. **Replaced a failing test instead of fixing the implementation.** `test_live_not_enabled_by_default` failed because `Settings.demo_enabled()` was missing. The implementation (the helper, per Section 19: project starts in DEMO mode) was the correct target of the fix; the method was added to `vindex/config/settings.py`.

## M2+ — Planned entries (to be added by learning, Milestones 6 and 12)

5. Repeated losses under similar conditions without logging the market regime (planned: regime at entry is recorded on every TradeRecord — Section 7/9).
6. Risk-reward miscalculation when the stop is absent or farther than the broker minimum (planned: dynamic stop placement, Section 10).
7. Duplicate-order retries after execution timeouts without broker reconciliation (planned: idempotency keys + reconciler, Section 13).
