#!/usr/bin/env python3
"""
Start all Vindex Trader servers:
1. HTTP Server on port 8097 (main application)
2. WebSocket Server on port 8098 (standalone, M15.25.5)

Usage: python start_all_servers.py
"""

import subprocess
import sys
import os
import signal
import time

def main():
    print("=== Starting Vindex Trader Servers (M15.25.5) ===")
    print()
    
    # 1. Kill existing servers
    print("[1/4] Cleaning up existing processes...")
    result = subprocess.run(['netstat', '-ano'], capture_output=True, text=True, shell=True)
    for line in result.stdout.split('\n'):
        if ':8097' in line and 'LISTENING' in line:
            pid = line.strip().split()[-1]
            try: os.kill(int(pid), signal.SIGTERM); print(f"  Killed {pid}")
            except: pass
        if ':8098' in line and 'LISTENING' in line:
            pid = line.strip().split()[-1]
            try: os.kill(int(pid), signal.SIGTERM); print(f"  Killed {pid}")
            except: pass
    time.sleep(2)
    
    # 2. Start WebSocket server (standalone)
    print("[2/4] Starting standalone WebSocket server on port 8098...")
    ws_proc = subprocess.Popen(
        [sys.executable, 'C:\\Users\\user\\VINDEX_AI_TRADER\\vindex\\monitoring\\ws_server_standalone.py'],
        cwd='C:\\Users\\user\\VINDEX_AI_TRADER',
        stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    print(f"  WebSocket server PID: {ws_proc.pid}")
    time.sleep(2)
    
    # 3. Start main HTTP server
    print("[3/4] Starting main HTTP server on port 8097...")
    http_proc = subprocess.Popen(
        [sys.executable, '-c',
         'import sys; sys.path.insert(0, "C:\\\\Users\\\\user\\\\VINDEX_AI_TRADER"); from vindex.visual_backtest.server import run_server; run_server(8097)'],
        cwd='C:\\Users\\user\\VINDEX_AI_TRADER'
    )
    print(f"  HTTP server PID: {http_proc.pid}")
    time.sleep(4)
    
    # 4. Verify both servers
    print("[4/4] Verifying servers...")
    import urllib.request
    
    # HTTP server
    try:
        r = urllib.request.urlopen('http://localhost:8097/api/health', timeout=5)
        print(f"  ✅ HTTP Server: HTTP {r.status}")
    except Exception as e:
        print(f"  ❌ HTTP Server: {e}")
    
    # WebSocket server
    try:
        import asyncio
        import websockets
        
        async def test_ws():
            async with websockets.connect('ws://localhost:8098/ws', open_timeout=5) as ws:
                msg = await ws.recv()
                data = json.loads(msg)
                return data.get('event') == 'initial_snapshot'
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        ok = loop.run_until_complete(test_ws())
        loop.close()
        print(f"  ✅ WebSocket Server: {'PASS' if ok else 'FAIL'}")
    except Exception as e:
        print(f"  ❌ WebSocket Server: {e}")
    
    print()
    print("=== All Servers Started ===")
    print(f"HTTP Server: http://localhost:8097/")
    print(f"WebSocket Server: ws://localhost:8098/ws")
    print()
    print("Press Ctrl+C to stop all servers.")

if __name__ == '__main__':
    main()
