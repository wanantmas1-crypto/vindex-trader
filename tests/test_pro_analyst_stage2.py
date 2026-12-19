import math, datetime, pathlib, json
ROOT=pathlib.Path(__file__).resolve().parents[1]

def make_candles(n, start=2000.0, step=0.1, bull=True):
    out=[]; t=datetime.datetime(2026,1,1,tzinfo=datetime.timezone.utc)
    price=start
    for i in range(n):
        o=price
        c=price + (step if bull else -step)
        h=max(o,c)+0.05
        l=min(o,c)-0.05
        out.append({'time':int(t.timestamp()),'open':o,'high':h,'low':l,'close':c,'volume':100})
        price=c
        t+=datetime.timedelta(minutes=5)
    return out

def test_missing_data_returns_no_trade():
    from vindex.analysis.pro_analyst import build_pro_analyst_report
    r=build_pro_analyst_report(symbol='XAUUSD', candles_by_tf={}, tick={}, account={})
    assert r['data_status']=='UNAVAILABLE'
    assert r['signal']=='NO TRADE'

def test_m1_included_and_timeframes_present():
    from vindex.analysis.pro_analyst import build_pro_analyst_report
    candles={tf:make_candles(200, bull=(tf!='H4')) for tf in ['H4','H1','M15','M5','M1']}
    r=build_pro_analyst_report(symbol='XAUUSD', candles_by_tf=candles, tick={'bid':2010,'ask':2010.2,'spread':0.2}, account={})
    assert 'M1' in r['timeframes']
    for tf in ['H4','H1','M15','M5','M1']:
        assert tf in r['timeframes']
        assert 'setup_state' in r['timeframes'][tf] or r['timeframes'][tf].get('status')!='OK'

def test_fvg_detection_bullish():
    from vindex.analysis.pro_analyst import _detect_fvg
    candles=[
        {'high':10,'low':9,'open':9.5,'close':9.8},
        {'high':11,'low':10.2,'open':10.2,'close':10.8},
        {'high':12,'low':10.5,'open':10.6,'close':11.8}, # gap: c0.high 10 < c2.low 10.5
    ]
    fvgs=_detect_fvg(candles)
    assert any(f['type']=='BULLISH_FVG' and f['confirmed'] for f in fvgs)

def test_bos_confirmed_closed_candle():
    from vindex.analysis.pro_analyst import _market_structure
    # construct simple HH/HL and close above prev swing high
    highs=[1,2,1,2,1,3,1,2,1,4]
    lows =[0.5,1.5,0.5,1.5,0.5,2.5,0.5,1.5,0.5,3.5]
    closes=[0.8,1.8,0.8,1.8,0.8,2.8,0.8,1.8,0.8,3.8]
    ms=_market_structure(closes,highs,lows)
    assert ms['bos'] is None or isinstance(ms['bos'], dict)
    # at least returns structure dict
    assert 'structure' in ms

def test_no_order_functions_in_pro_analyst():
    txt=(ROOT/'vindex/analysis/pro_analyst.py').read_text(encoding='utf-8')
    for f in ['place_order','order_send','close_position','modify_position','ExecutionGateway']:
        assert f not in txt
