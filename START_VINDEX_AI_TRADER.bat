@echo off
REM START_VINDEX_AI_TRADER.bat
REM Launches Vindex Trader server on port 8097 and keeps it running.
REM Run this script in a terminal window and keep the window open.

setlocal EnableDelayedExpansion

echo.
echo =====================================================
echo   Vindex Trader Live Trading Dashboard
echo =====================================================
echo.

REM Change to project directory
cd /d "C:\Users\user\VINDEX_AI_TRADER"

REM Check if port 8097 is already in use
echo Checking port 8097...
netstat -ano | findstr :8097 | findstr LISTENING >nul
if %errorlevel% == 0 (
    echo WARNING: Port 8097 is already in use!
    netstat -ano | findstr :8097
) else (
    echo Port 8097 is available.
)
echo.

REM Kill any existing server processes on 8097
echo Killing existing server processes...
for /f "tokens=5" %%a in ('netstat -ano^|findstr ":8097 "^|findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
echo Done.
echo.

REM Start the server
echo Starting Vindex Trader server...
python -c "import sys; sys.path.insert(0, 'C:\Users\user\VINDEX_AI_TRADER'); from vindex.visual_backtest.server import run_server; run_server(8097)"

if %errorlevel% neq 0 (
    echo.
    echo ERROR: Server failed to start or was terminated.
    echo.
    pause
    exit /b 1
)
echo Server terminated.
pause
