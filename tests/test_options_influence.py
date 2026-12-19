from vindex.vei.shadow_ledger import classify_options_influence


def test_options_unavailable_neutral():
    r = classify_options_influence(None)
    assert r['classification'] == 'UNAVAILABLE'
    assert r['authoritative'] is False


def test_options_stale():
    r = classify_options_influence({'options_evidence_quality':'STALE','options_data_age_seconds':5000})
    assert r['classification'] == 'STALE'
    assert r['authoritative'] is False


def test_options_cautionary_on_high_gamma():
    r = classify_options_influence({'options_evidence_quality':'DEGRADED','options_gamma_regime':'HIGH_GAMMA_CONCENTRATION','options_volatility_regime':'IV_AVAILABLE','options_data_age_seconds':10,'data_classification':'GLD_OPTIONS_PROXY'})
    assert r['classification'] == 'CAUTIONARY'
    assert r['authoritative'] is False


def test_options_neutral_when_available():
    r = classify_options_influence({'options_evidence_quality':'VALID','options_gamma_regime':'NORMAL','options_volatility_regime':'IV_AVAILABLE','options_data_age_seconds':10})
    assert r['classification'] in ('NEUTRAL','CAUTIONARY')
    assert r['authoritative'] is False
