from pathlib import Path
p=Path('web/index.html')
s=p.read_text(encoding='utf-8')
old='''                        <button class="btn-icon" id="chart-zoom-in" aria-label="Zoom in">+</button>
                        <button class="btn-icon" id="chart-zoom-out" aria-label="Zoom out">'''
# find this anchor and replace up to chart-container
idx=s.find(old)
if idx==-1:
    print('not found')
    raise SystemExit(1)
# find chart-container div after idx
cidx=s.find('<div class="chart-container" id="chart-container"></div>', idx)
if cidx==-1:
    print('chart container not found')
    raise SystemExit(1)
end=cidx+len('<div class="chart-container" id="chart-container"></div>')
block=s[idx:end]
new=('                        <button class="btn-secondary btn-sm" id="po-whatif-long" title="Planning only. Never places orders.">Long</button>\n'
     '                        <button class="btn-secondary btn-sm" id="po-whatif-short" title="Planning only. Never places orders.">Short</button>\n'
     '                        <button class="btn-secondary btn-sm" id="po-whatif-clear" title="Clear what-if">Clear</button>\n'
     '                        <button class="btn-icon" id="chart-zoom-in" aria-label="Zoom in">+</button>\n'
     '                        <button class="btn-icon" id="chart-zoom-out" aria-label="Zoom out">-</button>\n'
     '                    </div>\n'
     '                </div>\n'
     '                <div id="po-planned-status" style="font-size:12px;color:#94a3b8;padding:4px 8px;">Planned overlay: loading…</div>\n'
     '                <div class="chart-container" id="chart-container"></div>\n'
     '                <div id="position-overlay-panel" style="padding:8px;border-top:1px solid #334155;max-height:220px;overflow:auto;"></div>')
s=s[:idx]+new+s[end:]
# add script
s=s.replace('<script src="dashboard.js?v=20261127a"></script>','<script src="position_overlay.js?v=20261202a"></script>\n    <script src="dashboard.js?v=20261127a"></script>',1)
p.write_text(s,encoding='utf-8')
print('ok')