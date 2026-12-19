from pathlib import Path
p=Path('vindex/analysis/pro_analyst.py')
s=p.read_text(encoding='utf-8')
s=s.replace("if msr.get('bos',{}).get('type')=='BOS_UP': score+=1\n    if msr.get('bos',{}).get('type')=='BOS_DOWN': score-=1",
            "bos=msr.get('bos') or {}; choch=msr.get('choch') or {}\n    if bos.get('type')=='BOS_UP': score+=1\n    if bos.get('type')=='BOS_DOWN': score-=1",1)
s=s.replace("if msr.get('choch') and msr['choch'].get('confirmed'): setup_state='invalidated'",
            "if choch.get('confirmed'): setup_state='invalidated'",1)
s=s.replace("if bias in ('Bullish','Bearish') and (msr.get('bos') or msr.get('choch') or fvgs or obs or sweeps): setup_state='potential'\n    if bias in ('Bullish','Bearish') and msr.get('bos',{}).get('confirmed'): setup_state='confirmed'",
            "if bias in ('Bullish','Bearish') and (bos or choch or fvgs or obs or sweeps): setup_state='potential'\n    if bias in ('Bullish','Bearish') and bos.get('confirmed'): setup_state='confirmed'",1)
p.write_text(s,encoding='utf-8')
print('ok')
