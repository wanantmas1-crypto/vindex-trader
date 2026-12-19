from pathlib import Path
p=Path('web/style.css')
s=p.read_text(encoding='utf-8')
add='''

/* Stage 3/4 polish */
body, button, input, select, td, th { transition: background-color 150ms ease, color 150ms ease, border-color 150ms ease, opacity 150ms ease; }
.tabular, td, th, .mono, .value, .price, .stat, #position-overlay-panel { font-variant-numeric: tabular-nums; }
#position-overlay-panel { min-height: 56px; }
.skeleton { background: linear-gradient(90deg, rgba(148,163,184,.08), rgba(148,163,184,.16), rgba(148,163,184,.08)); background-size: 200% 100%; animation: poSk 1.2s infinite; border-radius: 4px; }
@keyframes poSk { 0%{background-position:200% 0} 100%{background-position:-200% 0} }
@media (max-width: 360px) {
  .top-nav { flex-wrap: wrap; gap: 8px; padding: 8px; }
  .nav-left, .nav-center, .nav-right { width: 100%; justify-content: space-between; }
  .chart-toolbar { flex-wrap: wrap; gap: 8px; }
  #chart-layers-panel label { width: 48%; }
  .tabular, td, th { font-size: 11px; }
}
'''
if 'Stage 3/4 polish' not in s:
    p.write_text(s+add,encoding='utf-8'); print('ok')
else:
    print('already')
