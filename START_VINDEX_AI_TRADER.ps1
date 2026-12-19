# START_VINDEX_AI_TRADER.ps1
# Reliable startup script for Vindex Trader Live Trading Dashboard
# Usage: Run from PowerShell (Administrator or standard user)

param(
    [switch]$Wait,
    [switch]$Test
)

Write-Host "=== Vindex Trader Startup Script ===" -ForegroundColor Cyan
Write-Host "This script starts the Vindex Trader server on port 8097." -ForegroundColor Gray
Write-Host ""

$projectRoot = "C:\Users\user\VINDEX_AI_TRADER"
$pythonExe = Get-Command python -ErrorAction SilentlyContinue

if (-not $pythonExe) {
    Write-Error "Python not found. Please ensure Python is installed and in PATH."
    exit 1
}

# Check port availability
Write-Host "Checking port 8097..." -ForegroundColor Yellow
$port = 8097
$isOccupied = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue

if ($isOccupied) {
    Write-Warning "Port 8097 is already occupied by another process."
    Write-Host "Existing connections:"
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Format-Table -AutoSize
    Write-Host ""
    $response = Read-Host "Do you want to continue? (Y/N)"
    if ($response -ne "Y" -and $response -ne "y") {
        Write-Host "Startup cancelled by user."
        exit 0
    }
}

# Start server
Write-Host "Starting Vindex Trader server..." -ForegroundColor Yellow
Write-Host "Working Directory: $projectRoot" -ForegroundColor Gray

$serverCommand = @'
import sys
sys.path.insert(0, "C:\Users\user\VINDEX_AI_TRADER")
from vindex.visual_backtest.server import run_server
run_server(8097)
'@

try {
    $process = Start-Process -FilePath $pythonExe.Source `
        -ArgumentList "-c", "`"$serverCommand`"" `
        -WorkingDirectory $projectRoot `
        -WindowStyle Normal `
        -PassThru `
        -ErrorAction Stop

    Write-Host "Server started with PID: $($process.Id)" -ForegroundColor Green

    if ($Wait -or $Test) {
        Write-Host "Waiting for server to be ready..." -ForegroundColor Yellow
        $maxAttempts = 15
        $attempt = 0

        while ($attempt -lt $maxAttempts) {
            Start-Sleep -Seconds 2
            $attempt++
            $response = $null
            try {
                $response = Invoke-WebRequest -Uri "http://localhost:8097/api/health" -Method Get -TimeoutSec 5 -ErrorAction SilentlyContinue
                if ($response.StatusCode -eq 200) {
                    Write-Host "Server is healthy!" -ForegroundColor Green
                    break
                }
            }
            catch {
                # Continue waiting
            }
        }

        if ($attempt -ge $maxAttempts -and $response -eq $null) {
            Write-Warning "Server health check failed. Please check the server logs."
        }
    }

    if (-not $Wait -and -not $Test) {
        Write-Host ""
        Write-Host "Server is starting in background..." -ForegroundColor Yellow
        Write-Host "Press Ctrl+C to stop this script without stopping the server." -ForegroundColor Gray
        Write-Host ""
        Write-Host "URL: http://localhost:8097/" -ForegroundColor Cyan
        Write-Host ""
        Write-Host "Press Enter to exit..." -ForegroundColor Gray
        $null = Read-Host
    }

    # Display final URL
    Write-Host ""
    Write-Host "=== Vindex Trader Server Status ===" -ForegroundColor Green
    Write-Host "URL: http://localhost:8097/" -ForegroundColor Cyan
    Write-Host "Status: " -ForegroundColor Yellow -NoNewline
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8097/api/health" -Method Get -TimeoutSec 5 -ErrorAction Stop
        Write-Host "Running ✅" -ForegroundColor Green
    }
    catch {
        Write-Host "Not Running ❌" -ForegroundColor Red
    }
    Write-Host ""

    exit 0
}
catch {
    Write-Error "Failed to start server: $_"
    exit 1
}
