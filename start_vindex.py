#!/usr/bin/env python3
"""Start the Vindex Trader server on port 8097 and verify connectivity."""

import subprocess
import sys
import time
import os
import signal

def kill_existing_servers():
    """Kill any existing python processes that might be running VINDEX server."""
    result = subprocess.run(['netstat', '-ano'], capture_output=True, text=True, shell=True)
    for line in result.stdout.split('\n'):
        if ':8097' in line and 'LISTENING' in line:
            pid = line.strip().split()[-1]
            try:
                os.kill(int(pid), signal.SIGTERM)
                print(f"  Killed existing server PID: {pid}")
            except:
                pass

def start_server():
    """Start the Vindex Trader server on port 8097."""
    print("Starting Vindex Trader server on port 8097...")
    proc = subprocess.Popen(
        [sys.executable, '-c',
         'import sys; sys.path.insert(0, "C:\\\\Users\\\\user\\\\VINDEX_AI_TRADER"); '
         'from vindex.visual_backtest.server import run_server; '
         'run_server(8097)'],
        cwd='C:\\Users\\user\\VINDEX_AI_TRADER',
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if hasattr(subprocess, 'CREATE_NEW_PROCESS_GROUP') else 0
    )
    print(f"Server started with PID: {proc.pid}")
    return proc

def test_connectivity():
    """Test all connectivity endpoints."""
    import urllib.request
    import urllib.error
    
    endpoints = [
        'http://localhost:8097/',
        'http://127.0.0.1:8097/',
        'http://localhost:8097/api/health',
        'http://127.0.0.1:8097/api/health',
        'http://localhost:8097/api/account',
        'http://localhost:8097/api/system/health',
        'http://localhost:8097/style.css',
        'http://localhost:8097/dashboard.js',
    ]
    
    print("\nTesting connectivity:")
    results = []
    for url in endpoints:
        try:
            r = urllib.request.urlopen(url, timeout=5)
            status = r.status
            content_type = r.info().get('Content-Type', 'unknown')
            body = r.read()
            results.append((url, status, len(body), content_type))
            print(f"  [PASS] {url}: HTTP {status}, {len(body)} bytes, Type: {content_type}")
        except Exception as e:
            results.append((url, None, 0, str(e)))
            print(f"  [FAIL] {url}: {e}")
    
    return results

def verify_server():
    """Verify server process is running and healthy."""
    print("\n=== PHASE 2: Connectivity Verification ===")
    print()
    
    results = test_connectivity()
    
    # Summary
    passed = sum(1 for r in results if r[1] is not None and r[1] == 200)
    total = len(results)
    print(f"\n=== Connectivity Summary: {passed}/{total} PASS ===")
    
    return passed == total

def main():
    print("=== M15.24.1 — Connectivity Repair ===")
    print()
    
    # 1. Kill existing servers
    print("=== Phase 1: Server Diagnosis ===")
    kill_existing_servers()
    time.sleep(2)
    
    # 2. Start server
    print()
    print("=== Phase 2: Start Server ===")
    proc = start_server()
    time.sleep(4)
    
    # 3. Verify connectivity
    print()
    ok = verify_server()
    
    # 4. Keep server running
    if ok:
        print()
        print("=== SUCCESS ===")
        print("Server is running and all endpoints are reachable.")
        print("URL: http://localhost:8097/")
        print()
        print("Press Ctrl+C to stop the server.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nStopping server...")
            proc.terminate()
            proc.wait(timeout=5)
    else:
        print()
        print("=== FAILURE ===")
        print("Server connectivity not established.")
        proc.terminate()
        proc.wait(timeout=5)
        return 1
    
    return 0

if __name__ == '__main__':
    sys.exit(main())
