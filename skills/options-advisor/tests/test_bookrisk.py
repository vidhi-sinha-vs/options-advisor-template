"""Tests for book-level risk checks (scripts/bookrisk.py).

Covers the six B-008 additions: roll-path feasibility, assignment-cash capacity,
loss-side review, correlated-cluster exposure, book stress, and bear-sleeve
accounting.

Every threshold in bookrisk is a caller-supplied USER PARAMETER. These tests
assert that omitting a parameter yields a REPORT (never an invented verdict) —
that property is the point of the module, so it is tested directly.
"""
import pytest

from bookrisk import (
    assignment_cash_check,
    bear_sleeve,
    check_cluster_caps,
    cluster_exposure,
    loss_side_review,
    roll_path_feasibility,
    stress_book,
)


def opt(sym, qty, type_, side, strike, expiration="2026-08-21", **extra):
    o = {"type": type_, "strike": strike, "expiration": expiration, "side": side}
    o.update(extra)
    return {"broker": "robinhood", "symbol": sym, "instrument": "option",
            "quantity": qty, "as_of": "2026-07-28", "option": o}


def eq(sym, qty):
    return {"broker": "robinhood", "symbol": sym, "instrument": "equity",
            "quantity": qty, "as_of": "2026-07-28"}


# --------------------------------------------------------- FW-8.1 roll path

def test_roll_path_flags_one_way_door_when_no_later_expiry_is_clean():
    """The one-way-door case: 8/7 is the last expiry before an 8/12 print."""
    r = roll_path_feasibility("2026-08-07", "2026-08-12",
                              ["2026-08-14", "2026-08-21", "2026-08-28"])
    assert r["has_clean_path"] is False
    assert r["one_way_door"] is True
    assert r["clean"] == []
    assert len(r["blocked"]) == 3
    assert all("2026-08-12" in b["reason"] for b in r["blocked"])


def test_roll_path_finds_clean_expiries_when_event_is_far_out():
    r = roll_path_feasibility("2026-08-07", "2026-09-04",
                              ["2026-08-14", "2026-08-21", "2026-09-18"])
    assert r["has_clean_path"] is True
    assert r["one_way_door"] is False
    assert r["clean"] == ["2026-08-14", "2026-08-21"]


def test_roll_path_with_unknown_event_reports_unavailable_not_clean():
    """No event date is NOT the same as a clean path — never assume no event."""
    r = roll_path_feasibility("2026-08-07", None, ["2026-08-14"])
    assert r["has_clean_path"] is None
    assert r["one_way_door"] is None
    assert "unconfirmed" in r["note"].lower()


def test_roll_path_expiry_on_the_event_day_is_blocked():
    """Same-day is not clean — an AMC print lands after the close."""
    r = roll_path_feasibility("2026-08-07", "2026-08-12", ["2026-08-12"])
    assert r["clean"] == []


# ------------------------------------------------- FW-8.2 assignment capacity

def test_assignment_cash_check_uses_gross_not_net_obligation():
    """The pin-risk case: short leg can assign while the long leg expires."""
    positions = [opt("UPS", -2, "put", "short", 255.0, "2026-07-31"),
                 opt("UPS", 2, "put", "long", 250.0, "2026-07-31")]
    r = assignment_cash_check(positions, available_cash=22000.0)
    assert r["gross_obligation"] == pytest.approx(51000.0)
    assert r["shortfall"] == pytest.approx(51000.0 - 22000.0)
    assert r["covered"] is False
    assert any(w["symbol"] == "UPS" for w in r["warnings"])


def test_assignment_headline_is_worst_single_expiry_not_the_book_sum():
    """Different expiries cannot be delivered on the same day — summing cries wolf."""
    positions = [opt("UPS", -2, "put", "short", 255.0, "2026-07-31"),
                 opt("ADP", -1, "put", "short", 275.0, "2026-08-07"),
                 opt("HON", -1, "put", "short", 185.0, "2026-08-21")]
    r = assignment_cash_check(positions, available_cash=60000.0)
    assert r["gross_obligation"] == pytest.approx(51000.0 + 27500.0 + 18500.0)
    assert r["worst_expiration"] == "2026-07-31"
    assert r["worst_expiration_obligation"] == pytest.approx(51000.0)
    # the cash covers the worst single day even though it is under the book sum
    assert r["covered"] is True
    assert r["warnings"] == []


def test_short_put_assignment_notional_excludes_leaps_and_calls():
    from bookrisk import short_put_assignment_notional
    positions = [opt("ADP", -1, "put", "short", 275.0),
                 opt("HON", -1, "put", "short", 185.0),
                 opt("TXN", 1, "call", "long", 750.0)]      # LEAP: not an obligation
    assert short_put_assignment_notional(positions) == {"ADP": 27500.0, "HON": 18500.0}


def test_assignment_cash_check_passes_when_cash_covers():
    r = assignment_cash_check([opt("HON", -1, "put", "short", 185.0)],
                              available_cash=20000.0)
    assert r["gross_obligation"] == pytest.approx(18500.0)
    assert r["covered"] is True
    assert r["warnings"] == []


def test_assignment_cash_check_ignores_calls_and_closed_positions():
    positions = [opt("TXN", -1, "call", "short", 1250.0),
                 opt("ABBV", 0, "put", "short", 240.0)]
    r = assignment_cash_check(positions, available_cash=0.0)
    assert r["gross_obligation"] == 0.0
    assert r["covered"] is True


# ------------------------------------------------------ FW-8.3 loss-side review

def test_loss_side_review_computes_loss_as_multiple_of_credit():
    r = loss_side_review(credit=11.28, mark=44.05, contracts=1)
    assert r["open_pl"] == pytest.approx(-3277.0)
    assert r["loss_multiple"] == pytest.approx((44.05 - 11.28) / 11.28)


def test_loss_side_review_without_trigger_reports_but_does_not_verdict():
    r = loss_side_review(credit=11.28, mark=44.05)
    assert r["triggered"] is None
    assert "no trigger_multiple" in r["note"]


def test_loss_side_review_fires_when_trigger_supplied_and_breached():
    r = loss_side_review(credit=1.15, mark=3.00, contracts=2, trigger_multiple=1.5)
    assert r["triggered"] is True
    assert r["mark_multiple"] == pytest.approx(3.00 / 1.15)
    assert r["loss_multiple"] == pytest.approx((3.00 - 1.15) / 1.15)


def test_loss_side_review_trigger_is_mark_over_credit_her_convention():
    # QF-030: a short-put case — a written line "1.5x = mark 7.50" on a 5.00
    # credit fired at mark 8.98 (1.80x mark/credit) while loss/credit read 0.80x.
    r = loss_side_review(credit=5.00, mark=8.98, contracts=1, trigger_multiple=1.5)
    assert r["triggered"] is True
    assert r["mark_multiple"] == pytest.approx(1.796)
    assert r["loss_multiple"] == pytest.approx(0.796)


def test_loss_side_review_not_triggered_on_a_winner():
    r = loss_side_review(credit=1.15, mark=0.87, contracts=2, trigger_multiple=1.5)
    assert r["triggered"] is False
    assert r["open_pl"] > 0


# ------------------------------------------------- FW-8.4 correlated clusters

def test_cluster_exposure_groups_symbols_and_leaves_unmapped_visible():
    summary = {"by_symbol": {"ADP": 27500.0, "HON": 19000.0, "GLD": 10000.0},
               "total_exposure": 56500.0}
    clusters = {"ai-hardware": ["ADP", "HON", "TXN"]}
    r = cluster_exposure(summary, clusters)
    assert r["by_cluster"]["ai-hardware"] == pytest.approx(46500.0)
    assert r["unmapped"] == {"GLD": 10000.0}


def test_check_cluster_caps_warns_over_cap_against_account_value():
    exposure = {"by_cluster": {"ai-hardware": 46500.0}, "unmapped": {}}
    w = check_cluster_caps(exposure, account_value=200000.0, cap_pct=0.20)
    assert len(w) == 1
    assert w[0]["cluster"] == "ai-hardware"
    assert w[0]["pct"] == pytest.approx(46500.0 / 200000.0)


def test_check_cluster_caps_without_cap_returns_no_warnings():
    """No cap set => report only. The module never invents a cap."""
    exposure = {"by_cluster": {"ai-hardware": 46500.0}, "unmapped": {}}
    assert check_cluster_caps(exposure, account_value=200000.0, cap_pct=None) == []


# --------------------------------------------------------- FW-8.5 book stress

def test_stress_book_shocks_equity_linearly():
    r = stress_book([eq("TSLA", 100)], {"TSLA": 302.39}, {"TSLA": -0.15})
    assert r["total_change"] == pytest.approx(100 * 302.39 * -0.15)
    assert r["skipped"] == []


def test_stress_book_uses_stored_delta_for_options_and_never_guesses():
    with_delta = opt("TXN", 1, "call", "long", 750.0, "2028-06-16", delta=0.7615)
    without = opt("CSCO", 1, "call", "long", 150.0, "2028-01-21")
    r = stress_book([with_delta, without], {"TXN": 804.01, "CSCO": 194.44},
                    {"TXN": -0.15, "CSCO": -0.15})
    assert r["total_change"] == pytest.approx(0.7615 * 100 * 804.01 * -0.15)
    assert len(r["skipped"]) == 1
    assert r["skipped"][0]["symbol"] == "CSCO"
    assert "delta" in r["skipped"][0]["reason"]


def test_stress_book_short_put_loses_on_a_down_shock():
    p = opt("ADP", -1, "put", "short", 275.0, "2026-08-07", delta=-0.7537)
    r = stress_book([p], {"ADP": 238.45}, {"ADP": -0.15})
    assert r["total_change"] < 0


# ------------------------------------------------------- FW-8.6 bear sleeve

def test_bear_sleeve_identifies_long_puts_and_uncovered_short_calls():
    positions = [
        opt("SPY", 1, "put", "long", 600.0),                 # bear
        opt("TXN", -1, "call", "short", 1250.0),              # covered by the LEAP below
        opt("TXN", 1, "call", "long", 750.0, "2028-06-16"),   # the cover
        opt("XYZ", -1, "call", "short", 100.0),              # UNCOVERED -> undefined risk
    ]
    r = bear_sleeve(positions, account_value=200000.0)
    syms = {p["symbol"] for p in r["positions"]}
    assert "SPY" in syms and "XYZ" in syms
    assert "TXN" not in syms          # overwrite against a held long is not a bear position
    assert any(w["kind"] == "undefined_risk" for w in r["warnings"])


def test_bear_sleeve_max_loss_pairs_a_defined_risk_debit_spread():
    positions = [opt("UPS", 1, "put", "long", 250.0, "2026-09-18", cost_basis=None),
                 opt("UPS", -1, "put", "short", 240.0, "2026-09-18")]
    r = bear_sleeve(positions, account_value=200000.0)
    assert r["defined_risk"] is True
    assert r["max_loss"] == pytest.approx(1000.0)   # 10-wide x 100

def test_bear_sleeve_without_caps_reports_only():
    r = bear_sleeve([opt("SPY", 1, "put", "long", 600.0)], account_value=200000.0)
    assert r["within_caps"] is None
    assert "no cap" in r["note"].lower()


def test_bear_sleeve_flags_breach_when_caps_supplied():
    positions = [opt("SPY", 1, "put", "long", 600.0),
                 opt("SPY", -1, "put", "short", 500.0)]
    r = bear_sleeve(positions, account_value=100000.0,
                    max_loss_cap_pct=0.03, single_cap_pct=0.01)
    assert r["max_loss"] == pytest.approx(10000.0)
    assert r["within_caps"] is False


def test_bear_sleeve_empty_book_is_clean():
    r = bear_sleeve([], account_value=200000.0, max_loss_cap_pct=0.03)
    assert r["positions"] == []
    assert r["max_loss"] == 0.0
    assert r["within_caps"] is True


def test_bear_sleeve_excludes_the_protective_leg_of_a_credit_spread():
    """A long put UNDER a short put is an income-trade hedge."""
    positions = [opt("UPS", -2, "put", "short", 255.0, "2026-07-31"),
                 opt("UPS", 2, "put", "long", 250.0, "2026-07-31")]
    r = bear_sleeve(positions, account_value=200000.0)
    assert r["positions"] == []
    assert r["max_loss"] == 0.0


def test_bear_sleeve_still_counts_a_debit_spread_as_bearish():
    """Long strike ABOVE short strike = a debit spread = a real directional bet."""
    positions = [opt("SPY", 1, "put", "long", 600.0, "2026-09-18"),
                 opt("SPY", -1, "put", "short", 580.0, "2026-09-18")]
    r = bear_sleeve(positions, account_value=200000.0)
    assert len(r["positions"]) == 2
    assert r["max_loss"] == pytest.approx(2000.0)


# ------------------------------------------------------- memory-driven params

def test_parse_book_risk_params_reads_clusters_and_percentages():
    from bookrisk import parse_book_risk_params
    body = ("cluster_ai_hardware: ADP, HON, TXN\n"
            "cluster_metals: GLD, SLV\n"
            "cluster_shortput_cap_pct: 25\n"
            "cluster_leap_cap_pct: 35\n"
            "loss_trigger_multiple: 1.5\n"
            "bear_total_max_loss_pct: 3\n"
            "bear_single_max_loss_pct: 1\n"
            "bear_defined_risk_only: true\n")
    r = parse_book_risk_params(body)
    assert r["clusters"]["ai-hardware"] == ["ADP", "HON", "TXN"]
    assert r["clusters"]["metals"] == ["GLD", "SLV"]
    assert r["cluster_shortput_cap_pct"] == pytest.approx(0.25)
    assert r["cluster_leap_cap_pct"] == pytest.approx(0.35)
    assert r["loss_trigger_multiple"] == pytest.approx(1.5)
    assert r["bear_total_max_loss_pct"] == pytest.approx(0.03)
    assert r["bear_defined_risk_only"] is True


def test_parse_book_risk_params_rejects_prose_like_the_csp_lens_outage():
    """Prose in csp-lens-params silently disabled that lens for four days."""
    from bookrisk import parse_book_risk_params
    with pytest.raises(ValueError, match="not a 'key: value' line"):
        parse_book_risk_params("cluster_metals: GLD\nThis paragraph breaks the parser.\n")


def test_parse_book_risk_params_rejects_unknown_key():
    from bookrisk import parse_book_risk_params
    with pytest.raises(ValueError, match="unknown key"):
        parse_book_risk_params("bear_total_max_lost_pct: 3\n")


def test_parse_book_risk_params_omitted_values_are_none_not_zero():
    from bookrisk import parse_book_risk_params
    r = parse_book_risk_params("cluster_ai_hardware: TXN\n")
    assert r["cluster_shortput_cap_pct"] is None
    assert r["loss_trigger_multiple"] is None
    assert r["bear_defined_risk_only"] is False


def test_leap_mark_by_symbol_sums_long_calls_only():
    from bookrisk import leap_mark_by_symbol
    positions = [dict(opt("TXN", 1, "call", "long", 750.0), mark=38800.0),
                 dict(opt("AVGO", 1, "call", "long", 260.0), mark=16018.0),
                 dict(opt("HON", -1, "put", "short", 185.0), mark=2095.0)]
    assert leap_mark_by_symbol(positions) == {"TXN": 38800.0, "AVGO": 16018.0}


# ------------------------------- bear sleeve venue + turnover

def test_parse_reads_bear_venue_and_turnover_budget():
    from bookrisk import parse_book_risk_params
    r = parse_book_risk_params("bear_venue: robinhood\nbear_max_round_trips_per_year: 6\n")
    assert r["bear_venue"] == "robinhood"
    assert r["bear_max_round_trips_per_year"] == 6


def test_bear_turnover_counts_round_trips_and_flags_the_budget():
    from bookrisk import bear_turnover_check
    trades = [{"symbol": "CSCO", "action": "buy_to_open", "timestamp": "2026-02-01T10:00:00"},
              {"symbol": "CSCO", "action": "sell_to_close", "timestamp": "2026-03-01T10:00:00"},
              {"symbol": "AMD", "action": "buy_to_open", "timestamp": "2026-04-01T10:00:00"},
              {"symbol": "AMD", "action": "sell_to_close", "timestamp": "2026-05-01T10:00:00"}]
    r = bear_turnover_check(trades, year=2026, limit=6)
    assert r["round_trips"] == 2
    assert r["remaining"] == 4
    assert r["over_budget"] is False


def test_bear_turnover_flags_when_budget_is_spent():
    from bookrisk import bear_turnover_check
    trades = [{"symbol": "X", "action": "sell_to_close", "timestamp": f"2026-0{m}-01T10:00:00"}
              for m in range(1, 8)]
    r = bear_turnover_check(trades, year=2026, limit=6)
    assert r["round_trips"] == 7
    assert r["over_budget"] is True
    assert r["remaining"] == 0


def test_bear_turnover_without_limit_reports_only():
    from bookrisk import bear_turnover_check
    r = bear_turnover_check([], year=2026, limit=None)
    assert r["over_budget"] is None
    assert "no limit" in r["note"].lower()


def test_stress_book_uses_signed_contracts_not_raw_quantity():
    """B-019: a positive-quantity short call must stress as SHORT.

    `stress_book` multiplied by the raw signed quantity, so the canonical
    record (qty=+5, side="short") stressed as if it were
    LONG 5 calls — a wrong number in a live book-risk report, and the reason
    the two-convention drift had to be fixed at the store rather than patched
    per consumer.
    """
    short_pos = {"symbol": "AAA", "broker": "b", "instrument": "option",
                 "quantity": 5, "as_of": "2026-07-30",
                 "option": {"side": "short", "type": "call", "strike": 210.0,
                            "expiration": "2026-08-21", "delta": 0.20}}
    out = stress_book([short_pos], {"AAA": 100.0}, {"AAA": 0.10})
    # short calls LOSE when the underlying rises
    assert out["total_change"] < 0
    assert out["total_change"] == pytest.approx(5 * -1 * 0.20 * 100 * 100.0 * 0.10)


# ------------------------- FW-5.7 held-LEAP appreciation check

def test_leap_harvest_flags_held_long_call_at_or_above_threshold():
    """Boundary is >= at her 0.92 (raised from an earlier 0.90
    to clear the QF-019 entry-search ceiling). A delta of 0.9228 still
    flags — the state that sat unprompted pre-FW-5.7."""
    from bookrisk import leap_harvest_check
    positions = [opt("TXN", 1, "call", "long", 750.0, "2028-06-16", delta=0.9228),
                 opt("AVGO", 1, "call", "long", 260.0, "2027-06-18", delta=0.92)]
    r = leap_harvest_check(positions)
    assert r["threshold"] == pytest.approx(0.92)
    flagged = {e["symbol"]: e for e in r["flagged"]}
    assert set(flagged) == {"TXN", "AVGO"}
    assert flagged["TXN"]["delta"] == pytest.approx(0.9228)
    assert flagged["AVGO"]["delta"] == pytest.approx(0.92)   # exactly at -> flags


def test_leap_harvest_does_not_flag_below_threshold():
    from bookrisk import leap_harvest_check
    r = leap_harvest_check([opt("CSCO", 1, "call", "long", 150.0, "2028-01-21",
                                delta=0.8357)])
    assert r["flagged"] == []
    (w,) = r["watch"]
    assert w["symbol"] == "CSCO"


def test_leap_harvest_entry_ceiling_delta_090_is_watch_not_flag():
    """The QF-019 adjacency fix: an extended-band entry filled exactly at the
    0.90 search ceiling starts BELOW her 0.92 harvest line — watch, never a
    day-one harvest prompt."""
    from bookrisk import leap_harvest_check
    r = leap_harvest_check([opt("SPCX", 1, "call", "long", 60.0, "2028-06-16",
                                delta=0.90)])
    assert r["flagged"] == []
    (w,) = r["watch"]
    assert w["symbol"] == "SPCX" and w["delta"] == pytest.approx(0.90)


def test_leap_harvest_missing_delta_is_unavailable_with_reason_never_guessed():
    from bookrisk import leap_harvest_check
    r = leap_harvest_check([opt("AMD", 1, "call", "long", 120.0, "2027-12-17")])
    assert r["flagged"] == []
    assert r["watch"] == []
    (u,) = r["unavailable"]
    assert u["symbol"] == "AMD"
    assert "delta" in u["reason"]
    assert "guess" in u["reason"] or "re-mark" in u["reason"]


def test_leap_harvest_ignores_short_calls_puts_equity_and_closed():
    from bookrisk import leap_harvest_check
    positions = [
        opt("TXN", -1, "call", "short", 1250.0, delta=0.95),   # short call: FW-5.5/8.x turf
        opt("SPY", 1, "put", "long", 600.0, delta=-0.95),     # long put: bear sleeve
        eq("TSLA", 100),                                      # equity: no delta band
        opt("ABBV", 0, "call", "long", 240.0, delta=0.95),    # closed
    ]
    r = leap_harvest_check(positions)
    assert r["flagged"] == [] and r["watch"] == [] and r["unavailable"] == []


def test_leap_harvest_ignores_canonical_positive_qty_short_call():
    """B-019: side, not sign — a qty=+5 side='short' call is SHORT and out of scope."""
    from bookrisk import leap_harvest_check
    p = {"symbol": "AAA", "broker": "b", "instrument": "option", "quantity": 5,
         "as_of": "2026-08-10",
         "option": {"side": "short", "type": "call", "strike": 210.0,
                    "expiration": "2026-08-21", "delta": 0.95}}
    r = leap_harvest_check([p])
    assert r["flagged"] == [] and r["watch"] == [] and r["unavailable"] == []


def test_leap_harvest_threshold_is_a_parameter():
    from bookrisk import leap_harvest_check
    positions = [opt("TXN", 1, "call", "long", 750.0, "2028-06-16", delta=0.92)]
    r = leap_harvest_check(positions, threshold=0.95)
    assert r["flagged"] == []
    assert r["threshold"] == pytest.approx(0.95)
    (w,) = r["watch"]
    assert w["symbol"] == "TXN"


def test_leap_harvest_conversation_covers_the_four_required_elements():
    """FW-5.7: re-gate (B-007 vol-only extrinsic + delta band), sleeve caps,
    tax advisory, optmath-at-decision-time roll economics."""
    import json
    from bookrisk import leap_harvest_check
    r = leap_harvest_check([opt("TXN", 1, "call", "long", 750.0, "2028-06-16",
                                delta=0.93)])
    text = json.dumps(r)
    assert "12%" in text and "extrinsic" in text            # (i) B-007 re-gate
    assert "0.75" in text and "0.85" in text                # (i) re-entry delta band
    assert "sleeve" in text.lower()                          # (ii) cap recheck
    assert "tax" in text.lower() and "consult tax guidance" in text  # (iii) advisory only
    assert "optmath" in text                                 # (iv) compute, never assert


def test_leap_harvest_output_never_uses_order_language():
    """Report-only: whatever the state, no output string may read as an order.
    Mirrors the recovery_watch banned-words test."""
    import json
    import re as _re
    from bookrisk import leap_harvest_check
    for delta in (0.95, 0.85, None):
        r = leap_harvest_check([opt("TXN", 1, "call", "long", 750.0, "2028-06-16",
                                    delta=delta)])
        text = json.dumps(r)
        for banned in (r"\bsell now\b", r"\bbuy now\b", r"\broll now\b",
                       r"\btrim now\b", r"\bexecute\b", r"\bplace\b",
                       r"\bgreen ?light\b", r"\bgo\b"):
            assert not _re.search(banned, text, _re.IGNORECASE), \
                f"banned order language {banned!r} in leap_harvest_check output"


def test_stress_book_agrees_across_both_conventions():
    base = {"symbol": "AAA", "broker": "b", "instrument": "option", "as_of": "2026-07-30",
            "option": {"type": "call", "strike": 210.0, "expiration": "2026-08-21",
                       "delta": 0.20}}
    canonical = dict(base, quantity=5, option=dict(base["option"], side="short"))
    legacy = dict(base, quantity=-5, option=dict(base["option"], side="short"))
    a = stress_book([canonical], {"AAA": 100.0}, {"AAA": 0.10})["total_change"]
    b = stress_book([legacy], {"AAA": 100.0}, {"AAA": 0.10})["total_change"]
    assert a == pytest.approx(b)


# ------------------------- FW-8.6 bear sleeve: phase 1 (audit 2026-11-24)
# (a) single_cap_pct was accepted and echoed back but never compared to anything.
# (b) a cap set with no account value read within_caps=True (or crashed on None).
# (c) "covered" was symbol-level: one long call or one round lot of shares anywhere
#     covered every short call on the symbol, at any broker, in any quantity.

def test_bear_sleeve_enforces_the_single_position_cap_and_names_the_symbol():
    positions = [opt("SPY", 1, "put", "long", 600.0, "2026-09-18"),
                 opt("SPY", -1, "put", "short", 590.0, "2026-09-18"),     # $1,000
                 opt("QQQ", 1, "put", "long", 500.0, "2026-09-18"),
                 opt("QQQ", -1, "put", "short", 470.0, "2026-09-18")]     # $3,000
    r = bear_sleeve(positions, account_value=100000.0,
                    max_loss_cap_pct=0.05, single_cap_pct=0.02)           # $5,000 / $2,000
    assert r["max_loss"] == pytest.approx(4000.0)        # inside the sleeve cap
    assert r["within_caps"] is False                      # QQQ alone is over the single cap
    single = [w for w in r["warnings"] if w["kind"] == "single_cap"]
    assert [w["symbol"] for w in single] == ["QQQ"]
    assert "QQQ" in single[0]["message"] and "3,000" in single[0]["message"]


def test_bear_sleeve_single_cap_alone_is_a_verdict_and_passes_when_inside():
    positions = [opt("SPY", 1, "put", "long", 600.0, "2026-09-18"),
                 opt("SPY", -1, "put", "short", 590.0, "2026-09-18")]
    r = bear_sleeve(positions, account_value=100000.0, single_cap_pct=0.02)
    assert r["within_caps"] is True
    assert not [w for w in r["warnings"] if w["kind"] == "single_cap"]
    lone = opt("SPY", 1, "put", "long", 600.0)
    lone["cost_basis"] = 2500.0
    over = bear_sleeve([lone], account_value=100000.0, single_cap_pct=0.02)
    assert over["defined_risk"] is True
    assert over["within_caps"] is False                   # a lone long put is a position too
    assert [w["symbol"] for w in over["warnings"] if w["kind"] == "single_cap"] == ["SPY"]


@pytest.mark.parametrize("account_value", [None, 0, 0.0])
def test_bear_sleeve_cap_with_no_account_value_is_unevaluable_not_passed(account_value):
    positions = [opt("SPY", 1, "put", "long", 600.0, "2026-09-18"),
                 opt("SPY", -1, "put", "short", 500.0, "2026-09-18")]
    r = bear_sleeve(positions, account_value=account_value,
                    max_loss_cap_pct=0.03, single_cap_pct=0.01)
    assert r["within_caps"] is None
    assert "account value" in r["note"].lower()
    assert r["max_loss"] == pytest.approx(10000.0)        # the arithmetic is still reported


def test_bear_sleeve_undefined_risk_still_fails_with_no_account_value():
    # An unbounded loss is over any cap; no account value is needed to know it.
    r = bear_sleeve([opt("XYZ", -1, "call", "short", 100.0)], account_value=None,
                    max_loss_cap_pct=0.03)
    assert r["within_caps"] is False


def _undefined(r):
    return [w for w in r["warnings"] if w["kind"] == "undefined_risk"]


def test_bear_sleeve_100_shares_cover_exactly_one_short_call():
    positions = [eq("XYZ", 100), opt("XYZ", -2, "call", "short", 100.0)]
    r = bear_sleeve(positions, account_value=200000.0)
    (w,) = _undefined(r)
    assert w["symbol"] == "XYZ" and "1 of 2" in w["message"]
    assert r["defined_risk"] is False
    covered = bear_sleeve([eq("XYZ", 200), opt("XYZ", -2, "call", "short", 100.0)],
                          account_value=200000.0)
    assert _undefined(covered) == [] and covered["positions"] == []


def test_bear_sleeve_two_50_share_lots_make_one_covering_100():
    positions = [eq("XYZ", 50), eq("XYZ", 50), opt("XYZ", -1, "call", "short", 100.0)]
    assert _undefined(bear_sleeve(positions, account_value=200000.0)) == []


def test_bear_sleeve_one_long_call_covers_one_short_call_not_all_of_them():
    positions = [opt("TXN", 1, "call", "long", 750.0, "2028-06-16"),
                 opt("TXN", -1, "call", "short", 1250.0, "2026-08-21"),
                 opt("TXN", -1, "call", "short", 1300.0, "2026-09-18")]
    r = bear_sleeve(positions, account_value=200000.0)
    assert len(_undefined(r)) == 1
    assert len(r["positions"]) == 1


def test_bear_sleeve_a_long_call_that_expires_first_covers_nothing():
    positions = [opt("TXN", 1, "call", "long", 750.0, "2026-08-21"),
                 opt("TXN", -1, "call", "short", 1250.0, "2026-09-18")]   # outlives its "cover"
    r = bear_sleeve(positions, account_value=200000.0)
    assert [w["symbol"] for w in _undefined(r)] == ["TXN"]
    same_day = [opt("TXN", 1, "call", "long", 750.0, "2026-09-18"),
                opt("TXN", -1, "call", "short", 1250.0, "2026-09-18")]
    assert _undefined(bear_sleeve(same_day, account_value=200000.0)) == []


def test_bear_sleeve_cover_at_another_broker_is_not_cover():
    leap = opt("TXN", 1, "call", "long", 750.0, "2028-06-16")
    leap["broker"] = "tradestation"
    shares = eq("TXN", 100)
    shares["broker"] = "fidelity"
    positions = [leap, shares, opt("TXN", -1, "call", "short", 1250.0)]   # short sits at robinhood
    r = bear_sleeve(positions, account_value=200000.0)
    (w,) = _undefined(r)
    assert w["symbol"] == "TXN" and "robinhood" in w["message"]


# ------------------------- book-risk-params: a mistyped cap is not a cluster
# Phase 1 (audit 2026-11-24): any unknown `cluster_*` key was read as a cluster
# definition, so `cluster_shortput_cap: 25` silently became a cluster named
# "shortput-cap" holding the symbol "25" — and the cap she meant was never set.

@pytest.mark.parametrize("line,key", [
    ("cluster_shortput_cap: 25", "cluster_shortput_cap"),
    ("cluster_leap_cap: 35", "cluster_leap_cap"),
    ("cluster_shortput_pct: 25", "cluster_shortput_pct"),
    ("cluster_csp_cap_pct: 25", "cluster_csp_cap_pct"),
    ("cluster_metals: 25", "cluster_metals"),            # a number is not a symbol list
    ("cluster_metals: GLD, 25%", "cluster_metals"),
])
def test_unknown_cluster_cap_key_raises_naming_the_key(line, key):
    from bookrisk import parse_book_risk_params
    with pytest.raises(ValueError) as exc:
        parse_book_risk_params("cluster_ai_hardware: ADP, HON\n" + line + "\n")
    assert key in str(exc.value)


def test_real_cluster_lines_and_known_caps_still_parse():
    from bookrisk import parse_book_risk_params
    # A cluster is told from a cap by its VALUE (symbols vs a number), not its
    # name: a cluster she calls "small_cap" is still a cluster.
    r = parse_book_risk_params("cluster_ai_hardware: adp, HON, BRK.B\n"
                               "cluster_small_cap: IWM, VB\n"
                               "cluster_shortput_cap_pct: 25\n")
    assert r["clusters"] == {"ai-hardware": ["ADP", "HON", "BRK.B"],
                             "small-cap": ["IWM", "VB"]}
    assert r["cluster_shortput_cap_pct"] == pytest.approx(0.25)


# ------------------------- legacy records: side from the SIGN (phase 1, item 9)
# B-019 made `datastore.option_side` the one definition of long/short — a
# negative quantity is short whether or not the record carries `option.side`.
# These readers still read the raw label, so a legacy short leg (negative
# quantity, no `side`) was invisible to every one of them.

def legacy(sym, qty, type_, strike, expiration="2026-08-21", **top):
    rec = {"broker": "robinhood", "symbol": sym, "instrument": "option", "quantity": qty,
           "as_of": "2026-07-28",
           "option": {"type": type_, "strike": strike, "expiration": expiration}}   # no `side`
    rec.update(top)
    return rec


def test_assignment_cash_check_counts_a_legacy_short_put():
    r = assignment_cash_check([legacy("UPS", -2, "put", 250.0)], available_cash=20000.0)
    assert r["gross_obligation"] == pytest.approx(50000.0)
    assert r["covered"] is False and r["shortfall"] == pytest.approx(30000.0)
    # a legacy LONG put (positive quantity, no side) is still not an obligation
    assert assignment_cash_check([legacy("UPS", 2, "put", 250.0)], 0.0)["gross_obligation"] == 0.0


def test_short_put_assignment_notional_counts_a_legacy_short_put():
    from bookrisk import short_put_assignment_notional
    positions = [legacy("ADP", -1, "put", 275.0), legacy("TXN", 1, "call", 750.0)]
    assert short_put_assignment_notional(positions) == {"ADP": 27500.0}


def test_bear_sleeve_reads_legacy_legs_by_sign():
    spread = [legacy("SPY", 1, "put", 600.0, "2026-09-18"),
              legacy("SPY", -1, "put", 580.0, "2026-09-18")]
    r = bear_sleeve(spread, account_value=200000.0)
    assert len(r["positions"]) == 2 and r["max_loss"] == pytest.approx(2000.0)
    naked = bear_sleeve([legacy("XYZ", -1, "call", 100.0)], account_value=200000.0)
    assert [w["symbol"] for w in naked["warnings"] if w["kind"] == "undefined_risk"] == ["XYZ"]
    # the protective leg of a legacy CREDIT spread is still not a bear position
    credit = [legacy("UPS", -2, "put", 255.0, "2026-07-31"),
              legacy("UPS", 2, "put", 250.0, "2026-07-31")]
    assert bear_sleeve(credit, account_value=200000.0)["positions"] == []


def test_leap_mark_by_symbol_reads_legacy_legs_by_sign():
    from bookrisk import leap_mark_by_symbol
    positions = [legacy("TXN", 1, "call", 750.0, "2028-06-16", mark=38800.0),
                 legacy("TXN", -1, "call", 1250.0, mark=900.0)]       # short: not a LEAP mark
    assert leap_mark_by_symbol(positions) == {"TXN": 38800.0}
