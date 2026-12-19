from pathlib import Path
p=Path('web/index.html')
s=p.read_text(encoding='utf-8')
old='''                <div id="po-planned-status" style="font-size:12px;color:#94a3b8;padding:4px 8px;">Planned overlay: loading…</div>'''
new='''                <div id="po-planned-status" style="font-size:12px;color:#94a3b8;padding:4px 8px;">Planned overlay: loading…</div>
                <div id="chart-layers-panel" style="display:flex;flex-wrap:wrap;gap:8px;padding:4px 8px;font-size:12px;color:var(--text-secondary);">
                  <label><input type="checkbox" data-layer="ema"> EMA20/50</label>
                  <label><input type="checkbox" data-layer="sr"> S/R (3+ touches)</label>
                  <label><input type="checkbox" data-layer="sessions"> Sessions</label>
                  <label><input type="checkbox" data-layer="news"> News windows</label>
                  <label><input type="checkbox" data-layer="positions" checked> Position boxes</label>
                  <label><input type="checkbox" data-layer="entries" checked> Bot entry/exit</label>
                  <label><input type="checkbox" data-layer="partials" checked> Partial close</label>
                </div>'''
if old in s and 'chart-layers-panel' not in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no', 'chart-layers-panel' in s)
