import math
from vindex.vei.options_intelligence.higher_order_greeks import higher_order_greeks

def test_higher_order_greeks_finite_difference_vanna_vomma():
    S=100;K=100;T=0.5;r=0.01;sigma=0.2
    base=higher_order_greeks(S=S,K=K,T=T,r=r,sigma=sigma,option_type='call')
    # vanna ~ dVega/dS
    ds=0.01
    v_up=higher_order_greeks(S=S+ds,K=K,T=T,r=r,sigma=sigma,option_type='call')['vega_raw']
    v_dn=higher_order_greeks(S=S-ds,K=K,T=T,r=r,sigma=sigma,option_type='call')['vega_raw']
    fd_vanna=(v_up-v_dn)/(2*ds)
    assert abs(base['vanna']-fd_vanna) < 1e-3
    # vomma ~ dVega/dSigma
    dv=0.0001
    vu=higher_order_greeks(S=S,K=K,T=T,r=r,sigma=sigma+dv,option_type='call')['vega_raw']
    vd=higher_order_greeks(S=S,K=K,T=T,r=r,sigma=sigma-dv,option_type='call')['vega_raw']
    fd_vomma=(vu-vd)/(2*dv)
    assert abs(base['vomma']-fd_vomma) < 1e-2

def test_higher_order_greeks_has_provenance():
    r=higher_order_greeks(S=100,K=100,T=0.5,r=0.01,sigma=0.2,option_type='put')
    assert r['source']=='MODEL_CALCULATED'
    assert 'approx' in r['method']
    assert r['gamma'] > 0
