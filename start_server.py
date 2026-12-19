import subprocess
import sys
import time

# Kill any existing server on 8097
subprocess.run(['taskkill', '/F', '/PID', '10252'], capture_output=True, shell=True)

proc = subprocess.Popen(
    [sys.executable, '-c',
     'import sys; sys.path.insert(0, "C:\\\\Users\\\\user\\\\VINDEX_AI_TRADER"); from vindex.visual_backtest.server import run_server; run_server(8097)'],
    cwd='C:\\Users\\user\\VINDEX_AI_TRADER'
)

print(f"Server started with PID {proc.pid}")
print(f"URL: http://localhost:8097/")
time.sleep(3)
print("Server running. Press Ctrl+C to stop.")
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    proc.terminate()
