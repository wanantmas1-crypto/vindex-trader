# create_scheduled_task.ps1
# Creates a Windows Scheduled Task to run the Vindex Trader server at login

# Create the server startup script
$serverScript = @'
$env:PYTHONPATH = "C:\Users\user\VINDEX_AI_TRADER"
cd C:\Users\user\VINDEX_AI_TRADER
python -c "import sys; sys.path.insert(0, 'C:\Users\user\VINDEX_AI_TRADER'); from vindex.visual_backtest.server import run_server; run_server(8097)"
'@

$serverScriptPath = "C:\Users\user\VINDEX_AI_TRADER\_server_startup.py"
$serverScript | Out-File -FilePath $serverScriptPath -Encoding UTF8

Write-Host "Created server startup script: $serverScriptPath"

# Create task trigger
$action = New-ScheduledTaskAction -Execute "python.exe" -Argument "-c ""import sys; sys.path.insert(0, 'C:\Users\user\VINDEX_AI_TRADER'); from vindex.visual_backtest.server import run_server; run_server(8097)""" -WorkingDirectory "C:\Users\user\VINDEX_AI_TRADER"

# Register the task
Register-ScheduledTask -TaskName "VINDEX_AI_TRADER_SERVER" `
    -Trigger (New-ScheduledTaskTrigger -AtLogOn) `
    -Action $action `
    -User "PHONER\user" `
    -RunLevel Highest `
    -Force 2>$null

if ($LASTEXITCODE -eq 0) {
    Write-Host "Scheduled task 'VINDEX_AI_TRADER_SERVER' created successfully."
    Write-Host "It will start at login. To start now, run:"
    Write-Host "  Start-ScheduledTask -TaskName 'VINDEX_AI_TRADER_SERVER'"
} else {
    Write-Host "Failed to create scheduled task. Try running PowerShell as Administrator."
}
