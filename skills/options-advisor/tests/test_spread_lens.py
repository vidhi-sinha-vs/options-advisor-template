"""Spread lens (FW-7.16, B-034 / G-027) — index-ETF iron condor + vertical VIEW.

Doctrine under test (RESEARCH §4s): the ONLY backed constants are Cboe CNDR's
— sell ~0.20Δ, buy ~0.05Δ wings, the listed expiry closest to 30 DTE, hold to
expiration (ST-1, 3-0 high). Every figure is index-level and gross of costs, so
single-name membership is labelled EXTRAPOLATION. The credit is a BSM ESTIMATE
at each contract's own IV — this plan has no bid/ask (ST-4/ST-11) — and is
never presented as fillable. Strikes are picked by delta ONCE and the cap fit is
REPORTED; there is no widen/shift-until-it-passes loop (G-036 gate-integrity).
ETF contexts fetched for the lens feed the lens only (byte-identity on every
other block). All fixtures synthetic; nothing touches the network.
"""
import json
import math
from datetime import date

import pytest

import screener
from optmath import price as bsm_price, prob_itm
from screener import (condor_structure, parse_spread_lens_params, run_scan,
                      spread_lens)
from usermemory import write_fact

TODAY = "2026-07-06"
EXP30 = "2026-08-05"     # exactly 30 calendar days out
EXP25 = "2026-07-31"     # 25 DTE
EXP39 = "2026-08-14"     # 39 DTE
CAP = 600.0


# --- fixtures ----------------------------------------------------------------

def ctx(symbol, atm_iv=0.40, rv=0.30, liquid=True, regime="sideways", **over):
    base = {
        "symbol": symbol, "as_of": TODAY, "spot": 100.0,
        "price_regime": regime, "iv_regime": "high", "chain_liquid": liquid,
        "atm_iv": atm_iv, "realized_vol": rv, "realized_vol_12m": rv,
        "return_20d": 0.02, "source": "polygon",
    }
    base.update(over)
    return base


def opt(strike, kind, delta, iv=0.30, oi=500, expiry=EXP30, last_trade=None,
        volume=20):
    # Polygon v3 snapshot shape on this plan: greeks + IV + OI + day; NO last_quote.
    c = {
        "details": {"strike_price": strike, "expiration_date": expiry,
                    "contract_type": kind},
        "greeks": {"delta": delta} if delta is not None else {},
        "implied_volatility": iv,
        "open_interest": oi,
        "day": {"volume": volume},
    }
    if last_trade is not None:
        c["last_trade"] = last_trade
    return c


# put deltas are NEGATIVE in the feed; the picker must read |delta|
PUTS = [(95.0, -0.30, 0.34), (92.0, -0.20, 0.36), (90.0, -0.15, 0.38),
        (85.0, -0.08, 0.42), (83.0, -0.05, 0.45), (80.0, -0.03, 0.48)]
CALLS = [(105.0, 0.30, 0.28), (108.0, 0.20, 0.27), (110.0, 0.15, 0.26),
         (115.0, 0.08, 0.25), (117.0, 0.05, 0.24), (120.0, 0.03, 0.23)]


def chain_for(expiry=EXP30, puts=PUTS, calls=CALLS, **over):
    out = [opt(k, "put", d, iv=iv, expiry=expiry, **over) for k, d, iv in puts]
    out += [opt(k, "call", d, iv=iv, expiry=expiry, **over) for k, d, iv in calls]
    return out


def chain_fn_for(chain, clipped=False):
    calls = []

    def fn(symbol, today, spot):
        calls.append(symbol)
        return list(chain), clipped
    fn.calls = calls
    return fn


def member(symbol, basis="index_etf", **over):
    m = {"symbol": symbol, "basis": basis, "spot": 100.0, "atm_iv": 0.40,
         "as_of": TODAY, "flags": [screener._EVENT_FLAG]}
    m.update(over)
    return m


def _T(expiry, today=TODAY):
    return (date.fromisoformat(expiry) - date.fromisoformat(today)).days / 365.0


# --- constants are the §4s ST-1 CNDR numbers, nothing else --------------------

def test_cndr_constants_are_the_research_values():
    assert screener._CNDR_SHORT_DELTA == 0.20
    assert screener._CNDR_WING_DELTA == 0.05
    assert screener._CNDR_DTE_TARGET == 30


# --- spread-lens-params parsing ---------------------------------------------

def test_parse_params_skips_comments_and_tolerates_dollar_and_comma():
    p = parse_spread_lens_params(
        "# provenance: her L3 sizing rule\n\nindex_etfs: SPY, QQQ IWM\n"
        "max_loss_usd: $1,200\n")
    assert p == {"index_etfs": ["SPY", "QQQ", "IWM"], "max_loss_usd": 1200.0}


def test_parse_params_missing_key_names_it():
    with pytest.raises(ValueError, match="max_loss_usd"):
        parse_spread_lens_params("index_etfs: SPY\n")


def test_parse_params_unknown_key_names_it():
    with pytest.raises(ValueError, match="short_delta"):
        parse_spread_lens_params("index_etfs: SPY\nmax_loss_usd: 600\nshort_delta: 0.16\n")


def test_parse_params_non_numeric_and_non_positive_cap_name_the_key():
    with pytest.raises(ValueError, match="max_loss_usd"):
        parse_spread_lens_params("index_etfs: SPY\nmax_loss_usd: six hundred\n")
    with pytest.raises(ValueError, match="max_loss_usd"):
        parse_spread_lens_params("index_etfs: SPY\nmax_loss_usd: 0\n")


def test_parse_params_rejects_empty_or_prose_universe():
    with pytest.raises(ValueError, match="index_etfs"):
        parse_spread_lens_params("index_etfs:\nmax_loss_usd: 600\n")
    # prose becomes fabricated tickers unless the shared ticker regex rejects it
    with pytest.raises(ValueError, match="WHICHEVER"):
        parse_spread_lens_params("index_etfs: whichever tracks the nasdaq\nmax_loss_usd: 600\n")


def test_write_fact_gate_validates_the_body_at_write_time(tmp_path):
    # F-B5: a machine-read fact must parse when written, not fail at the next scan
    with pytest.raises(ValueError, match="spread-lens-params"):
        write_fact(str(tmp_path / "mem"), "spread-lens-params", "d",
                   "index_etfs: SPY\n", source="stated")


# --- condor_structure: expiry ----------------------------------------------

def test_expiry_closest_to_30_dte_is_chosen_and_reported():
    chain = chain_for(EXP25) + chain_for(EXP30) + chain_for(EXP39)
    s = condor_structure(chain, 100.0, TODAY, 0.04, CAP)
    assert s["expiry"] == EXP30
    assert s["dte"] == 30
    assert s["expiries_seen"] == [EXP25, EXP30, EXP39]


def test_expiry_choice_reports_the_actual_dte_when_30_is_not_listed():
    s = condor_structure(chain_for(EXP25) + chain_for(EXP39), 100.0, TODAY, 0.04, CAP)
    assert (s["expiry"], s["dte"]) == (EXP25, 25)        # |25-30| < |39-30|


def test_expiry_tie_goes_to_the_nearer_expiry():
    e28, e32 = "2026-08-03", "2026-08-07"
    s = condor_structure(chain_for(e28) + chain_for(e32), 100.0, TODAY, 0.04, CAP)
    assert (s["expiry"], s["dte"]) == (e28, 28)
    assert "nearer" in s["expiry_note"]


def test_expired_and_same_day_rows_are_never_chosen():
    s = condor_structure(chain_for("2026-07-06") + chain_for(EXP39), 100.0, TODAY, 0.04, CAP)
    assert s["expiry"] == EXP39


# --- condor_structure: strikes -----------------------------------------------

def test_strikes_nearest_020_and_005_delta_with_actual_deltas_reported():
    s = condor_structure(chain_for(), 100.0, TODAY, 0.04, CAP)
    c = s["condor"]
    assert c["available"] is True
    assert (c["put_short"]["strike"], c["put_short"]["delta"]) == (92.0, -0.20)
    assert (c["put_long"]["strike"], c["put_long"]["delta"]) == (83.0, -0.05)
    assert (c["call_short"]["strike"], c["call_short"]["delta"]) == (108.0, 0.20)
    assert (c["call_long"]["strike"], c["call_long"]["delta"]) == (117.0, 0.05)
    assert c["put_width"] == 9.0 and c["call_width"] == 9.0
    for leg in ("put_short", "put_long", "call_short", "call_long"):
        assert c[leg]["expiry"] == EXP30
        assert c[leg]["oi"] == 500


def test_nearest_delta_is_reported_honestly_when_the_grid_is_coarse():
    puts = [(95.0, -0.30, 0.34), (90.0, -0.17, 0.38), (80.0, -0.07, 0.48)]
    s = condor_structure(chain_for(puts=puts), 100.0, TODAY, 0.04, CAP)
    c = s["condor"]
    assert (c["put_short"]["strike"], c["put_short"]["delta"]) == (90.0, -0.17)
    assert (c["put_long"]["strike"], c["put_long"]["delta"]) == (80.0, -0.07)


# --- condor_structure: credit is a labelled BSM estimate ---------------------

def test_credit_estimate_is_bsm_short_minus_long_at_each_contracts_own_iv():
    r = 0.04
    T = _T(EXP30)
    s = condor_structure(chain_for(), 100.0, TODAY, r, CAP)
    c = s["condor"]
    put_credit = bsm_price(100.0, 92.0, 0.36, T, r, kind="put") - bsm_price(100.0, 83.0, 0.45, T, r, kind="put")
    call_credit = bsm_price(100.0, 108.0, 0.27, T, r, kind="call") - bsm_price(100.0, 117.0, 0.24, T, r, kind="call")
    assert c["credit_est"] == pytest.approx(put_credit + call_credit)
    v = s["verticals"]
    assert v["put_credit_spread"]["credit_est"] == pytest.approx(put_credit)
    assert v["call_credit_spread"]["credit_est"] == pytest.approx(call_credit)
    assert c["estimate_basis"].startswith("bsm_at_contract_iv")
    assert "NOT a quote" in c["estimate_basis"]
    assert "ST-4" in c["estimate_basis"] and "platform quote" in c["estimate_basis"]
    assert s["day_count"] == "calendar (T = DTE/365)"


def test_credit_uses_calendar_day_count_not_trading_days():
    # optmath-daycount-convention: quoted IVs reconcile on days/365, never /252
    r = 0.04
    s = condor_structure(chain_for(), 100.0, TODAY, r, CAP)
    T_trading = 30 / 252.0
    wrong = (bsm_price(100.0, 92.0, 0.36, T_trading, r, kind="put")
             - bsm_price(100.0, 83.0, 0.45, T_trading, r, kind="put"))
    assert s["verticals"]["put_credit_spread"]["credit_est"] != pytest.approx(wrong)


def test_last_trade_is_carried_raw_as_a_reference_never_a_quote():
    lt = {"price": 1.23, "sip_timestamp": 1751800000000000000}
    chain = chain_for(last_trade=lt)
    s = condor_structure(chain, 100.0, TODAY, 0.04, CAP)
    assert s["condor"]["put_short"]["last_trade_ref"] == lt
    s2 = condor_structure(chain_for(), 100.0, TODAY, 0.04, CAP)
    assert s2["condor"]["put_short"]["last_trade_ref"] is None


# --- condor_structure: max loss, cap fit, NO widen-to-fit -------------------

def test_max_loss_arithmetic_condor_and_verticals():
    s = condor_structure(chain_for(), 100.0, TODAY, 0.04, 100000.0)
    c, v = s["condor"], s["verticals"]
    assert c["max_loss_usd"] == pytest.approx(9.0 * 100 - c["credit_est"] * 100)
    pcs, ccs = v["put_credit_spread"], v["call_credit_spread"]
    assert pcs["max_loss_usd"] == pytest.approx(9.0 * 100 - pcs["credit_est"] * 100)
    assert ccs["max_loss_usd"] == pytest.approx(9.0 * 100 - ccs["credit_est"] * 100)
    assert c["cap_blocked"] is False
    assert "≤" in c["cap_note"] and "100,000" in c["cap_note"]


def test_condor_max_loss_uses_the_wider_wing():
    puts = [(92.0, -0.20, 0.36), (78.0, -0.05, 0.45)]      # width 14
    s = condor_structure(chain_for(puts=puts), 100.0, TODAY, 0.04, 100000.0)
    c = s["condor"]
    assert (c["put_width"], c["call_width"]) == (14.0, 9.0)
    assert c["max_loss_usd"] == pytest.approx(14.0 * 100 - c["credit_est"] * 100)


def test_cap_miss_is_shown_with_arithmetic_and_strikes_are_never_widened_or_shifted():
    wide = condor_structure(chain_for(), 100.0, TODAY, 0.04, 100000.0)
    tight = condor_structure(chain_for(), 100.0, TODAY, 0.04, 50.0)
    assert tight["condor"]["cap_blocked"] is True
    assert tight["condor"]["max_loss_usd"] > 50.0
    note = tight["condor"]["cap_note"]
    assert ">" in note and "$50" in note and "G-036" in note
    # the SAME strikes as under a loose cap: picked by delta once, fit reported
    for leg in ("put_short", "put_long", "call_short", "call_long"):
        assert tight["condor"][leg]["strike"] == wide["condor"][leg]["strike"]
    assert tight["verticals"]["put_credit_spread"]["cap_blocked"] is True
    assert tight["verticals"]["put_credit_spread"]["short"]["strike"] == 92.0


# --- condor_structure: P(ITM) is N(±d2), never delta ------------------------

def test_prob_itm_short_strikes_uses_n_d2_not_delta():
    r = 0.04
    T = _T(EXP30)
    s = condor_structure(chain_for(), 100.0, TODAY, r, CAP)
    c = s["condor"]
    exp_put = prob_itm(100.0, 92.0, 0.36, T, r, kind="put")
    exp_call = prob_itm(100.0, 108.0, 0.27, T, r, kind="call")
    assert c["prob_itm_short_put"] == pytest.approx(exp_put)
    assert c["prob_itm_short_call"] == pytest.approx(exp_call)
    assert c["prob_itm_short_put"] != pytest.approx(0.20)   # not |delta|
    assert c["prob_itm_short_call"] != pytest.approx(0.20)
    assert s["verticals"]["put_credit_spread"]["prob_itm_short"] == pytest.approx(exp_put)


# --- condor_structure: eligibility, never guessed ----------------------------

def test_missing_delta_and_zero_oi_make_a_contract_ineligible():
    calls = [opt(108.0, "call", None), opt(117.0, "call", 0.05, oi=0)]
    chain = [opt(k, "put", d, iv=iv) for k, d, iv in PUTS] + calls
    s = condor_structure(chain, 100.0, TODAY, 0.04, CAP)
    assert s["condor"]["available"] is False
    assert "call" in s["condor"]["reason"]
    assert s["skipped"]["call"] == {"no_delta": 1, "zero_oi": 1, "no_iv": 0}
    v = s["verticals"]
    assert v["call_credit_spread"]["available"] is False
    assert "OI" in v["call_credit_spread"]["reason"] or "delta" in v["call_credit_spread"]["reason"]
    assert v["put_credit_spread"]["available"] is True     # the other side still builds


def test_a_side_with_one_strike_cannot_build_a_wing_and_says_so():
    s = condor_structure(chain_for(puts=[(92.0, -0.20, 0.36)]), 100.0, TODAY, 0.04, CAP)
    assert s["condor"]["available"] is False
    pcs = s["verticals"]["put_credit_spread"]
    assert pcs["available"] is False
    assert "92" in pcs["reason"] and "not shifted" in pcs["reason"]


def test_empty_chain_raises_naming_the_gap():
    with pytest.raises(ValueError, match="no listed expiry"):
        condor_structure([], 100.0, TODAY, 0.04, CAP)


# --- condor_structure: r None → structure yes, estimate no ------------------

def test_rate_missing_keeps_strikes_and_blanks_every_rate_dependent_figure():
    s = condor_structure(chain_for(), 100.0, TODAY, None, CAP)
    c = s["condor"]
    assert c["available"] is True
    assert c["put_short"]["strike"] == 92.0 and c["call_long"]["strike"] == 117.0
    for key in ("credit_est", "max_loss_usd", "cap_blocked",
                "prob_itm_short_put", "prob_itm_short_call"):
        assert c[key] is None
    assert "risk-free rate unavailable" in c["credit_note"]
    assert "no authored default" in c["credit_note"]
    pcs = s["verticals"]["put_credit_spread"]
    assert pcs["credit_est"] is None and pcs["width"] == 9.0
    assert "risk-free rate unavailable" in pcs["credit_note"]


# --- management + directional labels -----------------------------------------

def test_management_labels_backed_vs_house_convention():
    s = condor_structure(chain_for(), 100.0, TODAY, 0.04, CAP)
    m = s["management"]
    assert "hold to expiration" in m["backed"] and "ST-1" in m["backed"]
    assert "NOT evidence-backed" in m["house_convention"]
    assert "50" in m["house_convention"] and "ST-10" in m["house_convention"]


def test_verticals_are_labelled_directional_with_the_no_evidence_note():
    s = condor_structure(chain_for(), 100.0, TODAY, 0.04, CAP)
    for name in ("put_credit_spread", "call_credit_spread"):
        v = s["verticals"][name]
        assert v["directional"] is True
        assert "directional half" in v["directional_note"]
        assert "no direct evidence" in v["directional_note"]


# --- spread_lens: membership + per-entry shape --------------------------------

def test_spread_lens_entries_carry_basis_move_structure_and_expected_move():
    fn = chain_fn_for(chain_for())
    entries = spread_lens([member("SPY")], fn, TODAY, 0.04, CAP)
    (e,) = entries
    assert e["symbol"] == "SPY" and e["basis"] == "index_etf"
    assert e["available"] is True
    assert e["expected_move_30d_pct"] == pytest.approx(0.40 * math.sqrt(30 / 365))
    assert e["expected_move_30d_usd"] == pytest.approx(100.0 * 0.40 * math.sqrt(30 / 365))
    assert e["expiry"] == EXP30 and e["dte"] == 30
    assert e["condor"]["put_short"]["strike"] == 92.0
    assert e["clipped"] is False
    assert fn.calls == ["SPY"]


def test_spread_lens_spot_missing_blocks_without_a_fetch():
    fn = chain_fn_for(chain_for())
    (e,) = spread_lens([member("SPY", spot=None)], fn, TODAY, 0.04, CAP)
    assert e["available"] is False and "spot" in e["reason"]
    assert fn.calls == []


def test_spread_lens_chain_failure_degrades_that_entry_only():
    def fn(symbol, today, spot):
        if symbol == "BAD":
            raise RuntimeError("polygon down")
        return chain_for(), False
    entries = spread_lens([member("BAD"), member("SPY")], fn, TODAY, 0.04, CAP)
    by = {e["symbol"]: e for e in entries}
    assert by["BAD"]["available"] is False and "polygon down" in by["BAD"]["reason"]
    assert by["SPY"]["available"] is True


def test_spread_lens_clipped_chain_is_flagged_never_silent():
    (e,) = spread_lens([member("SPY")], chain_fn_for(chain_for(), clipped=True),
                       TODAY, 0.04, CAP)
    assert e["clipped"] is True and "250" in e["clip_note"]


# --- run_scan wiring ---------------------------------------------------------

def _plant(mem, index_etfs="SPY", cap="600"):
    write_fact(str(mem), "spread-lens-params", "spread lens parameters",
               f"# L3 sizing rule\nindex_etfs: {index_etfs}\nmax_loss_usd: {cap}\n",
               source="stated")


def _csp(mem, own="AAA, OVER, BIG", cap="45000", ceiling="120"):
    write_fact(str(mem), "csp-lens-params", "CSP lens parameters",
               f"own_worthy: {own}\ncap_usd: {cap}\niv_ceiling_pct: {ceiling}",
               source="stated")


def universe_ctx(symbol):
    if symbol == "OVER":                 # over the 120% ceiling → spreads_only
        return ctx(symbol, atm_iv=1.30, rv=0.60)
    if symbol == "BIG":                  # spot × 100 > cap → cap_blocked
        return ctx(symbol, spot=600.0)
    return ctx(symbol)                   # AAA: own-worthy, fits, under ceiling


def test_run_scan_membership_etf_plus_csp_markers_only(tmp_path):
    mem = tmp_path / "mem"
    _plant(mem, "SPY")
    _csp(mem)
    fn = chain_fn_for(chain_for())
    r = run_scan(["AAA", "OVER", "BIG"], store_dir=str(tmp_path / "store"),
                 context_fn=universe_ctx, today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=fn, leap_r=0.04, news_fn=lambda *a, **k: [])
    sl = r["spread_lens"]
    assert sl["available"] is True
    by = {e["symbol"]: e for e in sl["entries"]}
    assert set(by) == {"SPY", "OVER", "BIG"}          # AAA (own-worthy, fits) is ABSENT
    assert by["SPY"]["basis"] == "index_etf"
    assert by["OVER"]["basis"] == "single_name_extrapolation"
    assert by["BIG"]["basis"] == "single_name_extrapolation"
    assert "extrapolation" in by["OVER"]["basis_note"] and "§4s" in by["OVER"]["basis_note"]
    assert by["OVER"]["csp_markers"] == {"spreads_only": True, "cap_blocked": False}
    assert by["BIG"]["csp_markers"] == {"spreads_only": False, "cap_blocked": True}
    assert sorted(fn.calls) == ["BIG", "OVER", "SPY"]
    assert sl["extra_fetched"] == ["SPY"]              # SPY was not in the universe
    assert sl["single_name"]["available"] is True
    assert sl["constants"] == {"short_delta": 0.20, "wing_delta": 0.05,
                               "dte_target": 30, "source": "RESEARCH §4s ST-1 (Cboe CNDR)"}


def test_run_scan_etf_lazy_fetch_feeds_only_the_lens_byte_identity(tmp_path):
    outs = {}
    for label in ("with", "without"):
        store, mem = tmp_path / label / "store", tmp_path / label / "mem"
        _csp(mem)
        if label == "with":
            _plant(mem, "SPY, QQQ")
        fetched = []

        def context_fn(s, fetched=fetched):
            fetched.append(s)
            return universe_ctx(s)
        outs[label] = run_scan(["AAA", "OVER", "BIG"], store_dir=str(store),
                               context_fn=context_fn, today=TODAY,
                               memory_dir=str(mem), leap_r=0.04,
                               spread_chain_fn=chain_fn_for(chain_for()),
                               news_fn=lambda *a, **k: [])
        outs[label + "_fetched"] = fetched
        outs[label + "_dirs"] = (str(store), str(mem))
    assert outs["with_fetched"] == ["AAA", "OVER", "BIG", "SPY", "QQQ"]
    assert outs["without_fetched"] == ["AAA", "OVER", "BIG"]
    assert outs["with"]["spread_lens"]["extra_fetched"] == ["SPY", "QQQ"]
    assert outs["without"]["spread_lens"]["available"] is False

    def dump(label, key):
        # unavailable-lens reasons name the memory/store dir; neutralise the
        # per-label tmp paths so only real content differences can fail this
        text = json.dumps(outs[label][key], sort_keys=True, default=str)
        store, mem = outs[label + "_dirs"]
        return text.replace(mem, "<mem>").replace(store, "<store>")
    for key in ("ranked", "excluded", "leap_lens", "csp_lens", "overwrite_lens",
                "crash_speed", "technical", "recovery_watch", "price_levels",
                "dated_plans", "requested", "fetched", "degraded"):
        assert dump("with", key) == dump("without", key), \
            f"{key} changed when the spread lens fetched ETF contexts — they must feed the lens only"
    assert "SPY" not in [e["symbol"] for e in outs["with"]["ranked"]]
    assert outs["with"]["iv_history"]["written"] == outs["without"]["iv_history"]["written"]


def test_run_scan_etf_in_universe_reuses_its_context_no_extra_fetch(tmp_path):
    mem = tmp_path / "mem"
    _plant(mem, "SPY")
    fetched = []

    def context_fn(s):
        fetched.append(s)
        return ctx(s)
    r = run_scan(["SPY", "AAA"], store_dir=str(tmp_path / "store"),
                 context_fn=context_fn, today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=chain_fn_for(chain_for()), leap_r=0.04,
                 news_fn=lambda *a, **k: [])
    assert fetched == ["SPY", "AAA"]
    assert r["spread_lens"]["extra_fetched"] == []
    (e,) = r["spread_lens"]["entries"]
    assert e["symbol"] == "SPY" and e["available"] is True


def test_run_scan_etf_failing_hard_screens_is_shown_with_the_reason(tmp_path):
    mem = tmp_path / "mem"
    _plant(mem, "IWM")
    r = run_scan(["AAA"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s, regime="downtrend") if s == "IWM" else ctx(s),
                 today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=chain_fn_for(chain_for()), leap_r=0.04,
                 news_fn=lambda *a, **k: [])
    (e,) = r["spread_lens"]["entries"]
    assert e["symbol"] == "IWM" and e["basis"] == "index_etf"
    assert e["available"] is False
    assert "downtrend" in e["reason"] and "FW-7.3" in e["reason"]


def test_run_scan_etf_fetch_failure_is_a_per_name_unavailable(tmp_path):
    mem = tmp_path / "mem"
    _plant(mem, "SPY")

    def context_fn(s):
        if s == "SPY":
            raise RuntimeError("feed down")
        return ctx(s)
    r = run_scan(["AAA"], store_dir=str(tmp_path / "store"), context_fn=context_fn,
                 today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=chain_fn_for(chain_for()), leap_r=0.04,
                 news_fn=lambda *a, **k: [])
    (e,) = r["spread_lens"]["entries"]
    assert e["available"] is False and "feed down" in e["reason"]
    assert r["spread_lens"]["available"] is True
    assert len(r["ranked"]) == 1                        # the scan itself is fine


def test_run_scan_csp_unavailable_degrades_the_single_name_half_only(tmp_path):
    mem = tmp_path / "mem"
    _plant(mem, "SPY")                                  # no csp-lens-params fact
    r = run_scan(["AAA"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=chain_fn_for(chain_for()), leap_r=0.04,
                 news_fn=lambda *a, **k: [])
    sl = r["spread_lens"]
    assert sl["available"] is True
    assert sl["single_name"]["available"] is False
    assert "csp-lens-params" in sl["single_name"]["reason"]
    assert [e["symbol"] for e in sl["entries"]] == ["SPY"]


def test_run_scan_lens_unavailable_names_the_fact_when_missing(tmp_path):
    fn = chain_fn_for(chain_for())
    r = run_scan(["AAA"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today=TODAY,
                 memory_dir=str(tmp_path / "mem"), spread_chain_fn=fn,
                 leap_r=0.04, news_fn=lambda *a, **k: [])
    sl = r["spread_lens"]
    assert sl["available"] is False and "spread-lens-params" in sl["reason"]
    assert fn.calls == []                               # no fetch on an unavailable lens
    st = r["lens_status"]
    assert st["spread_lens"]["available"] is False
    assert "spread-lens-params" in st["spread_lens"]["reason"]
    assert "spread_lens" in st["unavailable"]


def test_run_scan_lens_unavailable_when_fact_malformed(tmp_path):
    from pathlib import Path
    mem = Path(str(tmp_path / "mem"))
    mem.mkdir(parents=True)
    (mem / "spread-lens-params.md").write_text(
        "---\nname: spread-lens-params\ndescription: d\ntype: parameter\n"
        "source: stated\ncreated: 2026-08-01\nupdated: 2026-08-01\n---\n\n"
        "index_etfs: SPY\n")
    r = run_scan(["AAA"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=chain_fn_for(chain_for()), leap_r=0.04,
                 news_fn=lambda *a, **k: [])
    sl = r["spread_lens"]
    assert sl["available"] is False
    assert "spread-lens-params" in sl["reason"] and "max_loss_usd" in sl["reason"]


def test_run_scan_survives_a_raising_spread_chain_fn_and_stamps(tmp_path):
    mem = tmp_path / "mem"
    _plant(mem, "SPY")

    def boom(symbol, today, spot):
        raise RuntimeError("polygon 429")
    r = run_scan(["AAA"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=boom, leap_r=0.04, news_fn=lambda *a, **k: [])
    (e,) = r["spread_lens"]["entries"]
    assert e["available"] is False and "polygon 429" in e["reason"]
    assert r["degraded"] is False
    stamp = json.loads((tmp_path / "store" / "scan" / "last_scan.json").read_text())
    assert stamp["spread_lens"]["entries"][0]["symbol"] == "SPY"
    assert "spread_lens" in stamp["lens_status"]


def test_run_scan_whole_lens_block_isolated_from_a_wiring_crash(tmp_path, monkeypatch):
    mem = tmp_path / "mem"
    _plant(mem, "SPY")

    def crash(*a, **k):
        raise RuntimeError("wiring bug")
    monkeypatch.setattr(screener, "spread_lens", crash)
    r = run_scan(["AAA"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=chain_fn_for(chain_for()), leap_r=0.04,
                 news_fn=lambda *a, **k: [])
    assert r["spread_lens"]["available"] is False
    assert "wiring bug" in r["spread_lens"]["reason"]
    assert len(r["ranked"]) == 1


def test_run_scan_rate_missing_leaves_structure_and_blanks_credit(tmp_path):
    mem = tmp_path / "mem"
    _plant(mem, "SPY")
    r = run_scan(["AAA"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=chain_fn_for(chain_for()),
                 news_fn=lambda *a, **k: [])          # leap_r not supplied
    (e,) = r["spread_lens"]["entries"]
    assert e["condor"]["put_short"]["strike"] == 92.0
    assert e["condor"]["credit_est"] is None
    assert "risk-free rate unavailable" in e["condor"]["credit_note"]


# --- event stamps: single names dated, ETFs n/a ------------------------------

def test_single_name_entries_get_dated_event_windows_and_etfs_read_na(tmp_path):
    mem = tmp_path / "mem"
    _plant(mem, "SPY")
    _csp(mem)
    write_fact(str(mem), "earnings-calendar", "dated prints",
               "OVER: 2026-07-15, confirmed, IR page\n", source="stated")
    r = run_scan(["AAA", "OVER"], store_dir=str(tmp_path / "store"),
                 context_fn=universe_ctx, today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=chain_fn_for(chain_for()), leap_r=0.04,
                 news_fn=lambda *a, **k: [])
    by = {e["symbol"]: e for e in r["spread_lens"]["entries"]}
    over = by["OVER"]
    assert over["event_date"] == "2026-07-15" and over["event_within_15d"] is True
    assert any("EVENT-BLOCKED" in f for f in over["flags"])
    spy = by["SPY"]
    assert spy["event_status"].startswith("n/a (ETF")
    assert screener._EVENT_FLAG not in spy["flags"]
    # the csp entry's own flag list was not shared with the lens entry
    csp_over = [e for e in r["csp_lens"]["entries"] if e["symbol"] == "OVER"][0]
    assert csp_over["flags"] is not over["flags"]


# --- notes -------------------------------------------------------------------

def test_notes_carry_the_4s_caveats_and_the_finds_only_posture(tmp_path):
    mem = tmp_path / "mem"
    _plant(mem, "SPY")
    r = run_scan(["AAA"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=chain_fn_for(chain_for()), leap_r=0.04,
                 news_fn=lambda *a, **k: [])
    notes = r["spread_lens"]["notes"]
    for phrase in ("index-level", "gross of cost", "ST-4", "ST-5", "risk-caps",
                   "Workflow 2", "never an order", "ESTIMATE", "FW-7.16"):
        assert phrase in notes, phrase
    assert "Level-3" in notes


# --- marketdata.spread_chain: discovery + single-expiry strike-sorted fetch --

class RecordingClient:
    def __init__(self, pages):
        self.pages = list(pages)
        self.calls = []

    def option_chain(self, ticker, exp_gte=None, exp_lte=None, contract_type="call",
                     strike_gte=None, strike_lte=None, sort="expiration_date",
                     order="asc"):
        self.calls.append({"ticker": ticker, "gte": exp_gte, "lte": exp_lte,
                           "type": contract_type, "strike_gte": strike_gte,
                           "strike_lte": strike_lte, "sort": sort, "order": order})
        return self.pages.pop(0) if self.pages else []


def _row(expiry, strike=100.0, kind="call"):
    return {"details": {"expiration_date": expiry, "strike_price": strike,
                        "contract_type": kind}}


def test_spread_chain_discovers_both_sides_of_the_target_and_picks_the_closest():
    from marketdata import spread_chain
    above = [_row("2026-08-07"), _row("2026-08-07", 101.0), _row("2026-08-21")]  # 32 DTE first
    below = [_row("2026-07-31"), _row("2026-07-24")]                               # 25 DTE first
    puts = [_row("2026-08-07", 90.0, "put")]
    calls = [_row("2026-08-07", 110.0, "call")]
    client = RecordingClient([above, below, puts, calls])
    contracts, clipped = spread_chain("SPY", TODAY, 100.0, 30, client=client)
    assert clipped is False
    assert contracts == puts + calls
    c0, c1, c2, c3 = client.calls
    assert (c0["gte"], c0["lte"], c0["order"], c0["sort"]) == ("2026-08-05", None, "asc", "expiration_date")
    assert (c1["gte"], c1["lte"], c1["order"]) == ("2026-07-07", "2026-08-05", "desc")
    # 32 DTE beats 25 DTE (|2| < |5|): the chosen expiry is fetched exactly, both sides
    assert (c2["gte"], c2["lte"], c2["type"]) == ("2026-08-07", "2026-08-07", "put")
    assert (c2["strike_lte"], c2["strike_gte"], c2["sort"], c2["order"]) == (100.0, None, "strike_price", "desc")
    assert (c3["gte"], c3["lte"], c3["type"]) == ("2026-08-07", "2026-08-07", "call")
    assert (c3["strike_gte"], c3["strike_lte"], c3["sort"], c3["order"]) == (100.0, None, "strike_price", "asc")


def test_spread_chain_tie_prefers_the_nearer_expiry_and_flags_clipping():
    from marketdata import spread_chain
    above = [_row("2026-08-08")]     # 33
    below = [_row("2026-08-02")]     # 27 — tie → nearer
    full = [_row("2026-08-02", 100.0 - i, "put") for i in range(250)]
    client = RecordingClient([above, below, full, [_row("2026-08-02", 110.0)]])
    contracts, clipped = spread_chain("SPY", TODAY, 100.0, 30, client=client)
    assert clipped is True
    assert client.calls[2]["gte"] == "2026-08-02"
    assert len(contracts) == 251


def test_spread_chain_with_no_listed_expiry_raises_naming_the_gap():
    from marketdata import spread_chain
    client = RecordingClient([[], []])
    with pytest.raises(RuntimeError, match="no listed expiry"):
        spread_chain("XXX", TODAY, 100.0, 30, client=client)
    assert len(client.calls) == 2           # no chain fetch without an expiry


def test_polygon_client_option_chain_passes_sort_and_order():
    from marketdata import PolygonClient
    seen = []

    def http_get(url):
        seen.append(url)
        return {"results": []}
    client = PolygonClient(api_key="k", http_get=http_get)
    client.option_chain("SPY", contract_type="put", strike_lte=100.0,
                        sort="strike_price", order="desc")
    assert "sort=strike_price" in seen[0] and "order=desc" in seen[0]
    client.option_chain("SPY")
    assert "sort=expiration_date" in seen[1] and "order=asc" in seen[1]


# --- cap-fitted wing: an OWNER SIZING variant beside the CNDR pick ------------
#
# Live check: every CNDR-delta structure on the index ETFs was cap_blocked at
# her max_loss_usd (wings 11–58 points wide — B-034 live check). The variant answers
# "what is the widest listed wing that fits my cap, holding the research short
# strike fixed" — sizing to an owner rule (the csp_lens cap_usd precedent), NOT
# a gate search: the 0.20Δ short, the DTE and the CNDR pick never move, and the
# CNDR blocks are byte-identical with the variant beside them. §4s has no
# cap-fitted or narrow-wing result, so every cap-fitted structure is labelled
# `basis: cap_fitted_sizing` and carries the not-evidence note.

# Golden captured from the PRE-CHANGE condor_structure (baseline commit, chain_for()
# at r=0.04, cap=600): the CNDR `condor` / `verticals` blocks must still read
# exactly this — same keys, same values — once `cap_fitted` sits beside them.
_LEG = {"expiry": EXP30, "last_trade_ref": None, "oi": 500}
_PS = dict(_LEG, strike=92.0, delta=-0.2, iv=0.36)
_PL = dict(_LEG, strike=83.0, delta=-0.05, iv=0.45)
_CS = dict(_LEG, strike=108.0, delta=0.2, iv=0.27)
_CL = dict(_LEG, strike=117.0, delta=0.05, iv=0.24)
_EST = ("bsm_at_contract_iv — NOT a quote; this plan has no bid/ask (§4s ST-4/ST-11); "
        "final check at her platform quote")
_DIR = "a single vertical is a directional half of the condor; §4s has no direct evidence for it"
_TAIL = (" — over the cap at these CNDR strikes; shown, not re-searched (G-036 "
         "gate-integrity) (credit is an estimate, so the fit is too)")
GOLDEN_CNDR_R04_CAP600 = {
    "condor": {
        "available": True, "put_short": _PS, "put_long": _PL, "call_short": _CS,
        "call_long": _CL, "put_width": 9.0, "call_width": 9.0, "estimate_basis": _EST,
        "credit_est": 1.4380180805130225, "max_loss_usd": 756.1981919486977,
        "cap_blocked": True,
        "cap_note": "max loss $756 = wider wing 9 × 100 − credit est $144 > max_loss_usd $600" + _TAIL,
        "prob_itm_short_put": 0.21530663017958518,
        "prob_itm_short_call": 0.16097111516036805,
    },
    "verticals": {
        "put_credit_spread": {
            "directional": True, "directional_note": _DIR, "available": True,
            "short": _PS, "long": _PL, "width": 9.0, "estimate_basis": _EST,
            "credit_est": 0.7384230647399077, "max_loss_usd": 826.1576935260092,
            "cap_blocked": True,
            "cap_note": "max loss $826 = width 9 × 100 − credit est $74 > max_loss_usd $600" + _TAIL,
            "prob_itm_short": 0.21530663017958518,
        },
        "call_credit_spread": {
            "directional": True, "directional_note": _DIR, "available": True,
            "short": _CS, "long": _CL, "width": 9.0, "estimate_basis": _EST,
            "credit_est": 0.6995950157731148, "max_loss_usd": 830.0404984226885,
            "cap_blocked": True,
            "cap_note": "max loss $830 = width 9 × 100 − credit est $70 > max_loss_usd $600" + _TAIL,
            "prob_itm_short": 0.16097111516036805,
        },
    },
}


def _assert_same(actual, golden, path="", rel=1e-9):
    """Exact structural equality; floats compared to `rel` (libm last-ulp tolerance)."""
    if isinstance(golden, dict):
        assert isinstance(actual, dict), path
        assert set(actual) == set(golden), f"{path}: keys {sorted(actual)} != {sorted(golden)}"
        for k in golden:
            _assert_same(actual[k], golden[k], f"{path}.{k}", rel)
    elif isinstance(golden, float):
        assert actual == pytest.approx(golden, rel=rel), path
    else:
        assert actual == golden, f"{path}: {actual!r} != {golden!r}"


def _put_max_loss(long_strike, long_iv, r=0.04):
    T = _T(EXP30)
    credit = (bsm_price(100.0, 92.0, 0.36, T, r, kind="put")
              - bsm_price(100.0, long_strike, long_iv, T, r, kind="put"))
    return (92.0 - long_strike) * 100 - credit * 100, credit


def _call_max_loss(long_strike, long_iv, r=0.04):
    T = _T(EXP30)
    credit = (bsm_price(100.0, 108.0, 0.27, T, r, kind="call")
              - bsm_price(100.0, long_strike, long_iv, T, r, kind="call"))
    return (long_strike - 108.0) * 100 - credit * 100, credit


def test_cndr_blocks_are_byte_identical_to_the_pre_change_golden():
    s = condor_structure(chain_for(), 100.0, TODAY, 0.04, CAP)
    _assert_same(s["condor"], GOLDEN_CNDR_R04_CAP600["condor"], "condor")
    _assert_same(s["verticals"], GOLDEN_CNDR_R04_CAP600["verticals"], "verticals")
    # the pre-change key sets under a tight cap and under r=None, unchanged
    tight = condor_structure(chain_for(), 100.0, TODAY, 0.04, 50.0)
    assert set(tight["condor"]) == set(GOLDEN_CNDR_R04_CAP600["condor"])
    none = condor_structure(chain_for(), 100.0, TODAY, None, CAP)
    assert set(none["condor"]) == set(GOLDEN_CNDR_R04_CAP600["condor"]) | {"credit_note"}
    assert set(none["verticals"]["put_credit_spread"]) == (
        set(GOLDEN_CNDR_R04_CAP600["verticals"]["put_credit_spread"]) | {"credit_note"})
    # the variant lives BESIDE the CNDR pick, never inside it
    assert set(s) == {"expiry", "dte", "expiry_note", "expiries_seen", "day_count",
                      "condor", "verticals", "skipped", "management", "cap_fitted"}


def test_cap_fitted_picks_the_widest_listed_wing_that_fits_holding_the_short_fixed():
    # ladder at $600: put longs 90 ($176 fits), 85 ($632 misses), 83 ($826 misses)
    s = condor_structure(chain_for(), 100.0, TODAY, 0.04, CAP)
    assert s["condor"]["cap_blocked"] is True                   # the CNDR pick misses
    cf = s["cap_fitted"]
    pcs, ccs = cf["put_credit_spread"], cf["call_credit_spread"]
    assert pcs["available"] is True and ccs["available"] is True
    assert pcs["short"] == s["condor"]["put_short"]              # short held EXACTLY
    assert ccs["short"] == s["condor"]["call_short"]
    assert (pcs["long"]["strike"], pcs["width"]) == (90.0, 2.0)
    assert (ccs["long"]["strike"], ccs["width"]) == (110.0, 2.0)
    ml, credit = _put_max_loss(90.0, 0.38)
    assert pcs["max_loss_usd"] == pytest.approx(ml) and ml <= CAP
    assert pcs["credit_est"] == pytest.approx(credit)
    assert pcs["cap_blocked"] is False
    # a looser cap admits the next rung out: 85 ($632) / 115 ($635) fit under $700
    s700 = condor_structure(chain_for(), 100.0, TODAY, 0.04, 700.0)
    assert s700["cap_fitted"]["put_credit_spread"]["long"]["strike"] == 85.0
    assert s700["cap_fitted"]["call_credit_spread"]["long"]["strike"] == 115.0
    assert s700["cap_fitted"]["put_credit_spread"]["short"]["strike"] == 92.0
    # the fit is INCLUSIVE at the cap: max_loss == cap still fits
    ml85, _ = _put_max_loss(85.0, 0.42)
    s_eq = condor_structure(chain_for(), 100.0, TODAY, 0.04, ml85)
    assert s_eq["cap_fitted"]["put_credit_spread"]["long"]["strike"] == 85.0


def test_cap_fitted_never_considers_a_long_wider_than_the_cndr_wing():
    # 80 (-0.03) / 120 (0.03) are listed beyond the 0.05Δ wings; even an unbounded
    # cap stops AT the CNDR wing — the variant sizes inward, never outward
    s = condor_structure(chain_for(), 100.0, TODAY, 0.04, 100000.0)
    cf = s["cap_fitted"]
    assert cf["put_credit_spread"]["long"]["strike"] == 83.0
    assert cf["call_credit_spread"]["long"]["strike"] == 117.0
    assert cf["condor"]["put_long"] == s["condor"]["put_long"]
    assert cf["condor"]["call_long"] == s["condor"]["call_long"]
    assert cf["condor"]["cap_blocked"] is False


def test_cap_fitted_adjacent_strike_over_cap_is_unavailable_with_the_arithmetic():
    ml90, _ = _put_max_loss(90.0, 0.38)                        # ~$176, the adjacent rung
    s = condor_structure(chain_for(), 100.0, TODAY, 0.04, ml90 - 1.0)
    pcs = s["cap_fitted"]["put_credit_spread"]
    assert pcs["available"] is False
    assert "90" in pcs["reason"] and "width 2" in pcs["reason"]
    assert f"${ml90:,.0f}" in pcs["reason"] and f"${ml90 - 1.0:,.0f}" in pcs["reason"]
    assert "92" in pcs["reason"]                                  # the short it was held to
    assert pcs["basis"] == "cap_fitted_sizing"
    # the CNDR pick beside it is untouched
    assert s["condor"]["put_long"]["strike"] == 83.0


def test_cap_fitted_condor_when_both_sides_fit_is_under_the_cap_and_not_blocked():
    s = condor_structure(chain_for(), 100.0, TODAY, 0.04, CAP)
    c = s["cap_fitted"]["condor"]
    assert c["available"] is True
    assert c["put_short"] == s["condor"]["put_short"]
    assert c["call_short"] == s["condor"]["call_short"]
    assert (c["put_long"]["strike"], c["call_long"]["strike"]) == (90.0, 110.0)
    assert (c["put_width"], c["call_width"]) == (2.0, 2.0)
    _, pc = _put_max_loss(90.0, 0.38)
    _, cc = _call_max_loss(110.0, 0.26)
    assert c["credit_est"] == pytest.approx(pc + cc)
    assert c["max_loss_usd"] == pytest.approx(2.0 * 100 - (pc + cc) * 100)
    assert c["max_loss_usd"] <= CAP
    assert c["cap_blocked"] is False
    assert "≤" in c["cap_note"] and "$600" in c["cap_note"]
    assert c["prob_itm_short_put"] == s["condor"]["prob_itm_short_put"]   # same shorts
    assert c["prob_itm_short_call"] == s["condor"]["prob_itm_short_call"]
    assert c["credit_to_width_pct"] == pytest.approx((pc + cc) / 2.0 * 100)


def test_cap_fitted_one_side_unavailable_leaves_the_other_vertical():
    # calls: only the 110 rung between short and wing; cap below its max loss
    ml110, _ = _call_max_loss(110.0, 0.26)                      # ~$168
    ml90, _ = _put_max_loss(90.0, 0.38)                         # ~$176
    assert ml110 < ml90
    s = condor_structure(chain_for(), 100.0, TODAY, 0.04, (ml110 + ml90) / 2)
    cf = s["cap_fitted"]
    assert cf["call_credit_spread"]["available"] is True
    assert cf["call_credit_spread"]["long"]["strike"] == 110.0
    assert cf["put_credit_spread"]["available"] is False
    assert cf["condor"]["available"] is False
    assert "put side" in cf["condor"]["reason"]
    assert cf["condor"]["basis"] == "cap_fitted_sizing"


def test_cap_fitted_side_unbuildable_at_cndr_is_unavailable_with_that_reason():
    s = condor_structure(chain_for(puts=[(92.0, -0.20, 0.36)]), 100.0, TODAY, 0.04, CAP)
    pcs = s["cap_fitted"]["put_credit_spread"]
    assert pcs["available"] is False and "not shifted" in pcs["reason"]
    assert s["cap_fitted"]["call_credit_spread"]["available"] is True
    assert s["cap_fitted"]["condor"]["available"] is False


def test_cap_fitted_labels_basis_note_wing_delta_and_credit_to_width():
    s = condor_structure(chain_for(), 100.0, TODAY, 0.04, CAP)
    cf = s["cap_fitted"]
    assert cf["basis"] == "cap_fitted_sizing"
    for phrase in ("OWNER sizing rule", "NOT evidence", "§4s", "0.20Δ short strike held fixed",
                   "max_loss_usd", "less credit", "ST-5", "RISK-LEVELS"):
        assert phrase in cf["basis_note"], phrase
    for name in ("put_credit_spread", "call_credit_spread", "condor"):
        blk = cf[name]
        assert blk["basis"] == "cap_fitted_sizing"
        assert blk["basis_note"] == cf["basis_note"]
        assert blk["estimate_basis"] == _EST
        assert "widest" in blk["cap_note"]
    pcs = cf["put_credit_spread"]
    assert pcs["wing_delta_actual"] == -0.15                    # the 90 put's ACTUAL delta
    assert cf["call_credit_spread"]["wing_delta_actual"] == 0.15
    assert pcs["credit_to_width_pct"] == pytest.approx(pcs["credit_est"] / pcs["width"] * 100)
    assert pcs["prob_itm_short"] == s["verticals"]["put_credit_spread"]["prob_itm_short"]
    assert pcs["directional"] is True and pcs["directional_note"] == _DIR
    assert cf["management"] == s["management"]


def test_cap_fitted_rate_missing_is_unavailable_with_the_b005_note():
    s = condor_structure(chain_for(), 100.0, TODAY, None, CAP)
    cf = s["cap_fitted"]
    assert cf["available"] is False
    assert "risk-free rate unavailable" in cf["credit_note"]
    assert "no authored default" in cf["credit_note"]
    assert "credit" in cf["reason"] and "fit" in cf["reason"]
    assert cf["basis"] == "cap_fitted_sizing"
    assert s["condor"]["put_short"]["strike"] == 92.0            # the CNDR pick still ships


def test_run_scan_lens_entry_carries_the_cap_fitted_block(tmp_path):
    mem = tmp_path / "mem"
    _plant(mem, "SPY")                                          # cap 600
    r = run_scan(["AAA"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today=TODAY, memory_dir=str(mem),
                 spread_chain_fn=chain_fn_for(chain_for()), leap_r=0.04,
                 news_fn=lambda *a, **k: [])
    (e,) = r["spread_lens"]["entries"]
    assert e["condor"]["cap_blocked"] is True                   # the CNDR pick, shown
    cf = e["cap_fitted"]
    assert cf["basis"] == "cap_fitted_sizing"
    assert cf["condor"]["available"] is True and cf["condor"]["cap_blocked"] is False
    assert cf["condor"]["max_loss_usd"] <= 600.0
    assert cf["put_credit_spread"]["short"]["strike"] == 92.0
    stamp = json.loads((tmp_path / "store" / "scan" / "last_scan.json").read_text())
    assert stamp["spread_lens"]["entries"][0]["cap_fitted"]["basis"] == "cap_fitted_sizing"


# --- QF-032: per-basis cap (the raised cap is index-ETF-scoped)
def test_parse_params_accepts_optional_single_name_cap_and_validates_it():
    import pytest
    body = "index_etfs: SPY\nmax_loss_usd: 1000\nmax_loss_usd_single_name: $600"
    assert parse_spread_lens_params(body)["max_loss_usd_single_name"] == 600.0
    assert "max_loss_usd_single_name" not in parse_spread_lens_params("index_etfs: SPY\nmax_loss_usd: 1000")
    with pytest.raises(ValueError, match="max_loss_usd_single_name"):
        parse_spread_lens_params("index_etfs: SPY\nmax_loss_usd: 1000\nmax_loss_usd_single_name: abc")
    with pytest.raises(ValueError, match="max_loss_usd_single_name"):
        parse_spread_lens_params("index_etfs: SPY\nmax_loss_usd: 1000\nmax_loss_usd_single_name: 0")


def _qf032_members():
    spot = globals().get("SPOT", 100.0)
    return [
        {"symbol": "SPY", "basis": "index_etf", "spot": spot, "atm_iv": 0.2, "as_of": TODAY},
        {"symbol": "MU", "basis": "single_name_extrapolation", "spot": spot, "atm_iv": 0.2, "as_of": TODAY},
    ]


def test_single_name_members_size_to_their_own_cap_and_etfs_to_theirs():
    entries = spread_lens(_qf032_members(), chain_fn_for(chain_for()), TODAY, 0.04, 1000.0, 600.0)
    by = {e["symbol"]: e for e in entries}
    assert by["SPY"]["cap_basis"] == "max_loss_usd" and by["SPY"]["cap_applied_usd"] == 1000.0
    assert by["MU"]["cap_basis"] == "max_loss_usd_single_name" and by["MU"]["cap_applied_usd"] == 600.0


def test_single_name_members_fall_back_to_the_etf_cap_and_say_so_when_key_absent():
    entries = spread_lens(_qf032_members(), chain_fn_for(chain_for()), TODAY, 0.04, 1000.0)
    mu = {e["symbol"]: e for e in entries}["MU"]
    assert mu["cap_applied_usd"] == 1000.0
    assert "max_loss_usd_single_name" in mu["cap_basis"] and "index-ETF cap" in mu["cap_basis"]
