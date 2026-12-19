# Uninstall VINDEX watchdog Scheduled Task.
$ErrorActionPreference = 'SilentlyContinue'
$taskName = 'VINDEX-Watchdog'
schtasks /Delete /TN $taskName /F | Out-Null
Write-Host "Removed $taskName (if it existed)."
