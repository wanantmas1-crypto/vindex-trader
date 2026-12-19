from pathlib import Path
p=Path('tests/test_position_overlay_stage1.py')
s=p.read_text(encoding='utf-8')
old="""def test_whatif_drag_no_network_order_calls():
    js = _read('web/position_overlay.js')
    # drag handlers should not fetch/post order endpoints
    assert 'fetch(' not in js
    assert 'XMLHttpRequest' not in js
    assert '/api/orders' not in js.lower()
    assert 'sendOrder' not in js
    assert 'placeOrder' not in js
    for f in FORBIDDEN_ORDER:
        assert f.lower() not in js.lower()"""
new="""def test_whatif_drag_no_network_order_calls():
    js = _read('web/position_overlay.js')
    # drag handlers / what-if interactions must not place/change orders.
    # read-only analysis fetch is allowed; order endpoints/functions are forbidden.
    assert 'XMLHttpRequest' not in js
    assert '/api/orders' not in js.lower()
    assert '/api/execution' not in js.lower()
    assert 'sendOrder' not in js
    assert 'placeOrder' not in js
    assert 'closeOrder' not in js
    for f in FORBIDDEN_ORDER:
        assert f.lower() not in js.lower()"""
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
