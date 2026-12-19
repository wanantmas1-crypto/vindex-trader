from pathlib import Path
p=Path('web/index.html')
s=p.read_text(encoding='utf-8')
old='''        <div class="nav-right">
            <div class="status-indicator">
                <span class="status-dot" id="status-dot"></span>
                <span id="status-text">Connecting...</span>
            </div>
            <span class="trading-mode" id="trading-mode">�?"</span>'''
new='''        <div class="nav-right">
            <button class="btn-secondary btn-sm" id="theme-toggle" title="Toggle theme (system/dark/light)">Theme</button>
            <button class="btn-secondary btn-sm" id="colorblind-toggle" title="Toggle color-blind palette">CB</button>
            <div class="status-indicator">
                <span class="status-dot" id="status-dot"></span>
                <span id="status-text">Connecting...</span>
            </div>
            <span class="trading-mode" id="trading-mode">�?"</span>'''
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
