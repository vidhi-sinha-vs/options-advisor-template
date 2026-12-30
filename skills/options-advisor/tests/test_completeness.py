"""Tests for the data-completeness check (scripts/completeness.py).

Make sure the system notices missing data — especially option greeks/metrics on
a bare portfolio screenshot — and asks for it instead of guessing.
"""
from completeness import check_candidate, check_position, missing_data_prompt


def test_full_equity_position_is_complete():
    rec = {"broker": "tradestation", "symbol": "AAPL", "instrument": "equity",
           "quantity": 100, "as_of": "2026-06-19", "cost_basis": 15000.0, "mark": 190.0}
    r = check_position(rec)
    assert r["storable"] and r["complete"]
    assert missing_data_prompt(r) == ""


def test_bare_option_screenshot_flags_greeks_as_recommended():
    # What a portfolio screenshot typically gives: the contract, no greeks.
    rec = {"broker": "robinhood", "symbol": "NVDA", "instrument": "option",
           "quantity": -1, "as_of": "2026-06-19",
           "option": {"type": "call", "strike": 130.0, "expiration": "2026-07-17", "side": "short"}}
    r = check_position(rec)
    assert r["storable"]              # contract is enough to store
    assert not r["complete"]          # but greeks/metrics are missing
    rec_missing = {m["field"] for m in r["recommended_missing"]}
    assert "option.delta" in rec_missing
    assert "option.iv" in rec_missing
    assert "option.theta" in rec_missing
    assert "cost_basis" in rec_missing
    prompt = missing_data_prompt(r)
    assert "delta" in prompt and "NVDA" in prompt


def test_missing_required_contract_field_blocks_storage():
    rec = {"broker": "robinhood", "symbol": "MU", "instrument": "option",
           "quantity": -1, "as_of": "2026-06-19",
           "option": {"type": "call", "expiration": "2026-07-17", "side": "short"}}  # no strike
    r = check_position(rec)
    assert not r["storable"]
    assert any(m["field"] == "option.strike" for m in r["required_missing"])
    assert "can't proceed" in missing_data_prompt(r).lower() or "need a bit more" in missing_data_prompt(r).lower()


def test_equity_position_does_not_demand_option_greeks():
    rec = {"broker": "tradestation", "symbol": "MSFT", "instrument": "equity",
           "quantity": 200, "as_of": "2026-06-19"}
    r = check_position(rec)
    fields = {m["field"] for m in r["recommended_missing"]}
    assert not any(f.startswith("option.") for f in fields)
    assert "cost_basis" in fields and "mark" in fields


def test_candidate_separates_auto_from_user_sources():
    cand = {"symbol": "AMD"}  # nothing else supplied
    r = check_candidate(cand)
    by_field = {m["field"]: m for m in r["required_missing"]}
    assert by_field["price_regime"]["source"] == "auto"
    assert by_field["iv_regime"]["source"] == "auto"
    assert by_field["own_business_6_18mo"]["source"] == "user"
    assert by_field["event_within_15d"]["source"] == "user"
    # auto items get the "I can fetch this" hint
    assert "auto-fetch" in missing_data_prompt(r)


def test_complete_candidate_yields_no_prompt():
    cand = {"symbol": "AMD", "price_regime": "uptrend", "iv_regime": "normal",
            "chain_liquid": True, "own_business_6_18mo": True,
            "assignment_acceptable": True, "event_within_15d": False,
            "iv_percentile": 55,   # G-011: advisory IV-percentile selectivity signal
            "return_20d": 0.03,    # REQUIRED since 2026-07-29 — see the return_20d block below
            "structure": "covered_call"}  # REQUIRED since 2026-08-18 (QF-025) — selects the gate branch
    r = check_candidate(cand)
    assert r["complete"]
    assert missing_data_prompt(r) == ""


def test_iv_percentile_is_a_browser_sourced_candidate_field():
    # G-011: IV percentile is scraped from Barchart via the browser, not auto-fetched
    # from the data API and not something only the user knows.
    cand = {"symbol": "NVDA"}
    r = check_candidate(cand)
    by_field = {m["field"]: m for m in r["recommended_missing"]}
    assert "iv_percentile" in by_field
    assert by_field["iv_percentile"]["source"] == "browser"
    assert "barchart" in missing_data_prompt(r).lower()


# --- sign conventions (stored records once carried a positive put delta) ---

def test_positive_put_delta_is_flagged_as_inconsistent():
    from completeness import check_position
    rec = {"broker": "robinhood", "symbol": "CRDO", "instrument": "option",
           "quantity": -1, "as_of": "2026-07-28",
           "option": {"type": "put", "strike": 185.0, "expiration": "2026-08-21",
                      "side": "short", "delta": 0.4267}}
    r = check_position(rec)
    assert len(r["inconsistent"]) == 1
    assert r["inconsistent"][0]["field"] == "option.delta"
    assert r["complete"] is False


def test_negative_put_delta_is_accepted():
    from completeness import check_position
    rec = {"broker": "robinhood", "symbol": "CRDO", "instrument": "option",
           "quantity": -1, "as_of": "2026-07-28",
           "option": {"type": "put", "strike": 185.0, "expiration": "2026-08-21",
                      "side": "short", "delta": -0.4267}}
    assert check_position(rec)["inconsistent"] == []


def test_negative_call_delta_is_flagged():
    from completeness import check_sign_conventions
    rec = {"instrument": "option",
           "option": {"type": "call", "strike": 150.0, "side": "long", "delta": -0.80}}
    assert len(check_sign_conventions(rec)) == 1


def test_sign_check_ignores_equity_and_missing_delta():
    from completeness import check_sign_conventions
    assert check_sign_conventions({"instrument": "equity"}) == []
    assert check_sign_conventions({"instrument": "option",
                                   "option": {"type": "put", "side": "short"}}) == []


# --- return_20d completeness: the decline-speed gate's input ---
# Two names down more than 40% were reported as passing every gate and were one
# confirmation away from being traded. filter.evaluate_candidate is correct and the
# FW-1.5 speed gate fires properly -- but only when `return_20d` is SUPPLIED, and
# check_candidate certified both candidates COMPLETE with the field absent. The
# checker whose job is to stop a half-filled candidate reaching the gates was blind
# to the omission that disables the most consequential gate. A silent pass is worse
# than a missing field.

def test_return_20d_is_a_required_auto_candidate_field():
    cand = {"symbol": "MRVL"}
    r = check_candidate(cand)
    by_field = {m["field"]: m for m in r["required_missing"]}
    assert "return_20d" in by_field, "return_20d must be REQUIRED, not optional"
    # marketdata.build_market_context already returns it, so it is genuinely auto
    assert by_field["return_20d"]["source"] == "auto"


def test_candidate_missing_return_20d_is_not_complete():
    # The exact failing shape: everything else present and passing.
    cand = {"symbol": "MRVL", "price_regime": "sideways", "iv_regime": "normal",
            "chain_liquid": True, "own_business_6_18mo": True,
            "assignment_acceptable": True, "event_within_15d": False,
            "iv_percentile": 94}
    r = check_candidate(cand)
    assert not r["complete"], "a candidate with no 20-day return must not read COMPLETE"
    assert not r["storable"], "return_20d is REQUIRED, so the candidate is not storable"
    assert "return_20d" in {m["field"] for m in r["required_missing"]}


# --- structure completeness (QF-025): the branch selector ---
# `structure` is load-bearing in TWO filter branches and fails in
# OPPOSITE directions when absent. FW-1.5 crash-speed is fail-SAFE ("unknown/absent
# structure -> hard reject"). The G-011 IV-percentile branch is fail-OPEN: absent
# structure falls through to the COVERED-CALL advice (size_down) instead of the CSP
# advice (prefer_wait). In one session four CSP candidates were gated with the field
# omitted, so all four reported size_down; the correct reading was prefer_wait --
# the same verdict that had PARKED a name the previous day. check_candidate
# certified every one of them COMPLETE. Same failure class as return_20d above: an
# absent optional field silently selects a different gate branch and the checker
# whose job is to catch half-filled candidates is blind to it.

def test_structure_is_a_required_user_candidate_field():
    r = check_candidate({"symbol": "MRK"})
    by_field = {m["field"]: m for m in r["required_missing"]}
    assert "structure" in by_field, "structure must be REQUIRED, not optional"
    # only the user knows which structure they intend -- it is not fetchable
    assert by_field["structure"]["source"] == "user"


def test_candidate_missing_structure_is_not_complete():
    # The exact failing shape: a CSP candidate, everything else present.
    cand = {"symbol": "MRK", "price_regime": "strong_uptrend", "iv_regime": "normal",
            "chain_liquid": True, "own_business_6_18mo": True,
            "assignment_acceptable": True, "event_within_15d": False,
            "return_20d": 0.0718, "iv_percentile": 12}
    r = check_candidate(cand)
    assert not r["complete"], "a candidate with no structure must not read COMPLETE"
    assert "structure" in {m["field"] for m in r["required_missing"]}


def test_missing_structure_prompt_names_the_branch_it_selects():
    prompt = missing_data_prompt(check_candidate({"symbol": "MRK"}))
    assert "structure" in prompt.lower()
    # the ask must say WHY, or it reads as paperwork and gets skipped
    assert "csp" in prompt.lower() or "covered call" in prompt.lower()


def test_missing_return_20d_prompt_names_the_decline_speed_gate():
    r = check_candidate({"symbol": "INTC"})
    prompt = missing_data_prompt(r).lower()
    assert "20-session return" in prompt or "20-day return" in prompt
    assert "decline-speed" in prompt or "crash" in prompt


def test_supplying_return_20d_restores_completeness():
    cand = {"symbol": "MRVL", "price_regime": "sideways", "iv_regime": "normal",
            "chain_liquid": True, "own_business_6_18mo": True,
            "assignment_acceptable": True, "event_within_15d": False,
            "iv_percentile": 94, "return_20d": -0.4515,
            "structure": "covered_call"}   # QF-025
    r = check_candidate(cand)
    assert r["complete"]
    assert missing_data_prompt(r) == ""


def test_zero_return_20d_is_present_not_missing():
    # 0.0 is a real reading (flat), not absent data -- must not be treated as missing.
    cand = {"symbol": "MRK", "price_regime": "uptrend", "iv_regime": "normal",
            "chain_liquid": True, "own_business_6_18mo": True,
            "assignment_acceptable": True, "event_within_15d": False,
            "iv_percentile": 55, "return_20d": 0.0,
            "structure": "covered_call"}   # QF-025
    r = check_candidate(cand)
    assert "return_20d" in r["present"]
    assert r["complete"]


# --- entry greeks on option trades (B: entry-greeks-on-trades, 2026-10-07) ----
#
# check_trade mirrors check_position. It asks for delta / iv / greeks_source
# ONLY on an option trade that OPENS (sell_to_open / buy_to_open) — that is the
# fill whose entry delta feeds the FW-2.6 0.80-0.85 LEAP gate and FW-5.7's 0.92
# line. Closes, assignments and equity fills are silent. `iv_percentile` is
# deliberately NOT asked: she cannot answer it from a fill card.

def _trade(action="sell_to_open", instrument="option", kind="call", **opt):
    rec = {"broker": "robinhood", "symbol": "NVDA", "instrument": instrument,
           "action": action, "quantity": 1, "price": 3.20,
           "timestamp": "2026-10-07T10:15:00"}
    if instrument == "option":
        o = {"type": kind, "strike": 130.0, "expiration": "2027-01-15", "side": "short"}
        o.update(opt)
        rec["option"] = o
    return rec


def _rec_missing(r):
    return {m["field"] for m in r["recommended_missing"]}


def test_check_trade_report_mirrors_check_position_shape():
    from completeness import check_trade
    r = check_trade(_trade())
    for k in ("kind", "symbol", "present", "required_missing", "recommended_missing",
              "inconsistent", "storable", "complete"):
        assert k in r
    assert r["kind"] == "trade"
    assert r["symbol"] == "NVDA"


def test_sell_to_open_option_trade_prompts_for_entry_greeks():
    from completeness import check_trade
    r = check_trade(_trade("sell_to_open"))
    assert r["storable"]                      # the fill can be stored
    assert not r["complete"]
    assert {"option.delta", "option.iv", "option.greeks_source"} <= _rec_missing(r)
    assert "iv_percentile" not in " ".join(_rec_missing(r))


def test_buy_to_open_option_trade_prompts_for_entry_greeks():
    from completeness import check_trade
    r = check_trade(_trade("buy_to_open", side="long"))
    assert {"option.delta", "option.iv", "option.greeks_source"} <= _rec_missing(r)


def test_close_assignment_and_equity_trades_are_silent():
    from completeness import check_trade
    for action in ("buy_to_close", "sell_to_close", "expire", "assign"):
        r = check_trade(_trade(action))
        assert r["recommended_missing"] == [], action
        assert r["complete"], action
    r = check_trade(_trade("buy", instrument="equity"))
    assert r["recommended_missing"] == []
    assert r["complete"]


def test_complete_open_trade_yields_no_prompt():
    from completeness import check_trade, missing_data_prompt
    r = check_trade(_trade(delta=0.31, iv=0.42, greeks_source="broker"))
    assert r["complete"]
    assert missing_data_prompt(r) == ""


def test_required_trade_fields_still_flagged_on_a_close():
    """Silent on greeks does not mean silent on a missing price."""
    from completeness import check_trade
    t = _trade("buy_to_close")
    del t["price"]
    r = check_trade(t)
    assert "price" in {m["field"] for m in r["required_missing"]}
    assert not r["storable"]


def test_trade_delta_without_greeks_source_is_inconsistent():
    from completeness import check_trade
    r = check_trade(_trade(delta=0.31, iv=0.42))
    fields = {m["field"] for m in r["inconsistent"]}
    assert "option.greeks_source" in fields
    assert not r["complete"]


def test_put_with_positive_delta_on_a_trade_gets_the_sign_warning():
    """Same convention as positions: OPTION delta, negative for any put."""
    from completeness import check_trade
    r = check_trade(_trade("sell_to_open", kind="put", delta=0.28, iv=0.5,
                           greeks_source="broker"))
    bad = [m for m in r["inconsistent"] if m["field"] == "option.delta"]
    assert len(bad) == 1
    assert "put delta is positive" in bad[0]["message"]
    assert not r["complete"]


def test_legacy_trade_without_the_block_only_gets_the_recommended_list():
    from completeness import check_trade
    r = check_trade(_trade("sell_to_open"))
    assert r["required_missing"] == []
    assert r["inconsistent"] == []
    assert r["storable"]


def test_missing_data_prompt_renders_a_trade_report_with_the_estimate_label():
    from completeness import check_trade, missing_data_prompt
    text = missing_data_prompt(check_trade(_trade("sell_to_open")))
    assert "NVDA" in text
    assert "delta" in text and "IV" in text
    assert "greeks_source" in text or "greeks source" in text
    assert "model = estimate" in text         # readouts label model values as estimates
    assert "sell_to_open" in text              # says WHICH fill it is asking about


def test_missing_data_prompt_renders_trade_sign_warning():
    from completeness import check_trade, missing_data_prompt
    text = missing_data_prompt(check_trade(_trade("sell_to_open", kind="put", delta=0.28,
                                                  iv=0.5, greeks_source="broker")))
    assert "wrong-signed" in text
