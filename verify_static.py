import subprocess
import time
import sys
import urllib.request
import json

# Start server on port 8097
print("Starting server on port 8097...")
proc = subprocess.Popen([
    sys.executable, '-c',
    'import sys; sys.path.insert(0, "C:\\\\Users\\\\user\\\\VINDEX_AI_TRADER"); '
    'from vindex.visual_backtest.server import run_server; run_server(port=8097)'
], cwd='C:\\Users\\user\\VINDEX_AI_TRADER',
    stdout=subprocess.PIPE, stderr=subprocess.PIPE)

# Wait for server to start
time.sleep(3)

print("Server started.")
print()

tests = [
    ('/', 'HTML'),
    ('/style.css', 'CSS'),
    ('/chart.js', 'JavaScript'),
    ('/api/health', 'Health API'),
    ('/api/state', 'State API'),
    ('/api/candles', 'Candles API'),
    ('/api/decision?index=20', 'Decision API'),
    ('/api/performance', 'Performance API'),
    ('/api/regime', 'Regime API'),
    ('/api/position', 'Position API'),
]

all_ok = True
print("=== STATIC FILE SERVER VERIFICATION ===")
print()

for path, desc in tests:
    try:
        r = urllib.request.urlopen(f'http://localhost:8097{path}', timeout=5)
        content_type = r.info().get('Content-Type', 'none')
        print(f'  OK: {desc}: HTTP {r.status}, Type: {content_type}')
    except Exception as e:
        print(f'  ERROR: {desc}: {e}')
        all_ok = False

# Detailed CSS check
print()
print("=== DETAILED STATIC FILE CHECKS ===")

# Check CSS
try:
    r = urllib.request.urlopen('http://localhost:8097/style.css', timeout=5)
    css = r.read().decode()
    if '#0B0F14' in css or '0b0f14' in css:
        print('  OK: style.css contains dark theme color #0B0F14')
    else:
        print('  WARN: style.css missing expected colors')
    if '@media' in css or ':root' in css or 'terminal-header' in css:
        print('  OK: style.css has CSS structure')
    else:
        print('  WARN: style.css missing expected CSS structures')
except Exception as e:
    print(f'  ERROR: style.css: {e}')
    all_ok = False

# Check JS
try:
    r = urllib.request.urlopen('http://localhost:8097/chart.js', timeout=5)
    js = r.read().decode()
    if 'LightweightCharts' in js and 'initChart' in js:
        print('  OK: chart.js uses LightweightCharts and has initChart')
    else:
        print('  WARN: chart.js missing expected JS')
except Exception as e:
    print(f'  ERROR: chart.js: {e}')
    all_ok = False

# Check HTML
try:
    r = urllib.request.urlopen('http://localhost:8097/', timeout=5)
    html = r.read().decode()
    if 'terminal-header' in html and 'performance-strip' in html and 'intelligence-panel' in html:
        print('  OK: HTML has new trading terminal structure')
    else:
        print('  WARN: HTML missing expected trading terminal elements')
except Exception as e:
    print(f'  ERROR: HTML: {e}')
    all_ok = False

print()
print(f'=== ALL STATIC FILES: {"PASS" if all_ok else "FAIL"} ===')

proc.terminate()
proc.wait(timeout=5)
