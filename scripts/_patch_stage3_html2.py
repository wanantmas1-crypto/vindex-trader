from pathlib import Path
p=Path('web/index.html')
s=p.read_text(encoding='utf-8')
# flexible replace
import re
m=re.search(r'<div class="nav-right">.*?<span class="trading-mode" id="trading-mode">.*?</span>', s, flags=re.S)
if m:
    block=m.group(0)
    if 'theme-toggle' not in block:
        new=block.replace('<div class="status-indicator">','<button class="btn-secondary btn-sm" id="theme-toggle" title="Toggle theme (system/dark/light)">Theme</button>\n            <button class="btn-secondary btn-sm" id="colorblind-toggle" title="Toggle color-blind palette">CB</button>\n            <div class="status-indicator">',1)
        s=s[:m.start()]+new+s[m.end():]
        p.write_text(s,encoding='utf-8'); print('ok')
    else:
        print('already')
else:
    print('no')
