import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import importlib.util
spec=importlib.util.spec_from_file_location('htf_old', ROOT/'scripts'/'htf_trend_study.py')
old=importlib.util.module_from_spec(spec); sys.modules['htf_old']=old; spec.loader.exec_module(old)
m1=old.tps.load_csv(ROOT/'data'/'xauusd_m1.csv','M1')
m5=old.tps.load_csv(ROOT/'data'/'xauusd_m5.csv','M5')
m15=old.resample(m1,15,'M15'); h1=old.resample(m1,60,'H1')
trades,_=old.run_variant('V0_FULL_OLD', m1,m5,m15,h1, old.v0, spread_mult=1.0)
def norm(ts):
    return [{'entry_time':t.entry_time,'direction':t.direction,'r':round(t.pnl_r,6),'exit_time':t.exit_time,'entry':round(t.entry,5),'exit_price':(round(t.exit_price,5) if t.exit_price is not None else None)} for t in ts if t.exit_time]
fast=json.load(open(ROOT/'data'/'htf_fast_V0_M5_only_1x.json',encoding='utf-8'))
ft=[{'entry_time':t['entry_time'],'direction':t['direction'],'r':round(t['pnl_r'],6),'exit_time':t['exit_time'],'entry':round(t['entry'],5),'exit_price':(round(t['exit_price'],5) if t.get('exit_price') is not None else None)} for t in fast['trades'] if t.get('exit_time')]
ot=norm(trades)
diff=[]
for i in range(max(len(ft),len(ot))):
    a=ft[i] if i<len(ft) else None; b=ot[i] if i<len(ot) else None
    if a!=b: diff.append({'i':i,'fast':a,'old':b})
out={'eq_bars':len(m1),'fast_n':len(ft),'old_n':len(ot),'same':len(diff)==0,'diff_count':len(diff),'diff_head':diff[:30]}
(Path(ROOT/'data'/'htf_full_v0_equiv.json')).write_text(json.dumps(out,indent=2,default=str),encoding='utf-8')
print(json.dumps(out,default=str))