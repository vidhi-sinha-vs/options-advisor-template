

# --- canonical short/long sign (B-019) -------------------------------------
#
# The store grew TWO conventions for a short option: a NEGATIVE quantity
# (-1) and a POSITIVE quantity with side="short" (both shapes were on
# file). Consumers disagreed about which was authoritative:
# screener._held_capacity under-counted coverage, and bookrisk.stress_book
# multiplies by the SIGNED quantity, so a positive-quantity short call stressed
# as if it were LONG. Normalise on write; resolve BOTH conventions on read.

import datastore as ds


def _opt(side=None, qty=1, kind="call"):
    rec = {"symbol": "AAA", "broker": "b", "instrument": "option", "quantity": qty,
           "as_of": "2026-07-30",
           "option": {"type": kind, "strike": 100.0, "expiration": "2026-08-21"}}
    if side:
        rec["option"]["side"] = side
    return rec


def test_option_side_resolves_both_conventions():
    assert ds.option_side(_opt("short", 1)) == "short"
    assert ds.option_side(_opt(None, -1)) == "short"      # sign alone marks short
    assert ds.option_side(_opt("short", -1)) == "short"   # both agree
    assert ds.option_side(_opt("long", 2)) == "long"
    assert ds.option_side(_opt(None, 2)) == "long"


def test_negative_quantity_wins_over_a_contradictory_long_side():
    """A record saying side=long with a negative quantity is short. Sign is
    physical; `side` is a label that has been wrong in this store."""
    assert ds.option_side(_opt("long", -1)) == "short"


def test_signed_contracts_is_negative_for_shorts_either_way():
    assert ds.signed_contracts(_opt("short", 3)) == -3
    assert ds.signed_contracts(_opt(None, -3)) == -3
    assert ds.signed_contracts(_opt("long", 3)) == 3


def test_contract_count_is_always_the_magnitude():
    assert ds.contract_count(_opt("short", 3)) == 3
    assert ds.contract_count(_opt(None, -3)) == 3


def test_equity_signed_and_count_pass_through():
    eq = {"symbol": "AAA", "broker": "b", "instrument": "equity", "quantity": 250}
    assert ds.signed_contracts(eq) == 250 and ds.contract_count(eq) == 250


def test_validate_position_normalises_a_negative_short_on_write():
    rec = ds.validate_position(_opt(None, -2))
    assert rec["quantity"] == 2                 # magnitude
    assert rec["option"]["side"] == "short"     # side made explicit
    assert ds.signed_contracts(rec) == -2       # meaning preserved


def test_validate_position_leaves_a_clean_record_alone():
    rec = ds.validate_position(_opt("short", 2))
    assert rec["quantity"] == 2 and rec["option"]["side"] == "short"


def test_validate_trade_normalises_the_same_way():
    t = {"symbol": "AAA", "broker": "b", "instrument": "option", "action": "sell_to_open",
         "quantity": -2, "price": 1.0, "timestamp": "2026-07-30T11:05:00",
         "option": {"type": "call", "strike": 100.0, "expiration": "2026-08-21"}}
    out = ds.validate_trade(t)
    assert out["quantity"] == 2 and out["option"]["side"] == "short"


def test_zero_quantity_stays_zero_and_side_is_none():
    rec = _opt("short", 0)
    assert ds.signed_contracts(rec) == 0
    assert ds.option_side(rec) == "short"       # a closed short is still a short leg


def _open_short_put(qty, cost_basis, as_of="2026-08-05"):
    return {
        "symbol": "FTNT", "broker": "robinhood", "instrument": "option",
        "quantity": qty, "as_of": as_of, "cost_basis": cost_basis,
        "option": {"strike": 140.0, "expiration": "2026-09-18",
                   "type": "put", "side": "short"},
    }


def test_quantity_change_without_restated_basis_raises(tmp_path):
    # QF-019: a doubled-leg artifact — doubling a leg while the old lot's
    # cost_basis silently carried produced a phantom 1.88x loss-trigger fire.
    import pytest as _pytest
    ds.save_position(_open_short_put(1, -205.0), tmp_path)
    with _pytest.raises(ValueError, match="cost_basis"):
        ds.save_position(_open_short_put(2, None, as_of="2026-08-10"), tmp_path)


def test_quantity_change_with_restated_basis_merges(tmp_path):
    ds.save_position(_open_short_put(1, -205.0), tmp_path)
    ds.save_position(_open_short_put(2, -365.0, as_of="2026-08-10"), tmp_path)
    recs = [r for r in ds.load_positions(tmp_path)
            if r.get("instrument") == "option" and r.get("symbol") == "FTNT"]
    assert len(recs) == 1
    assert recs[0]["quantity"] == 2
    assert recs[0]["cost_basis"] == -365.0


def test_quantity_change_with_carried_old_total_raises(tmp_path):
    # QF-064: an assignment — the lot was cut and the
    # pre-assignment total basis was re-sent unchanged, so the QF-019 guard
    # read it as restated; the broker's own average cost disagreed for 12
    # weeks before anyone compared them.
    import pytest as _pytest
    ds.save_position(_open_short_put(2, -365.0), tmp_path)
    with _pytest.raises(ValueError, match="carried unchanged"):
        ds.save_position(_open_short_put(1, -365.0, as_of="2026-08-10"), tmp_path)
    # a genuinely restated total still merges
    ds.save_position(_open_short_put(1, -182.5, as_of="2026-08-10"), tmp_path)
    recs = [r for r in ds.load_positions(tmp_path)
            if r.get("instrument") == "option" and r.get("symbol") == "FTNT"]
    assert recs[0]["quantity"] == 1 and recs[0]["cost_basis"] == -182.5


def test_full_close_is_exempt_from_the_basis_carry_guards(tmp_path):
    # QF-065: the morning after QF-064 landed, two
    # resting buy-to-closes were refused as "carried
    # unchanged" — a full close has no lot left to restate. closed_on +
    # quantity 0 passes with the old basis carried, with it omitted, and
    # stamps status closed; a PARTIAL close (quantity remaining) still trips.
    import pytest as _pytest
    ds.save_position(_open_short_put(2, -365.0), tmp_path)
    close = _open_short_put(0, -365.0, as_of="2026-08-10")
    close["closed_on"] = "2026-08-10"
    ds.save_position(close, tmp_path)
    recs = [r for r in ds.load_positions(tmp_path)
            if r.get("instrument") == "option" and r.get("symbol") == "FTNT"]
    assert recs[0]["quantity"] == 0 and recs[0]["status"] == "closed"
    assert recs[0]["cost_basis"] == -365.0
    ds.save_position(_open_short_put(2, -365.0, as_of="2026-08-11"), tmp_path)  # reopen (archives)
    close2 = _open_short_put(0, None, as_of="2026-08-12")
    close2["closed_on"] = "2026-08-12"
    ds.save_position(close2, tmp_path)
    recs = [r for r in ds.load_positions(tmp_path)
            if r.get("instrument") == "option" and r.get("symbol") == "FTNT"]
    assert recs[0]["status"] == "closed" and recs[0]["cost_basis"] == -365.0
    ds.save_position(_open_short_put(2, -365.0, as_of="2026-08-13"), tmp_path)
    partial = _open_short_put(1, -365.0, as_of="2026-08-14")
    partial["closed_on"] = "2026-08-14"
    with _pytest.raises(ValueError, match="carried unchanged"):
        ds.save_position(partial, tmp_path)


def test_same_quantity_remark_still_carries_sticky_basis(tmp_path):
    ds.save_position(_open_short_put(1, -205.0), tmp_path)
    ds.save_position(_open_short_put(1, None, as_of="2026-08-10"), tmp_path)
    recs = [r for r in ds.load_positions(tmp_path)
            if r.get("instrument") == "option" and r.get("symbol") == "FTNT"]
    assert recs[0]["cost_basis"] == -205.0


def test_closed_on_stamps_status_closed(tmp_path):
    # QF-028: a false unstored-close flag — a fully closed leg
    # (closed_on set, quantity 0) with no status field read as open to every
    # status-defaulting reader. Quantity remaining = partial close, no stamp.
    rec = _open_short_put(0, -205.0)
    rec["closed_on"] = "2026-08-20"
    ds.save_position(rec, tmp_path)
    stored = ds.load_positions(tmp_path)[0]
    assert stored["status"] == "closed"
    partial = _open_short_put(1, -205.0)
    partial["symbol"] = "COHR"
    partial["closed_on"] = "2026-08-20"   # one lot closed, one still open
    ds.save_position(partial, tmp_path)
    kept = [r for r in ds.load_positions(tmp_path) if r["symbol"] == "COHR"][0]
    assert kept.get("status") != "closed"


def test_status_closed_without_closed_on_raises(tmp_path):
    import pytest as _pytest
    rec = _open_short_put(1, -205.0)
    rec["status"] = "closed"
    with _pytest.raises(ValueError, match="closed_on"):
        ds.save_position(rec, tmp_path)


def test_remark_after_close_keeps_status_closed(tmp_path):
    # A thinner re-drop must not resurrect a closed leg as open: closed_on is
    # sticky, and the stamp re-applies on every merge.
    rec = _open_short_put(0, -205.0)
    rec["closed_on"] = "2026-08-20"
    ds.save_position(rec, tmp_path)
    ds.save_position(_open_short_put(0, None, as_of="2026-08-21"), tmp_path)
    stored = ds.load_positions(tmp_path)[0]
    assert stored["status"] == "closed"
    assert stored["closed_on"] == "2026-08-20"


# --- entry greeks on option trades (B: entry-greeks-on-trades, 2026-10-07) ----
#
# A fill card gives the delta and IV she traded AT; the position store only ever
# holds the CURRENT greeks, so the entry delta that feeds the FW-2.6 0.80-0.85
# LEAP gate and FW-5.7's 0.92 line was never recorded. Three RECOMMENDED fields
# on the trade's option block, never defaulted, and provenance is mandatory
# whenever a value is stated.

def _open_trade(action="sell_to_open", kind="call", **opt):
    o = {"type": kind, "strike": 100.0, "expiration": "2026-12-18", "side": "short"}
    o.update(opt)
    return {"symbol": "AAA", "broker": "b", "instrument": "option", "action": action,
            "quantity": 1, "price": 2.50, "timestamp": "2026-10-07T10:15:00",
            "option": o}


def test_validate_trade_accepts_entry_greeks_with_provenance():
    out = ds.validate_trade(_open_trade(delta=0.31, iv=0.42, greeks_source="broker"))
    assert out["option"]["delta"] == 0.31
    assert out["option"]["iv"] == 0.42
    assert out["option"]["greeks_source"] == "broker"


def test_entry_greeks_round_trip_through_save_and_load(tmp_path):
    ds.save_trade(_open_trade(delta=-0.28, iv=0.55, greeks_source="stated", kind="put"),
                  tmp_path)
    (stored,) = ds.load_trades(tmp_path)
    assert stored["option"]["delta"] == -0.28
    assert stored["option"]["iv"] == 0.55
    assert stored["option"]["greeks_source"] == "stated"


def test_every_enum_value_is_accepted():
    for src in ("broker", "delayed", "stated", "model"):
        ds.validate_trade(_open_trade(delta=0.8, greeks_source=src))


def test_invalid_greeks_source_is_rejected():
    import pytest
    with pytest.raises(ValueError, match="greeks_source"):
        ds.validate_trade(_open_trade(delta=0.31, greeks_source="guess"))
    with pytest.raises(ValueError, match="greeks_source"):
        ds.validate_trade(_open_trade(greeks_source="Broker"))     # exact enum, no case-folding


def test_delta_without_greeks_source_is_rejected():
    import pytest
    with pytest.raises(ValueError, match="provenance is required"):
        ds.validate_trade(_open_trade(delta=0.31))


def test_iv_without_greeks_source_is_rejected():
    import pytest
    with pytest.raises(ValueError, match="provenance is required"):
        ds.validate_trade(_open_trade(iv=0.42))


def test_non_numeric_entry_greeks_are_rejected():
    import pytest
    with pytest.raises(ValueError):
        ds.validate_trade(_open_trade(delta="0.31", greeks_source="broker"))
    with pytest.raises(ValueError):
        ds.validate_trade(_open_trade(iv=True, greeks_source="broker"))


def test_missing_entry_greeks_are_never_defaulted(tmp_path):
    """A fill card with no greeks stores NO greeks — no None, no 0, no source."""
    ds.save_trade(_open_trade(), tmp_path)
    (stored,) = ds.load_trades(tmp_path)
    for k in ("delta", "iv", "greeks_source"):
        assert k not in stored["option"]


def test_legacy_trade_without_the_block_round_trips_unchanged(tmp_path):
    import copy
    legacy = {"symbol": "AAA", "broker": "b", "instrument": "option",
              "action": "sell_to_open", "quantity": 1, "price": 1.10,
              "timestamp": "2026-07-01T09:31:00",
              "option": {"type": "call", "strike": 100.0, "expiration": "2026-08-21",
                         "side": "short"}}
    before = copy.deepcopy(legacy)
    ds.save_trade(legacy, tmp_path)
    (stored,) = ds.load_trades(tmp_path)
    assert stored == before


def test_equity_trade_ignores_the_greeks_rule():
    """No option block, nothing to validate — an equity fill never trips provenance."""
    t = {"symbol": "AAA", "broker": "b", "instrument": "equity", "action": "buy",
         "quantity": 100, "price": 50.0, "timestamp": "2026-10-07T10:15:00"}
    assert ds.validate_trade(dict(t)) == t
