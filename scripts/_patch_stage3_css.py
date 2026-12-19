from pathlib import Path
import re
p=Path('web/style.css')
s=p.read_text(encoding='utf-8')
pat=r"/\* .*?1\. THEME VARIABLES.*?\*/\s*:root\s*\{.*?\n\}"
m=re.search(pat,s,flags=re.S)
new=r'''/* 1. THEME VARIABLES - dark/light/system, color-blind safe option */
:root {
    --bg-main: #0b1220;
    --bg-secondary: #111827;
    --bg-primary-surface: #0f172a;
    --bg-elevated: #1e293b;
    --bg-subtle: #24324a;
    --bg-border: #334155;
    --text-main: #e5e7eb;
    --text-secondary: #cbd5e1;
    --text-muted: #94a3b8;
    --text-muted-soft: #64748b;
    --color-positive: #22c55e;
    --color-negative: #ef4444;
    --color-accent: #38bdf8;
    --color-warning: #f59e0b;
    --color-neutral: #64748b;
    --color-danger: #ef4444;
    --color-success: #22c55e;
    --grid-muted: rgba(148,163,184,0.18);
    --border-light: #334155;
    --border-medium: #475569;
    --border-bright: #64748b;
    --sp: 8px; --sp-sm: 12px; --sp-md: 16px; --sp-lg: 24px; --sp-xl: 32px;
    --radius-sm: 6px; --radius-md: 8px; --radius-lg: 12px;
    --font-main: 'Space Grotesk', sans-serif;
    --font-mono: 'JetBrains Mono', monospace;
    --shadow-sm: 0 1px 2px rgba(0,0,0,.15);
    --shadow-md: 0 4px 12px rgba(0,0,0,.25);
    --shadow-lg: 0 8px 24px rgba(0,0,0,.35);
}
@media (prefers-color-scheme: light) {
  :root:not([data-theme="dark"]) {
    --bg-main:#f8fafc; --bg-secondary:#ffffff; --bg-primary-surface:#ffffff; --bg-elevated:#f1f5f9; --bg-subtle:#e2e8f0; --bg-border:#cbd5e1;
    --text-main:#0f172a; --text-secondary:#334155; --text-muted:#475569; --text-muted-soft:#64748b;
    --grid-muted: rgba(71,85,105,0.16);
    --border-light:#e2e8f0; --border-medium:#cbd5e1; --border-bright:#94a3b8;
  }
}
:root[data-theme="light"] {
    --bg-main:#f8fafc; --bg-secondary:#ffffff; --bg-primary-surface:#ffffff; --bg-elevated:#f1f5f9; --bg-subtle:#e2e8f0; --bg-border:#cbd5e1;
    --text-main:#0f172a; --text-secondary:#334155; --text-muted:#475569; --text-muted-soft:#64748b;
    --grid-muted: rgba(71,85,105,0.16);
    --border-light:#e2e8f0; --border-medium:#cbd5e1; --border-bright:#94a3b8;
}
:root[data-theme="dark"] {
    --bg-main:#0b1220; --bg-secondary:#111827; --bg-primary-surface:#0f172a; --bg-elevated:#1e293b; --bg-subtle:#24324a; --bg-border:#334155;
    --text-main:#e5e7eb; --text-secondary:#cbd5e1; --text-muted:#94a3b8; --text-muted-soft:#64748b;
    --grid-muted: rgba(148,163,184,0.18);
}
:root[data-colorblind="true"] {
    --color-positive:#2563eb; --color-negative:#f97316; --color-success:#2563eb; --color-danger:#f97316;
}'''
if m:
    p.write_text(s[:m.start()]+new+s[m.end():], encoding='utf-8')
    print('ok')
else:
    print('no')
