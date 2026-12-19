@echo off
cd /d "%~dp0\.."
echo [Vindex] Status
powershell -NoProfile -Command "$ports=8097,8098,18099; foreach($p in $ports){ $l=Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue; if($l){ Write-Output ('PORT ' + $p + ': LISTEN') } else { Write-Output ('PORT ' + $p + ': DOWN') } }; $ng=Get-Process ngrok -ErrorAction SilentlyContinue; if($ng){ Write-Output 'NGROK: RUNNING' } else { Write-Output 'NGROK: NOT RUNNING' }; try { $t=(Invoke-RestMethod http://127.0.0.1:4040/api/tunnels -TimeoutSec 3).tunnels | Where-Object {$_.public_url -like 'https*'} | Select-Object -First 1; if($t){ Write-Output ('PUBLIC_URL: ' + $t.public_url) } } catch {}"
echo [Vindex] Done.
