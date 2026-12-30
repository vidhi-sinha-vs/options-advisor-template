"""Closed-form BSM-Merton pricing/greeks + hybrid implied-vol solver (U24, was G-012).

Research basis: RESEARCH.md §4d Topic-1 (HOLDS-WC, 0/3, high — corrected values
re-verified) and §4e (pinned CSP EV convention + test vectors). The load-bearing
correction this module encodes: **risk-neutral P(ITM) is N(d2) for calls /
N(−d2) for puts — never |delta| = N(d1)-family** (§4e CSP-1, 12-0).

European-style pricing for American-style equity options: adequate for the
delta/extrinsic/EV screens this engine runs (q=0 calls have no early-exercise
premium ex-dividends), but marks on dividend payers embed early-exercise value
this model omits — pair with the dividend early-assignment rule (§4f LEAP-1).

**T day-count convention:** T is in years — build it with
`year_fraction()` so the denominator is explicit. Broker/Polygon QUOTED IVs
reconcile with their own marks only under calendar-day T (days/365); pairing a
quoted IV with trading-day T (days/252) overstates BSM fair ~15-20% on
short-dated contracts and manufactures phantom negative EV.
Trading-day T is correct only when sigma was itself annualized on trading days
(e.g. marketdata.realized_vol).

Pure functions, stdlib only. Raises ValueError on bad inputs instead of
guessing (house rule: never invent data).
"""
from math import erf, exp, log, pi, sqrt

_SIGMA_MIN, _SIGMA_MAX = 1e-6, 5.0   # §4d solver guards
_IV_TOL = 1e-6
_IV_MAX_ITER = 100
_VEGA_FLOOR = 1e-10


class ImpliedVolUnidentified(ValueError):
    """The price does not identify a volatility — there is no IV to return.

    Raised by `implied_vol` instead of a number when the answer would be
    arbitrary. `reason` is one of:
      * "at_intrinsic"     — the target is within the solver's price tolerance
                             of the zero-vol floor (a mark at intrinsic): every
                             small sigma prices it, so none is implied;
      * "vega_negligible"  — the price is insensitive to vol where it would
                             be solved: the target is within tolerance of the
                             price at the vol ceiling (saturated — every high
                             sigma matches), or a sigma matched where the price
                             tolerance alone spans the whole answer
                             (vega x sigma <= tolerance);
      * "no_convergence"   — the iteration cap was hit before the price matched.
    A ValueError subclass, so a caller that already catches the out-of-bounds
    ValueError keeps working; catch this class to tell the cases apart.
    """

    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason


def _norm_cdf(x):
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def _norm_pdf(x):
    return exp(-0.5 * x * x) / sqrt(2.0 * pi)


def _validate(S, K, sigma, T):
    if S <= 0 or K <= 0:
        raise ValueError(f"S and K must be positive (got S={S}, K={K})")
    if sigma <= 0:
        raise ValueError(f"sigma must be positive (got {sigma})")
    if T <= 0:
        raise ValueError(f"T must be positive years (got {T})")


def year_fraction(days, basis="calendar"):
    """Days-to-expiry → T in years, with the day-count denominator explicit.

    basis='calendar' (days/365): required when sigma is a broker/Polygon quoted
    IV — those reconcile with their own marks only on calendar days.
    basis='trading' (days/252): only when sigma was annualized on trading days
    (e.g. marketdata.realized_vol). See module docstring.
    """
    if days <= 0:
        raise ValueError(f"days must be positive (got {days})")
    if basis == "calendar":
        return days / 365.0
    if basis == "trading":
        return days / 252.0
    raise ValueError(f"basis must be 'calendar' or 'trading' (got {basis!r})")


def d1_d2(S, K, sigma, T, r, q=0.0):
    """d1 = [ln(S/K) + (r − q + σ²/2)T] / (σ√T);  d2 = d1 − σ√T (§4d)."""
    _validate(S, K, sigma, T)
    st = sigma * sqrt(T)
    d1 = (log(S / K) + (r - q + 0.5 * sigma * sigma) * T) / st
    return d1, d1 - st


def price(S, K, sigma, T, r, q=0.0, kind="call"):
    """BSM-Merton European price. kind: 'call' | 'put'. T via year_fraction()
    — quoted IVs need basis='calendar' (module docstring)."""
    d1, d2 = d1_d2(S, K, sigma, T, r, q)
    if kind == "call":
        return S * exp(-q * T) * _norm_cdf(d1) - K * exp(-r * T) * _norm_cdf(d2)
    if kind == "put":
        return K * exp(-r * T) * _norm_cdf(-d2) - S * exp(-q * T) * _norm_cdf(-d1)
    raise ValueError(f"kind must be 'call' or 'put' (got {kind!r})")


def delta(S, K, sigma, T, r, q=0.0, kind="call"):
    """Call: e^(−qT)·N(d1); put: −e^(−qT)·N(−d1). A hedge ratio, NOT P(ITM).
    T via year_fraction() — quoted IVs need basis='calendar'."""
    d1, _ = d1_d2(S, K, sigma, T, r, q)
    if kind == "call":
        return exp(-q * T) * _norm_cdf(d1)
    if kind == "put":
        return -exp(-q * T) * _norm_cdf(-d1)
    raise ValueError(f"kind must be 'call' or 'put' (got {kind!r})")


def gamma(S, K, sigma, T, r, q=0.0):
    d1, _ = d1_d2(S, K, sigma, T, r, q)
    return exp(-q * T) * _norm_pdf(d1) / (S * sigma * sqrt(T))


def vega(S, K, sigma, T, r, q=0.0):
    """∂price/∂σ per 1.00 of vol (divide by 100 for per-vol-point)."""
    d1, _ = d1_d2(S, K, sigma, T, r, q)
    return S * exp(-q * T) * _norm_pdf(d1) * sqrt(T)


def theta_per_day(S, K, sigma, T, r, q=0.0, kind="call"):
    """Annualized theta ÷ 365 → per-calendar-day decay (§4d convention)."""
    d1, d2 = d1_d2(S, K, sigma, T, r, q)
    decay = -S * exp(-q * T) * _norm_pdf(d1) * sigma / (2.0 * sqrt(T))
    if kind == "call":
        annual = decay - r * K * exp(-r * T) * _norm_cdf(d2) + q * S * exp(-q * T) * _norm_cdf(d1)
    elif kind == "put":
        annual = decay + r * K * exp(-r * T) * _norm_cdf(-d2) - q * S * exp(-q * T) * _norm_cdf(-d1)
    else:
        raise ValueError(f"kind must be 'call' or 'put' (got {kind!r})")
    return annual / 365.0


def prob_itm(S, K, sigma, T, r, q=0.0, kind="call"):
    """Risk-neutral P(expiring ITM): call N(d2), put N(−d2) — never |delta| (§4e CSP-1).

    European P(ITM); American early assignment makes true assignment frequency
    slightly higher (§4e caveat). T via year_fraction() — quoted IVs need
    basis='calendar'.
    """
    _, d2 = d1_d2(S, K, sigma, T, r, q)
    if kind == "call":
        return _norm_cdf(d2)
    if kind == "put":
        return _norm_cdf(-d2)
    raise ValueError(f"kind must be 'call' or 'put' (got {kind!r})")


def implied_vol(target_price, S, K, T, r, q=0.0, kind="call"):
    """Hybrid Newton-Raphson (σ₀=0.30) with bisection fallback (§4d).

    Guards: σ ∈ [1e-6, 5.0], |vega| < 1e-10 → bisection step, tol 1e-6 on price,
    100-iteration cap. Raises ValueError if the target sits outside no-arbitrage
    bounds (e.g. below the S − K·e^(−rT) call floor — see §4f State B).
    The returned IV inherits T's day-count basis: solve at
    year_fraction(days, 'calendar') to compare against broker quoted IVs.

    **Never returns a number the price did not determine.** When the price is
    insensitive to vol — a mark at intrinsic, a saturated price, or no
    convergence — it raises `ImpliedVolUnidentified` (a ValueError; `.reason`
    says which). Until 2026-11-24 those cases returned the 0.30 seed or
    whatever sigma the loop stopped on.
    """
    if T <= 0:
        raise ValueError(f"T must be positive years (got {T})")
    floor = price(S, K, _SIGMA_MIN, T, r, q, kind)
    cap = price(S, K, _SIGMA_MAX, T, r, q, kind)
    if not (floor - _IV_TOL <= target_price <= cap + _IV_TOL):
        raise ValueError(
            f"target {target_price} outside no-arbitrage price range "
            f"[{floor:.4f}, {cap:.4f}] for this {kind} — no IV can produce it"
        )
    if target_price - floor <= _IV_TOL:
        raise ImpliedVolUnidentified(
            "at_intrinsic",
            f"target {target_price} is at the zero-vol floor {floor:.6f} for this "
            f"{kind} (a mark at intrinsic carries no time value) — no vol is implied")
    if cap - target_price <= _IV_TOL:
        raise ImpliedVolUnidentified(
            "vega_negligible",
            f"target {target_price} is within tolerance of this {kind}'s price at "
            f"the {_SIGMA_MAX:.0%} vol ceiling ({cap:.6f}) — the price has saturated, "
            "vega is negligible, and every high sigma matches; no IV is identified")
    lo, hi = _SIGMA_MIN, _SIGMA_MAX
    sigma = 0.30
    for _ in range(_IV_MAX_ITER):
        p = price(S, K, sigma, T, r, q, kind)
        err = p - target_price
        v = vega(S, K, sigma, T, r, q)
        if abs(err) < _IV_TOL:
            # A match only identifies sigma if the price actually moves with
            # it: when vega x sigma is inside the price tolerance, every sigma
            # across the whole neighbourhood "matches" and this one is arbitrary.
            # (The floor / ceiling checks above catch the natural cases; this
            # is the same test at the point of return.)
            if abs(v) * sigma <= _IV_TOL:
                raise ImpliedVolUnidentified(
                    "vega_negligible",
                    f"target {target_price} is matched at sigma {sigma:.4f} but vega "
                    f"there is {v:.3g} — the price is insensitive to vol, so no IV "
                    "is identified")
            return sigma
        if err > 0:
            hi = sigma
        else:
            lo = sigma
        if abs(v) < _VEGA_FLOOR:
            sigma = 0.5 * (lo + hi)          # bisection fallback
            continue
        nxt = sigma - err / v                # Newton-Raphson step
        sigma = nxt if lo < nxt < hi else 0.5 * (lo + hi)
    raise ImpliedVolUnidentified(
        "no_convergence",
        f"no sigma priced within {_IV_TOL} of target {target_price} in "
        f"{_IV_MAX_ITER} iterations — not returning a best estimate")


def q_from_quarterly_div(D, S):
    """Discrete quarterly dividend → continuous yield: q = 4·(D/S) (§4d)."""
    if S <= 0:
        raise ValueError(f"S must be positive (got {S})")
    return 4.0 * D / S


def csp_ev(prem_net, S, K, sigma, T, r, q=0.0):
    """Pinned CSP EV (§4e): EV_PV = prem_net − P_BSM. A richness/edge measure —
    EV > 0 ⟺ premium exceeds model value; NOT expected profit. Display
    decomposition: P(assign) = prob_itm(kind='put'); PV loss given assignment
    = P_BSM / P(assign). Treat as an upper bound (§4e American caveat).
    T via year_fraction() — a quoted IV with basis='trading' manufactures
    phantom negative EV (module docstring)."""
    return prem_net - price(S, K, sigma, T, r, q, "put")
