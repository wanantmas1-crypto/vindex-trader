# Vindex Trader Windows build (WIN-1A foundation)
# Run from repo root in a prepared build venv.
param(
  [switch]$SkipInstall
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root
if (-not $SkipInstall) {
  python -m pip install --upgrade pip
  python -m pip install pyinstaller pywebview MetaTrader5 fastapi uvicorn pydantic
}
if (Test-Path build) { Remove-Item -Recurse -Force build }
if (Test-Path dist) { Remove-Item -Recurse -Force dist }
python -m PyInstaller packaging/windows/VindexTrader.spec --noconfirm
Write-Host "Build output: dist/VINDEX-AI-TRADER/"
