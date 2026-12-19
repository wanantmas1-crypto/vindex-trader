from pathlib import Path
p=Path('scripts/htf_trend_study.py')
s=p.read_text(encoding='utf-8')
start=s.index('def v4(bias, a,b,c):')
end=s.index("VARIANTS = [('V0_M5_only'", start)
end2=s.index(']', end)+1
new=r"""def v4_majority(bias, a,b,c):
    td = 1 if bias==Direction.BUY else -1
    # V4b majority-vote (added variant): agrees if >=2 of 3 A/B/C agree, else 0.5x. Neutral does not count as agreement.
    votes = sum([1 if a==td else 0, 1 if b==td else 0, 1 if c==td else 0])
    return (1.0, True, 'OK') if votes>=2 else (0.5, True, 'HTF_HALF')

def v4_a_size_only(bias, a,b,c):
    td = 1 if bias==Direction.BUY else -1
    # V4a original as specified: HTF trend A agrees = full size, disagrees = 0.5x.
    return (1.0, True, 'OK') if a==td else (0.5, True, 'HTF_A_HALF')

VARIANTS = [
    ('V0_M5_only',v0),
    ('V1_M5_plus_A_M15_EMA',v1),
    ('V2_M5_plus_B_H1_EMA',v2),
    ('V3_M5_plus_C_M15_ZigZag',v3),
    ('V4a_A_size_only_original',v4_a_size_only),
    ('V4b_HTF_majority_half',v4_majority),
]"""
p.write_text(s[:start]+new+s[end2:], encoding='utf-8')
print('ok')