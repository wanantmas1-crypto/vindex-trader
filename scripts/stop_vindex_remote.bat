@echo off
cd /d "%~dp0\.."
echo [Vindex] Stopping remote stack components started by this project...
powershell -NoProfile -Command "Get-Process ngrok -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue; Write-Output '[Vindex] ngrok stopped (if running).'"
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 18099 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { try { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue } catch {} }; Write-Output '[Vindex] proxy stop requested (port 18099).'"
echo [Vindex] Engine/API/WS left running unless stopped manually (to avoid killing unrelated sessions).
echo [Vindex] Done.
