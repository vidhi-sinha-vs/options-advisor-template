"""Tests for portfolio aggregation + cap checks (scripts/portfolio.py).

Exposure is measured as underlying notional (the research's sizing/concentration
controls are exposure-based). Prices are injected so tests need no network.
"""
from portfolio import (
    DEFAULT_MAX_SINGLE_NAME_PCT,
    build_portfolio_summary,
    check_caps,
    summarize_portfolio,
)


def equity(sym, qty):
    return {"broker": "tradestation", "symbol": sym, "instrument": "equity",
            "quantity": qty, "as_of": "2026-06-18"}


def option(sym, qty, type_, side, strike):
    return {"broker": "tradestation", "symbol": sym, "instrument": "option",
            "quantity": qty, "as_of": "2026-06-18",
            "option": {"type": type_, "strike": strike, "expiration": "2026-08-21", "side": side}}


def test_equity_exposure_is_qty_times_price():
    s = summarize_portfolio([equity("MSFT", 100)], {"MSFT": 400.0})
    assert s["total_exposure"] == 40000.0
    assert s["weights"]["MSFT"] == 1.0


def test_long_call_valued_at_underlying_notional():
    s = summarize_portfolio([option("TXN", 2, "call", "long", 100.0)], {"TXN": 120.0})
    assert s["by_symbol"]["TXN"] == 2 * 100 * 120.0          # contracts * 100 * spot
    assert "TXN" in s["long_call_symbols"]                   # flagged as LEAP/PMCC-like


def test_short_call_tracked_as_notional_not_long_exposure():
    s = summarize_portfolio([option("TXN", -1, "call", "short", 130.0)], {"TXN": 120.0})
    assert s["short_call_notional"] == 100 * 130.0
    assert s["total_exposure"] == 0.0                      # short call is not long exposure


def test_weights_across_two_names():
    s = summarize_portfolio([equity("MSFT", 100), equity("AAPL", 100)],
                            {"MSFT": 400.0, "AAPL": 300.0})
    assert s["weights"]["MSFT"] == 40000 / 70000
    assert s["weights"]["AAPL"] == 30000 / 70000


def test_short_stock_is_skipped_per_scope():
    # Negative equity quantity (short stock) is out of scope; must not pollute exposure.
    s = summarize_portfolio([equity("MSFT", 100), equity("SHORTY", -50)],
                            {"MSFT": 400.0, "SHORTY": 100.0})
    assert "SHORTY" not in s["by_symbol"]
    assert s["total_exposure"] == 40000.0


def test_missing_price_skips_position_without_crashing():
    s = summarize_portfolio([equity("MSFT", 100), equity("XYZ", 50)], {"MSFT": 400.0})
    assert "XYZ" not in s["by_symbol"]
    assert s["total_exposure"] == 40000.0


def test_check_caps_warns_over_default_when_no_memory_cap():
    s = summarize_portfolio([equity("MSFT", 100)], {"MSFT": 400.0})  # 100% weight
    warns = check_caps(s)
    assert len(warns) == 1
    assert warns[0]["symbol"] == "MSFT"
    assert warns[0]["default_cap"] is True
    assert warns[0]["cap"] == DEFAULT_MAX_SINGLE_NAME_PCT


def test_check_caps_uses_memory_cap_when_set():
    s = summarize_portfolio([equity("MSFT", 60), equity("AAPL", 40)],
                            {"MSFT": 100.0, "AAPL": 100.0})  # 60% / 40%
    assert check_caps(s, max_single_name_pct=0.65) == []        # 60% under 65% cap
    warns = check_caps(s, max_single_name_pct=0.50)             # 60% over 50% cap
    assert len(warns) == 1 and warns[0]["default_cap"] is False


def test_check_caps_never_raises_and_returns_list():
    s = summarize_portfolio([], {})
    assert check_caps(s) == []


# --- CL-9 / G-009: per-name realized-vol sizing (replaces the sector binary) ---

def test_vol_sizing_flags_name_above_hv_ratio():
    from portfolio import check_vol_sizing
    s = summarize_portfolio(
        [equity("AVGO", 100), equity("MSFT", 100), equity("CSCO", 100)],
        {"AVGO": 300.0, "MSFT": 300.0, "CSCO": 300.0})
    # median HV = 0.46; 1.5x = 0.69. AVGO 0.79 > 0.69 -> flagged; CSCO/MSFT below.
    hv = {"AVGO": 0.79, "MSFT": 0.20, "CSCO": 0.46}
    warns = check_vol_sizing(s, hv)
    assert any(w["symbol"] == "AVGO" for w in warns)
    assert all(w["symbol"] != "MSFT" for w in warns)


def test_vol_sizing_is_warn_only_with_too_little_data():
    from portfolio import check_vol_sizing
    s = summarize_portfolio([equity("MSFT", 100)], {"MSFT": 300.0})
    assert check_vol_sizing(s, {"MSFT": 0.5}) == []


def test_build_summary_loads_store_and_uses_injected_prices(tmp_path):
    from datastore import save_position
    save_position(equity("MSFT", 100), tmp_path)
    summary = build_portfolio_summary(tmp_path, price_fn=lambda sym: 400.0)
    assert summary["total_exposure"] == 40000.0


def test_short_put_counts_assignment_notional_in_exposure():
    # U19: a cash-secured put obligates purchase at the strike — that assignment
    # notional is per-name exposure, no longer skipped.
    s = summarize_portfolio([option("MRVL", -1, "put", "short", 70.0)], {"MRVL": 75.0})
    assert s["by_symbol"]["MRVL"] == 100 * 70.0            # contracts * 100 * strike
    assert s["short_put_notional"] == 100 * 70.0
    assert s["weights"]["MRVL"] == 1.0
    assert "MRVL" in s["short_put_symbols"]


def test_short_put_concentration_combines_with_equity():
    s = summarize_portfolio([equity("MSFT", 100), option("ARM", -2, "put", "short", 100.0)],
                            {"MSFT": 400.0, "ARM": 380.0})
    assert s["by_symbol"]["ARM"] == 2 * 100 * 100.0
    assert s["weights"]["ARM"] == 20000 / 60000
    assert s["weights"]["MSFT"] == 40000 / 60000


def test_long_put_stays_out_of_scope():
    # Protective puts are hedges, not exposure; only SHORT puts count (U19).
    s = summarize_portfolio([option("CSCO", 1, "put", "long", 120.0)], {"CSCO": 130.0})
    assert "CSCO" not in s["by_symbol"]
    assert s["short_put_notional"] == 0.0


def test_freshness_flags_stale_option_positions():
    # U25 (was G-014): the stale-greeks case — stored one day, used a week later at a very
    # different spot. Age-based flag, warn-only.
    from portfolio import check_freshness
    stale = option("ARM", -1, "put", "short", 100.0)          # as_of 2026-06-18 (fixture)
    warnings = check_freshness([stale], today="2026-06-25")
    assert len(warnings) == 1
    assert warnings[0]["symbol"] == "ARM"
    assert warnings[0]["age_days"] == 7
    assert "fresh mark" in warnings[0]["message"]


def test_freshness_passes_recent_options_and_ignores_equity():
    from portfolio import check_freshness
    fresh_opt = option("TXN", 1, "call", "long", 100.0)        # as_of 2026-06-18
    old_equity = equity("MSFT", 100)                          # equity: spot re-fetched live
    assert check_freshness([fresh_opt, old_equity], today="2026-06-20") == []


def test_freshness_flags_missing_as_of_and_never_raises():
    from portfolio import check_freshness
    broken = option("CSCO", 1, "call", "long", 120.0)
    broken.pop("as_of")
    warnings = check_freshness([broken], today="2026-06-25")
    assert len(warnings) == 1 and warnings[0]["age_days"] is None


# ---- held-to-expiry counterfactual (QF-060) ----

def _closed_short(sym, type_, strike, expiration, credit, realized, close_price, closed_on="2026-10-10", **ov):
    rec = {"broker": "fidelity", "symbol": sym, "instrument": "option", "quantity": 0,
           "as_of": closed_on, "status": "closed", "closed_on": closed_on,
           "cost_basis": -credit, "realized_pnl": realized, "close_price": close_price,
           "option": {"type": type_, "strike": strike, "expiration": expiration, "side": "short"}}
    rec.update(ov)
    return rec


def test_held_to_expiry_counterfactual_scores_expired_early_exits(tmp_path):
    from datastore import save_position
    from portfolio import held_to_expiry_counterfactual
    # 2 contracts, credit 308, closed at 50% (cost 154 = 0.77 x 100 x 2); spot finished under the strike -> full credit
    save_position(_closed_short("GE", "call", 395.0, "2026-10-16", 308.0, 154.0, 0.77), tmp_path)
    # 1 put, credit 238, closed at 68%; spot finished 7.90 under the strike -> held = 238 - 790 = -552
    save_position(_closed_short("BA", "put", 144.0, "2026-10-30", 238.0, 163.0, 0.75, closed_on="2026-10-21"), tmp_path)
    spots = {("GE", "2026-10-16"): 359.13, ("BA", "2026-10-30"): 136.10}
    out = held_to_expiry_counterfactual(tmp_path, spot_at=lambda s, d: spots.get((s, d)),
                                        today="2026-11-04", month="2026-10")
    rows = {r["symbol"]: r for r in out["legs"]}
    assert rows["GE"]["contracts"] == 2 and rows["GE"]["held_pnl"] == 308.0 and rows["GE"]["difference"] == 154.0
    assert rows["BA"]["held_pnl"] == -552.0 and rows["BA"]["would_have_lost"] is True
    assert out["totals"] == {"realized": 317.0, "held_to_expiry": -244.0, "difference": -561.0}
    assert out["unavailable"] == []
    assert "readout" in out["note"].lower()


def test_held_to_expiry_counterfactual_reports_unknowns_never_guesses(tmp_path):
    from datastore import save_position
    from portfolio import held_to_expiry_counterfactual
    save_position(_closed_short("CSCO", "call", 225.0, "2026-11-13", 798.0, 474.0, 1.08, closed_on="2026-10-30"), tmp_path)   # expiry not passed
    save_position(_closed_short("TXN", "call", 1300.0, "2026-10-30", 850.0, 390.0, 4.60, closed_on="2026-10-05"), tmp_path)    # no spot on file
    save_position(_closed_short("AVGO", "call", 420.0, "2026-10-23", 425.0, 215.0, None, closed_on="2026-10-12"), tmp_path)   # no close price
    save_position(_closed_short("MDT", "put", 185.0, "2026-10-16", 265.0, 265.0, 0.0, closed_on="2026-10-16"), tmp_path)     # kept in full: nothing to score
    out = held_to_expiry_counterfactual(tmp_path, spot_at=lambda s, d: None, today="2026-11-04", month="2026-10")
    assert out["legs"] == [] and out["totals"]["realized"] == 0.0
    reasons = {u["symbol"]: u["reason"] for u in out["unavailable"]}
    assert "not passed" in reasons["CSCO"] and "spot" in reasons["TXN"] and "close price" in reasons["AVGO"]
    assert "MDT" not in reasons


# --- held-to-expiry counterfactual: refuse what cannot be scored (phase 1) ----
# Audit 2026-11-24: (a) the contract count was `max(1, round(cost / close price))`,
# so an inferred 0.4 became 1 and 2.5 became 2 and the leg was scored anyway;
# (b) `iv_history_spot` falls back to the last stored spot BEFORE the date, with
# no age bound, so a weeks-old spot was scored as the close at expiry.

import pytest  # noqa: E402


def _write_iv_history(tmp_path, rows):
    import json
    p = tmp_path / "scan"
    p.mkdir(parents=True, exist_ok=True)
    (p / "iv_history.jsonl").write_text(
        "\n".join(json.dumps({"as_of": d, "symbol": s, "spot": x}) for s, d, x in rows) + "\n")


@pytest.mark.parametrize("credit,realized,close_price,shown", [
    (500.0, 250.0, 1.00, "2.5"),      # 2.5 contracts was silently rounded to 2
    (100.0, 60.0, 1.00, "0.4"),       # 0.4 contracts was silently lifted to 1
])
def test_counterfactual_refuses_a_non_whole_inferred_contract_count(tmp_path, credit, realized,
                                                                    close_price, shown):
    from datastore import save_position
    from portfolio import held_to_expiry_counterfactual
    save_position(_closed_short("GE", "call", 395.0, "2026-10-16", credit, realized, close_price),
                  tmp_path)
    out = held_to_expiry_counterfactual(tmp_path, spot_at=lambda s, d: 410.0,
                                        today="2026-11-04", month="2026-10")
    assert out["legs"] == [] and out["totals"]["held_to_expiry"] == 0.0
    (u,) = out["unavailable"]
    assert "whole" in u["reason"] and shown in u["reason"]


def test_counterfactual_still_scores_a_count_that_is_whole_within_cent_rounding(tmp_path):
    from datastore import save_position
    from portfolio import held_to_expiry_counterfactual
    # 2 contracts closed at 0.77: the cost on file is 6 cents off 154.00 — inside
    # what rounding the per-share close price to the cent can explain.
    save_position(_closed_short("GE", "call", 395.0, "2026-10-16", 308.0, 153.94, 0.77), tmp_path)
    out = held_to_expiry_counterfactual(tmp_path, spot_at=lambda s, d: 400.0,
                                        today="2026-11-04", month="2026-10")
    (leg,) = out["legs"]
    assert leg["contracts"] == 2 and leg["held_pnl"] == 308.0 - 5.0 * 100 * 2


def test_iv_history_spot_says_which_day_its_spot_is_from(tmp_path):
    from portfolio import iv_history_spot
    _write_iv_history(tmp_path, [("GE", "2026-10-08", 350.0), ("GE", "2026-10-20", 380.0)])
    spot_at = iv_history_spot(tmp_path)
    s = spot_at("GE", "2026-10-16")
    assert s == 350.0 and s.as_of == "2026-10-08"      # still a float; now dated
    assert spot_at("GE", "2026-10-01") is None and spot_at("CSCO", "2026-10-16") is None


def test_counterfactual_refuses_a_spot_more_than_5_trading_days_before_expiry(tmp_path):
    from datastore import save_position
    from portfolio import held_to_expiry_counterfactual, iv_history_spot
    save_position(_closed_short("GE", "call", 395.0, "2026-10-16", 308.0, 154.0, 0.77), tmp_path)
    save_position(_closed_short("AMD", "call", 200.0, "2026-10-16", 308.0, 154.0, 0.77), tmp_path)
    save_position(_closed_short("TXN", "call", 100.0, "2026-10-16", 308.0, 154.0, 0.77), tmp_path)
    _write_iv_history(tmp_path, [
        ("GE", "2026-10-08", 359.13),    # Thu; 6 sessions before the Fri 10-16 expiry
        ("AMD", "2026-10-09", 190.00),     # Fri; exactly 5 sessions before
        ("TXN", "2026-10-16", 90.00)])      # the expiry close itself
    out = held_to_expiry_counterfactual(tmp_path, spot_at=iv_history_spot(tmp_path),
                                        today="2026-11-04", month="2026-10")
    assert sorted(l["symbol"] for l in out["legs"]) == ["AMD", "TXN"]
    (u,) = out["unavailable"]
    assert u["symbol"] == "GE"
    assert "2026-10-08" in u["reason"] and "6 trading days" in u["reason"]
    by = {l["symbol"]: l for l in out["legs"]}
    assert by["AMD"]["spot_as_of"] == "2026-10-09" and by["TXN"]["spot_as_of"] == "2026-10-16"


# --- legacy records: side from the SIGN (phase 1, item 9) ---------------------

def _legacy(sym, qty, type_, strike):
    return {"broker": "fidelity", "symbol": sym, "instrument": "option", "quantity": qty,
            "as_of": "2026-06-19",
            "option": {"type": type_, "strike": strike, "expiration": "2026-08-21"}}   # no `side`


def test_summarize_portfolio_reads_legacy_legs_by_sign():
    # `opt["side"]` raised KeyError on a record with no side label.
    positions = [_legacy("CSCO", -1, "call", 150.0),     # short call
                 _legacy("MSFT", 2, "call", 400.0),      # long call
                 _legacy("AMD", -1, "put", 120.0)]       # short put
    s = summarize_portfolio(positions, {"CSCO": 140.0, "MSFT": 470.0, "AMD": 130.0})
    assert s["short_call_notional"] == pytest.approx(15000.0)
    assert s["by_symbol"] == {"MSFT": pytest.approx(94000.0), "AMD": pytest.approx(12000.0)}
    assert s["short_put_notional"] == pytest.approx(12000.0)
    assert s["long_call_symbols"] == ["MSFT"] and s["short_put_symbols"] == ["AMD"]


def test_summarize_portfolio_sign_wins_over_a_contradictory_side_label():
    rec = _legacy("CSCO", -1, "call", 150.0)
    rec["option"]["side"] = "long"                       # the label has been wrong in this store
    s = summarize_portfolio([rec], {"CSCO": 140.0})
    assert s["short_call_notional"] == pytest.approx(15000.0) and s["by_symbol"] == {}


def test_counterfactual_identifies_the_short_leg_through_option_side(tmp_path, monkeypatch):
    # Closed legs have quantity 0, so the label is the only signal either way —
    # this pins that the reader goes through the ONE definition, not a raw read.
    import portfolio
    from datastore import save_position
    save_position(_closed_short("GE", "call", 395.0, "2026-10-16", 308.0, 154.0, 0.77), tmp_path)
    seen = []
    real = portfolio.option_side
    monkeypatch.setattr(portfolio, "option_side", lambda rec: seen.append(rec["symbol"]) or real(rec))
    out = portfolio.held_to_expiry_counterfactual(tmp_path, spot_at=lambda s, d: 359.13,
                                                  today="2026-11-04", month="2026-10")
    assert seen == ["GE"] and len(out["legs"]) == 1
