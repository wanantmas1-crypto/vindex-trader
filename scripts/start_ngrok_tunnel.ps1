# Starts ngrok tunnel to the local Vindex remote proxy (single port).
# Prereqs: ngrok installed+authenticated, remote proxy running, security checks passed.
$ErrorActionPreference = 'Stop'
$ngrok = "C:\Users\user\AppData\Local\Microsoft\WinGet\Packages\Ngrok.Ngrok_Microsoft.Winget.Source_8wekyb3d8bbwe\ngrok.exe"
if (-not (Test-Path $ngrok)) { Write-Error "ngrok not found at $ngrok" }
$port = if ($env:VINDEX_REMOTE_PORT) { $env:VINDEX_REMOTE_PORT } else { '18099' }
Write-Output "Preflight:"
Write-Output "  ngrok: $ngrok"
& $ngrok version
Write-Output "  target: http://127.0.0.1:$port (Vindex remote read-only proxy)"
Write-Output "  NOTE: Ensure backend security tests passed and remote proxy is running before exposing tunnel."
Write-Output "  NOTE: Do NOT expose tunnel if token/auth not configured."
Write-Output "Starting ngrok tunnel..."
& $ngrok http $port --log=stdout
