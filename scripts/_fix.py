from pathlib import Path
p=Path('scripts/htf_trend_study.py')
s=p.read_text(encoding='utf-8')
s=s.replace("strat=TrendPullbackScalpStrategy(symbol='XAUUSD')","strat=TrendPullbackScalpStrategy()")
p.write_text(s,encoding='utf-8')
print('ok', s.count('TrendPullbackScalpStrategy()'))