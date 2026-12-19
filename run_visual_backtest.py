#!/usr/bin/env python
"""Entry point for VINDEX Visual Backtesting (M15.21.1).

Run this script to start the visual backtesting server with web UI.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from vindex.visual_backtest.frontend import generate_frontend_html
from vindex.visual_backtest.api import run_server


def main():
    parser = argparse.ArgumentParser(description="Vindex Trader - Visual Backtesting")
    parser.add_argument("--host", default="0.0.0.0", help="Server host")
    parser.add_argument("--port", type=int, default=8080, help="Server port")
    parser.add_argument("--generate-only", action="store_true", help="Only generate frontend HTML")
    parser.add_argument("--output", help="Output path for generated HTML")

    args = parser.parse_args()

    if args.generate_only:
        output = args.output or str(PROJECT_ROOT / "vindex" / "visual_backtest" / "visual_backtest.html")
        path = generate_frontend_html(output)
        print(f"Frontend generated at: {path}")
        return 0

    # Generate frontend first
    frontend_path = PROJECT_ROOT / "vindex" / "visual_backtest" / "visual_backtest.html"
    generate_frontend_html(str(frontend_path))
    print(f"Frontend generated at: {frontend_path}")

    # Run server
    print(f"Starting VINDEX Visual Backtest server on http://{args.host}:{args.port}")
    print("Open this URL in your browser to access the visual backtesting interface")
    run_server(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())