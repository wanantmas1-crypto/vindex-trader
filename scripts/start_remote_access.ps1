# Starts Vindex remote read-only proxy (single port for API + WS).
# Requires token file (run scripts\generate_remote_token.ps1 first).
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$tokenFile = Join-Path $env:LOCALAPPDATA 'VindexTrader\secrets\remote_access_token.txt'
if (-not (Test-Path $tokenFile)) {
  Write-Error "Token file not found: $tokenFile. Run scripts\generate_remote_token.ps1 first."
}
$env:VINDEX_REMOTE_TOKEN_FILE = $tokenFile
$env:VINDEX_REMOTE_HOST = if ($env:VINDEX_REMOTE_HOST) { $env:VINDEX_REMOTE_HOST } else { '127.0.0.1' }
$env:VINDEX_REMOTE_PORT = if ($env:VINDEX_REMOTE_PORT) { $env:VINDEX_REMOTE_PORT } else { '18099' }
$env:VINDEX_API_UPSTREAM = if ($env:VINDEX_API_UPSTREAM) { $env:VINDEX_API_UPSTREAM } else { 'http://127.0.0.1:8097' }
$env:VINDEX_WS_UPSTREAM = if ($env:VINDEX_WS_UPSTREAM) { $env:VINDEX_WS_UPSTREAM } else { 'ws://127.0.0.1:8098/ws' }
$env:VINDEX_ALLOWED_ORIGINS = if ($env:VINDEX_ALLOWED_ORIGINS) { $env:VINDEX_ALLOWED_ORIGINS } else { 'https://vindex-trader.vercel.app' }
Write-Output "Starting Vindex remote read-only proxy..."
Write-Output "  API upstream: $env:VINDEX_API_UPSTREAM"
Write-Output "  WS upstream:  $env:VINDEX_WS_UPSTREAM"
Write-Output "  Listen:       $($env:VINDEX_REMOTE_HOST):$($env:VINDEX_REMOTE_PORT)"
Write-Output "  Allowed origins: $env:VINDEX_ALLOWED_ORIGINS"
Write-Output "  Token file:   $tokenFile (not printed)"
Set-Location $repo
& "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe" -m vindex.remote.secure_proxy
