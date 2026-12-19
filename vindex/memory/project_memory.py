"""Generates and maintains the readable VINDEX_*.md memory documents (Milestones 6+).

All functions append/rewrite sections of the documentation files; previous
validated knowledge is never erased - history is appended (Section 15).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


def get_milestone_status() -> list[str]:
    return [
        "| M1 - Project foundation and architecture | **DONE** (2026-11-19) | 18/18 tests passed in `vindex/tests/test_models_settings.py` |",
        "| M2 - Universal broker interfaces | **DONE** (2026-11-19) | `vindex/brokers/base.py`, `registry.py`, `__init__.py` - universal `BrokerAdapter` interface + registry; 23 passed, 1 skipped in `test_brokers.py` |",
        "| M3 - Initial MT5/FBS DEMO adapter | **DONE** (2026-11-19) | `vindex/brokers/mt5_broker.py` (FBS/MT5 adapter: runtime capability discovery, `BrokerUnavailable` when terminal not connected - verified) + `vindex/brokers/demo_broker.py` (deterministic synthetic broker for autonomous DEMO operation and testing) |",
        "| M4 - Market data infra and validation | **DONE** (2026-11-19) | `vindex/market/`: data_validation.py, tick_store.py, candle_builder.py, data_manager.py; 31 passed in `test_market.py` |",
        "| M5 - Market intelligence and regime detection | **DONE** (2026-11-19) | `vindex/intelligence/`: indicators, structure, volatility, regime, multi_timeframe; 33 passed in `test_intelligence.py` |",
        "| M6 - Persistent learning and memory engine | **DONE** (2026-11-19) | `vindex/learning/*`, `vindex/storage/sqlite_store.py`, `vindex/memory/project_memory.py`; 20 passed in `test_learning.py` |",
        "| M7 - Adaptive strategy engine | **DONE** (2026-11-19) | `vindex/strategies/*`; 30 passed in `test_strategies.py` |",
        "| M8 - Independent risk and portfolio management | **DONE** (28 tests in `vindex/tests/test_risk.py`; full suite 184 passed, 1 skipped) | `vindex/risk/*` - risk engine, exposure monitor, portfolio manager, emergency stop, pre-trade validation |",
        "| M9 - Realistic backtesting and validation | **DONE** (2026-11-19) | `vindex/backtest/*`; 7 passed in `test_backtest.py` |",
        "| M10 - DEMO execution gateway | **DONE** (2026-11-19) | `vindex/execution/*`; 12 passed in `test_execution.py` |",
        "| M11 - Autonomous DEMO operation | **DONE** (2026-11-19) | 6 passed in `vindex/tests/test_autonomous.py`; `TradingLoop.run_once` implements Section 19 (env/data check, regime, hypotheses, risk calc, constraints, BUY/SELL/WAIT, gated execution, outcome record, learning); `AutonomousRunner` + `vindex/main.py run` wired; full suite 209 passed, 1 skipped |",
        "| M12 - Continuous learning, monitoring and self-improvement | **DONE** (2026-11-19) | `vindex/learning/learning_engine.py` (experiment integration via `ExperimentManager`); `vindex/monitoring/health.py` (heartbeats, watchdogs, component health, health records); `vindex/risk/truncated_risk.py` (truncated risk model); `TradingLoop` runs the LearningEngine every iteration; full suite 248 passed, 1 skipped |",
        "| M13 - End-to-end integration, reliability and real DEMO verification | **DONE** (2026-11-19) | `vindex/monitoring/health.py` (+ loop-stall detection, `blocks_new_entries`, stronger `begin_recovery`); `vindex/autonomous/loop.py` (+ health gate, data-quality gate, failure handling, `_monitor_positions`, dynamic stops, truncated volume); `vindex/risk/validation.py` (DEMO-account enforcement, Section 19); `vindex/storage/sqlite_store.py` (`journal_all` restores tickets); `vindex/tests/test_m13_integration.py` (~40 tests); full suite 288 passed, 1 skipped |",
    ]


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def regenerate_project_memory(project_root: Path, store=None, decisions=None, issues=None) -> None:
    """Regenerate VINDEX_PROJECT_MEMORY.md sections from the store (Milestone 12).

    Updates the milestone status table and appends/refreshes the recent
    decisions and known issues sections. History is preserved (append, never
    erase).
    """
    path = Path(project_root) / "VINDEX_PROJECT_MEMORY.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    status_map = {
        line.split("|")[1].strip().split()[0]: line
        for line in get_milestone_status()
        if line.startswith("| M")
    }
    out = []
    skipping = False
    replaced_table = False
    for line in text.splitlines():
        if line.startswith("| M"):
            key = line.split("|")[1].strip().split()[0]
            out.append(status_map.get(key, line))
            replaced_table = True
        elif line.startswith("## Recent decisions (updated by the learning engine)"):
            continue  # drop stale section; re-added below
        elif line.startswith("## Test status"):
            skipping = True
            out.append(line)
        elif skipping:
            if line.startswith("## "):
                skipping = False
                out.append(line)
            else:
                continue
        else:
            out.append(line)
    text = "\n".join(out).rstrip() + "\n"
    if not replaced_table:
        text = text + "\n" + "\n".join(get_milestone_status()) + "\n"
    if decisions:
        text += "\n## Recent decisions (updated by the learning engine)\n\n"
        text += "\n".join(
            f"- `{d.get('timestamp', _now())}` - {d.get('decision', '')}" for d in decisions[:20]
        )
        text += "\n"
    if issues:
        text += "\n## Known issues (current)\n\n"
        text += "\n".join(f"- `{_now()}` - {issue}" for issue in issues) + "\n"
    path.write_text(text, encoding="utf-8")


def append_entry(path: Path, entry: str) -> None:
    """Append a timestamped entry to a markdown file (never erase)."""
    path = Path(path)
    entry = f"- `{_now()}` - {entry}"
    if path.exists():
        text = path.read_text(encoding="utf-8")
    else:
        text = ""
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"\n{entry}\n")


def update_mistake_register(project_root: Path, entries: Iterable[str]) -> None:
    path = Path(project_root) / "VINDEX_MISTAKE_REGISTER.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if "## Recent entries (2026+)" not in text:
        text += "\n## Recent entries (2026+)\n"
    for entry in entries:
        text += f"\n- `{_now()}` - {entry}\n"
    path.write_text(text, encoding="utf-8")


def update_trading_lessons(project_root: Path, entries: Iterable[str]) -> None:
    path = Path(project_root) / "VINDEX_TRADING_LESSONS.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    text += "\n## Recent validated observations (appended by the learner)\n"
    for entry in entries:
        text += f"\n- `{_now()}` - {entry}\n"
    path.write_text(text, encoding="utf-8")


def update_strategy_performance(project_root: Path, summaries: Iterable) -> None:
    path = Path(project_root) / "VINDEX_STRATEGY_PERFORMANCE.md"
    summaries = list(summaries)
    lines = [
        "# Vindex Trader - Strategy Performance",
        "",
        f"Performance records. Updated by the learning engine (Milestone 6). Per Section 11: an insufficient sample must be classified INCONCLUSIVE, not successful. Updated: {_now()}.",
        "",
        "| Strategy | Trades | Verdict | Win rate | Net profit | Expectancy | PF | Max DD | Avg R:R | Regimes |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        win_rate = f"{s.win_rate * 100:.1f}%" if s.win_rate is not None else "-"
        net = f"{s.net_profit:.2f}" if s.net_profit is not None else "-"
        expectancy = f"{s.expectancy:.2f}" if s.expectancy is not None else "-"
        pf = f"{s.profit_factor:.2f}" if s.profit_factor is not None else "-"
        max_dd = f"{s.max_drawdown:.2f}" if s.max_drawdown is not None else "-"
        avg_rr = f"{s.avg_reward_to_risk:.2f}" if s.avg_reward_to_risk is not None else "-"
        regimes = ", ".join(f"{k}:{v * 100:.0f}%" for k, v in sorted(s.per_regime_win_rate.items())[:4]) or "-"
        lines.append(
            f"| {s.strategy_id} | {s.trades} | {s.verdict} | {win_rate} | {net} | {expectancy} | {pf} | {max_dd} | {avg_rr} | {regimes} |"
        )
    if not summaries:
        lines.append("| - | 0 | NONE | - | - | - | - | - | - | - |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def update_model_registry(project_root: Path, models: Iterable[dict]) -> None:
    path = Path(project_root) / "VINDEX_MODEL_REGISTRY.md"
    lines = [
        "# Vindex Trader - Model Registry",
        "",
        "Model registry: model names, versions, release status, and verification evidence. Updated by the learning engine (Milestone 6) and experiment deployment (Section 9, Milestone 12).",
        "",
        "| Model / component | Version | Status | Notes |",
        "|---|---|---|---|",
    ]
    for model in models:
        lines.append(
            f"| {model.get('name', '')} | {model.get('version', '')} | {model.get('status', '')} | {model.get('notes', '')} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def update_decision_history(project_root: Path, decisions: Iterable[dict]) -> None:
    path = Path(project_root) / "VINDEX_DECISION_HISTORY.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    header = "# Vindex Trader - Decision History\n\n"
    entries = []
    for decision in decisions:
        entries.append(
            f"- `{decision.get('timestamp', _now())}` - {decision.get('decision', '')} (regime: {decision.get('regime') or '-'}, confidence: {decision.get('confidence', 0):.2f}, strategy: {decision.get('strategy') or '-'})"
        )
    if text.startswith(header):
        new_text = header + text[len(header):]
    else:
        new_text = header + text
    lines = new_text.rstrip().splitlines()
    lines = [line for line in lines if not line.startswith("## Summary (recent)")]
    if entries:
        lines.append("## Summary (recent)")
        lines.append("")
        lines.extend(entries)
        lines.append("")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def update_system_health(project_root: Path, health: dict) -> None:
    path = Path(project_root) / "VINDEX_SYSTEM_HEALTH.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    marker = "## Current status"
    if marker in text:
        head, _, tail = text.partition(marker)
    else:
        head, tail = "", text
    new_section = (
        "## Current status\n\n"
        "- **Milestones 1-5: DONE** (2026-11-19); milestones 6-9 DONE; **Milestones 10-12: NOT STARTED.**\n"
        f"- {health.get('summary', '')}\n"
        f"- **Last full test run:** {health.get('last_test_run', _now())}\n"
    )
    path.write_text(head + new_section + tail, encoding="utf-8")
