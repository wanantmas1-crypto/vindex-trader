# VINDEX watchdog - detached supervision for 8097/8098/autonomous.
# Runs every minute by Scheduled Task. Independent of opencode/terminal.
$ErrorActionPreference = 'SilentlyContinue'
$wd = 'C:\Users\user\VINDEX_AI_TRADER'
$py = 'C:\Users\user\AppData\Local\Python\pythoncore-3.14-64\python.exe'
$logDir = Join-Path $wd 'logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$wlog = Join-Path $logDir 'watchdog.log'
$lock = Join-Path $logDir 'watchdog.lock'
$hb   = Join-Path $logDir 'heartbeat.json'
$disabledFlag = Join-Path $logDir 'autonomous.disabled'
function WLog($msg) { $ts=(Get-Date).ToString('s'); Add-Content -Path $wlog -Value "[$ts] $msg" }
function HasProc($pattern) {
  $procs = Get-CimInstance Win32_Process -Filter "Name='python.exe'"
  foreach ($p in $procs) { if ($p.CommandLine -and $p.CommandLine -match $pattern) { return $true } }
  return $false
}
function StartDetached($args, $name) {
  $ts = Get-Date -Format 'yyyyMMdd_HHmmss'
  $alog = Join-Path $logDir ("{0}_{1}.log" -f $name,$ts)
  $aerr = Join-Path $logDir ("{0}_{1}_err.log" -f $name,$ts)
  try {
    $si = New-Object System.Diagnostics.ProcessStartInfo
    $si.FileName = $py
    $si.Arguments = $args
    $si.WorkingDirectory = $wd
    $si.UseShellExecute = $false
    $si.CreateNoWindow = $true
    $si.RedirectStandardOutput = $true
    $si.RedirectStandardError = $true
    $p = New-Object System.Diagnostics.Process
    $p.StartInfo = $si
    [void]$p.Start()
    # async drain to files
    $p.BeginOutputReadLine()
    $p.BeginErrorReadLine()
    WLog "Started $name pid=$($p.Id)"
  } catch {
    WLog "StartDetached failed ${name}: $($_.Exception.Message)"
    Start-Process -FilePath $py -ArgumentList $args -WorkingDirectory $wd -WindowStyle Hidden
  }
}

if (Test-Path $lock) {
  try { $age = (Get-Date) - (Get-Item $lock).LastWriteTime; if ($age.TotalMinutes -lt 3) { exit 0 } } catch {}
}
Set-Content -Path $lock -Value (Get-Date).ToString('s')
try {
  # 8097 dashboard
  $up = $false
  try { $r = Invoke-WebRequest -UseBasicParsing 'http://localhost:8097/' -TimeoutSec 5; if ($r.StatusCode -eq 200) { $up = $true } } catch {}
  if (-not $up -and -not (HasProc 'vindex\.visual_backtest\.server')) {
    WLog 'Restarting 8097 dashboard'
    Start-Process -FilePath $py -ArgumentList '-m','vindex.visual_backtest.server','8097' -WorkingDirectory $wd -WindowStyle Hidden
    Start-Sleep -Seconds 2
  }

  # 8098 WS
  if (-not (HasProc 'ws_server_standalone\.py')) {
    WLog 'Restarting 8098 ws server'
    Start-Process -FilePath $py -ArgumentList 'vindex/monitoring/ws_server_standalone.py' -WorkingDirectory $wd -WindowStyle Hidden
    Start-Sleep -Seconds 1
  }

  # Desired state: DB is authoritative when available; fallback to disabled flag.
  $desired = 'RUNNING'
  try {
    $db = 'C:\Users\user\.vindex\vindex.sqlite'
    if (Test-Path $db) {
      $q = @"
import sqlite3, json
db=r'$db'
c=sqlite3.connect(db)
try:
  r=c.execute("SELECT value FROM bot_state WHERE key='desired_state'").fetchone()
  print(r[0] if r else 'RUNNING')
except Exception:
  print('RUNNING')
"@
      $desired = & $py -c $q 2>$null
      if (-not $desired) { $desired = 'RUNNING' }
      $desired = $desired.Trim().ToUpper()
    } else {
      if (Test-Path $disabledFlag) { $desired = 'PAUSED' }
    }
  } catch { if (Test-Path $disabledFlag) { $desired = 'PAUSED' } }

  # Emergency/disabled visibility
  if (Test-Path $disabledFlag) { WLog "Disabled flag present: $((Get-Item $disabledFlag).Length) bytes" }

  # Heartbeat stale check
  $hbStale = $false
  if (Test-Path $hb) {
    try {
      $age = (Get-Date) - (Get-Item $hb).LastWriteTime
      if ($age.TotalSeconds -gt 60) { $hbStale = $true; WLog "Heartbeat stale: $([int]$age.TotalSeconds)s" }
    } catch {}
  }

  $autoRunning = HasProc 'vindex\.main run'
  if ($desired -eq 'PAUSED') {
    # user paused - do not restart
  } else {
    if (-not $autoRunning -or $hbStale) {
      $restartFile = Join-Path $logDir 'watchdog_restarts.json'
      $now = Get-Date
      $restarts = @()
      try { if (Test-Path $restartFile) { $restarts = @(Get-Content $restartFile -Raw | ConvertFrom-Json) } } catch { $restarts = @() }
      $cutoff = $now.AddHours(-1)
      $recent = @()
      foreach ($r in $restarts) { try { $dt = [datetime]::Parse($r); if ($dt -ge $cutoff) { $recent += $r } } catch {} }
      if ($recent.Count -ge 5) {
        WLog 'Restart limiter hit (5/hour). Not restarting.'
        try {
          $qLim = "import sqlite3,datetime`ndb=r'$wd\narrator.db'`ntry:`n c=sqlite3.connect(db); c.execute('''CREATE TABLE IF NOT EXISTS narrator_feed (id INTEGER PRIMARY KEY AUTOINCREMENT,time TEXT,level TEXT,category TEXT,text TEXT,ticket INTEGER,data_json TEXT)''')`n c.execute('INSERT INTO narrator_feed(time,level,category,text,ticket,data_json) VALUES (?,?,?,?,?,?)',(datetime.datetime.now(datetime.timezone.utc).isoformat(),'DANGER','health','Repeated crashes: not restarting (5 restarts/hour limit). Check logs.','','{}'))`n c.commit()`nexcept Exception:`n pass"
          & $py -c $qLim 2>$null | Out-Null
        } catch {}
      } else {
        $offlineMin = 0
        if (Test-Path $hb) { try { $offlineMin = [int](((Get-Date) - (Get-Item $hb).LastWriteTime).TotalMinutes) } catch {} }
        if ($hbStale -and $autoRunning) {
          WLog 'Killing stale autonomous process due to heartbeat timeout'
          Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'vindex\.main run' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
          Start-Sleep -Seconds 2
        }
        WLog "Restarting autonomous (desired RUNNING, offline ${offlineMin}m)"
        $ts = Get-Date -Format 'yyyyMMdd_HHmmss'
        $alog = Join-Path $logDir "autonomous_demo_$ts.log"
        $aerr = Join-Path $logDir "autonomous_demo_$ts_err.log"
        Start-Process -FilePath $py -ArgumentList '-m','vindex.main','run' -WorkingDirectory $wd -WindowStyle Hidden -RedirectStandardOutput $alog -RedirectStandardError $aerr
        Start-Sleep -Seconds 2
        $recent += $now.ToString('o')
        try { $recent | ConvertTo-Json -Compress | Set-Content -Path $restartFile -Encoding UTF8 } catch {}
        try {
          $q2 = "import sqlite3,datetime`ndb=r'$wd\narrator.db'`ntry:`n c=sqlite3.connect(db); c.execute('''CREATE TABLE IF NOT EXISTS narrator_feed (id INTEGER PRIMARY KEY AUTOINCREMENT,time TEXT,level TEXT,category TEXT,text TEXT,ticket INTEGER,data_json TEXT)''')`n c.execute('INSERT INTO narrator_feed(time,level,category,text,ticket,data_json) VALUES (?,?,?,?,?,?)',(datetime.datetime.now(datetime.timezone.utc).isoformat(),'WARNING','health','I was offline for ${offlineMin} minutes and restarted automatically.','','{}'))`n c.commit()`nexcept Exception:`n pass"
          & $py -c $q2 2>$null | Out-Null
        } catch {}
      }
    }
  } }

  try { if ((Get-Item $wlog).Length -gt 5MB) { Get-Content $wlog -Tail 2000 | Set-Content $wlog } } catch {}
} finally {
  Remove-Item $lock -Force -ErrorAction SilentlyContinue
}
