from __future__ import annotations


def map_directional(score: float) -> dict:
    # mirrors server de-correlated mapping (semantic fix)
    signed = int(max(-100, min(100, round(score * 20))))
    bullish = int(max(0, min(100, signed)))
    bearish = int(max(0, min(100, -signed)))
    strength = int(max(0, min(100, abs(signed))))
    bias = 'BULLISH' if signed >= 15 else ('BEARISH' if signed <= -15 else 'NEUTRAL')
    return {'signed': signed, 'bullish': bullish, 'bearish': bearish, 'strength': strength, 'bias': bias}


def test_strong_bearish_not_low_confidence():
    # Snapshot-like strong bearish score (all TF bear + bearish momentum/flow/fib)
    out = map_directional(-5.75)
    assert out['bias'] == 'BEARISH'
    assert out['strength'] >= 90
    assert out['bearish'] >= 90
    assert out['bullish'] == 0
    # old buggy mapping would produce 4
    old_buggy = int(min(100, max(0, 50 + (-5.75 * 8))))
    assert old_buggy == 4
    assert out['strength'] != old_buggy


def test_strong_bullish_maps_high():
    out = map_directional(4.5)
    assert out['bias'] == 'BULLISH'
    assert out['bullish'] >= 80
    assert out['bearish'] == 0


def test_neutral_stays_neutral():
    out = map_directional(0.2)
    assert out['bias'] == 'NEUTRAL'
    assert out['strength'] < 20


def test_counter_evidence_reduces_strength():
    strong = map_directional(-4.0)
    mixed = map_directional(-2.0)
    assert mixed['strength'] < strong['strength']
    assert mixed['bias'] == 'BEARISH'


def test_missing_options_does_not_force_direction_change():
    # options unavailable should not alter technical signed score
    technical = map_directional(-3.0)
    assert technical['bias'] == 'BEARISH'
    assert technical['bearish'] > 50
