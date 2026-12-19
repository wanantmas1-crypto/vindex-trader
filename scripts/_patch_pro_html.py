from pathlib import Path
p=Path('web/index.html')
s=p.read_text(encoding='utf-8')
old_btn='''            <button class="tab" data-tab="bot-voice">Bot Voice</button>
        </div>'''
new_btn='''            <button class="tab" data-tab="bot-voice">Bot Voice</button>
            <button class="tab" data-tab="pro-analyst">Pro Analyst</button>
        </div>'''
if old_btn in s:
    s=s.replace(old_btn,new_btn,1)
    print('btn ok')
else:
    print('btn no')
old_content='''        <div class="tab-content" id="tab-system-health">
            <div class="tab-toolbar"><h3>System Health</h3></div>
            <div class="table-wrap"><table class="data-table" id="system-health-table"><thead><tr><th>Component</th><th>Status</th><th>Details</th></tr></thead><tbody id="system-health-body"></tbody></table></div>
        </div>

    </section>

    <!-- ========= EVENT LOG ========= -->'''
new_content='''        <div class="tab-content" id="tab-system-health">
            <div class="tab-toolbar"><h3>System Health</h3></div>
            <div class="table-wrap"><table class="data-table" id="system-health-table"><thead><tr><th>Component</th><th>Status</th><th>Details</th></tr></thead><tbody id="system-health-body"></tbody></table></div>
        </div>

        <div class="tab-content" id="tab-pro-analyst">
            <div class="tab-toolbar"><h3>Professional XAU/USD Analyst (Read-only)</h3><button class="btn-secondary btn-sm" id="pro-analyst-refresh">Refresh</button></div>
            <div id="pro-analyst-status" style="font-size:12px;color:#94a3b8;margin:8px 0;">No analysis loaded.</div>
            <div id="pro-analyst-report" style="display:grid;gap:12px;"></div>
        </div>

    </section>

    <!-- ========= EVENT LOG ========= -->'''
if old_content in s:
    s=s.replace(old_content,new_content,1)
    print('content ok')
else:
    print('content no')
p.write_text(s,encoding='utf-8')
