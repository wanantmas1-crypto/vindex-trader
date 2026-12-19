import datetime, copy, pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]

def make_candles(n, start=2000.0, step=0.1, bull=True, tf_min=5, start_dt=None):
    out=[]; t=start_dt or datetime.datetime(2026,1,1,tzinfo=datetime.timezone.utc)
    price=start
    for i in range(n):
        o=price
        c=price + (step if bull else -step)
        h=max(o,c)+0.05
        l=min(o,c)-0.05
        out.append({'time':int(t.timestamp()),'open':o,'high':h,'low':l,'close':c,'volume':100})
        price=c
        t+=datetime.timedelta(minutes=tf_min)
    return out

def test_no_lookahead_as_of():
    from vindex.analysis.pro_analyst import build_pro_analyst_report
    base={tf:make_candles(220, start=2000, step=0.2, bull=True, tf_min={'H4':240,'H1':60,'M15':15,'M5':5,'M1':1}[tf]) for tf in ['H4','H1','M15','M5','M1']}
    as_of=datetime.datetime(2026,1,2,tzinfo=datetime.timezone.utc)
    r1=build_pro_analyst_report(candles_by_tf=copy.deepcopy(base), tick={'bid':2050,'ask':2050.1,'spread':0.1,'age_seconds':10}, as_of=as_of)
    # add future candles
    fut=copy.deepcopy(base)
    for tf in fut:
        fut[tf]+=make_candles(30, start=fut[tf][-1]['close'], step=5.0, bull=False, tf_min={'H4':240,'H1':60,'M15':15,'M5':5,'M1':1}[tf], start_dt=datetime.datetime(2026,1,3,tzinfo=datetime.timezone.utc))
    r2=build_pro_analyst_report(candles_by_tf=fut, tick={'bid':2050,'ask':2050.1,'spread':0.1,'age_seconds':10}, as_of=as_of)
    assert r1['signal']==r2['signal']
    assert r1['market_bias']==r2['market_bias']
    assert r1['timeframes']['M5']['close']==r2['timeframes']['M5']['close']

def test_conflicting_timeframes_wait():
    from vindex.analysis.pro_analyst import build_pro_analyst_report
    candles={
        'H4':make_candles(220, bull=True, tf_min=240),
        'H1':make_candles(220, bull=False, tf_min=60),
        'M15':make_candles(220, bull=True, tf_min=15),
        'M5':make_candles(220, bull=False, tf_min=5),
        'M1':make_candles(220, bull=True, tf_min=1),
    }
    r=build_pro_analyst_report(candles_by_tf=candles, tick={'bid':2000,'ask':2000.1,'spread':0.1,'age_seconds':5})
    assert r['signal'] in ('WAIT','NO TRADE')

def test_stale_data_wait():
    from vindex.analysis.pro_analyst import build_pro_analyst_report
    candles={tf:make_candles(220, bull=True, tf_min={'H4':240,'H1':60,'M15':15,'M5':5,'M1':1}[tf]) for tf in ['H4','H1','M15','M5','M1']}
    r=build_pro_analyst_report(candles_by_tf=candles, tick={'bid':2050,'ask':2050.1,'spread':0.1,'age_seconds':9999})
    assert r['signal']=='WAIT'
    assert r['data_quality']['stale'] is True

def test_missing_data_no_trade():
    from vindex.analysis.pro_analyst import build_pro_analyst_report
    r=build_pro_analyst_report(candles_by_tf={}, tick={'bid':2000,'ask':2000.1,'spread':0.1})
    assert r['signal']=='NO TRADE'
    assert r['data_status']=='UNAVAILABLE'

def test_stale_timeframe_blocks_entry():
    from vindex.analysis.pro_analyst import build_pro_analyst_report
    # M5 candles are old relative to as_of -> should be marked stale and block entry.
    candles={tf:make_candles(220, bull=True, tf_min={'H4':240,'H1':60,'M15':15,'M5':5,'M1':1}[tf]) for tf in ['H4','H1','M15','M5','M1']}
    as_of=datetime.datetime(2026,1,10,tzinfo=datetime.timezone.utc)  # far after candle data
    r=build_pro_analyst_report(candles_by_tf=candles, tick={'bid':2050,'ask':2050.1,'spread':0.1,'age_seconds':1}, as_of=as_of)
    assert 'M5' in r['data_quality']['stale_timeframes']
    assert r['signal'] == 'WAIT'
    assert r['trade_plan']['entry_price'] is None

def test_report_exposes_timeframe_freshness_metadata():
    from vindex.analysis.pro_analyst import build_pro_analyst_report
    candles={tf:make_candles(220, bull=True, tf_min={'H4':240,'H1':60,'M15':15,'M5':5,'M1':1}[tf]) for tf in ['H4','H1','M15','M5','M1']}
    as_of=datetime.datetime(2026,1,1,18,20,tzinfo=datetime.timezone.utc)
    r=build_pro_analyst_report(candles_by_tf=candles, tick={'bid':2050,'ask':2050.1,'spread':0.1,'age_seconds':1}, as_of=as_of)
    assert r.get('success') is not False
    m5=r['timeframes']['M5']
    assert m5['status']=='OK'
    assert 'last_candle_age_seconds' in m5
    assert 'stale' in m5
    assert 'bars_used' in m5
    assert r['data_quality']['timeframe_ages']['M5'] == m5['last_candle_age_seconds']

def test_no_order_functions_in_pro_analyst():
    txt=(ROOT/'vindex/analysis/pro_analyst.py').read_text(encoding='utf-8')
    for f in ['place_order','order_send','close_position','modify_position','ExecutionGateway']:
        assert f not in txt
