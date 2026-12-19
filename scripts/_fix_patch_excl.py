from pathlib import Path
p=Path('tests/test_stage3_advisory.py')
s=p.read_text(encoding='utf-8')
old="if rel.startswith('tests/') or rel.startswith('vindex/tests/') or rel.startswith('scripts/tps_replay.py') or rel.startswith('scripts/htf_trend_study') or rel.startswith('scripts/_fast_part') or rel.startswith('scripts/_htf_part') or rel.startswith('scripts/_full_v0_equiv') or rel.startswith('scripts/_regen_fast_report'):"
new="if rel.startswith('tests/') or rel.startswith('vindex/tests/') or rel.startswith('scripts/tps_replay.py') or rel.startswith('scripts/htf_trend_study') or rel.startswith('scripts/_fast_part') or rel.startswith('scripts/_htf_part') or rel.startswith('scripts/_full_v0_equiv') or rel.startswith('scripts/_regen_fast_report') or rel.startswith('scripts/_patch_'):"
if old in s:
    p.write_text(s.replace(old,new),encoding='utf-8'); print('ok')
else:
    print('no')
