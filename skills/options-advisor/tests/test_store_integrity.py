"""Ingest data integrity (audit 2026-07-29, F-A4 / F-A10).

Three measured defects:
  F-A4  `_check_required` checked the option block by MEMBERSHIP only, so
        `strike: None` validated, stored as `...putNone_None...json`, and two
        different null-strike legs on one symbol collided onto one record.
        SKILL.md:82-83 says such a record CANNOT be stored.
  F-A10 `save_position` was an unconditional whole-file overwrite with no merge
        and no `as_of` guard. 59% of store/positions' bytes were model-authored
        `note`/`close_note` narrative, and `note` is not in the documented
        schema — so an agent normalizing a re-drop BY THE BOOK destroyed it.
        A schema-conformant re-drop of a closed position also stripped
        `status`/`closed_on`/`realized_pnl` and resurrected it as OPEN.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

import datastore
from datastore import load_positions, save_position, validate_position


def _opt(**over):
    rec = {
        "broker": "robinhood", "symbol": "NVDA", "instrument": "option",
        "quantity": -1, "as_of": "2026-07-20",
        "option": {"type": "put", "strike": 200.0,
                   "expiration": "2026-08-21", "side": "short"},
    }
    rec.update(over)
    return rec


# --- F-A4: a null strike is not storable ------------------------------------

@pytest.mark.parametrize("field", ["strike", "expiration", "type"])
def test_none_in_option_block_is_rejected(field):
    """Unrecoverable fields: nothing else in the record implies them."""
    rec = _opt()
    rec["option"][field] = None
    with pytest.raises(ValueError, match="option block"):
        validate_position(rec)


def test_null_side_is_RECOVERED_when_the_sign_is_unambiguous():
    """B-019: `side` is the one option field the record can imply.

    A negative quantity means short, full stop — so recovering it beats
    rejecting a record whose meaning is not actually in doubt. This is the
    write half of the two-convention fix; `option_side` is the read half.
    """
    rec = _opt(quantity=-1)          # negative == short
    rec["option"]["side"] = None
    out = validate_position(rec)
    assert out["option"]["side"] == "short" and out["quantity"] == 1


def test_null_side_is_still_REJECTED_when_the_sign_is_ambiguous():
    """A positive quantity with no side could be either under the old
    convention, so guessing "long" would launder an invalid record."""
    rec = _opt(quantity=1)
    rec["option"]["side"] = None
    with pytest.raises(ValueError, match="option block"):
        validate_position(rec)


def test_null_strike_never_reaches_disk(tmp_path):
    rec = _opt()
    rec["option"]["strike"] = None
    with pytest.raises(ValueError):
        save_position(rec, tmp_path)
    assert list((tmp_path / "positions").glob("*.json")) == [] or \
        not any("None" in p.name for p in (tmp_path / "positions").glob("*.json"))


def test_apply_ingest_refuses_the_null_strike_record(tmp_path):
    import ingest
    rec = _opt()
    rec["record_type"] = "position"
    rec["option"]["strike"] = None
    plan = ingest.plan_ingest([rec])
    assert plan["errors"], "plan_ingest should have flagged the null strike"


# --- F-A10: re-ingest merges, it does not destroy ---------------------------

def test_reingest_preserves_fields_the_new_record_omits(tmp_path):
    rich = _opt(as_of="2026-07-20")
    rich["option"].update({"delta": -0.21, "iv": 0.55})
    rich.update({"cost_basis": 12.4, "mark": 8.1,
                 "note": "exit plan: close at 50% or on a break of 195"})
    save_position(rich, tmp_path)

    thin = _opt(as_of="2026-07-28")          # schema-conformant, no note/greeks
    save_position(thin, tmp_path)

    got = load_positions(tmp_path)[0]
    assert got["note"] == "exit plan: close at 50% or on a break of 195"
    assert got["cost_basis"] == 12.4
    assert got["option"]["delta"] == -0.21
    assert got["as_of"] == "2026-07-28", "newer snapshot should win on as_of"


def test_reingest_refuses_to_move_as_of_backwards(tmp_path):
    save_position(_opt(as_of="2026-07-28"), tmp_path)
    with pytest.raises(ValueError, match="as_of"):
        save_position(_opt(as_of="2026-06-01"), tmp_path)
    assert load_positions(tmp_path)[0]["as_of"] == "2026-07-28"


def test_same_as_of_reingest_is_allowed(tmp_path):
    """B-019 changed the STORED REPRESENTATION, not the meaning.

    Shorts are now written in one canonical convention (positive magnitude +
    explicit `side`) instead of a negative quantity, so this asserts what the
    test was always really about — that the second ingest took effect — via
    `signed_contracts`, which is the accessor every consumer must now use.
    """
    from datastore import signed_contracts
    save_position(_opt(as_of="2026-07-28"), tmp_path)
    save_position(_opt(as_of="2026-07-28", quantity=-2), tmp_path)
    got = load_positions(tmp_path)[0]
    assert signed_contracts(got) == -2                  # meaning survived
    assert got["quantity"] == 2 and got["option"]["side"] == "short"  # canonical form


def test_closed_position_is_not_resurrected_as_open(tmp_path):
    closed = _opt(as_of="2026-07-20", quantity=0)
    closed.update({"status": "closed", "closed_on": "2026-07-20",
                   "realized_pnl": 420.0, "close_note": "assigned"})
    save_position(closed, tmp_path)

    # A routine refresh that knows nothing about the close.
    save_position(_opt(as_of="2026-07-28", quantity=0), tmp_path)

    got = load_positions(tmp_path)[0]
    assert got["status"] == "closed"
    assert got["realized_pnl"] == 420.0
    assert got["close_note"] == "assigned"


def test_explicit_reopen_is_still_possible(tmp_path):
    """Merging must not make a genuine state change impossible.

    Tightened for B-036: the re-opened leg is a NEW lifecycle, so it must not
    inherit the old close's fields — the merge used to carry closed_on /
    close_note / realized_pnl / close_price onto the live leg (seen on two
    re-opened short calls).
    """
    closed = _opt(quantity=0, as_of="2026-07-20")
    closed.update({"status": "closed", "closed_on": "2026-07-20",
                   "close_note": "bought back", "realized_pnl": 918.0,
                   "close_price": 0.42})
    save_position(closed, tmp_path)
    save_position(_opt(quantity=-1, as_of="2026-07-28", status="open"), tmp_path)
    live = _live(tmp_path)
    assert live["status"] == "open"
    for f in ("closed_on", "close_note", "realized_pnl", "close_price"):
        assert f not in live, f"re-opened leg inherited {f} from the closed lifecycle"


# --- B-036: a re-open archives the closed lifecycle instead of merging -------
# Evidence: two short calls at two brokers, each re-opened after a full close
# (one's first-cycle realized gain went uncounted for weeks)
# — both merged onto their closed record, so the live leg
# carried the dead lifecycle's close fields and the realized P&L was either
# double-counted, zero-counted, or overwritten on the next close.

def _live(store):
    live = [p for p in load_positions(store) if datastore.is_open(p)]
    assert len(live) == 1, live
    return live[0]


def _closed_cycle(**over):
    closed = _opt(quantity=0, as_of="2026-07-20")
    closed.update({"status": "closed", "closed_on": "2026-07-20",
                   "close_note": "bought back at 0.42", "realized_pnl": 918.0,
                   "close_price": 0.42})
    closed.update(over)
    return closed


def _archive_path(store, closed_on="2026-07-20"):
    key = datastore._position_key(_opt())
    return store / "positions" / f"{key}__archived-closed-{closed_on}.json"


def test_reopen_without_status_writes_a_fresh_lifecycle(tmp_path):
    """A plain fill drop (no status stated) is the real-world shape of a re-open."""
    save_position(_closed_cycle(), tmp_path)
    save_position(_opt(quantity=-1, as_of="2026-08-14", cost_basis=3.1), tmp_path)
    live = _live(tmp_path)
    assert live.get("status") != "closed"
    assert live["as_of"] == "2026-08-14" and live["cost_basis"] == 3.1
    for f in ("closed_on", "close_note", "realized_pnl", "close_price"):
        assert f not in live, f"re-opened leg inherited {f}"


def test_reopen_archives_the_closed_lifecycle_intact(tmp_path):
    save_position(_closed_cycle(), tmp_path)
    save_position(_opt(quantity=-1, as_of="2026-08-14"), tmp_path)
    arch = _archive_path(tmp_path)
    assert arch.exists(), sorted((tmp_path / "positions").iterdir())
    got = json.loads(arch.read_text())
    assert got["quantity"] == 0
    assert got["status"] == "closed"
    assert got["closed_on"] == "2026-07-20"
    assert got["realized_pnl"] == 918.0
    assert got["close_note"] == "bought back at 0.42"
    assert got["close_price"] == 0.42


def test_archived_realized_pnl_is_counted_exactly_once(tmp_path):
    import portfolio
    save_position(_closed_cycle(), tmp_path)
    save_position(_opt(quantity=-1, as_of="2026-08-14"), tmp_path)
    inc = portfolio.summarize_realized(tmp_path)["realized_income"]
    assert inc["totals"]["option_premium_realized"] == 918.0
    assert inc["by_month"] == {"2026-07": {"option_premium_realized": 918.0,
                                            "assignment_equity_realized": 0.0}}
    assert inc["closed_missing_realized_pnl"] == 0   # the live leg contributes nothing


def test_archive_loads_as_closed_and_live_leg_as_open(tmp_path):
    save_position(_closed_cycle(), tmp_path)
    save_position(_opt(quantity=-1, as_of="2026-08-14"), tmp_path)
    recs = load_positions(tmp_path)
    assert len(recs) == 2
    assert sorted(datastore.is_open(r) for r in recs) == [False, True]


def test_redrop_of_still_closed_record_merges_in_place_no_archive(tmp_path):
    """F-A10 unchanged: a refresh that still shows the leg closed is a merge."""
    save_position(_closed_cycle(), tmp_path)
    save_position(_opt(quantity=0, as_of="2026-07-28"), tmp_path)
    recs = load_positions(tmp_path)
    assert len(recs) == 1
    assert recs[0]["status"] == "closed"
    assert recs[0]["realized_pnl"] == 918.0
    assert recs[0]["as_of"] == "2026-07-28"
    assert not _archive_path(tmp_path).exists()


def test_reopen_refuses_when_closed_record_has_no_close_date(tmp_path):
    """Never invent a close date: a dateless close is unauditable."""
    key = datastore._position_key(_opt())
    path = tmp_path / "positions" / f"{key}.json"
    path.parent.mkdir(parents=True)
    dateless = _opt(quantity=0, as_of="2026-07-20")
    dateless.update({"status": "closed", "realized_pnl": 918.0})
    path.write_text(json.dumps(dateless))          # bypass the write-side guard
    with pytest.raises(ValueError, match=key):
        save_position(_opt(quantity=-1, as_of="2026-08-14"), tmp_path)
    assert json.loads(path.read_text()) == dateless
    assert list((tmp_path / "positions").glob("*archived*")) == []


def test_reopen_refuses_archive_name_collision_and_touches_nothing(tmp_path):
    save_position(_closed_cycle(), tmp_path)
    arch = _archive_path(tmp_path)
    arch.write_text('{"sentinel": true}')
    key = datastore._position_key(_opt())
    path = tmp_path / "positions" / f"{key}.json"
    before = path.read_text()
    with pytest.raises(ValueError, match=str(arch)):
        save_position(_opt(quantity=-1, as_of="2026-08-14"), tmp_path)
    assert path.read_text() == before
    assert arch.read_text() == '{"sentinel": true}'


def test_reopen_dated_before_the_close_is_still_refused(tmp_path):
    save_position(_closed_cycle(), tmp_path)
    with pytest.raises(ValueError, match="as_of"):
        save_position(_opt(quantity=-1, as_of="2026-07-10"), tmp_path)
    recs = load_positions(tmp_path)
    assert len(recs) == 1 and recs[0]["status"] == "closed"
    assert not _archive_path(tmp_path).exists()


def test_writes_are_atomic(tmp_path):
    save_position(_opt(), tmp_path)
    assert list((tmp_path / "positions").glob("*.tmp")) == []


# --- F-A10b: check_freshness stops crying about closed positions ------------

def test_check_freshness_ignores_closed_positions():
    import portfolio
    closed = _opt(quantity=0, as_of="2026-01-01")
    closed["status"] = "closed"
    warnings = portfolio.check_freshness([closed], today="2026-07-29")
    assert warnings == [], f"closed positions are not stale data: {warnings}"


def test_check_freshness_still_flags_a_stale_open_position():
    import portfolio
    stale = _opt(quantity=-1, as_of="2026-01-01")
    assert portfolio.check_freshness([stale], today="2026-07-29")


# --- F-A5: the sign validator is visible in the prescribed prompt -----------

def test_missing_data_prompt_surfaces_wrong_signed_delta():
    import completeness
    rec = _opt()
    rec["option"]["delta"] = 0.21          # positive delta on a PUT
    report = completeness.check_position(rec)
    assert report["inconsistent"], "check_position should flag the sign"
    prompt = completeness.missing_data_prompt(report)
    assert "wrong-signed" in prompt
    assert "option.delta" in prompt


def test_sign_warning_leads_the_prompt():
    """Wrong-signed data is silent and worse than missing data, so it goes first."""
    import completeness
    rec = _opt()
    rec["option"]["delta"] = 0.21
    prompt = completeness.missing_data_prompt(completeness.check_position(rec))
    assert prompt.index("wrong-signed") < prompt.index("please also share")


def test_clean_record_prompt_has_no_sign_warning():
    import completeness
    rec = _opt()
    rec["option"]["delta"] = -0.21
    assert "wrong-signed" not in completeness.missing_data_prompt(
        completeness.check_position(rec))


# --- F-A9: the trade ledger finally has a reader -----------------------------

def test_summarize_realized_reads_the_trade_ledger(tmp_path):
    import portfolio
    from datastore import save_trade
    save_trade({"broker": "rh", "symbol": "NVDA", "action": "buy",
                "instrument": "equity", "quantity": 100, "price": 180.0,
                "timestamp": "2026-07-01T15:00:00"}, tmp_path)
    save_trade({"broker": "rh", "symbol": "NVDA", "action": "sell",
                "instrument": "equity", "quantity": 100, "price": 200.0,
                "timestamp": "2026-07-20T15:00:00",
                "note": "shares delivered on assignment"}, tmp_path)
    s = portfolio.summarize_realized(tmp_path)
    assert s["total"] == 2
    assert s["by_symbol"]["NVDA"]["opens"] == 1
    assert s["by_symbol"]["NVDA"]["closes"] == 1
    assert s["assignments"] == 1
    assert s["by_symbol"]["NVDA"]["last"] == "2026-07-20T15:00:00"


def test_summarize_realized_refuses_to_guess_pnl(tmp_path):
    """A guessed open/close pairing would be the F-A2 invented-number failure."""
    import portfolio
    s = portfolio.summarize_realized(tmp_path)
    assert s["realized_pnl"] is None
    assert "guessed" in s["note"]


def test_summarize_realized_filters_by_symbol(tmp_path):
    import portfolio
    from datastore import save_trade
    for sym in ("NVDA", "AMD"):
        save_trade({"broker": "rh", "symbol": sym, "action": "buy",
                    "instrument": "equity", "quantity": 1, "price": 1.0,
                    "timestamp": "2026-07-01T15:00:00"}, tmp_path)
    assert portfolio.summarize_realized(tmp_path, symbol="AMD")["total"] == 1
