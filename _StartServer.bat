@echo off
REM _StartServer.bat
REM Starts Vindex Trader server - double-click to run

echo.
echo ================================================================
echo   Vindex Trader Server Starter
echo ================================================================
echo.
echo Starting server on port 8097...
echo.

cd /d "C:\Users\user\VINDEX_AI_TRADER"

REM Kill any existing server
netstat -ano | findstr :8097 | findstr LISTENING | for /f "tokens=5" %%a in ('more') do taskkill /F /PID %%a 2>nul
timeout /t 2 >nul

REM Start server
python -c "import sys; sys.path.insert(0, 'C:\Users\user\VINDEX_AI_TRADER'); from vindex.visual_backtest.server import run_server; run_server(8097)"

echo.
echo Server stopped. URL: http://localhost:8097/
pause
