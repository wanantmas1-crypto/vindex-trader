@echo off
cd /d C:\Users\user\VINDEX_AI_TRADER
python.exe -c "import sys; sys.path.insert(0, 'C:\Users\user\VINDEX_AI_TRADER'); from vindex.visual_backtest.server import run_server; run_server(8097)"
