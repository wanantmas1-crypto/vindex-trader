@echo off
REM Start Vindex Trader server on port 8097
cd /d C:\Users\user\VINDEX_AI_TRADER
python -c "import sys; sys.path.insert(0, 'C:\Users\user\VINDEX_AI_TRADER'); from vindex.visual_backtest.server import run_server; run_server(8097)"
