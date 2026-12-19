from pathlib import Path
p=Path('vindex/analysis/pro_analyst.py')
s=p.read_text(encoding='utf-8')
old='''def _drop_forming(candles):
    if not candles: return []
    return candles[:-1] if len(candles)>2 else candles'''
new='''def _drop_forming(candles, as_of_ts: int | None = None, tf_seconds: int | None = None):
    if not candles: return []
    out=list(candles)
    # filter by as_of if provided (no look-ahead)
    if as_of_ts is not None:
        out=[c for c in out if int(c.get('time',0)) <= int(as_of_ts)]
    if not out: return []
    # drop forming candle: if last candle start + tf_seconds > as_of or we can't prove closed, drop last
    if tf_seconds is not None and as_of_ts is not None:
        last=int(out[-1].get('time',0))
        if last + int(tf_seconds) > int(as_of_ts):
            out=out[:-1]
    elif len(out)>2:
        out=out[:-1]
    return out

_TF_SECONDS={'M1':60,'M5':300,'M15':900,'H1':3600,'H4':14400,'D1':86400}'''
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
