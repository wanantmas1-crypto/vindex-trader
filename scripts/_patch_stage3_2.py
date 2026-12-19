from pathlib import Path
p=Path('vindex/analysis/pro_analyst.py')
s=p.read_text(encoding='utf-8')
s=s.replace(
"def analyze_timeframe(tf, candles, now):\n    candles=_drop_forming(candles)",
"def analyze_timeframe(tf, candles, now, as_of_ts=None):\n    candles=_drop_forming(candles, as_of_ts=as_of_ts, tf_seconds=_TF_SECONDS.get(tf))",
1
)
s=s.replace(
"def build_pro_analyst_report(symbol='XAUUSD', candles_by_tf: dict[str,list]=None, tick:dict=None, account:dict=None):\n    now=_utcnow()\n    candles_by_tf=candles_by_tf or {}\n    tfs=['H4','H1','M15','M5','M1']\n    tf_results={tf: analyze_timeframe(tf, candles_by_tf.get(tf,[]), now) for tf in tfs}",
"def build_pro_analyst_report(symbol='XAUUSD', candles_by_tf: dict[str,list]=None, tick:dict=None, account:dict=None, as_of:datetime|None=None):\n    now=as_of or _utcnow()\n    as_of_ts=int(now.timestamp())\n    candles_by_tf=candles_by_tf or {}\n    tfs=['H4','H1','M15','M5','M1']\n    tf_results={tf: analyze_timeframe(tf, candles_by_tf.get(tf,[]), now, as_of_ts=as_of_ts) for tf in tfs}",
1
)
p.write_text(s,encoding='utf-8')
print('ok')
