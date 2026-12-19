from pathlib import Path
p=Path('vindex/visual_backtest/server.py')
s=p.read_text(encoding='utf-8')
s=s.replace("tfs = ['H4','H1','M15','M5']", "tfs = ['H4','H1','M15','M5','M1']", 1)
p.write_text(s,encoding='utf-8')
print('ok', "['H4','H1','M15','M5','M1']" in s)
