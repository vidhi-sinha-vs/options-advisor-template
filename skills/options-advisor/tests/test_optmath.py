"""Tests for optmath.py (U24, was G-012) — every number below is a verified
research vector: RESEARCH.md §4d Topic-1 (Hull TV1), §4e (pinned EV + put
vectors, maintainer-recomputed), §4f (call vectors, maintainer-recomputed).
"""
import math

import pytest

from optmath import (
    csp_ev,
    delta,
    implied_vol,
    price,
    prob_itm,
    q_from_quarterly_div,
    theta_per_day,
    vega,
    year_fraction,
)

Y = 365.0


def test_4d_tv1_hull_call():
    # §4d TV1: S=100, K=100, r=5%, q=0, sigma=20%, T=1y
    args = (100, 100, 0.20, 1.0, 0.05)
    assert price(*args) == pytest.approx(10.4506, abs=1e-4)
    assert delta(*args) == pytest.approx(0.6368, abs=1e-4)
    assert vega(*args) == pytest.approx(37.524, abs=1e-3)
    assert theta_per_day(*args) == pytest.approx(-0.01757, abs=1e-5)
    assert price(*args, kind="put") == pytest.approx(5.5735, abs=1e-4)  # PCP


def test_4e_put_vectors_price_and_prob_itm():
    # §4e TV-A/B/C (r=4.5%): P_BSM and N(-d2), maintainer-verified to 4dp
    assert price(100, 92, 0.44, 30 / Y, 0.045, kind="put") == pytest.approx(1.7520, abs=1e-4)
    assert prob_itm(100, 92, 0.44, 30 / Y, 0.045, kind="put") == pytest.approx(0.2652, abs=1e-4)
    assert price(190, 175, 0.44, 30 / Y, 0.045, 0.013, kind="put") == pytest.approx(3.4286, abs=1e-4)
    assert prob_itm(190, 175, 0.44, 30 / Y, 0.045, 0.013, kind="put") == pytest.approx(0.2710, abs=1e-4)
    assert price(130, 115, 0.60, 45 / Y, 0.045, kind="put") == pytest.approx(4.2619, abs=1e-4)


def test_prob_itm_exceeds_abs_delta_for_puts():
    # The §4e CSP-1 correction: N(-d2) > N(-d1) = |put delta| whenever sigma*sqrt(T) > 0
    p_itm = prob_itm(100, 92, 0.44, 30 / Y, 0.045, kind="put")
    assert p_itm > abs(delta(100, 92, 0.44, 30 / Y, 0.045, kind="put"))


def test_4e_pinned_csp_ev():
    assert csp_ev(2.00, 100, 92, 0.44, 30 / Y, 0.045) == pytest.approx(0.2480, abs=1e-4)
    assert csp_ev(2.10, 190, 175, 0.44, 30 / Y, 0.045, 0.013) == pytest.approx(-1.3286, abs=1e-4)
    assert csp_ev(3.60, 130, 115, 0.60, 45 / Y, 0.045) == pytest.approx(-0.6619, abs=1e-4)


def test_4f_leap_call_vectors():
    # §4f States A/B (r=4%, q=0), maintainer-verified to 4dp
    assert price(185, 130, 0.33, 310 / Y, 0.04) == pytest.approx(61.5652, abs=1e-4)
    assert delta(185, 130, 0.33, 310 / Y, 0.04) == pytest.approx(0.9228, abs=1e-4)
    assert price(220, 130, 0.42, 280 / Y, 0.04) == pytest.approx(95.6479, abs=1e-4)
    assert delta(220, 130, 0.42, 280 / Y, 0.04) == pytest.approx(0.9552, abs=1e-4)


def test_implied_vol_4f_state_c():
    # §4f State C: mark 28.00 at S=148, K=130, 200 DTE -> IV 38.11%
    assert implied_vol(28.00, 148, 130, 200 / Y, 0.04) == pytest.approx(0.3811, abs=1e-4)


def test_implied_vol_round_trip():
    for sigma in (0.15, 0.44, 0.90):
        p = price(190, 175, sigma, 30 / Y, 0.045, 0.013, kind="put")
        assert implied_vol(p, 190, 175, 30 / Y, 0.045, 0.013, kind="put") == pytest.approx(sigma, abs=1e-5)


def test_implied_vol_rejects_sub_arbitrage_price():
    # §4f State B lesson: 93.50 sits below the S - K*e^(-rT) = 93.9285 floor
    with pytest.raises(ValueError):
        implied_vol(93.50, 220, 130, 280 / Y, 0.04)


def test_year_fraction_daycount_avgo_regression():
    # memory/optmath-daycount-convention.md (a recorded gate run): a
    # 380 put, broker mark 2.64 @ quoted IV 46.48%, 18 DTE. Recorded BSM: 2.59 at
    # T=18/365 (EV +0.05 at mark) vs phantom 4.47 at T=18/252 (EV -1.83).
    # S=426.83, r=4.5%, q=0 back-solved from the T365 value and cross-checked
    # against the independent T252 value (one unknown, two recorded numbers).
    args = (426.83, 380.0, 0.4648)
    assert price(*args, year_fraction(18, "calendar"), 0.045, kind="put") == pytest.approx(2.59, abs=5e-3)
    assert price(*args, year_fraction(18, "trading"), 0.045, kind="put") == pytest.approx(4.47, abs=5e-3)
    assert csp_ev(2.64, *args, year_fraction(18, "calendar"), 0.045) == pytest.approx(0.05, abs=5e-3)
    assert csp_ev(2.64, *args, year_fraction(18, "trading"), 0.045) == pytest.approx(-1.83, abs=5e-3)


def test_year_fraction_basis():
    assert year_fraction(18) == pytest.approx(18 / 365.0)
    assert year_fraction(18, "trading") == pytest.approx(18 / 252.0)
    for bad in (dict(days=0), dict(days=-5), dict(days=18, basis="biz")):
        with pytest.raises(ValueError):
            year_fraction(**bad)


def test_q_from_quarterly_div():
    # a modest payer: $0.62/qtr at S=190 -> q ~ 1.3%
    assert q_from_quarterly_div(0.62, 190) == pytest.approx(0.01305, abs=1e-5)


def test_bad_inputs_raise():
    for bad in [dict(S=0), dict(K=-1), dict(sigma=0), dict(T=0)]:
        kw = dict(S=100, K=100, sigma=0.2, T=1.0)
        kw.update(bad)
        with pytest.raises(ValueError):
            price(kw["S"], kw["K"], kw["sigma"], kw["T"], 0.05)
    with pytest.raises(ValueError):
        price(100, 100, 0.2, 1.0, 0.05, kind="straddle")


# --- implied_vol refuses when the price cannot identify a vol (phase 1) -------
# Audit 2026-11-24: on a price that is insensitive to vol the solver returned
# its 0.30 seed (first-iteration "convergence") or whatever sigma it happened to
# stop on. A caller could not tell that number from a solved IV.

def test_implied_vol_refuses_a_mark_at_intrinsic_instead_of_returning_the_seed():
    from optmath import ImpliedVolUnidentified
    # Deep ITM, r=0: the 30-day 130C on a 220 stock is worth 90.00 at ANY vol
    # under ~50%. The old solver "converged" on iteration one and returned 0.30.
    with pytest.raises(ImpliedVolUnidentified) as exc:
        implied_vol(90.0, 220, 130, 30 / Y, 0.0)
    assert exc.value.reason == "at_intrinsic"
    assert isinstance(exc.value, ValueError)          # existing `except ValueError` callers still catch it


def test_implied_vol_refuses_a_mark_at_intrinsic_when_the_seed_is_not_a_match():
    from optmath import ImpliedVolUnidentified
    # 90C on a 100 stock: at 0.30 there is real time value, so the old solver
    # walked DOWN and returned whichever small sigma first priced within tolerance.
    with pytest.raises(ImpliedVolUnidentified) as exc:
        implied_vol(10.0, 100, 90, 30 / Y, 0.0)
    assert exc.value.reason == "at_intrinsic"
    # ... and with carry: within tolerance of the S - K*e^(-rT) floor.
    floor = 100 - 90 * math.exp(-0.04 * 30 / Y)
    with pytest.raises(ImpliedVolUnidentified):
        implied_vol(floor + 5e-7, 100, 90, 30 / Y, 0.04)
    with pytest.raises(ImpliedVolUnidentified):
        implied_vol(30.0, 100, 130, 30 / Y, 0.0, kind="put")


def test_implied_vol_refuses_when_vega_is_negligible_at_the_solution():
    from optmath import ImpliedVolUnidentified
    # Saturated: a 10-year ATM call is worth the stock at any vol above ~300%.
    with pytest.raises(ImpliedVolUnidentified) as exc:
        implied_vol(100 - 5e-7, 100, 100, 10.0, 0.0)
    assert exc.value.reason == "vega_negligible"


def test_implied_vol_checks_vega_at_the_point_of_return(monkeypatch):
    import optmath
    # Belt and braces: a "match" at a sigma where the price does not move with
    # vol is refused even if the floor / ceiling checks did not see it coming.
    monkeypatch.setattr(optmath, "vega", lambda *a, **k: 0.0)
    with pytest.raises(optmath.ImpliedVolUnidentified) as exc:
        implied_vol(28.00, 148, 130, 200 / Y, 0.04)
    assert exc.value.reason == "vega_negligible"


def test_implied_vol_refuses_at_the_iteration_cap_instead_of_a_best_estimate(monkeypatch):
    import optmath
    monkeypatch.setattr(optmath, "_IV_MAX_ITER", 1)
    with pytest.raises(optmath.ImpliedVolUnidentified) as exc:
        implied_vol(28.00, 148, 130, 200 / Y, 0.04)
    assert exc.value.reason == "no_convergence"


def test_implied_vol_still_solves_an_ordinary_deep_itm_mark_with_time_value():
    # One cent of time value on the same 90C is a solvable price, not a refusal.
    sigma = implied_vol(10.01, 100, 90, 30 / Y, 0.0)
    assert price(100, 90, sigma, 30 / Y, 0.0) == pytest.approx(10.01, abs=1e-5)
