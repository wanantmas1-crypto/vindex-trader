from __future__ import annotations
import math

def _pdf(x): return math.exp(-0.5*x*x)/math.sqrt(2*math.pi)

def higher_order_greeks(*, S: float, K: float, T: float, r: float, sigma: float, option_type: str='call') -> dict:
    """Model-calculated higher-order Greeks (Black-Scholes/European approximation).
    Provenance: MODEL_CALCULATED. Limitations: GLD options may be American; dividends/borrow not modeled; use as proxy context only.
    Units: T in years, sigma decimal, rates decimal.
    """
    if min(S,K,T,sigma) <= 0:
        raise ValueError('invalid inputs')
    sqrtT = math.sqrt(T)
    d1 = (math.log(S/K) + (r + 0.5*sigma*sigma)*T) / (sigma*sqrtT)
    d2 = d1 - sigma*sqrtT
    pdf = _pdf(d1)
    # Vanna: dDelta/dSigma = dVega/dS
    vanna = pdf * sqrtT * (1 - d1/(sigma*sqrtT))
    # Vomma (volga): dVega/dVol = Vega * d1*d2/sigma (Vega per 1.0 vol unit here)
    vega_raw = S * pdf * sqrtT
    vomma = vega_raw * d1 * d2 / sigma
    # Charm: dDelta/dt (per year, negative means delta decays toward 0/1 over time depending on side)
    # Charm (call) = -pdf*(2*r*T - d2*sigma*sqrtT)/(2*T*sigma*sqrtT)
    charm_call = -pdf * (2*r*T - d2*sigma*sqrtT) / (2*T*sigma*sqrtT)
    charm = charm_call if option_type.lower().startswith('c') else charm_call - r*math.exp(-r*T)* (1) * 0  # put charm adjusted below
    # simpler standard put charm
    if not option_type.lower().startswith('c'):
        charm = -pdf * (2*r*T - d2*sigma*sqrtT) / (2*T*sigma*sqrtT) + r*math.exp(-r*T) * _norm_cdf(-d2)
    # Speed: dGamma/dS = -gamma*(1 + d1/(sigma*sqrtT))/S
    gamma = pdf/(S*sigma*sqrtT)
    speed = -gamma * (1 + d1/(sigma*sqrtT)) / S
    # Zomma: dGamma/dVol = gamma*(d1*d2 - 1)/sigma
    zomma = gamma * (d1*d2 - 1) / sigma
    return {
        'source': 'MODEL_CALCULATED',
        'method': 'black_scholes_european_approx',
        'assumptions': {'T_years':T,'r':r,'sigma':sigma,'option_type':option_type,'note':'GLD proxy; American exercise/dividends not modeled; supplementary only.'},
        'vanna': vanna,
        'charm_per_year': charm,
        'vomma': vomma,
        'speed': speed,
        'zomma': zomma,
        'gamma': gamma,
        'vega_raw': vega_raw,
    }

def _norm_cdf(x):
    return 0.5*(1.0+math.erf(x/math.sqrt(2.0)))
