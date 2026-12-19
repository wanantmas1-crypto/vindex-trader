from pathlib import Path
p=Path('web/index.html')
s=p.read_text(encoding='utf-8')
old='''        <div class="tab-content" id="tab-system-health">
            <div class="health-grid" id="health-grid"></div>
            <div class="health-summary" id="health-summary"></div>
        </div>
    </section>'''
new='''        <div class="tab-content" id="tab-system-health">
            <div class="health-grid" id="health-grid"></div>
            <div class="health-summary" id="health-summary"></div>
        </div>

        <div class="tab-content" id="tab-pro-analyst">
            <div class="tab-toolbar"><h3>Professional XAU/USD Analyst (Read-only)</h3><button class="btn-secondary btn-sm" id="pro-analyst-refresh">Refresh</button></div>
            <div id="pro-analyst-status" style="font-size:12px;color:#94a3b8;margin:8px 0;">No analysis loaded. Advisory only - no orders placed.</div>
            <div id="pro-analyst-report" style="display:grid;gap:12px;"></div>
        </div>
    </section>'''
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
