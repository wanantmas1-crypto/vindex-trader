from pathlib import Path
p=Path('scripts/htf_trend_study.py')
s=p.read_text(encoding='utf-8')
old='    for i in range(60, len(m1)):\n        bar=m1[i]'
new='    for i in range(60, len(m1)):\n        if i % 5000 == 0:\n            print(f"[{name}] bar {i}/{len(m1)} trades={len([t for t in trades if t.exit_time])}", flush=True)\n        bar=m1[i]'
c=s.count(old)
s=s.replace(old,new)
p.write_text(s,encoding='utf-8')
print('replaced',c)