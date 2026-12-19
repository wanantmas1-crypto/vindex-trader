from pathlib import Path
p=Path('tests/test_stage3_advisory.py')
s=p.read_text(encoding='utf-8')
old="for rel in ['vindex/visual_backtest/server.py', 'web/dashboard.js']:"
new="for rel in ['vindex/visual_backtest/server.py', 'web/dashboard.js', 'web/position_overlay.js', 'web/index.html']:"
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8')
    print('ok')
else:
    print('not found')