#!/usr/bin/env python3
"""Verify chart visibility fix."""

import subprocess
import sys
import os
import signal
import time
import urllib.request
import json

def main():
    print("=== Verifying Chart Visibility Fix ===")
    print()
    
    # 1. Kill and restart
    print("[1/3] Restarting server...")
    result = subprocess.run(['netstat', '-ano'], capture_output=True, text=True, shell=True)
    for line in result.stdout.split('\n'):
        if ':8097' in line and 'LISTENING' in line:
            pid = line.strip().split()[-1]
            try: os.kill(int(pid), signal.SIGTERM)
            except: pass
    time.sleep(2)
    
    proc = subprocess.Popen(
        [sys.executable, '-c',
         'import sys; sys.path.insert(0, "C:\\\\Users\\\\user\\\\VINDEX_AI_TRADER"); from vindex.visual_backtest.server import run_server; run_server(8097)'],
        cwd='C:\\Users\\user\\VINDEX_AI_TRADER',
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    time.sleep(4)
    
    # 2. Test HTML
    print("[2/3] Testing HTML...")
    try:
        r = urllib.request.urlopen('http://localhost:8097/', timeout=5)
        html = r.read().decode()
        print(f"  HTML: HTTP {r.status}, {len(html)} bytes")
    except Exception as e:
        print(f"  HTML: ERROR - {e}")
    
    # 3. Test dashboard.js
    print("[3/3] Testing dashboard.js...")
    try:
        r = urllib.request.urlopen('http://localhost:8097/dashboard.js', timeout=5)
        js = r.read().decode()
        print(f"  dashboard.js: {len(js)} bytes")
        print(f"  Uses LightweightCharts.createChart: {'LightweightCharts.createChart' in js}")
        print(f"  Uses new LightweightCharts.Chart: {'new LightweightCharts.Chart' in js}")
        
        # Check candles data
        r = urllib.request.urlopen('http://localhost:8097/api/market/xauusd/candles', timeout=5)
        data = json.loads(r.read().decode())
        print(f"  Candles available: {len(data.get('candles', []))}")
    except Exception as e:
        print(f"  Error: {e}")
    
    proc.terminate()
    proc.wait(timeout=5)
    
    print()
    print("=== Chart Fix Verification Complete ===")
    print()
    print("The chart should now be visible when opened in browser:")
    print("  http://localhost:8097/")

if __name__ == '__main__':
    main()
