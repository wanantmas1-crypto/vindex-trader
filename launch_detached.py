#!/usr/bin/env python3
"""Launch Vindex Trader server as a properly detached process.

This script starts the server in a way that survives the current session.
"""

import subprocess
import sys
import os
import signal
import time
import urllib.request

def kill_port_process(port=8097):
    """Kill any process listening on the given port."""
    result = subprocess.run(['netstat', '-ano'], capture_output=True, text=True, shell=True)
    for line in result.stdout.split('\n'):
        if f':{port}' in line and 'LISTENING' in line:
            pid = line.strip().split()[-1]
            try:
                import os
                os.kill(int(pid), signal.SIGTERM)
                print(f"Killed existing process on port {port}: PID {pid}")
            except Exception as e:
                print(f"Warning: Could not kill PID {pid}: {e}")

def start_detached_server():
    """Start the server detached from the current process tree."""
    print("Starting Vindex Trader server (detached)...")
    
    # Create a small runner script
    runner_script = '''
import sys
sys.path.insert(0, "C:\\\\Users\\\\user\\\\VINDEX_AI_TRADER")
from vindex.visual_backtest.server import run_server
run_server(8097)
'''
    
    runner_path = 'C:\\Users\\user\\VINDEX_AI_TRADER\\_run_server.py'
    with open(runner_path, 'w') as f:
        f.write(runner_script)
    
    # Start the server as a detached process
    # On Windows, use CREATE_NEW_PROCESS_GROUP + DETACHED_PROCESS flags
    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP
    
    proc = subprocess.Popen(
        [sys.executable, runner_path],
        cwd='C:\\Users\\user\\VINDEX_AI_TRADER',
        creationflags=creationflags,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    
    return proc

def wait_for_server(timeout=15):
    """Wait for server to be ready."""
    print("Waiting for server to be ready...")
    for i in range(timeout * 2):
        time.sleep(0.5)
        try:
            r = urllib.request.urlopen('http://localhost:8097/api/health', timeout=2)
            print(f"Server is ready! Status: HTTP {r.status}")
            return True
        except Exception:
            pass
    print("Server did not become ready in time.")
    return False

def verify_endpoints():
    """Verify all key endpoints."""
    print("\nVerifying endpoints:")
    endpoints = [
        '/', '/api/health', '/api/account', '/api/system/health',
        '/api/trading/statistics', '/api/market/xauusd/candles',
        '/api/positions', '/api/trading/history',
        '/style.css', '/dashboard.js',
    ]
    all_ok = True
    for ep in endpoints:
        try:
            r = urllib.request.urlopen(f'http://localhost:8097{ep}', timeout=3)
            ok = r.status == 200
            print(f"  {'PASS' if ok else 'FAIL'}: {ep} - HTTP {r.status}")
            if not ok:
                all_ok = False
        except Exception as e:
            print(f"  FAIL: {ep} - {e}")
            all_ok = False
    return all_ok

def main():
    print("=== M15.24.2 — Detached Server Startup ===\n")
    
    # 1. Kill existing
    print("[1/4] Cleaning up existing processes...")
    kill_port_process()
    time.sleep(1)
    
    # 2. Start detached server
    print("[2/4] Starting server (detached)...")
    proc = start_detached_server()
    time.sleep(1)
    
    # 3. Wait for ready
    print("[3/4] Waiting for server...")
    ready = wait_for_server()
    
    # 4. Verify
    print("[4/4] Verifying endpoints...")
    ok = verify_endpoints()
    
    print()
    if ready and ok:
        print("=== SUCCESS ===")
        print(f"Server PID: {proc.pid}")
        print("URL: http://localhost:8097/")
        print()
        print("The server is now running in the background.")
        print("Open your browser at http://localhost:8097/")
    else:
        print("=== FAILURE ===")
        print("Server did not start properly.")
        proc.terminate()
        return 1
    
    return 0

if __name__ == '__main__':
    sys.exit(main())
