"""Tests for the pre-trade decision-tree filter (reference/FRAMEWORK.md §Workflow tree)."""
import pytest

from filter import evaluate_candidate


def base_candidate(**overrides):
    """A candidate that passes every gate -> 'trade' by default (sideways, normal IV)."""
    c = {
        "symbol": "MSFT",
        "structure": "covered_call",
        "own_business_6_18mo": True,
        "event_within_15d": False,
        "event_vol_sale": False,
        "chain_liquid": True,
        "iv_regime": "normal",
        "price_regime": "sideways",
        "assignment_acceptable": True,
    }
    c.update(overrides)
    return c


def test_clean_sideways_normal_iv_is_a_trade():
    v = evaluate_candidate(base_candidate())
    assert v["decision"] == "trade"


def test_no_durable_thesis_is_rejected():
    v = evaluate_candidate(base_candidate(own_business_6_18mo=False))
    assert v["decision"] == "reject"
    assert any("thesis" in r.lower() for r in v["reasons"])


def test_event_window_is_rejected():
    v = evaluate_candidate(base_candidate(event_within_15d=True))
    assert v["decision"] == "reject"
    assert any("event" in r.lower() for r in v["reasons"])


def test_event_window_allowed_when_explicit_vol_sale():
    v = evaluate_candidate(base_candidate(event_within_15d=True, event_vol_sale=True))
    assert v["decision"] == "trade"


def test_unconfirmed_event_date_is_rejected_never_passed():
    # QF-062: None (estimate / no calendar line) must not fall through as False.
    # A re-cap on an ESTIMATED print date once read TRADE.
    v = evaluate_candidate(base_candidate(event_within_15d=None))
    assert v["decision"] == "reject"
    assert any("unconfirmed" in r.lower() for r in v["reasons"])
    # an explicit vol sale does not rescue an unconfirmed date either
    v2 = evaluate_candidate(base_candidate(event_within_15d=None, event_vol_sale=True))
    assert v2["decision"] == "reject"


def test_illiquid_chain_is_rejected():
    v = evaluate_candidate(base_candidate(chain_liquid=False))
    assert v["decision"] == "reject"
    assert any("liquid" in r.lower() for r in v["reasons"])


def test_downtrend_is_rejected():
    v = evaluate_candidate(base_candidate(price_regime="downtrend"))
    assert v["decision"] == "reject"
    assert any("downtrend" in r.lower() for r in v["reasons"])


def test_unacceptable_assignment_is_rejected():
    v = evaluate_candidate(base_candidate(assignment_acceptable=False))
    assert v["decision"] == "reject"
    assert any("assignment" in r.lower() for r in v["reasons"])


def test_strong_uptrend_modifies_to_partial_lower_delta():
    # CL-1 (WEAKENED): strong-uptrend delta ceiling tightened 0.20 -> 0.15.
    v = evaluate_candidate(base_candidate(price_regime="strong_uptrend"))
    assert v["decision"] == "modify"
    assert v["adjustments"]["coverage_max"] <= 0.5
    assert v["adjustments"]["delta_max"] <= 0.15


def test_high_iv_modifies_to_wider_strike_only_not_partial():
    # CL-7 (WEAKENED): high IV -> wider/lower-delta strike, but NOT smaller size
    # or partial-only (that clamp belongs to the earnings gate, not IV level).
    v = evaluate_candidate(base_candidate(iv_regime="high"))
    assert v["decision"] == "modify"
    assert v["adjustments"]["strike"] == "wider/lower-delta"
    assert "partial_only" not in v["adjustments"]
    assert "size" not in v["adjustments"]


def test_low_iv_favors_stock_or_leap_light_overwrite():
    v = evaluate_candidate(base_candidate(iv_regime="low"))
    assert v["decision"] == "modify"
    assert v["adjustments"]["favor_stock_or_leap"] is True


def test_low_iv_percentile_is_advisory_not_a_reject():
    # G-011 (CL-4): low IV percentile = thin premium. ADVISORY only — never a reject.
    v = evaluate_candidate(base_candidate(iv_percentile=20))
    assert v["decision"] == "modify"
    assert v["adjustments"]["iv_selectivity"] == "thin_premium"
    assert not any("percentile" in r.lower() and "reject" in r.lower() for r in v["reasons"])


def test_high_iv_percentile_stays_a_clean_trade():
    v = evaluate_candidate(base_candidate(iv_percentile=75))
    assert v["decision"] == "trade"


def test_semis_floor_is_higher_than_general():
    # Same IVP=60: below the 66 semis floor (advisory) but above the 50 general floor.
    semi = evaluate_candidate(base_candidate(iv_percentile=60, is_semi=True))
    assert semi["decision"] == "modify"
    assert semi["adjustments"]["iv_selectivity"] == "thin_premium"
    general = evaluate_candidate(base_candidate(iv_percentile=60, is_semi=False))
    assert general["decision"] == "trade"


def test_iv_percentile_floor_is_overridable_from_memory():
    # A user-supplied floor (memory-tunable) overrides the default.
    v = evaluate_candidate(base_candidate(iv_percentile=55), iv_percentile_floor=66)
    assert v["decision"] == "modify"
    assert v["adjustments"]["iv_selectivity"] == "thin_premium"


def test_iv_percentile_ivr_divergence_raises_spike_alarm():
    # G-011: IV Rank is spike-distorted; a >30pt gap from IV percentile flags it.
    v = evaluate_candidate(base_candidate(iv_percentile=20, iv_rank=60))
    assert v["adjustments"].get("iv_reading_unreliable") is True


def test_csp_and_cc_get_different_low_iv_advice():
    # CSP -> prefer to wait (cash reserved). CC -> keep writing but size down.
    csp = evaluate_candidate(base_candidate(structure="cash_secured_put", iv_percentile=20))
    assert csp["adjustments"]["iv_action"] == "prefer_wait"
    cc = evaluate_candidate(base_candidate(structure="covered_call", iv_percentile=20))
    assert cc["adjustments"]["iv_action"] == "size_down"


def test_all_reject_reasons_are_collected_not_short_circuited():
    v = evaluate_candidate(
        base_candidate(own_business_6_18mo=False, chain_liquid=False)
    )
    assert v["decision"] == "reject"
    assert len(v["reasons"]) == 2


def test_healthy_uptrend_is_a_clean_trade():
    # 'uptrend' (healthy) shares the canonical regime vocabulary with regime.py.
    v = evaluate_candidate(base_candidate(price_regime="uptrend"))
    assert v["decision"] == "trade"


# --- CL-14: own-the-business is a hard gate for covered calls only ---

def test_covered_call_without_ownership_thesis_still_rejects():
    v = evaluate_candidate(base_candidate(structure="covered_call", own_business_6_18mo=False))
    assert v["decision"] == "reject"
    assert any("thesis" in r.lower() for r in v["reasons"])


def test_csp_without_ownership_thesis_is_advisory_not_reject():
    # CL-14: a CSP obligates purchase, not a 6-18mo hold — the operative willingness
    # test is assignment_acceptable, not own_business. So own_business is advisory for
    # CSPs, not a hard reject.
    v = evaluate_candidate(base_candidate(structure="cash_secured_put", own_business_6_18mo=False))
    assert v["decision"] != "reject"
    assert any("covered call" in r.lower() or "operative" in r.lower() for r in v["reasons"])


def test_csp_without_ownership_still_rejects_if_assignment_unacceptable():
    # The CSP willingness test lives in assignment_acceptable; failing it still rejects.
    v = evaluate_candidate(base_candidate(
        structure="cash_secured_put", own_business_6_18mo=False, assignment_acceptable=False))
    assert v["decision"] == "reject"
    assert any("assignment" in r.lower() for r in v["reasons"])


# --- CL-10 / G-010: decline-speed gate replaces the blanket downtrend reject ---

def test_downtrend_crash_speed_is_rejected():
    # 20-day return below -10% = crash speed -> reject regardless of IV.
    v = evaluate_candidate(base_candidate(price_regime="downtrend", return_20d=-0.15, iv_regime="high"))
    assert v["decision"] == "reject"
    assert any("downtrend" in r.lower() for r in v["reasons"])


def test_downtrend_slow_decline_with_positive_vrp_allows_partial_only():
    # Slow decline (>= -10%/20d) + positive VRP (high IV) -> partial-only, not a blanket reject.
    v = evaluate_candidate(base_candidate(price_regime="downtrend", return_20d=-0.06, iv_regime="high"))
    assert v["decision"] == "modify"
    assert v["adjustments"]["coverage_max"] <= 0.4
    assert v["adjustments"]["delta_max"] <= 0.20


def test_downtrend_slow_decline_without_positive_vrp_still_rejects():
    v = evaluate_candidate(base_candidate(price_regime="downtrend", return_20d=-0.06, iv_regime="normal"))
    assert v["decision"] == "reject"


def test_downtrend_without_return_data_blanket_rejects():
    # No 20-day-return input -> keep the conservative blanket reject (current behavior).
    v = evaluate_candidate(base_candidate(price_regime="downtrend"))
    assert v["decision"] == "reject"


# --- FW-1.5: the decline-speed gate is REGIME-INDEPENDENT ---
# The trend classifier needs spot < SMA50 < SMA200 to say "downtrend", so the first
# hard break of an uptrend is still labelled "sideways" while the name collapses.
# Nesting the crash-speed check inside the downtrend branch made it unreachable
# exactly then. Speed of decline is the risk, not the label.

@pytest.mark.parametrize("regime", ["sideways", "uptrend", "strong_uptrend"])
def test_crash_speed_rejects_outside_downtrend(regime):
    v = evaluate_candidate(base_candidate(price_regime=regime, return_20d=-0.15))
    assert v["decision"] == "reject"
    assert any("crash-speed" in r.lower() for r in v["reasons"])
    # It must NOT claim the name is in a downtrend — it isn't.
    assert not any("downtrend" in r.lower() for r in v["reasons"])


@pytest.mark.parametrize("regime", ["sideways", "uptrend", "strong_uptrend"])
@pytest.mark.parametrize("structure", ["cash_secured_put", None])
def test_crash_speed_rejects_outside_downtrend_at_any_iv(regime, structure):
    # High IV (positive VRP) does not buy a crash-speed name a partial write when the
    # structure commits NEW capital (CSP) — or when the structure is unknown, which is
    # never treated as an exemption. (The covered-call carve-out is pinned separately
    # below; before 2026-07-29 this test ran on the default covered_call candidate.)
    v = evaluate_candidate(
        base_candidate(price_regime=regime, return_20d=-0.15, iv_regime="high",
                       structure=structure))
    assert v["decision"] == "reject"


def test_mrvl_2026_07_29_crash_is_rejected_despite_sideways_label():
    # Regression: a real tape — spot 164.87, sma50 238.97, sma200 134.09 ->
    # classified "sideways" because sma50 > sma200; 20-day return -44.57%
    # (297.89 -> 165.12 over 20 sessions). Before the fix this returned "trade".
    v = evaluate_candidate({
        "symbol": "MRVL",
        "structure": "cash_secured_put",
        "own_business_6_18mo": True,
        "event_within_15d": False,
        "event_vol_sale": False,
        "chain_liquid": True,
        "iv_regime": "normal",
        "price_regime": "sideways",
        "return_20d": -0.4457,
        "assignment_acceptable": True,
    })
    assert v["decision"] == "reject"
    assert any("crash-speed" in r.lower() for r in v["reasons"])


@pytest.mark.parametrize("regime", ["sideways", "uptrend", "strong_uptrend"])
def test_non_downtrend_without_return_data_does_not_reject(regime):
    # Absent data is not a crash. Only an actual reading below -10% rejects outside
    # a confirmed downtrend (which keeps its conservative blanket reject).
    v = evaluate_candidate(base_candidate(price_regime=regime))
    assert v["decision"] != "reject"


def test_crash_speed_boundary_is_not_a_reject_outside_downtrend():
    # Exactly -10% over 20 sessions is not below the line -> no crash-speed reject.
    v = evaluate_candidate(base_candidate(price_regime="sideways", return_20d=-0.10))
    assert v["decision"] == "trade"


def test_shallow_decline_outside_downtrend_is_untouched():
    v = evaluate_candidate(base_candidate(price_regime="uptrend", return_20d=-0.04))
    assert v["decision"] == "trade"


# --- FW-1.5: the crash-speed action is STRUCTURE-AWARE ---
# The reading means the same thing for every structure; what it should DO does not.
# A CSP commits NEW capital into a falling knife -> hard reject, unchanged. A covered
# call on stock ALREADY HELD adds no downside (the exposure exists either way) — the
# real objection is capping the rebound, so it gets the framework's existing defensive
# treatment (partial-only + low delta) instead of a veto. No constant is introduced:
# the clamps are the same ones the slow-decline downtrend allowance already uses.

@pytest.mark.parametrize("regime", ["sideways", "uptrend", "strong_uptrend"])
@pytest.mark.parametrize("structure", ["covered_call", "cc"])
def test_crash_speed_covered_call_with_positive_vrp_is_partial_only_not_reject(regime, structure):
    v = evaluate_candidate(base_candidate(
        price_regime=regime, return_20d=-0.15, iv_regime="high", structure=structure))
    assert v["decision"] == "modify"
    assert v["adjustments"]["coverage_max"] <= 0.4
    assert v["adjustments"]["delta_max"] <= 0.20
    # The reason must name the crash-speed decline AND the rebound-capping rationale,
    # and must not claim a downtrend it cannot see.
    joined = " ".join(v["reasons"]).lower()
    assert "crash-speed" in joined
    assert "rebound" in joined
    assert "downtrend" not in joined


def test_crash_speed_covered_call_reason_states_the_already_held_scope():
    v = evaluate_candidate(base_candidate(
        price_regime="sideways", return_20d=-0.15, iv_regime="high"))
    joined = " ".join(v["reasons"]).lower()
    assert "already held" in joined


@pytest.mark.parametrize("iv", ["normal", "low"])
def test_crash_speed_covered_call_without_positive_vrp_still_rejects(iv):
    # Thin premium plus a capped rebound is the worst of both — mirrors how the
    # slow-decline path treats a non-high-IV downtrend.
    v = evaluate_candidate(base_candidate(
        price_regime="sideways", return_20d=-0.15, iv_regime=iv, structure="covered_call"))
    assert v["decision"] == "reject"
    assert any("crash-speed" in r.lower() for r in v["reasons"])
    assert not any("downtrend" in r.lower() for r in v["reasons"])


def test_crash_speed_csp_with_positive_vrp_still_rejects():
    # B-012 regression: a CSP commits new capital, so positive VRP buys it nothing.
    v = evaluate_candidate(base_candidate(
        price_regime="sideways", return_20d=-0.15, iv_regime="high",
        structure="cash_secured_put"))
    assert v["decision"] == "reject"


@pytest.mark.parametrize("structure", [None, "", "iron_condor", "pmcc"])
def test_crash_speed_without_a_known_covered_call_structure_still_rejects(structure):
    # Missing/unknown structure must fall through to the reject path — absent data is
    # not an exemption. PMCC's short call is written against a LEAP, not held stock.
    v = evaluate_candidate(base_candidate(
        price_regime="sideways", return_20d=-0.15, iv_regime="high", structure=structure))
    assert v["decision"] == "reject"


def test_crash_speed_covered_call_inside_a_confirmed_downtrend_still_rejects():
    # The downtrend branch is untouched by the structure split: there the standing
    # instruction is still reduce/hedge the long before writing for income.
    v = evaluate_candidate(base_candidate(
        price_regime="downtrend", return_20d=-0.15, iv_regime="high",
        structure="covered_call"))
    assert v["decision"] == "reject"


def test_nvda_style_held_long_crash_speed_covered_call_is_a_partial_only_modify():
    # Real-data regression: a held large-cap long, classified "sideways" (sma50 still
    # above sma200), down 30% over 20 sessions, elevated post-crash IV. Before this
    # build the crash-speed gate hard-rejected the one structure that pays in a
    # drawdown; now it is a defensive partial-only write.
    v = evaluate_candidate({
        "symbol": "NVDA",
        "structure": "covered_call",
        "own_business_6_18mo": True,
        "event_within_15d": False,
        "event_vol_sale": False,
        "chain_liquid": True,
        "iv_regime": "high",
        "price_regime": "sideways",
        "return_20d": -0.30,
        "assignment_acceptable": True,
    })
    assert v["decision"] == "modify"
    assert v["adjustments"]["coverage_max"] == 0.4
    assert v["adjustments"]["delta_max"] == 0.20
    assert any("crash-speed" in r.lower() for r in v["reasons"])


def test_unknown_price_regime_raises():
    with pytest.raises(ValueError):
        evaluate_candidate(base_candidate(price_regime="melt_up"))


def test_unknown_iv_regime_raises():
    with pytest.raises(ValueError):
        evaluate_candidate(base_candidate(iv_regime="elevated"))


# --- FW-1.4 low VRP = size-down, not no-write (RESEARCH §4p, 2026-09-04) -----

def test_low_iv_is_a_size_down_sizing_input_not_a_no_write_rule():
    # New spec (v2.10): the low-IV adjustment names sizing, never "light or none".
    v = evaluate_candidate(base_candidate(iv_regime="low"))
    assert v["decision"] == "modify"                       # still a modify, never a reject
    assert v["adjustments"]["favor_stock_or_leap"] is True
    assert v["adjustments"]["overwrite"] == "size_down"
    joined = " ".join(v["reasons"]).lower()
    assert "light or none" not in joined
    assert "12-month" in joined                            # the RV basis is named
    assert "size down" in joined and "lighter delta" in joined
    assert "not a no-write" in joined                      # explicitly not a timing rule
    assert "4p" in joined                                  # cites RESEARCH §4p


# --- structure matching is by explicit alias, not substring (phase 1) ----------
# Audit 2026-11-24: `"put" in structure` made a put CREDIT SPREAD, a LONG put and
# a protective put all read as cash-secured puts — so each got the CSP-only
# own-the-business waiver and the CSP "prefer wait" advice.

import hashlib  # noqa: E402
import itertools  # noqa: E402
import json  # noqa: E402

_CANONICAL = ("covered_call", "cc", "cash_secured_put", "csp")


def _verdict_grid():
    rows = []
    for structure, regime, iv, own, r20, ivp in itertools.product(
            _CANONICAL, ("strong_uptrend", "uptrend", "sideways", "downtrend"),
            ("low", "normal", "high"), (True, False), (None, -0.05, -0.15), (None, 20)):
        over = {"structure": structure, "price_regime": regime, "iv_regime": iv,
                "own_business_6_18mo": own}
        if r20 is not None:
            over["return_20d"] = r20
        if ivp is not None:
            over["iv_percentile"] = ivp
        v = evaluate_candidate(base_candidate(**over))
        rows.append([structure, regime, iv, own, r20, ivp, v["decision"], v["adjustments"]])
    return rows


def test_canonical_structure_verdicts_are_pinned():
    # PIN, captured from the code BEFORE the alias change: every decision and
    # adjustment for the four canonical spellings across 576 gate combinations.
    # The alias change must not move one of them. (Reason TEXT is not pinned
    # here — the uptrend pass message is deliberately corrected below.)
    rows = _verdict_grid()
    assert len(rows) == 576
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    assert digest == "ed4333b1c0637788487757109d39548297bbf4a968190340fd8db268f9631283"


@pytest.mark.parametrize("structure", ["cash_secured_put", "csp", "CSP", "cash-secured put",
                                       "Cash Secured Put", "short_put", "short-put"])
def test_csp_spellings_keep_the_csp_branch(structure):
    waived = evaluate_candidate(base_candidate(structure=structure, own_business_6_18mo=False))
    assert waived["decision"] == "modify"
    assert any("advisory only for a CSP" in r for r in waived["reasons"])
    thin = evaluate_candidate(base_candidate(structure=structure, iv_percentile=20))
    assert thin["adjustments"]["iv_action"] == "prefer_wait"
    crash = evaluate_candidate(base_candidate(structure=structure, return_20d=-0.15,
                                              iv_regime="high"))
    assert crash["decision"] == "reject"


@pytest.mark.parametrize("structure", ["covered_call", "cc", "covered-call", "covered call",
                                       "CoveredCall"])
def test_covered_call_spellings_keep_the_covered_call_branch(structure):
    assert evaluate_candidate(base_candidate(
        structure=structure, own_business_6_18mo=False))["decision"] == "reject"
    thin = evaluate_candidate(base_candidate(structure=structure, iv_percentile=20))
    assert thin["adjustments"]["iv_action"] == "size_down"
    crash = evaluate_candidate(base_candidate(structure=structure, return_20d=-0.15,
                                              iv_regime="high"))
    assert crash["decision"] == "modify" and crash["adjustments"]["coverage_max"] == 0.4


@pytest.mark.parametrize("structure", ["put_credit_spread", "long_put", "put_debit_spread",
                                       "protective_put", "bull_put_spread", "put_long"])
def test_other_put_structures_are_not_cash_secured_puts(structure):
    # No CSP own-the-business waiver ...
    v = evaluate_candidate(base_candidate(structure=structure, own_business_6_18mo=False))
    assert v["decision"] == "reject"
    assert not any("CSP" in r for r in v["reasons"])
    # ... and no CSP "prefer wait" advice: an unrecognised structure keeps the
    # documented fall-through (QF-025), it is not relabelled a CSP.
    thin = evaluate_candidate(base_candidate(structure=structure, iv_percentile=20))
    assert thin["adjustments"]["iv_action"] == "size_down"
    assert not any("CSP" in r for r in thin["reasons"])


def test_pass_message_names_the_actual_regime():
    up = evaluate_candidate(base_candidate(price_regime="uptrend"))
    assert up["decision"] == "trade"
    assert "Sideways" not in up["reasons"][0] and "Uptrend" in up["reasons"][0]
    side = evaluate_candidate(base_candidate(price_regime="sideways"))
    assert side["reasons"] == ["Sideways/normal regime, all gates pass - standard overwrite"]


def test_buy_write_is_not_given_the_already_held_carve_out():
    # OPEN OWNER DECISION, pinned as it stands: a buy-write BUYS the stock, and
    # FW-1.5 says new capital into a crash-speed decline is a hard reject — the
    # covered-call carve-out is for stock ALREADY HELD. Adding "buy-write" to the
    # covered-call aliases would flip this verdict to a partial write.
    for structure in ("buy-write", "buy_write", "buywrite"):
        v = evaluate_candidate(base_candidate(structure=structure, return_20d=-0.15,
                                              iv_regime="high"))
        assert v["decision"] == "reject"
