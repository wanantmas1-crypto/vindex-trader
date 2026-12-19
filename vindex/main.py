"""Vindex Trader CLI entry point (Milestone 11).

Usage:
  python -m vindex.main run [--mode demo] [--symbol XAUUSD] [--duration SECONDS]

The default mode is DEMO (Section 19). Live mode requires the separate
`live_authorized` authorisation (Settings).
"""

from __future__ import annotations

import argparse

from vindex.autonomous import run_autonomous
from vindex.config import Settings, load_settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vindex", description="Vindex Trader autonomous trading platform"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run", help="Run the autonomous trading loop")
    run_parser.add_argument(
        "--broker", default=None, help="Broker adapter name (default: configured broker, fbs_mt5)"
    )
    run_parser.add_argument(
        "--mode", choices=["demo", "live"], default=None, help="Trading mode (default: DEMO)"
    )
    run_parser.add_argument("--symbol", default=None, help="Instrument (default: XAUUSD)")
    run_parser.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Run for N seconds then exit (default: run until stopped)",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    settings = load_settings()
    if args.broker:
        settings.broker_name = args.broker
    if args.mode:
        settings.trading_mode = args.mode.upper()
    if args.symbol:
        settings.symbol = args.symbol
    return run_autonomous(settings, duration_seconds=args.duration)


if __name__ == "__main__":
    raise SystemExit(main())
