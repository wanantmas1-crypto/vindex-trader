#!/usr/bin/env python3
"""Final connectivity verification."""

import subprocess
import sys
import time
import urllib.request
import json
import os
import signal

def kill_servers():
    """Kill any existing servers on port 8097."""
    result = subprocess.run(['netstat', '-ano'], capture_output=True, text=True, shell=True)
    for line in result.stdout.split('\n'):
        if ':8097' in line and 'LISTENING' in line:
            pid = line.strip().split()[-1]
            try:
                os.kill(int(pid), signal.SIGTERM)
                print(f"Killed PID: {pid}")
            except:
                pass

def test_connectivity():
    """Test all connectivity endpoints."""
    print("\n=== FINAL CONNECTIVITY VERIFICATION ===")
    print()
    
    results = []
    
    # Start server
    print("Starting server on port 8097...")
    proc = subprocess.Popen([
        sys.executable, '-c',
        'import sys; sys.path.insert(0, "C:\\\\Users\\\\user\\\\VINDEX_AI_TRADER"); from vindex.visual_backtest.server import run_server; run_server(8097)'
    ], cwd='C:\\Users\\user\\VINDEX_AI_TRADER',
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    
    time.sleep(4)
    
    # Test endpoints
    endpoints = [
        # M15.24
        ('http://localhost:8097/api/account', 200),
        ('http://localhost:8097/api/account/health', 200),
        ('http://localhost:8097/api/positions', 200),
        ('http://localhost:8097/api/trading/statistics', 200),
        ('http://localhost:8097/api/trading/history', 200),
        ('http://localhost:8097/api/market/xauusd/candles', 200),
        ('http://localhost:8097/api/market/xauusd/tick', 200),
        ('http://localhost:8097/api/system/health', 200),
        ('http://localhost:8097/api/journal/decisions', 200),
        ('http://localhost:8097/api/journal/executions', 200),
        ('http://localhost:8097/api/journal/system', 200),
        ('http://localhost:8097/api/journal/export', 200),
        # M15.23
        ('http://localhost:8097/api/health', 200),
        ('http://localhost:8097/api/state', 200),
        ('http://localhost:8097/api/candles', 200),
        ('http://localhost:8097/api/decision?index=20', 200),
        ('http://localhost:8097/api/performance', 200),
        ('http://localhost:8097/api/regime', 200),
        ('http://localhost:8097/api/position', 200),
        # Static
        ('http://localhost:8097/', 200),
        ('http://localhost:8097/style.css', 200),
        ('http://localhost:8097/dashboard.js', 200),
        ('http://localhost:8097/lightweight-charts.js', 200),
    ]
    
    passed = 0
    for url, expected_status in endpoints:
        try:
            r = urllib.request.urlopen(url, timeout=5)
            status = r.status
            body = r.read()
            ok = status == expected_status
            results.append((url, ok, status, len(body)))
            print(f"  {'PASS' if ok else 'FAIL'}: {url}: HTTP {status} ({len(body)} bytes)")
            if ok:
                passed += 1
        except Exception as e:
            results.append((url, False, str(e), 0))
            print(f"  FAIL: {url}: {e}")
    
    # Also test 127.0.0.1
    print()
    print("Testing 127.0.0.1 variants:")
    for url in ['http://127.0.0.1:8097/', 'http://127.0.0.1:8097/api/health', 'http://127.0.0.1:8097/api/account']:
        try:
            r = urllib.request.urlopen(url, timeout=5)
            print(f"  PASS: {url}: HTTP {r.status}")
        except Exception as e:
            print(f"  FAIL: {url}: {e}")
    
    # Kill server
    proc.terminate()
    proc.wait(timeout=5)
    
    return passed, len(endpoints)

def main():
    kill_servers()
    time.sleep(2)
    passed, total = test_connectivity()
    
    print()
    print(f"=== FINAL RESULT: {passed}/{total} PASS ===")
    
    return 0 if passed == total else 1

if __name__ == '__main__':
    sys.exit(main())
