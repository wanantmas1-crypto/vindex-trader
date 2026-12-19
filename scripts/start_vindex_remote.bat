@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0\.."
echo [Vindex] Starting Vindex Trader remote stack...
REM 1) Engine/API (8097) - use existing startup
powershell -NoProfile -Command "$l=Get-NetTCPConnection -LocalPort 8097 -State Listen -ErrorAction SilentlyContinue; if(-not $l){ Write-Output '[Vindex] Starting engine/API (8097)...'; Start-Process -FilePath 'C:\Users\user\AppData\Local\Python\pythoncore-3.14-64\python.exe' -ArgumentList 'desktop_app.py' -WorkingDirectory (Get-Location).Path -WindowStyle Hidden; Start-Sleep -Seconds 8 } else { Write-Output '[Vindex] Engine/API already listening on 8097.' }"
REM 2) WS (8098) - started by engine usually; check
powershell -NoProfile -Command "$l=Get-NetTCPConnection -LocalPort 8098 -State Listen -ErrorAction SilentlyContinue; if(-not $l){ Write-Output '[Vindex] WS 8098 not listening. Ensure engine started WS service.' } else { Write-Output '[Vindex] WS already listening on 8098.' }"
REM 3) Secure proxy (18099)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$l=Get-NetTCPConnection -LocalPort 18099 -State Listen -ErrorAction SilentlyContinue; if(-not $l){ $token=Join-Path $env:LOCALAPPDATA 'VindexTrader\secrets\remote_access_token.txt'; if(-not (Test-Path $token)){ Write-Output '[Vindex] ERROR: remote token missing. Run scripts\generate_remote_token.ps1'; exit 1 }; $env:VINDEX_REMOTE_TOKEN_FILE=$token; $env:VINDEX_REMOTE_HOST='127.0.0.1'; $env:VINDEX_REMOTE_PORT='18099'; $env:VINDEX_API_UPSTREAM='http://127.0.0.1:8097'; $env:VINDEX_WS_UPSTREAM='ws://127.0.0.1:8098/ws'; $env:VINDEX_ALLOWED_ORIGINS='https://vindex-trader.vercel.app'; Start-Process -FilePath 'C:\Users\user\AppData\Local\Python\pythoncore-3.14-64\python.exe' -ArgumentList '-m','vindex.remote.secure_proxy' -WorkingDirectory (Get-Location).Path -WindowStyle Hidden; Start-Sleep -Seconds 2; Write-Output '[Vindex] Secure proxy started on 18099.' } else { Write-Output '[Vindex] Secure proxy already listening on 18099.' }"
REM 4) ngrok
powershell -NoProfile -Command "$ng='C:\Users\user\AppData\Local\Microsoft\WinGet\Packages\Ngrok.Ngrok_Microsoft.Winget.Source_8wekyb3d8bbwe\ngrok.exe'; $p=Get-Process ngrok -ErrorAction SilentlyContinue; if(-not $p){ Start-Process -FilePath $ng -ArgumentList 'http','18099' -WindowStyle Hidden; Start-Sleep -Seconds 5; Write-Output '[Vindex] ngrok started.' } else { Write-Output '[Vindex] ngrok already running.' }"
REM 5) Report
powershell -NoProfile -Command "try { $t=(Invoke-RestMethod http://127.0.0.1:4040/api/tunnels -TimeoutSec 5).tunnels | Where-Object {$_.public_url -like 'https*'} | Select-Object -First 1; if($t){ Write-Output ('[Vindex] Public URL: ' + $t.public_url); Write-Output ('[Vindex] WS URL: ' + ($t.public_url -replace '^https:','wss:') + '/ws?ngrok-skip-browser-warning=1') } else { Write-Output '[Vindex] No ngrok tunnel found.' } } catch { Write-Output '[Vindex] Could not query ngrok local API.' }"
echo [Vindex] Done. Open https://vindex-trader.vercel.app and connect with your remote access token.
endlocal
