"""QF-016: the 1.5x loss-review line must be swept automatically.

A short call once fired its 1.5x trigger intraday, was RECORDED
in the re-mark note the same morning, and was never raised by any routine
readout — the rule lived in her params and in loss_side_review, but no routine
code path compared any mark to it. The sweep closes that gap: every scan
session compares open short options to credit x multiple and surfaces fired
triggers like freshness warnings.
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))

from bookrisk import loss_trigger_sweep


def _short_call(sym="AVGO", basis=609.96, per_ct_mark=17.55, qty=1, **over):
    rec = {
        "symbol": sym, "instrument": "option", "quantity": qty,
        "cost_basis": basis, "mark": -per_ct_mark * 100 * abs(qty) if per_ct_mark else None,
        "option": {"type": "call", "side": "short", "strike": 420.0,
                   "expiration": "2026-08-21", "mark": per_ct_mark},
    }
    rec.update(over)
    return rec


def test_fired_trigger_is_reported_with_ratio():
    out = loss_trigger_sweep([_short_call()], 1.5)
    assert len(out["fired"]) == 1
    e = out["fired"][0]
    assert e["symbol"] == "AVGO"
    assert 2.8 < e["ratio"] < 3.0          # 17.55 / 6.0996
    assert e["fired"] is True


def test_inside_band_lands_in_watch_not_fired():
    out = loss_trigger_sweep([_short_call(sym="FTNT", basis=-205.0, per_ct_mark=2.05)], 1.5)
    assert out["fired"] == []
    assert len(out["watch"]) == 1
    assert abs(out["watch"][0]["ratio"] - 1.0) < 0.01   # sign of cost_basis must not matter


def test_long_options_and_equity_are_ignored():
    long_leap = _short_call(basis=12900.0, per_ct_mark=197.53)
    long_leap["option"]["side"] = "long"
    equity = {"symbol": "TSLA", "instrument": "equity", "quantity": 100, "mark": 32255.0}
    out = loss_trigger_sweep([long_leap, equity], 1.5)
    assert out["fired"] == [] and out["watch"] == [] and out["unevaluable"] == []


def test_negative_quantity_short_convention_is_swept():
    # B-019: a negative quantity IS a short even with no side label
    rec = _short_call(qty=-1)
    del rec["option"]["side"]
    out = loss_trigger_sweep([rec], 1.5)
    assert len(out["fired"]) == 1


def test_missing_basis_is_unevaluable_never_silent():
    out = loss_trigger_sweep([_short_call(basis=None)], 1.5)
    assert out["fired"] == [] and out["watch"] == []
    assert len(out["unevaluable"]) == 1
    assert "cost_basis" in out["unevaluable"][0]["reason"]


def test_zero_quantity_closed_leg_is_skipped():
    out = loss_trigger_sweep([_short_call(qty=0)], 1.5)
    assert out["fired"] == [] and out["watch"] == [] and out["unevaluable"] == []


def test_disagreeing_marks_use_top_level_and_flag_conflict():
    # QF-018 regression: a re-mark updated the top-level mark but
    # left option.mark stale; the sweep read the stale nested copy, every
    # ratio at one broker froze, and a fire was invisible until both were patched.
    rec = _short_call(basis=609.96)          # fresh top-level: 17.38/ct
    rec["mark"] = -1738.0
    rec["option"]["mark"] = 17.85            # stale nested copy
    out = loss_trigger_sweep([rec], 1.5)
    e = out["fired"][0]
    assert e["mark_per_contract"] == 17.38   # top-level (ingest-validated) wins
    assert "mark_conflict" in e
    assert "17.85" in e["mark_conflict"] and "17.38" in e["mark_conflict"]


def test_agreeing_marks_carry_no_conflict():
    out = loss_trigger_sweep([_short_call()], 1.5)
    assert "mark_conflict" not in out["fired"][0]


def test_nested_only_mark_still_evaluates():
    rec = _short_call()
    rec["mark"] = None                       # only option.mark present
    out = loss_trigger_sweep([rec], 1.5)
    assert len(out["fired"]) == 1
    assert out["fired"][0]["mark_per_contract"] == 17.55


# QF-039: time value on the swept leg from an injected quote.
def _ibm_400c():
    rec = _short_call(sym="IBM", basis=-5600.0, per_ct_mark=117.85)
    rec["option"].update({"strike": 400.0, "expiration": "2027-01-15"})
    return rec


def test_quote_fn_adds_time_value_and_keeps_store_ratio_authoritative():
    calls = []
    def quote_fn(sym, exp, kind, strike):
        calls.append((sym, exp, kind, strike))
        return {"mark": 143.46, "spot": 519.64, "source": "test"}
    out = loss_trigger_sweep([_ibm_400c()], 1.5, quote_fn=quote_fn)
    e = out["fired"][0]
    assert calls == [("IBM", "2027-01-15", "call", 400.0)]
    assert abs(e["ratio"] - 2.1) < 0.01                    # store mark still sets fired/ratio
    assert abs(e["time_value_per_contract"] - 23.82) < 0.01  # 143.46 - (519.64 - 400)
    assert abs(e["intrinsic_per_contract"] - 119.64) < 0.01
    assert abs(e["quote_ratio"] - 2.557) < 0.01
    assert e["time_value_note"] == "test"


def test_quote_fn_none_or_failure_reports_unavailable_never_guesses():
    out = loss_trigger_sweep([_ibm_400c()], 1.5, quote_fn=lambda *a: None)
    e = out["fired"][0]
    assert e["time_value_per_contract"] is None and "unavailable" in e["time_value_note"]
    def boom(*a):
        raise RuntimeError("api down")
    e2 = loss_trigger_sweep([_ibm_400c()], 1.5, quote_fn=boom)["fired"][0]
    assert e2["time_value_per_contract"] is None and "quote failed" in e2["time_value_note"]


def test_no_quote_fn_is_byte_identical_to_before():
    a = loss_trigger_sweep([_ibm_400c()], 1.5)
    assert "time_value_per_contract" not in a["fired"][0]


def test_put_time_value_uses_put_intrinsic():
    rec = _short_call(sym="ABT", basis=-500.0, per_ct_mark=7.05)
    rec["option"].update({"type": "put", "strike": 195.0, "expiration": "2026-10-16"})
    e = loss_trigger_sweep([rec], 1.5, quote_fn=lambda *a: {"mark": 7.60, "spot": 208.45, "source": "t"})["watch"][0]
    assert e["intrinsic_per_contract"] == 0.0 and abs(e["time_value_per_contract"] - 7.60) < 0.01


# QF-040: remaining-rent readout beside the resting-order rule.
def _mu_1250c():
    rec = _short_call(sym="TXN", basis=-620.0, per_ct_mark=5.10)
    rec["option"].update({"strike": 1250.0, "expiration": "2026-09-25"})
    return rec


def test_remaining_rent_readout_with_floor():
    q = lambda *a: {"mark": 5.10, "spot": 1016.0, "source": "t"}
    e = loss_trigger_sweep([_mu_1250c()], 1.5, quote_fn=q, today="2026-09-09", rent_floor_pct=7.5)["watch"][0]
    assert e["days_left"] == 16
    assert abs(e["capture_pct"] - 17.7) < 0.2                 # 1 - 5.10/6.20
    assert abs(e["remaining_rent_ann_pct"] - 11.45) < 0.1     # 5.10/1016*365/16
    assert e["rent_floor_pct"] == 7.5 and e["under_rent_floor"] is False
    assert e["rent_denominator"] == "spot"


def test_remaining_rent_flags_under_floor_and_uses_time_value_not_intrinsic():
    q = lambda *a: {"mark": 2.0, "spot": 1016.0, "source": "t"}
    e = loss_trigger_sweep([_mu_1250c()], 1.5, quote_fn=q, today="2026-09-15", rent_floor_pct=7.5)["watch"][0]
    assert e["days_left"] == 10 and e["under_rent_floor"] is True   # 2/1016*365/10 = 7.19%
    # ITM leg: only time value counts as rent
    rec = _ibm_400c()
    e2 = loss_trigger_sweep([rec], 1.5, quote_fn=lambda *a: {"mark": 143.46, "spot": 519.64, "source": "t"},
                            today="2026-09-09", rent_floor_pct=7.5)["fired"][0]
    assert abs(e2["remaining_rent_ann_pct"] - (23.82 / 519.64 * 365 / 128 * 100)) < 0.05


def test_remaining_rent_absent_without_floor_or_today_and_put_uses_strike():
    q = lambda *a: {"mark": 7.60, "spot": 208.45, "source": "t"}
    rec = _short_call(sym="ABT", basis=-500.0, per_ct_mark=7.05)
    rec["option"].update({"type": "put", "strike": 195.0, "expiration": "2026-10-16"})
    e = loss_trigger_sweep([rec], 1.5, quote_fn=q)["watch"][0]
    assert "remaining_rent_ann_pct" not in e
    e2 = loss_trigger_sweep([rec], 1.5, quote_fn=q, today="2026-09-09", rent_floor_pct=7.5)["watch"][0]
    assert e2["rent_denominator"] == "strike" and abs(e2["remaining_rent_ann_pct"] - (7.60 / 195 * 365 / 37 * 100)) < 0.05
    e3 = loss_trigger_sweep([rec], 1.5, quote_fn=q, today="2026-09-09")["watch"][0]
    assert e3["rent_floor_pct"] is None and e3["under_rent_floor"] is None


# QF-043: a leg the store never re-marks can read past the
# line on the scan's own DELAYED quote while its store ratio sits at 1.0 — the
# stale-store-mark case. quote_fired is a readout line.
def test_quote_ratio_past_the_line_is_reported_as_quote_fired_not_fired():
    rec = _short_call(sym="TSLA", basis=-154.0, per_ct_mark=1.54)   # store ratio 1.0
    out = loss_trigger_sweep([rec], 1.5, quote_fn=lambda *a: {"mark": 3.10, "spot": 369.67, "source": "t"})
    assert out["fired"] == []                       # the store ratio stays hers
    (e,) = out["quote_fired"]
    assert e["symbol"] == "TSLA" and e["quote_fired"] is True and e["fired"] is False
    assert abs(e["quote_ratio"] - 2.013) < 0.01
    assert out["watch"][0] is e                      # still listed under watch too


def test_quote_fired_is_false_without_a_quote_and_absent_from_fired_list():
    out = loss_trigger_sweep([_short_call(sym="TSLA", basis=-154.0, per_ct_mark=1.54)], 1.5)
    assert out["quote_fired"] == [] and out["watch"][0]["quote_fired"] is False
    fired = loss_trigger_sweep([_short_call()], 1.5, quote_fn=lambda *a: {"mark": 17.55, "spot": 300.0, "source": "t"})
    assert fired["fired"][0]["quote_fired"] is True and fired["quote_fired"] == []  # fired stays fired, not double-listed


# --- mutation guard (phase 1, item 10): the line fires AT 1.5x, not past it ----
# Her written lines are the level itself ("mark 7.50" on a 5.00 credit). Every
# existing example sat far past the line, so `>=` -> `>` survived the suite.

def test_sweep_fires_exactly_at_the_trigger_multiple():
    at = loss_trigger_sweep([_short_call(sym="ABT", basis=-500.0, per_ct_mark=7.50)], 1.5)
    assert [e["symbol"] for e in at["fired"]] == ["ABT"] and at["fired"][0]["ratio"] == 1.5
    under = loss_trigger_sweep([_short_call(sym="ABT", basis=-500.0, per_ct_mark=7.49)], 1.5)
    assert under["fired"] == [] and len(under["watch"]) == 1


def test_quote_fired_exactly_at_the_trigger_multiple():
    # store mark flat at 1.0x; the delayed quote reads exactly 1.5x
    rec = _short_call(sym="NVDA", basis=-500.0, per_ct_mark=5.00)
    out = loss_trigger_sweep([rec], 1.5,
                             quote_fn=lambda *a: {"mark": 7.50, "spot": 400.0, "source": "t"})
    assert [e["symbol"] for e in out["quote_fired"]] == ["NVDA"]
    assert out["watch"][0]["quote_fired"] is True and out["watch"][0]["fired"] is False


def test_loss_side_review_triggers_exactly_at_the_multiple():
    from bookrisk import loss_side_review
    assert loss_side_review(credit=5.00, mark=7.50, trigger_multiple=1.5)["triggered"] is True
    assert loss_side_review(credit=5.00, mark=7.49, trigger_multiple=1.5)["triggered"] is False
