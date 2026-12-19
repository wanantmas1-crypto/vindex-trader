# START_SERVER.ps1
# Starts Vindex Trader server detached from the current session

Write-Host "Starting Vindex Trader server..."

# Use Start-Process to create a detached process
Start-Process -FilePath "python.exe" `
    -ArgumentList "-c", "import sys; sys.path.insert(0, 'C:\Users\user\VINDEX_AI_TRADER'); from vindex.visual_backtest.server import run_server; run_server(8097)" `
    -WorkingDirectory "C:\Users\user\VINDEX_AI_TRADER" `
    -WindowStyle Normal `
    -PassThru

Write-Host "Server started. URL: http://localhost:8097/"
