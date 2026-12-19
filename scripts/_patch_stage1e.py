from pathlib import Path
p=Path('vindex/visual_backtest/server.py')
s=p.read_text(encoding='utf-8')
old="""        elif parsed == '/api/analysis/validate':
            self._handle_api_analysis_validate(params)"""
new="""        elif parsed == '/api/analysis/validate':
            self._handle_api_analysis_validate(params)
        elif parsed == '/api/analysis/planned_overlay':
            self._handle_api_analysis_planned_overlay(params)"""
# replace only the routing occurrence (early in file), not any other
idx=s.find(old)
if idx!=-1 and idx < 2000:
    s=s[:idx]+new+s[idx+len(old):]
    p.write_text(s,encoding='utf-8')
    print('ok', idx)
else:
    print('skip', idx)