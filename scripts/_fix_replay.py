from pathlib import Path
p=Path('scripts/tps_replay.py')
s=p.read_text(encoding='utf-8')
old="r = float(st.get('r', tr.r)) if st else float(tr.r)"
new="r = float(st.get('r', getattr(tr,'r',0.0) or 1.0)) if st else float(getattr(tr,'r',0.0) or 1.0)"
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8')
    print('ok')
else:
    print('not found')