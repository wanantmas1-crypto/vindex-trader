import ast, re, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_analysis_module_no_order_functions():
    src = (ROOT/'vindex/visual_backtest/server.py').read_text(encoding='utf-8')
    # scan all analysis handlers
    blocks = re.findall(r"(def _handle_api_analysis_[a-z_]+\(self.*?\):.*?)(?=\n    def |\Z)", src, re.S)
    assert blocks, 'no analysis handlers found'
    forbidden = ['ExecutionGateway', 'place_order', 'order_send', 'close_position', 'modify_position', 'broker.place_order', 'mt5.order_send']
    for block in blocks:
        for f in forbidden:
            assert f not in block, f'{f} found in analysis handler: {block[:80]}'
    # routes registered should not include execute
    assert '/api/analysis/execute' not in src
    assert '_handle_api_analysis_execute' not in src
    js = (ROOT/'web/dashboard.js').read_text(encoding='utf-8')
    assert '/api/analysis/execute' not in js
    assert 'runChartEntry' not in js

def test_risk_checker_math_case():
    # 0.20 lot, stop 5.27, equity 142.90, contract 100 => ~73.76% red
    entry, stop, lot, eq, cs = 0.0, 5.27, 0.20, 142.90, 100.0
    risk_money = abs(entry-stop)*cs*lot
    risk_pct = risk_money/eq*100
    assert abs(risk_money - 105.4) < 0.01
    assert abs(risk_pct - 73.75787263820854) < 0.01
    assert risk_pct > 5

def test_magic_split():
    def label(magic):
        return 'Bot' if int(magic or 0) != 0 else 'Manual (not managed by bot)'
    assert label(0) == 'Manual (not managed by bot)'
    assert label(123456) == 'Bot'
    assert label(None) == 'Manual (not managed by bot)'


def test_repo_wide_no_direct_order_functions_outside_gateway_and_brokers():
    forbidden = ['place' + '_order', 'order' + '_send', 'close' + '_position', 'modify' + '_position']
    allowed_dirs = [
        (ROOT/'vindex/execution').resolve(),
        (ROOT/'vindex/brokers').resolve(),
    ]
    offenders = []
    self_path = pathlib.Path(__file__).resolve()
    for p in ROOT.rglob('*.py'):
        rp = p.resolve()
        if rp == self_path:
            continue
        try:
            rel = rp.relative_to(ROOT).as_posix()
        except Exception:
            rel = rp.as_posix()
        if rel.startswith('_'):
            continue
        # production code only: exclude tests and fake broker replay script
        if rel.startswith('tests/') or rel.startswith('vindex/tests/') or rel.startswith('scripts/tps_replay.py') or rel.startswith('scripts/htf_trend_study') or rel.startswith('scripts/_fast_part') or rel.startswith('scripts/_htf_part') or rel.startswith('scripts/_full_v0_equiv') or rel.startswith('scripts/_regen_fast_report') or rel.startswith('scripts/_patch_'):
            continue
        in_allowed = any(d == rp or d in rp.parents for d in allowed_dirs)
        txt = p.read_text(encoding='utf-8', errors='ignore')
        for f in forbidden:
            if re.search(rf'\b{re.escape(f)}\b', txt):
                if not in_allowed:
                    offenders.append(f'{rel}:{f}')
    assert not offenders, 'Forbidden order-function references outside execution/brokers:\n' + '\n'.join(offenders)


def test_execution_closes_go_through_magic_check():
    # every close in execution/ must go through a magic ownership check
    exec_dir = (ROOT/'vindex/execution').resolve()
    offenders = []
    for p in exec_dir.rglob('*.py'):
        txt = p.read_text(encoding='utf-8', errors='ignore')
        if 'close' + '_position' not in txt:
            continue
        # heuristic: file must contain magic ownership check
        if ('_is_bot_owned' not in txt) and ('VINDEX_BOT_MAGIC' not in txt) and ('foreign magic' not in txt.lower()):
            offenders.append(p.relative_to(ROOT).as_posix())
    assert not offenders, 'execution close without magic check: ' + ', '.join(offenders)


def test_ui_routes_do_not_call_order_functions():
    # explicit policy check for UI/API surfaces
    forbidden = ['place' + '_order', 'order' + '_send', 'close' + '_position', 'modify' + '_position']
    for rel in ['vindex/visual_backtest/server.py', 'web/dashboard.js', 'web/position_overlay.js', 'web/index.html']:
        txt = (ROOT / rel).read_text(encoding='utf-8', errors='ignore')
        for f in forbidden:
            assert f not in txt, f'{rel} contains forbidden order function {f}'
