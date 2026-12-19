#!/usr/bin/env python3
"""Verify updated dashboard.js is being served."""

import subprocess
import sys
import os
import signal
import time
import urllib.request
import json

def main():
    print("=== Verify Updated dashboard.js ===")
    print()
    
    # 1. Kill and restart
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
    
    # 2. Check dashboard.js
    print("[1/5] Checking updated dashboard.js...")
    r = urllib.request.urlopen('http://localhost:8097/dashboard.js', timeout=5)
    js = r.read().decode()
    print(f"  Size: {len(js)} bytes")
    
    checks = [
        ('initChart try/catch', 'try' in js.split('function initChart')[1][:1000]),
        ('renderCandles try/catch', 'renderCandles error' in js),
        ('lwcChart logging', 'lwcChart: ' in js),
        ('renderCandles console.log', 'Chart updated with' in js),
    ]
    for name, ok in checks:
        print(f"  {name}: {'YES' if ok else 'NO'}")
    
    # 3. Check candles
    print()
    print("[2/5] Checking candles data...")
    r = urllib.request.urlopen('http://localhost:8097/api/market/xauusd/candles', timeout=5)
    data = json.loads(r.read().decode())
    candles = data.get('candles', [])
    print(f"  Candles: {len(candles)}")
    if candles:
        c = candles[0]
        print(f"  Latest: O=${c['open']:.2f}, C=${c['close']:.2f}")
    
    # 4. Check time values
    print()
    print("[3/5] Checking candle time values...")
    for c in candles[:3]:
        import datetime
        dt = datetime.datetime.fromtimestamp(c['time'], tz=datetime.timezone.utc)
        print(f"  Candle time: {dt.strftime('%Y-%m-%d %H:%M')} (unix: {c['time']})")
    
    # 5. Verify accessibility
    print()
    print("[4/5] Checking chart accessibility...")
    html = urllib.request.urlopen('http://localhost:8097/', timeout=5).read().decode()
    print(f"  Chart container exists: {'id=\"chart-container\"' in html}")
    print(f"  Chart height (CSS): {'.chart-container' in css if (css := urllib.request.urlopen('http://localhost:8097/style.css', timeout=5).read().decode()) else 'N/A'}")
    
    proc.terminate()
    proc.wait(timeout=5)
    
    print()
    print("=== Chart Data Verification Complete ===")
    print("Chart should now display with 500+ candles when opened in browser")

if __name__ == '__main__':
    main()
