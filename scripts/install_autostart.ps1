$wd = 'C:\Users\user\VINDEX_AI_TRADER'
$taskName = 'VINDEX-Watchdog'
$script = Join-Path $wd 'scripts\watchdog_vindex.ps1'
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`""
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1) -RepetitionDuration ([TimeSpan]::MaxValue)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopOnIdleEnd -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -RunLevel Highest -Force | Out-Null
Write-Host "Installed scheduled task $taskName"
Write-Host "Check: Get-ScheduledTask -TaskName '$taskName' | Get-ScheduledTaskInfo"
