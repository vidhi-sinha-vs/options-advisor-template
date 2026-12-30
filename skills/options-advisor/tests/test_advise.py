"""The gates get a caller (audit 2026-11-24, F-C9; phase 2).

`filter.evaluate_candidate`, `regime.recommend` and most of `bookrisk` had no
caller in `scripts/`: every advise turn hand-assembled the gate inputs, which
is where `return_20d` and, later, `structure` went missing.
Doctrine under test:

* `build_candidate` NEVER invents a value — what it cannot source is in
  `missing` / `asked`, and every standing answer it reuses is in `assumed`
  with the fact it came from (the point is to assume and SAY so, not to ask
  again: assignment from the machine-read `assignment-rulings` fact, ownership
  from what she holds or lists as own-worthy, the risk level as last declared);
* only a CONFIRMED earnings date ever sets `event_within_15d`;
* `gate` does not gate an incomplete candidate, keeps the engine's raw reasons
  beside a plain-language version, and a check that lacked an input reads
  "not run: <input missing>" — never "passed";
* `find_trades` is a BOUNDED forward search: the band is `regime.recommend`'s
  own, it is never widened, contracts are chosen by closeness to the band
  midpoint and never by premium, and every reject is returned beside every
  pass (the anti-shopping guarantee).

ALL fixtures are synthetic — invented holdings, prices, rulings and dates.
"""
import json
import re
from pathlib import Path

import pytest

import filter as gatefilter
import ledger
import optmath
import regime
import screener
from datastore import save_position, save_snapshot, save_trade

import advise

TODAY = "2026-11-24"
IDS = re.compile(r"\b(QF|FW|B|G|CL|DR|RW|ST|E)-\d+|§\d")
E1, E2, E3 = "2026-12-18", "2026-12-24", "2026-12-31"       # 24, 30 and 37 days out
TOO_SOON, TOO_FAR = "2026-12-11", "2027-01-15"              # 17 and 52 days out


# ----------------------------------------------------------------- fixtures

@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """No test in this file may reach the market-data feed: `build_candidate`
    fetches a context itself when it is given no scan entry, so the default
    fetch is replaced by a failure (a test that wants one injects `context_for`)."""
    import marketdata

    def down(*a, **k):
        raise RuntimeError("market data is switched off in tests")
    monkeypatch.setattr(marketdata, "build_market_context", down)


def _fact(memory_dir, name, body, description="synthetic test fact", source="stated",
          updated=TODAY):
    memory_dir = Path(str(memory_dir))
    memory_dir.mkdir(parents=True, exist_ok=True)
    (memory_dir / f"{name}.md").write_text(
        f"---\nname: {name}\ndescription: {description}\ntype: parameter\n"
        f"source: {source}\ncreated: {TODAY}\nupdated: {updated}\n---\n\n{body}\n")


def entry(sym="NVDA", **over):
    e = {"symbol": sym, "price_regime": "sideways", "iv_regime": "normal", "return_20d": 0.02,
         "chain_liquid": True, "spot": 100.0, "atm_iv": 0.40}
    e.update(over)
    return e


@pytest.fixture
def world(tmp_path):
    store, mem = tmp_path / "store", tmp_path / "mem"
    store.mkdir()
    _fact(mem, "earnings-calendar",
          "NVDA: 2027-02-24, confirmed, issuer notice\n"
          "MSFT: 2026-12-02, confirmed, issuer notice\n"
          "AVGO: 2026-12-11, estimated, broker relay\n"
          "AMD: 2027-02-03, confirmed, issuer notice\n"
          "INTC: 2027-01-28, confirmed, issuer notice")
    _fact(mem, "assignment-rulings",
          "# one line per account and name\n\nfidelity NVDA: yes\nfidelity MSFT: yes\n"
          "fidelity AVGO: yes\nfidelity INTC: yes\nfidelity AMD: no")
    _fact(mem, "csp-lens-params",
          "own_worthy: NVDA, MSFT, AVGO, INTC, AMD\ncap_usd: 50000\niv_ceiling_pct: 80")
    _fact(mem, "weekly-risk-level", "Declared each week; unchanged for sixteen weeks.",
          description="CURRENT: Level 3 — her declared weekly risk level")
    # advise-rebuild (2026-11-24): a call is only eligible at an account approved for
    # options, so the synthetic household has its approvals on file
    _fact(mem, "account-approvals", "fidelity: yes\nrobinhood: yes")
    return {"store": str(store), "mem": str(mem)}


def build(world, sym="NVDA", structure="covered_call", scan_entry="default", **kw):
    se = entry(sym) if scan_entry == "default" else scan_entry
    return advise.build_candidate(sym, structure, scan_entry=se, memory_dir=world["mem"],
                                  store_dir=world["store"], today=TODAY, **kw)


def K(strike, expiry, delta, iv=0.40, price=3.0, kind="call", oi=500):
    return {"strike": float(strike), "expiry": expiry, "type": kind, "delta": delta, "iv": iv,
            "price": price, "open_interest": oi}


def scan_of(*entries, **over):
    """A scan result whose `ranked` holds the given entries (liquid by construction)."""
    ranked = []
    for e in entries:
        e = dict(e)
        e.pop("chain_liquid", None)        # ranked entries do not carry the field
        ranked.append(e)
    r = {"as_of": TODAY, "ranked": ranked, "excluded": [],
         "overwrite_lens": {"candidates": [], "held_no_context": []},
         "technical_readout": {"available": True, "entries": [
             {"symbol": e["symbol"], "spot": e.get("spot"), "price_regime": e.get("price_regime"),
              "return_20d": e.get("return_20d")} for e in ranked]},
         "_hand_built": True}             # its income and put views are filled by `with_views`
    r.update(over)
    return r


# ---- advise-rebuild (2026-11-24): what is eligible is what the readout lists, so
# the fixtures now hold what a real morning holds — shares to write a covered call
# against, and a scan that carries its income and put views. Both are produced by
# the scan's OWN functions over the test's store and memory (never typed in here),
# and neither changes what any test below asserts.

_COVERED = ("covered_call", "coveredcall", "cc")


def _norm(structure):
    return str(structure or "").lower().replace("-", "_").replace(" ", "_")


def hold_shares(world, symbols, structure="covered_call", qty=1000):
    """Give her shares to write a covered call against, for each name she holds none of."""
    if _norm(structure) not in _COVERED:
        return
    from datastore import load_positions
    held = {str(p.get("symbol")).upper() for p in load_positions(world["store"])
            if p.get("instrument") == "equity" and (p.get("quantity") or 0) > 0}
    for sym in dict.fromkeys(str(s).upper() for s in symbols):
        if sym not in held:
            save_position({"broker": "fidelity", "symbol": sym, "instrument": "equity",
                           "quantity": qty, "as_of": TODAY}, world["store"])


def with_views(world, scan):
    """A hand-built scan with the income view, the put view, the approvals note, the
    dated earnings windows and the loss-line sweep a real scan carries."""
    if not isinstance(scan, dict) or not scan.get("_hand_built"):
        return scan
    import readout
    # one market context per name the hand-built scan knows: its ranked entries, and any
    # held name a test typed straight into the income view (excluded for trend, say)
    typed = [e for e in (scan.get("overwrite_lens") or {}).get("candidates") or []]
    ranked = {e["symbol"] for e in scan.get("ranked") or []}
    contexts = [{"realized_vol": 0.30, "realized_vol_12m": 0.32, **e, "chain_liquid": True}
                for e in list(scan.get("ranked") or []) + [e for e in typed if e["symbol"] not in ranked]]
    views = readout.eligibility_blocks(contexts, world["store"], world["mem"], TODAY)
    out = dict(scan)
    for key in ("csp_lens", "account_approvals", "earnings_calendar", "loss_triggers"):
        out.setdefault(key, views[key])
    out["overwrite_lens"] = views["overwrite_lens"]
    return out


# ---- review pass 5 (2026-11-25): a call is not offered until its IV percentile has
# been read (her rule: the read is mandatory for every name a call is written on), so
# an unread reading is its own status and no longer a pass. The tests in this file
# that are about ANOTHER rule need the read out of the way, exactly as a real advise
# turn has it: the helpers below (`find`, `gate`, `rb_find`, `rb_gate`) supply a
# reading at or above both floors for a call structure unless the test passes its
# own, and `ivp=None` leaves it unread for the tests that are about the read itself.

IVP_READ = 70


def _is_call(structure):
    return _norm(structure) in advise._CALL_STRUCTURES


def _read_for(symbols, structure, overrides, ivp):
    """`overrides` with an IV percentile for every call-writing name that has none."""
    if ivp is None or not _is_call(structure):
        return overrides
    out = dict(overrides or {})
    if "iv_percentile" in out:                       # a flat answer: that one name's own
        return out
    names = list(dict.fromkeys(str(s).upper() for s in symbols))
    if len(names) == 1 and any(not isinstance(v, dict) and k != "risk_level"
                               for k, v in out.items()):
        return dict(out, iv_percentile=ivp)          # the flat single-name form stays flat
    for name in names:
        key = next((k for k, v in out.items() if isinstance(v, dict) and str(k).upper() == name),
                   name)
        if "iv_percentile" not in out.get(key, {}):
            out[key] = dict(out.get(key, {}), iv_percentile=ivp)
    return out


def _read_on(bundle, ivp):
    """The bundle with an IV percentile on a call candidate that carries none."""
    cand = bundle.get("candidate") or {}
    if ivp is None or not _is_call(cand.get("structure")) or cand.get("iv_percentile") is not None:
        return bundle
    return dict(bundle, candidate=dict(cand, iv_percentile=ivp))


def find(world, symbols, chain, structure="covered_call", scan=None, hold=True, ivp=IVP_READ,
         **kw):
    kw["overrides"] = _read_for(symbols, structure, kw.get("overrides"), ivp)
    calls = []

    def chain_for(symbol):
        calls.append(symbol)
        c = chain[symbol] if isinstance(chain, dict) else chain
        if isinstance(c, Exception):
            raise c
        return c

    if hold:
        hold_shares(world, symbols, structure)
    scan = with_views(world, scan or scan_of(*[entry(s) for s in symbols]))
    out = advise.find_trades(symbols, structure, scan=scan,
                             memory_dir=world["mem"], store_dir=world["store"],
                             chain_for=chain_for, today=TODAY, **kw)
    out["_chain_calls"] = calls
    return out


def rows(out, sym=None, status=None):
    return [r for r in out["evaluated"]
            if (sym is None or r["symbol"] == sym) and (status is None or r["status"] == status)]


# ---- review pass 6: a proposal is frozen only with a verdict on every rule the
# checks declared and did not test (`advise.record(verdicts=...)`). The tests in
# this file that are about ANOTHER part of `record` supply "holds" for each, as an
# advise turn does once it has applied them; the tests about the verdicts
# themselves call `advise.record` directly.

def _all_hold(result):
    """"holds" on every declared rule — flat for one gate result, per name for a search."""
    hold = {"verdict": "holds", "basis": "synthetic: applied by the test"}
    if "evaluated" not in result:
        return {x["rule"]: dict(hold) for x in result.get("not_applied") or []}
    out = {}
    for r in result["evaluated"]:
        for x in r.get("not_applied") or []:
            out.setdefault(r["symbol"], {})[x["rule"]] = dict(hold)
    return out


def record(store_dir, result, **kw):
    if isinstance(result, dict):
        kw.setdefault("verdicts", _all_hold(result))
    return advise.record(store_dir, result, **kw)


# ============================================================ build_candidate

def test_fills_every_gate_input_the_scan_entry_carries(world):
    b = build(world, scan_entry=entry("NVDA", price_regime="uptrend", iv_regime="high",
                                      return_20d=-0.04))
    c = b["candidate"]
    assert (c["symbol"], c["structure"]) == ("NVDA", "covered_call")
    assert (c["price_regime"], c["iv_regime"], c["return_20d"], c["chain_liquid"]) == \
        ("uptrend", "high", -0.04, True)
    assert set(b) >= {"candidate", "asked", "assumed", "missing"}


def test_a_confirmed_date_outside_the_window_clears_it_and_shows_the_arithmetic(world):
    b = build(world, "NVDA")
    assert b["candidate"]["event_within_15d"] is False
    assert b["event"] == {"date": "2027-02-24", "status": "confirmed", "days": 92,
                          "window_days": gatefilter._EVENT_WINDOW_DAYS,
                          "source": "earnings-calendar"}


def test_a_confirmed_date_inside_the_window_sets_it(world):
    b = build(world, "MSFT")
    assert b["candidate"]["event_within_15d"] is True
    assert b["event"]["days"] == 8


def test_an_estimated_date_stays_none_and_is_missing_with_the_date_to_confirm(world):
    b = build(world, "AVGO")
    assert b["candidate"]["event_within_15d"] is None
    m = [x for x in b["missing"] if x["field"] == "event_within_15d"]
    assert len(m) == 1 and m[0]["date_to_confirm"] == "2026-12-11"
    assert "estimate" in m[0]["detail"]


def test_the_scan_entrys_own_event_flag_never_overrides_the_calendar(world):
    b = build(world, "AVGO", scan_entry=entry("AVGO", event_within_15d=False))
    assert b["candidate"]["event_within_15d"] is None


def test_a_name_absent_from_the_calendar_is_missing_never_assumed_clear(world):
    b = build(world, "TSLA", scan_entry=entry("TSLA"))
    assert b["candidate"]["event_within_15d"] is None
    m = [x for x in b["missing"] if x["field"] == "event_within_15d"][0]
    assert "no earnings date on file" in m["detail"] and "date_to_confirm" not in m


def test_a_missing_or_malformed_calendar_is_missing_naming_the_fact(world, tmp_path):
    empty = tmp_path / "nomem"
    b = advise.build_candidate("NVDA", "cc", scan_entry=entry(), memory_dir=str(empty),
                               store_dir=world["store"], today=TODAY)
    assert b["candidate"]["event_within_15d"] is None
    assert "earnings-calendar" in [x for x in b["missing"] if x["field"] == "event_within_15d"][0]["detail"]
    _fact(world["mem"], "earnings-calendar", "NVDA some time in february")
    b = build(world, "NVDA")
    assert b["candidate"]["event_within_15d"] is None
    assert "malformed" in [x for x in b["missing"] if x["field"] == "event_within_15d"][0]["detail"]


def test_an_explicit_per_name_yes_is_reused_and_listed_as_assumed_with_its_fact(world):
    b = build(world, "NVDA")
    assert b["candidate"]["assignment_acceptable"] is True
    assert b["candidate"]["own_business_6_18mo"] is True
    by = {a["field"]: a for a in b["assumed"]}
    assert by["assignment_acceptable"]["fact"] == "assignment-rulings"
    assert by["assignment_acceptable"]["value"] is True
    assert by["assignment_acceptable"]["line"] == "fidelity NVDA: yes"
    assert by["own_business_6_18mo"]["fact"] == "csp-lens-params"
    assert by["own_business_6_18mo"]["value"] is True
    assert "own-worthy" in by["own_business_6_18mo"]["source"]
    assert b["asked"] == []


def test_an_explicit_per_name_no_is_reused_too(world):
    b = build(world, "AMD", scan_entry=entry("AMD"))
    assert b["candidate"]["assignment_acceptable"] is False
    assert {"field": "assignment_acceptable", "value": False} == \
        {k: v for k, v in [a for a in b["assumed"] if a["field"] == "assignment_acceptable"][0].items()
         if k in ("field", "value")}


def test_a_name_with_no_ruling_line_is_asked_never_assumed(world):
    b = build(world, "GOOG", scan_entry=entry("GOOG"))
    assert b["candidate"]["assignment_acceptable"] is None
    assert b["candidate"]["own_business_6_18mo"] is None
    asked = {a["field"]: a for a in b["asked"]}
    assert set(asked) == {"assignment_acceptable", "own_business_6_18mo"}
    assert "assignment-rulings" in asked["assignment_acceptable"]["note"]
    assert "GOOG" in asked["assignment_acceptable"]["note"]
    assert not [a for a in b["assumed"] if a["field"] in ("assignment_acceptable", "own_business_6_18mo")]


def test_the_prose_facts_are_no_longer_read(world):
    _fact(world["mem"], "ira-assignment-acceptable", "GOOG: yes")
    _fact(world["mem"], "rh-assignment-rulings", "GOOG: yes")
    _fact(world["mem"], "own-business-rulings", "GOOG: yes")
    b = build(world, "GOOG", scan_entry=entry("GOOG"))
    assert b["candidate"]["assignment_acceptable"] is None
    assert b["candidate"]["own_business_6_18mo"] is None


def test_accounts_that_disagree_are_asked_unless_the_account_is_named(world):
    _fact(world["mem"], "assignment-rulings", "fidelity NVDA: yes\nrobinhood NVDA: no")
    b = build(world, "NVDA")
    assert b["candidate"]["assignment_acceptable"] is None
    note = [a for a in b["asked"] if a["field"] == "assignment_acceptable"][0]["note"]
    assert "fidelity" in note and "robinhood" in note
    b = build(world, "NVDA", broker="robinhood")
    assert b["candidate"]["assignment_acceptable"] is False
    assert [a for a in b["assumed"] if a["field"] == "assignment_acceptable"][0]["line"] == "robinhood NVDA: no"


def test_for_a_call_the_ruling_is_read_for_the_account_that_holds_the_shares(world):
    _fact(world["mem"], "assignment-rulings", "fidelity NVDA: yes\nrobinhood NVDA: no")
    save_position({"broker": "robinhood", "symbol": "NVDA", "instrument": "equity",
                   "quantity": 200, "as_of": TODAY}, world["store"])
    b = build(world, "NVDA")
    assert b["candidate"]["assignment_acceptable"] is False
    a = [x for x in b["assumed"] if x["field"] == "assignment_acceptable"][0]
    assert a["line"] == "robinhood NVDA: no" and a["accounts"] == ["robinhood"]
    # held somewhere the fact has no line for: asked, naming the account
    save_position({"broker": "tradestation", "symbol": "MSFT", "instrument": "equity",
                   "quantity": 100, "as_of": TODAY}, world["store"])
    _fact(world["mem"], "assignment-rulings", "fidelity MSFT: yes")
    b = build(world, "MSFT", scan_entry=entry("MSFT"))
    assert b["candidate"]["assignment_acceptable"] is None
    assert "tradestation MSFT" in [x for x in b["asked"] if x["field"] == "assignment_acceptable"][0]["note"]


def test_a_missing_or_malformed_rulings_fact_is_asked_naming_the_problem(world, tmp_path):
    b = advise.build_candidate("NVDA", "cc", scan_entry=entry(), memory_dir=str(tmp_path / "nomem"),
                               store_dir=world["store"], today=TODAY)
    note = [a for a in b["asked"] if a["field"] == "assignment_acceptable"][0]["note"]
    assert "assignment-rulings" in note and "not on file" in note
    _fact(world["mem"], "assignment-rulings", "fidelity NVDA: yes\nNVDA in the IRA is fine")
    b = build(world, "NVDA")
    assert b["candidate"]["assignment_acceptable"] is None
    note = [a for a in b["asked"] if a["field"] == "assignment_acceptable"][0]["note"]
    assert "malformed" in note and "line 2" in note


def test_parse_assignment_rulings():
    got = advise.parse_assignment_rulings(
        "# her rulings, one per account and name\n\nfidelity NVDA: yes\n"
        "fidelity-hsa SLV: no\nRobinhood brk.b: YES   # her word\n")
    assert got == {"fidelity": {"NVDA": True}, "fidelity-hsa": {"SLV": False},
                   "robinhood": {"BRK.B": True}}
    assert advise.parse_assignment_rulings("") == {}
    for bad, named in (("NVDA: yes", "line 1"), ("fidelity NVDA: maybe", "line 1"),
                       ("fidelity NVDA: yes\nassignment is fine in the IRA", "line 2"),
                       ("fidelity NVDA yes", "line 1")):
        with pytest.raises(ValueError, match=named):
            advise.parse_assignment_rulings(bad)
    with pytest.raises(ValueError, match="fidelity NVDA appears twice"):
        advise.parse_assignment_rulings("fidelity NVDA: yes\nfidelity nvda: no")


def test_owning_it_is_assumed_from_the_store_or_the_own_worthy_list_and_says_which(world):
    # on the own-worthy list
    a = [x for x in build(world, "NVDA")["assumed"] if x["field"] == "own_business_6_18mo"][0]
    assert (a["value"], a["fact"]) == (True, "csp-lens-params")
    # held in the store (and NOT on the list)
    save_position({"broker": "fidelity", "symbol": "GOOG", "instrument": "equity",
                   "quantity": 50, "as_of": TODAY}, world["store"])
    b = build(world, "GOOG", scan_entry=entry("GOOG"))
    a = [x for x in b["assumed"] if x["field"] == "own_business_6_18mo"][0]
    assert b["candidate"]["own_business_6_18mo"] is True
    assert a["fact"] is None and "held" in a["source"] and "fidelity" in a["source"]
    # neither: asked, never assumed — and a closed position is not a holding
    save_position({"broker": "fidelity", "symbol": "TSLA", "instrument": "equity",
                   "quantity": 0, "as_of": TODAY}, world["store"])
    b = build(world, "TSLA", scan_entry=entry("TSLA"))
    assert b["candidate"]["own_business_6_18mo"] is None
    assert [x for x in b["asked"] if x["field"] == "own_business_6_18mo"]
    # a malformed list is not read as a yes
    _fact(world["mem"], "csp-lens-params", "these are the names I like")
    b = build(world, "NVDA")
    assert b["candidate"]["own_business_6_18mo"] is None
    assert "csp-lens-params" in [x for x in b["asked"] if x["field"] == "own_business_6_18mo"][0]["note"]


def test_the_risk_level_is_assumed_as_last_declared_and_never_defaulted(world):
    b = build(world)
    a = [x for x in b["assumed"] if x["field"] == "risk_level"][0]
    assert a["value"] == 3 and a["fact"] == "weekly-risk-level"
    assert a["text"] == "Level 3, declared this week" and a["updated"] == TODAY   # pass 4 wording
    assert b["risk_level"] == 3 and "risk_level" not in b["candidate"]
    # the body form
    _fact(world["mem"], "weekly-risk-level", "notes\ncurrent_level: 4\nmore notes")
    b = build(world)
    assert [x for x in b["assumed"] if x["field"] == "risk_level"][0]["value"] == 4
    # neither form parses, or the fact is missing: asked, never a default
    for body, desc in (("she said level three last week", "her weekly risk level"),
                       ("current_level: 9", "her weekly risk level")):
        _fact(world["mem"], "weekly-risk-level", body, description=desc)
        b = build(world)
        assert b["risk_level"] is None
        assert not [x for x in b["assumed"] if x["field"] == "risk_level"]
        assert [x for x in b["asked"] if x["field"] == "risk_level"]
    Path(world["mem"], "weekly-risk-level.md").unlink()
    b = build(world)
    assert b["risk_level"] is None and [x for x in b["asked"] if x["field"] == "risk_level"]
    b = build(world, overrides={"risk_level": 2})
    assert b["risk_level"] == 2 and not [x for x in b["asked"] if x["field"] == "risk_level"]


def test_an_answer_from_a_fact_she_has_not_confirmed_says_so(world):
    _fact(world["mem"], "assignment-rulings", "fidelity NVDA: yes", source="inferred")
    _fact(world["mem"], "weekly-risk-level", "x", description="CURRENT: Level 3",
          source="unattributed")
    b = build(world)
    by = {a["field"]: a for a in b["assumed"]}
    assert by["assignment_acceptable"]["note"] == "not yet confirmed by her"
    assert by["risk_level"]["note"] == "not yet confirmed by her"
    assert "note" not in by["own_business_6_18mo"]            # csp-lens-params is stated
    g = gate(world, b)
    line = [p for p in g["plain"] if p.startswith("Assuming, as before")][0]
    assert line.count("not yet confirmed by you") == 2


def test_nothing_is_invented_when_the_scan_has_no_entry(world):
    b = build(world, "NVDA", scan_entry=None)
    c = b["candidate"]
    for field in ("price_regime", "iv_regime", "return_20d", "chain_liquid"):
        assert c[field] is None
        assert [m for m in b["missing"] if m["field"] == field and m["source"] == "auto"]


def test_a_scan_entry_without_the_liquidity_field_leaves_it_missing(world):
    e = entry()
    del e["chain_liquid"]
    b = build(world, scan_entry=e)
    assert b["candidate"]["chain_liquid"] is None
    assert [m for m in b["missing"] if m["field"] == "chain_liquid"]


def test_overrides_fill_what_she_answered_in_chat_and_are_not_called_assumed(world):
    b = build(world, "GOOG", scan_entry=entry("GOOG"),
              overrides={"assignment_acceptable": True, "own_business_6_18mo": True,
                         "event_within_15d": False})
    c = b["candidate"]
    assert (c["assignment_acceptable"], c["own_business_6_18mo"], c["event_within_15d"]) == \
        (True, True, False)
    assert b["asked"] == []
    assert not [m for m in b["missing"] if m["field"] == "event_within_15d"]
    assert sorted(o["field"] for o in b["overridden"]) == \
        ["assignment_acceptable", "event_within_15d", "own_business_6_18mo"]
    assert [a["field"] for a in b["assumed"]] == ["risk_level"]


def test_an_unknown_override_key_is_refused(world):
    with pytest.raises(ValueError):
        build(world, overrides={"delta": 0.3})


def test_held_accounts_come_from_the_store_as_context_only(world):
    save_position({"broker": "fidelity", "symbol": "NVDA", "instrument": "equity",
                   "quantity": 300, "as_of": TODAY}, world["store"])
    b = build(world, "NVDA")
    assert b["context"]["held_at"] == {"fidelity": {"shares": 300, "long_calls": 0, "short_calls": 0}}
    assert b["context"]["spot"] == 100.0


# ----------------------------------------------------------- scan_entry_for

def test_scan_entry_for_a_ranked_name_is_liquid_by_construction():
    s = scan_of(entry("NVDA", price_regime="uptrend"))
    e = advise.scan_entry_for(s, "nvda")
    assert e["chain_liquid"] is True and e["price_regime"] == "uptrend" and e["spot"] == 100.0


def test_scan_entry_for_a_held_name_excluded_for_trend_reads_the_income_view():
    s = scan_of(excluded=[{"symbol": "INTC", "reason": "downtrend — default no-write (FW-2.1)"}],
                overwrite_lens={"candidates": [
                    {"symbol": "INTC", "price_regime": "downtrend", "iv_regime": "high",
                     "return_20d": -0.06, "atm_iv": 0.6}], "held_no_context": []},
                technical_readout={"available": True, "entries": [
                    {"symbol": "INTC", "spot": 30.0, "price_regime": "downtrend", "return_20d": -0.06}]})
    e = advise.scan_entry_for(s, "INTC")
    assert (e["price_regime"], e["iv_regime"], e["return_20d"], e["spot"]) == \
        ("downtrend", "high", -0.06, 30.0)
    assert e["chain_liquid"] is True       # it passed the liquidity screen before the trend screen


def test_scan_entry_for_an_illiquid_exclusion_does_not_claim_liquidity():
    s = scan_of(excluded=[{"symbol": "THIN", "reason":
                           "chain not liquid (or liquidity unknown) — (FW-7.3/SCR-3)"}],
                technical_readout={"available": True, "entries": [
                    {"symbol": "THIN", "spot": 9.0, "price_regime": "sideways", "return_20d": 0.0}]})
    e = advise.scan_entry_for(s, "THIN")
    assert "chain_liquid" not in e or e["chain_liquid"] is None
    assert advise.scan_entry_for(s, "NOPE") is None
    assert advise.scan_entry_for(None, "NVDA") is None


def test_the_screen_still_checks_liquidity_before_trend():
    """`scan_entry_for` reads 'excluded for downtrend' as 'liquid'. That holds only
    while `screener.screen` tests liquidity BEFORE trend — pinned here so a
    re-ordering there fails loudly instead of silently mislabelling a name."""
    ctx = {"symbol": "X", "atm_iv": 0.4, "realized_vol": 0.3, "realized_vol_12m": 0.3,
           "chain_liquid": False, "price_regime": "downtrend"}
    assert screener.screen([ctx])["excluded"][0]["reason"].startswith("chain not liquid")
    ctx["chain_liquid"] = True
    assert screener.screen([ctx])["excluded"][0]["reason"].startswith("downtrend")


# ======================================================================= gate

def gate(world, bundle, hold=True, ivp=IVP_READ, **kw):
    """`advise.gate`, with the day's scan passed in as a real advise turn has it on
    file (advise-rebuild: the gate reads what is free to write from that scan) and —
    review pass 5 — the IV percentile read for a call (`ivp=None` leaves it unread)."""
    bundle = _read_on(bundle, ivp)
    cand, ctx = bundle["candidate"], bundle["context"]
    if "scan" not in kw:
        if hold:
            hold_shares(world, [cand["symbol"]], cand.get("structure"))
        kw["scan"] = with_views(world, scan_of(entry(
            cand["symbol"], price_regime=cand.get("price_regime"), iv_regime=cand.get("iv_regime"),
            return_20d=cand.get("return_20d"), spot=ctx.get("spot"), atm_iv=ctx.get("atm_iv"))))
    return advise.gate(bundle, store_dir=world["store"], memory_dir=world["mem"], **kw)


def test_an_incomplete_candidate_is_not_gated(world, monkeypatch):
    def never(*a, **k):
        raise AssertionError("a half-filled candidate reached the gate")
    monkeypatch.setattr(gatefilter, "evaluate_candidate", never)
    monkeypatch.setattr(regime, "recommend", never)
    g = gate(world, build(world, "AVGO"))          # estimated earnings date
    assert g["verdict"] == "incomplete"
    assert g["raw"] is None and g["structure"] is None
    assert any("2026-12-11" in a["detail"] for a in g["ask"])
    assert g["checks"]["completeness"]["status"] == "ran"
    assert g["checks"]["gates"]["status"].startswith("not run: ")
    assert "filter.evaluate_candidate" not in g["ran"]


def test_a_candidate_with_an_unrecognised_regime_label_is_incomplete_not_a_crash(world):
    g = gate(world, build(world, scan_entry=entry(iv_regime="mid")))
    assert g["verdict"] == "incomplete"
    assert any(a["field"] == "iv_regime" for a in g["ask"])


def test_a_passing_candidate_returns_the_regime_defaults_exactly(world):
    g = gate(world, build(world))
    assert g["verdict"] == "trade"
    rec = regime.recommend("sideways", "normal")
    assert g["structure"]["delta_band"] == rec["delta_range"]
    assert g["structure"]["dte_band"] == rec["dte_range"]
    assert g["structure"]["dte_target"] == rec["dte_target"]
    assert g["structure"]["coverage_range"] == rec["coverage_range"]
    assert g["ran"][:3] == ["completeness.check_candidate", "filter.evaluate_candidate",
                            "regime.recommend"]
    assert g["raw"]["decision"] == "trade"


def test_a_reject_stops_before_the_regime_table(world, monkeypatch):
    called = []
    real = regime.recommend
    monkeypatch.setattr(regime, "recommend", lambda *a, **k: called.append(a) or real(*a, **k))
    g = gate(world, build(world, "MSFT", scan_entry=entry("MSFT")))     # earnings in 8 days
    assert g["verdict"] == "reject"
    assert called == []
    assert g["structure"] is None
    assert g["checks"]["structure"]["status"].startswith("not run: ")
    assert g["checks"]["size_caps"]["status"].startswith("not run: ")
    assert any("15 days" in p for p in g["plain"])
    assert g["raw"]["reasons"] == gatefilter.evaluate_candidate(
        build(world, "MSFT", scan_entry=entry("MSFT"))["candidate"])["reasons"]


CASES = [
    ("crash, new money", "INTC", "cash_secured_put", dict(return_20d=-0.2), "reject"),
    ("crash, held, rich premium", "INTC", "covered_call",
     dict(return_20d=-0.2, iv_regime="high"), "modify"),
    ("crash, held, thin premium", "INTC", "covered_call",
     dict(return_20d=-0.2, iv_regime="normal"), "reject"),
    ("slow downtrend, rich premium", "INTC", "covered_call",
     dict(price_regime="downtrend", return_20d=-0.05, iv_regime="high"), "modify"),
    ("downtrend", "INTC", "covered_call", dict(price_regime="downtrend"), "reject"),
    ("illiquid", "INTC", "covered_call", dict(chain_liquid=False), "reject"),
    ("earnings inside the window", "MSFT", "covered_call", {}, "reject"),
    ("assignment not acceptable", "AMD", "covered_call", {}, "reject"),
    ("rich premium", "NVDA", "covered_call", dict(iv_regime="high"), "modify"),
    ("thin premium", "NVDA", "covered_call", dict(iv_regime="low"), "modify"),
    ("strong uptrend", "NVDA", "covered_call", dict(price_regime="strong_uptrend"), "modify"),
    ("plain pass", "NVDA", "cash_secured_put", dict(price_regime="uptrend"), "trade"),
]


@pytest.mark.parametrize("name,sym,structure,over,verdict", CASES, ids=[c[0] for c in CASES])
def test_plain_reasons_carry_no_internal_ids_and_raw_keeps_the_engine_text(
        world, name, sym, structure, over, verdict):
    b = build(world, sym, structure, scan_entry=entry(sym, **over))
    g = gate(world, b)
    assert g["verdict"] == verdict
    assert g["plain"], "a verdict with no plain-language reason"
    for line in g["plain"]:
        assert not IDS.search(line), line
        assert not re.search(r"(?i)\bposture\b|\bre-?gate\b|one-way door|(?<![-\w])lens(?![-\w])", line), line
    assert g["raw"]["reasons"] == gatefilter.evaluate_candidate(b["candidate"])["reasons"]
    assert len([p for p in g["plain"] if p]) >= len(g["raw"]["reasons"])


def test_ivp_overrides_reach_the_gate_and_the_raw_adjustments_survive(world):
    b = build(world, "NVDA", overrides={"iv_percentile": 31, "iv_rank": 70})
    g = gate(world, b)
    assert g["verdict"] == "modify"
    assert g["raw"]["adjustments"]["iv_action"] == "size_down"
    assert any("IV percentile 31" in p for p in g["plain"])
    assert all(not IDS.search(p) for p in g["plain"])


def test_a_modify_verdict_carries_the_gates_own_limits(world):
    g = gate(world, build(world, "INTC", scan_entry=entry("INTC", return_20d=-0.2, iv_regime="high")))
    assert g["structure"]["gate_limits"] == {
        "coverage_max": gatefilter._DOWNTREND_PARTIAL_COVERAGE_MAX,
        "delta_max": gatefilter._DOWNTREND_PARTIAL_DELTA_MAX}
    assert g["structure"]["delta_band"] == regime.recommend("sideways", "high")["delta_range"]


def test_standing_answers_are_stated_as_assumptions(world):
    g = gate(world, build(world))
    line = [p for p in g["plain"] if p.startswith("Assuming, as before")]
    assert len(line) == 1 and "assignment-rulings" in line[0]
    assert "fidelity NVDA: yes" in line[0] and "own-worthy" in line[0]
    assert "Level 3, declared this week" in line[0]           # pass 4 wording
    assert g["open_questions"] == []


def test_an_undeclared_risk_level_is_an_open_question_not_a_reason_to_stall(world):
    Path(world["mem"], "weekly-risk-level.md").unlink()
    g = gate(world, build(world))
    assert g["verdict"] == "trade"                       # the level is stated, never a gate input
    assert [q["field"] for q in g["open_questions"]] == ["risk_level"]
    assert any(p.startswith("Still to ask: ") and "risk level" in p for p in g["plain"])


def test_a_check_without_its_input_reads_not_run_never_passed(world):
    g = gate(world, build(world), hold=False)            # an empty book: nothing to size against
    for name in ("size_caps", "roll_path", "assignment_cash", "cluster_caps"):
        st = g["checks"][name]["status"]
        assert st.startswith("not run: "), (name, st)
        assert name in g["skipped"]
    for name, chk in g["checks"].items():
        assert chk["status"] == "ran" or chk["status"].startswith("not run: ")
        assert "pass" not in chk["status"].lower()
    assert any(p.startswith("Size check not run: ") for p in g["plain"])
    assert set(g["ran"]) & {"portfolio.check_caps", "bookrisk.roll_path_feasibility",
                            "bookrisk.assignment_cash_check", "bookrisk.check_cluster_caps"} == set()


def _book(world):
    for sym, qty in (("NVDA", 900), ("AAPL", 100)):
        save_position({"broker": "fidelity", "symbol": sym, "instrument": "equity",
                       "quantity": qty, "as_of": TODAY}, world["store"])
    for sym, strike in (("AMD", 100.0), ("INTC", 30.0)):
        save_position({"broker": "robinhood", "symbol": sym, "instrument": "option", "quantity": 1,
                       "as_of": TODAY, "option": {"type": "put", "strike": strike,
                                                  "expiration": E1, "side": "short"}},
                      world["store"])


def test_size_caps_run_when_prices_are_supplied(world):
    _book(world)
    g = gate(world, build(world), prices={"NVDA": 100.0, "AAPL": 100.0, "AMD": 100.0})
    chk = g["checks"]["size_caps"]
    assert chk["status"] == "ran" and "portfolio.check_caps" in g["ran"]
    assert any(w["symbol"] == "NVDA" for w in chk["warnings"])
    assert chk["unpriced"] == ["INTC"]
    assert chk["default_cap"] is True
    assert any("NVDA" in p and "%" in p for p in chk["plain"])


def test_size_caps_use_her_cap_when_the_fact_states_one(world):
    _book(world)
    _fact(world["mem"], "max-single-name-size", "max_single_name_pct: 95")
    g = gate(world, build(world), prices={"NVDA": 100.0, "AAPL": 100.0, "AMD": 100.0, "INTC": 30.0})
    assert g["checks"]["size_caps"]["default_cap"] is False
    assert g["checks"]["size_caps"]["warnings"] == []


def test_assignment_cash_runs_for_a_put_when_buying_power_is_supplied(world):
    _book(world)
    # (review pass 5: a cash figure handed in belongs to an account, and only that
    # account's open puts are counted against it — so the account is named: the one
    # holding the two open puts)
    b = build(world, "NVDA", "cash_secured_put", broker="robinhood",
              overrides={"assignment_acceptable": True})
    g = gate(world, b, available_cash=5000.0,
             contract={"strike": 90.0, "expiration": E1, "listed_expirations": [E1, E2]})
    chk = g["checks"]["assignment_cash"]
    assert chk["status"] == "ran" and "bookrisk.assignment_cash_check" in g["ran"]
    assert chk["result"]["worst_expiration_obligation"] == 100 * (100.0 + 30.0 + 90.0)
    assert chk["result"]["covered"] is False
    assert any("shortfall" in p.lower() for p in chk["plain"])
    assert gate(world, build(world), available_cash=5000.0)["checks"]["assignment_cash"][
        "status"].startswith("not run: ")           # a call against held shares: not applicable


def test_cluster_caps_run_on_short_put_notional_against_her_cap(world):
    _book(world)
    _fact(world["mem"], "book-risk-params",
          "loss_trigger_multiple: 1.5\ncluster_shortput_cap_pct: 20\ncluster_semis: NVDA, AMD, INTC")
    b = build(world, "NVDA", "cash_secured_put")
    g = gate(world, b, account_value=50000.0, contract={"strike": 90.0, "expiration": E1})
    chk = g["checks"]["cluster_caps"]
    assert chk["status"] == "ran" and "bookrisk.check_cluster_caps" in g["ran"]
    assert chk["exposure"]["by_cluster"]["semis"] == 100 * (100.0 + 30.0 + 90.0)
    assert chk["warnings"] and chk["warnings"][0]["cluster"] == "semis"
    assert any("semis" in p for p in chk["plain"])
    # with no basis line her cap is unavailable (2026-11-27) — and with one, and no
    # account value to read, it is "not supplied" as before
    assert gate(world, b)["checks"]["cluster_caps"]["status"].startswith("not run: unavailable")
    _fact(world["mem"], "book-risk-params",
          "loss_trigger_multiple: 1.5\ncluster_shortput_cap_pct: 20\ncap_basis: household\n"
          "cluster_semis: NVDA, AMD, INTC")
    assert gate(world, b)["checks"]["cluster_caps"]["status"] == "not run: account value not supplied"


def test_cluster_caps_never_run_on_a_malformed_or_missing_fact(world):
    b = build(world, "NVDA", "cash_secured_put")
    st = gate(world, b, account_value=50000.0)["checks"]["cluster_caps"]["status"]
    assert st.startswith("not run: ") and "book-risk-params" in st
    _fact(world["mem"], "book-risk-params", "this is prose, not parameters")
    st = gate(world, b, account_value=50000.0)["checks"]["cluster_caps"]["status"]
    assert st.startswith("not run: ") and "malformed" in st


def test_roll_path_runs_with_an_expiry_and_a_confirmed_date(world):
    _fact(world["mem"], "earnings-calendar", "NVDA: 2026-12-22, confirmed, issuer notice")
    b = build(world)                                  # 28 days out: outside the 15-day window
    g = gate(world, b, contract={"expiration": E1, "listed_expirations": [E1, E2, E3]})
    chk = g["checks"]["roll_path"]
    assert chk["status"] == "ran" and "bookrisk.roll_path_feasibility" in g["ran"]
    assert chk["result"]["one_way_door"] is True
    assert any("closed or accepted" in p for p in chk["plain"])
    assert all(not re.search(r"(?i)one-way door", p) for p in chk["plain"])
    g = gate(world, b, contract={"expiration": TOO_SOON, "listed_expirations": [TOO_SOON, E1, E2]})
    assert g["checks"]["roll_path"]["result"]["clean"] == [E1]


def test_roll_path_with_only_a_past_print_on_file_reads_unconfirmed_not_blocked(world):
    _fact(world["mem"], "earnings-calendar", "NVDA: 2026-11-19, confirmed, issuer notice")
    g = gate(world, build(world), contract={"expiration": E1, "listed_expirations": [E1, E2]})
    chk = g["checks"]["roll_path"]
    assert chk["result"]["has_clean_path"] is None
    assert any("past" in p for p in g["plain"])       # the stale date is said out loud


def test_gate_and_build_write_nothing(world):
    _book(world)
    before = sorted(str(p) for p in Path(world["store"]).parent.rglob("*"))
    gate(world, build(world), prices={"NVDA": 100.0}, account_value=1e5, available_cash=1e4,
         contract={"expiration": E1, "listed_expirations": [E1, E2]})
    assert sorted(str(p) for p in Path(world["store"]).parent.rglob("*")) == before


# ================================================================ find_trades

CHAIN = [
    K(104, TOO_SOON, 0.30),                       # expiry under the band: never considered
    K(103, E1, 0.45, price=4.5), K(105, E1, 0.36, price=3.6), K(107, E1, 0.30, price=3.0),
    K(110, E1, 0.24, price=2.2), K(115, E1, 0.12, price=0.9),
    K(105, E2, 0.38, price=4.4), K(108, E2, 0.29, price=3.3), K(112, E2, 0.22, price=2.4),
    K(108, E3, 0.30, price=3.9),                  # third-nearest expiry: never considered
    K(110, TOO_FAR, 0.30, price=5.0),             # expiry over the band: never considered
    K(95, E1, -0.30, kind="put"),                 # wrong type for a call structure
]


def test_passes_sit_inside_both_bands_on_the_two_nearest_expiries(world):
    out = find(world, ["NVDA"], CHAIN)
    band = out["by_symbol"]["NVDA"]["band"]
    passes = rows(out, "NVDA", "pass")
    assert len(passes) == 4
    for r in passes:
        assert band["delta"][0] <= r["contract"]["delta"] <= band["delta"][1]
        assert r["contract"]["expiry"] in (E1, E2)
        assert r["contract"]["type"] == "call"
    assert {(r["contract"]["strike"], r["contract"]["expiry"]) for r in passes} == \
        {(107.0, E1), (108.0, E2), (110.0, E1), (105.0, E1)}
    assert out["by_symbol"]["NVDA"]["expiries_used"] == [E1, E2]


def test_the_band_is_the_regime_tables_own_exactly(world):
    for pr, iv in (("sideways", "normal"), ("uptrend", "high"), ("strong_uptrend", "normal")):
        out = find(world, ["NVDA"], CHAIN, scan=scan_of(entry("NVDA", price_regime=pr, iv_regime=iv)))
        rec = regime.recommend(pr, iv)
        band = out["by_symbol"]["NVDA"]["band"]
        assert band["delta"] == rec["delta_range"]
        assert band["dte"] == rec["dte_range"]
        assert band["source"] == "regime.recommend"
        for r in rows(out, "NVDA", "pass"):
            assert rec["delta_range"][0] <= abs(r["contract"]["delta"]) <= rec["delta_range"][1]
            assert rec["dte_range"][0] <= r["contract"]["dte"] <= rec["dte_range"][1]


def test_contracts_are_chosen_by_closeness_to_the_midpoint_never_by_premium(world):
    rich = [K(105, E1, 0.37, price=99.0), K(107, E1, 0.30, price=0.5), K(110, E1, 0.23, price=50.0)]
    out = find(world, ["NVDA"], rich, max_per_symbol=1)
    passes = rows(out, "NVDA", "pass")
    band = [r for r in passes if not r.get("shield_end")]
    assert [(r["contract"]["strike"]) for r in band] == [107.0]       # 0.30 is nearest 0.295
    # her second row (pass 3): the shield end, picked by LOWEST delta — never by premium either
    assert [r["contract"]["strike"] for r in passes if r.get("shield_end")] == [110.0]
    left = rows(out, "NVDA", "outside_band")
    assert {r["contract"]["strike"] for r in left} == {105.0}         # the richest premium of the three
    assert all("limit of 1" in r["reason"] for r in left)


def test_a_rejected_symbol_contributes_no_pass_rows_whatever_the_chain_holds(world):
    perfect = [K(107, E1, 0.295, price=9.0), K(108, E2, 0.295, price=9.0)]
    out = find(world, ["MSFT", "NVDA"], perfect)               # MSFT prints in 8 days
    assert rows(out, "MSFT", "pass") == []
    rej = rows(out, "MSFT")
    assert len(rej) == 1 and rej[0]["status"] == "rejected" and rej[0]["contract"] is None
    assert any("15 days" in p for p in rej[0]["plain"])
    assert out["_chain_calls"] == ["NVDA"]                     # the chain was never even fetched
    assert len(rows(out, "NVDA", "pass")) == 2                 # rejects sit beside passes
    assert rej[0]["ledger_row"]["label"].startswith("MSFT")
    assert rej[0]["ledger_row"]["strike"] is None


def test_an_incomplete_symbol_is_returned_with_what_to_ask(world):
    out = find(world, ["AVGO", "GOOG"], CHAIN)                 # held; GOOG is not ruled on
    a, g = rows(out, "AVGO"), rows(out, "GOOG")
    assert [r["status"] for r in a] == ["incomplete"] and "2026-12-11" in a[0]["reason"]
    assert [r["status"] for r in g] == ["incomplete"]
    # holding it answers "would you own the business"; assignment is still hers to rule on
    assert {q["field"] for q in g[0]["ask"]} >= {"assignment_acceptable"}
    assert out["_chain_calls"] == []


def test_overrides_per_symbol_complete_a_candidate(world):
    out = find(world, ["GOOG"], CHAIN, overrides={"GOOG": {
        "assignment_acceptable": True, "own_business_6_18mo": True, "event_within_15d": False}})
    assert len(rows(out, "GOOG", "pass")) == 4


def test_no_chain_is_a_status_with_its_reason(world):
    out = find(world, ["NVDA"], [])
    assert [r["status"] for r in rows(out, "NVDA")] == ["no_chain"]
    out = find(world, ["NVDA"], RuntimeError("feed down"))
    assert [r["status"] for r in rows(out, "NVDA")] == ["no_chain"]
    assert "feed down" in rows(out, "NVDA")[0]["reason"]
    out = find(world, ["NVDA"], [K(95, E1, -0.3, kind="put")])
    assert [r["status"] for r in rows(out, "NVDA")] == ["no_chain"]


def test_nothing_in_band_yields_no_pass_and_the_band_is_not_widened(world):
    off = [K(103, E1, 0.45), K(115, E1, 0.12), K(104, E2, 0.40), K(120, E2, 0.08)]
    out = find(world, ["NVDA"], off)
    assert rows(out, "NVDA", "pass") == []
    assert len(rows(out, "NVDA", "outside_band")) == 4
    assert out["by_symbol"]["NVDA"]["band"]["delta"] == regime.recommend("sideways", "normal")["delta_range"]
    assert out["by_symbol"]["NVDA"]["mechanical_control"] is None


def test_no_expiry_inside_the_days_band_is_outside_band_not_a_reach(world):
    out = find(world, ["NVDA"], [K(107, TOO_SOON, 0.30), K(107, TOO_FAR, 0.30)])
    r = rows(out, "NVDA")
    assert [x["status"] for x in r] == ["outside_band"] and r[0]["contract"] is None
    assert TOO_SOON in r[0]["reason"] and TOO_FAR in r[0]["reason"]


def test_every_symbol_and_every_contract_considered_appears_exactly_once(world):
    out = find(world, ["NVDA", "MSFT", "AVGO", "NVDA"], CHAIN)
    assert set(out["by_symbol"]) == {"NVDA", "MSFT", "AVGO"}
    assert {r["symbol"] for r in out["evaluated"]} == {"NVDA", "MSFT", "AVGO"}
    keys = [(r["symbol"], (r["contract"] or {}).get("strike"), (r["contract"] or {}).get("expiry"))
            for r in out["evaluated"]]
    assert len(keys) == len(set(keys))
    on_two_nearest = [c for c in CHAIN if c["type"] == "call" and c["expiry"] in (E1, E2)]
    assert len(rows(out, "NVDA")) == len(on_two_nearest) == 8
    assert all(r["status"] in ("pass", "rejected", "incomplete", "outside_band", "no_chain")
               for r in out["evaluated"])
    assert all(r["reason"] for r in out["evaluated"])
    assert out["by_symbol"]["NVDA"]["not_considered"] == {"other_expiries": 3, "other_type": 1,
                                                          "unreadable": 0}


def test_the_ledger_row_has_the_ledger_shape(world):
    out = find(world, ["NVDA"], CHAIN, r=0.04)
    row = [r for r in rows(out, "NVDA", "pass") if r["contract"]["strike"] == 107.0][0]
    led = row["ledger_row"]
    assert set(led) == {"label", "type", "side", "strike", "expiry", "delta", "p_itm",
                        "credit_est", "credit_basis", "rent_ann_pct"}
    assert (led["label"], led["type"], led["side"]) == (f"NVDA {E1} 107C", "call", "short")
    assert (led["strike"], led["expiry"], led["delta"]) == (107.0, E1, 0.30)
    assert led["credit_est"] == 3.0 and led["credit_basis"] == "delayed"
    assert led["p_itm"] == pytest.approx(optmath.prob_itm(
        100.0, 107.0, 0.40, optmath.year_fraction(24, "calendar"), 0.04, kind="call"))
    assert led["rent_ann_pct"] == pytest.approx(3.0 / 100.0 * 365 / 24 * 100)
    assert row["p_itm_basis"] == "r=0.04"


def test_p_itm_is_none_without_an_iv_and_says_which_rate_it_used(world):
    out = find(world, ["NVDA"], [K(107, E1, 0.30, iv=None), K(108, E2, 0.29)])
    by = {r["contract"]["strike"]: r for r in rows(out, "NVDA", "pass")}
    assert by[107.0]["ledger_row"]["p_itm"] is None
    assert by[108.0]["ledger_row"]["p_itm"] == pytest.approx(optmath.prob_itm(
        100.0, 108.0, 0.40, optmath.year_fraction(30, "calendar"), 0.0, kind="call"))
    assert "no rate supplied" in by[108.0]["p_itm_basis"]


def test_the_mechanical_control_is_nearest_the_midpoint_on_the_nearest_expiry(world):
    out = find(world, ["NVDA"], CHAIN)
    mc = out["by_symbol"]["NVDA"]["mechanical_control"]
    assert (mc["strike"], mc["expiry"], mc["delta"]) == (107.0, E1, 0.30)
    assert set(mc) == {"label", "type", "side", "strike", "expiry", "delta", "p_itm",
                       "credit_est", "credit_basis", "rent_ann_pct"}
    assert out["by_symbol"]["MSFT"]["mechanical_control"] is None if "MSFT" in out["by_symbol"] else True


def test_a_call_under_her_rent_floor_is_returned_as_rejected_with_its_row(world):
    _fact(world["mem"], "overwrite-entry-floor",
          "rent_floor_multiple: 2\ncash_yield_reference: SPAXX 4.0%")
    thin = [K(107, E1, 0.30, price=0.40), K(105, E1, 0.36, price=3.6)]
    out = find(world, ["NVDA"], thin)
    by = {r["contract"]["strike"]: r for r in rows(out, "NVDA")}
    assert by[107.0]["status"] == "rejected"           # 0.40/100*365/24 = 6.1% < 8%
    assert re.search(r"6\.1% a year.*8% floor", by[107.0]["reason"])
    assert by[107.0]["ledger_row"]["rent_ann_pct"] == pytest.approx(0.40 / 100 * 365 / 24 * 100)
    assert by[105.0]["status"] == "pass" and by[105.0]["checks"]["rent_floor"] == "ran"


def test_without_a_readable_floor_the_rent_check_reads_not_run(world):
    out = find(world, ["NVDA"], [K(107, E1, 0.30, price=0.40)])
    r = rows(out, "NVDA")[0]
    assert r["status"] == "pass"
    assert r["checks"]["rent_floor"].startswith("not run: ") and "overwrite-entry-floor" in r["checks"]["rent_floor"]


def test_a_put_structure_reads_puts_by_absolute_delta(world):
    puts = [K(95, E1, -0.30, kind="put", price=2.5), K(90, E1, -0.18, kind="put"),
            K(107, E1, 0.30, kind="call")]
    _snap(world, "fidelity", 100000, cash=50000)       # pass 4: a put row is tested against cash
    out = find(world, ["NVDA"], puts, structure="cash_secured_put")
    p = rows(out, "NVDA", "pass")
    assert [(r["contract"]["strike"], r["contract"]["type"]) for r in p] == [(95.0, "put")]
    assert p[0]["ledger_row"]["label"] == f"NVDA {E1} 95P"
    assert p[0]["ledger_row"]["rent_ann_pct"] == pytest.approx(2.5 / 95.0 * 365 / 24 * 100)
    assert p[0]["ledger_row"]["p_itm"] == pytest.approx(optmath.prob_itm(
        100.0, 95.0, 0.40, optmath.year_fraction(24, "calendar"), 0.0, kind="put"))
    assert [r["contract"]["strike"] for r in rows(out, "NVDA", "outside_band")] == [90.0]
    assert p[0]["checks"]["rent_floor"].startswith("not run: ")     # the floor is a call-writing rule


def test_the_gates_own_delta_ceiling_binds_inside_the_band(world):
    # crash speed on held shares with rich premium: the gate allows a call at 0.20 delta
    # or lower, the regime band starts at 0.22 — nothing qualifies, and nothing is stretched.
    s = scan_of(entry("INTC", return_20d=-0.2, iv_regime="high"))
    out = find(world, ["INTC"], [K(107, E1, 0.30), K(112, E1, 0.19), K(110, E1, 0.23)], scan=s)
    assert out["by_symbol"]["INTC"]["gate"]["verdict"] == "modify"
    assert rows(out, "INTC", "pass") == []
    reasons = " ".join(r["reason"] for r in rows(out, "INTC", "outside_band"))
    assert "0.20" in reasons
    assert out["by_symbol"]["INTC"]["band"]["delta"] == regime.recommend("sideways", "high")["delta_range"]
    assert out["by_symbol"]["INTC"]["band"]["delta_ceiling"] == gatefilter._DOWNTREND_PARTIAL_DELTA_MAX


def test_a_regime_with_no_band_yields_no_contracts(world):
    s = scan_of(entry("INTC", price_regime="downtrend", return_20d=-0.05, iv_regime="high"))
    s["ranked"] = []
    s["excluded"] = [{"symbol": "INTC", "reason": "downtrend — default no-write (FW-2.1)"}]
    s["overwrite_lens"]["candidates"] = [{"symbol": "INTC", "price_regime": "downtrend",
                                          "iv_regime": "high", "return_20d": -0.05, "atm_iv": 0.6}]
    out = find(world, ["INTC"], CHAIN, scan=s)
    r = rows(out, "INTC")
    assert [x["status"] for x in r] == ["outside_band"] and r[0]["contract"] is None
    assert out["_chain_calls"] == []
    assert out["by_symbol"]["INTC"]["gate"]["verdict"] == "modify"


def test_peer_prints_inside_the_expirys_life_are_named_readout_only(world):
    _fact(world["mem"], "book-risk-params",
          "loss_trigger_multiple: 1.5\ncluster_semis: NVDA, AMD, AVGO, INTC")
    _fact(world["mem"], "earnings-calendar",
          "NVDA: 2027-02-24, confirmed, issuer notice\nAMD: 2026-12-15, confirmed, issuer notice\n"
          "AVGO: 2026-12-11, estimated, broker relay\nINTC: 2027-01-28, confirmed, issuer notice")
    out = find(world, ["NVDA"], CHAIN)
    row = rows(out, "NVDA", "pass")[0]
    assert row["peer_prints"] == [{"symbol": "AVGO", "date": "2026-12-11", "status": "estimated"},
                                  {"symbol": "AMD", "date": "2026-12-15", "status": "confirmed"}]
    assert row["status"] == "pass"                      # a readout line: it gates nothing


def test_an_unsupported_structure_is_refused_up_front(world):
    # pass 4: refused as a STATUS on every symbol (it used to raise), so the
    # refusal reaches her in words; nothing is searched and nothing can pass.
    out = find(world, ["NVDA", "MSFT"], CHAIN, structure="long_leap")
    assert [(r["symbol"], r["status"], r["contract"]) for r in out["evaluated"]] == \
        [("NVDA", "unsupported", None), ("MSFT", "unsupported", None)]
    assert out["_chain_calls"] == []
    with pytest.raises(ValueError):                       # the chain reader still refuses outright
        advise.chain_from_marketdata("long_leap", today=TODAY)


def test_a_chain_adapter_that_reports_clipping_is_carried_through(world):
    def chain_for(symbol):
        return CHAIN, True
    hold_shares(world, ["NVDA"])
    out = advise.find_trades(["NVDA"], "covered_call",
                             scan=with_views(world, scan_of(entry("NVDA"))),
                             memory_dir=world["mem"], store_dir=world["store"],
                             chain_for=chain_for, today=TODAY,
                             overrides={"iv_percentile": IVP_READ})     # pass 5: read first
    assert out["by_symbol"]["NVDA"]["chain_clipped"] is True
    assert len(rows(out, "NVDA", "pass")) == 4


def test_malformed_chain_rows_are_counted_never_guessed(world):
    out = find(world, ["NVDA"], [K(107, E1, 0.30), {"strike": 108.0}, "junk", None,
                                 {"strike": 109.0, "expiry": E1, "type": "call", "delta": None}])
    assert len(rows(out, "NVDA", "pass")) == 1
    assert out["by_symbol"]["NVDA"]["not_considered"]["unreadable"] == 3
    ob = rows(out, "NVDA", "outside_band")
    assert len(ob) == 1 and "no delta" in ob[0]["reason"]


def test_find_trades_writes_no_file(world):
    _book(world)
    hold_shares(world, ["NVDA", "MSFT", "AVGO"])           # the fixture's holdings, before the look
    before = sorted(str(p) for p in Path(world["store"]).parent.rglob("*"))
    find(world, ["NVDA", "MSFT", "AVGO"], CHAIN)
    assert sorted(str(p) for p in Path(world["store"]).parent.rglob("*")) == before


def test_find_trades_reads_a_real_scan_result(world, tmp_path):
    def context(symbol):
        return {"symbol": symbol, "as_of": TODAY, "spot": 100.0, "price_regime": "sideways",
                "iv_regime": "normal", "chain_liquid": symbol != "THIN", "atm_iv": 0.40,
                "realized_vol": 0.30, "realized_vol_12m": 0.32, "return_20d": 0.02}
    hold_shares(world, ["NVDA", "THIN"])       # the scan reads the book she holds (its income view)
    s = screener.run_scan(["NVDA", "THIN"], store_dir=world["store"],
                          memory_dir=world["mem"], context_fn=context, today=TODAY,
                          news_fn=lambda *a, **k: [], option_quote_fn=lambda *a, **k: None)
    out = find(world, ["NVDA", "THIN"], CHAIN, scan=s,
               overrides={"THIN": {"assignment_acceptable": True, "own_business_6_18mo": True,
                                   "event_within_15d": False}})
    assert len(rows(out, "NVDA", "pass")) == 4
    thin = rows(out, "THIN")
    assert [r["status"] for r in thin] == ["incomplete"]
    assert any(a["field"] == "chain_liquid" for a in thin[0]["ask"])


# ------------------------------------------------------- the chain adapter

class _StubClient:
    def __init__(self, rows_):
        self.rows, self.calls = rows_, []

    def option_chain(self, ticker, **kw):
        self.calls.append((ticker, kw))
        return self.rows


def _polygon(strike, expiry, delta, kind="call"):
    return {"details": {"strike_price": strike, "expiration_date": expiry, "contract_type": kind},
            "greeks": {"delta": delta}, "implied_volatility": 0.41, "open_interest": 321,
            "day": {"close": 2.75, "volume": 40}}


def test_the_marketdata_adapter_flattens_polygon_rows_inside_the_days_band():
    client = _StubClient([_polygon(107.0, E1, 0.30), _polygon(110.0, E2, 0.24)])
    chain_for = advise.chain_from_marketdata("covered_call", today=TODAY, client=client,
                                             spot_for=lambda s: 100.0)
    contracts, clipped = chain_for("nvda")
    assert clipped is False
    assert contracts[0] == {"strike": 107.0, "expiry": E1, "type": "call", "delta": 0.30,
                            "iv": 0.41, "price": 2.75, "open_interest": 321}
    ticker, kw = client.calls[0]
    lo, hi = regime.recommend("sideways", "normal")["dte_range"]
    assert ticker == "NVDA" and kw["contract_type"] == "call"
    assert kw["exp_gte"] == "2026-12-15" and kw["exp_lte"] == "2027-01-08"       # today + 21 / + 45
    assert (lo, hi) == (21, 45)
    assert kw["strike_gte"] == 100.0 and "strike_lte" not in kw


def test_the_marketdata_adapter_asks_for_puts_below_spot_and_reports_a_full_page():
    client = _StubClient([_polygon(95.0, E1, -0.30, "put")] * 250)
    contracts, clipped = advise.chain_from_marketdata(
        "cash_secured_put", today=TODAY, client=client, spot_for=lambda s: 100.0)("NVDA")
    assert clipped is True and len(contracts) == 250
    kw = client.calls[0][1]
    assert kw["contract_type"] == "put" and kw["strike_lte"] == 100.0 and "strike_gte" not in kw


# ------------------------------------------------------- output discipline

def test_a_pass_row_says_when_its_own_earnings_date_falls_inside_the_expiry(world):
    _fact(world["mem"], "earnings-calendar", "NVDA: 2026-12-22, confirmed, issuer notice")
    out = find(world, ["NVDA"], [K(107, E1, 0.30), K(108, E2, 0.29)])
    by = {r["contract"]["expiry"]: r for r in rows(out, "NVDA", "pass")}
    assert by[E1]["own_print_inside_expiry"] is False
    assert by[E2]["own_print_inside_expiry"] == {"date": "2026-12-22", "status": "confirmed"}
    assert by[E2]["status"] == "pass"            # a readout: the 15-day entry rule is the gate


def test_contract_rows_stay_small_and_point_at_the_one_gate_result(world):
    out = find(world, ["NVDA", "MSFT"], CHAIN)
    for r in rows(out, "NVDA"):
        assert "plain" not in r                  # the gate text lives once, under by_symbol
    assert out["by_symbol"]["NVDA"]["gate"]["plain"]
    rej = rows(out, "MSFT")[0]
    assert "15 days" in rej["reason"] and "Assuming" not in rej["reason"]


def test_a_clean_pass_says_so_once(world):
    g = gate(world, build(world))
    assert len([p for p in g["plain"] if "pre-trade check" in p]) == 1


# ============================================================ the ledger glue
#
# `advise.record` is the ONLY function in advise.py that writes, and only under
# <store>/ledger/. It freezes what the search said — before any outcome — through
# `ledger.record_proposal`, whose validation it conforms to exactly.

AT = "2026-11-24T15:00:00Z"


def _tree(world):
    return sorted(str(p) for p in Path(world["store"]).parent.rglob("*") if p.is_file())


def test_record_freezes_one_proposal_per_symbol_that_has_pass_rows(world):
    out = find(world, ["NVDA", "MSFT", "AVGO"], CHAIN, r=0.04)
    before = _tree(world)
    ids = record(world["store"], out, skill_sha="abc1234", model="test-model", made_at=AT)
    assert ids == ["20261124-NVDA-1"]
    (p,) = ledger.read_proposals(world["store"])
    assert (p["kind"], p["symbol"], p["structure"], p["made_at"]) == \
        ("proposal", "NVDA", "covered_call", AT)
    assert (p["skill_sha"], p["model"]) == ("abc1234", "test-model")
    passes = rows(out, "NVDA", "pass")
    assert [r["label"] for r in p["rows"]] == [r["ledger_row"]["label"] for r in passes]
    assert p["rows"][0] == passes[0]["ledger_row"]              # exactly the numbers that were stated
    assert p["default_label"] == f"NVDA {E1} 107C"               # the row nearest the band midpoint
    mech = p["controls"]["mechanical"]
    assert (mech["strike"], mech["expiry"], mech["type"], mech["side"]) == (107.0, E1, "call", "short")
    assert mech["credit_est"] == 3.0 and mech["credit_basis"] == "delayed"
    assert p["controls"]["no_write"] is True
    assert p["gate"] == {"verdict": "trade", "reasons": out["by_symbol"]["NVDA"]["gate"]["raw"]["reasons"]}
    assert p["context"]["band"]["delta"] == list(regime.recommend("sideways", "normal")["delta_range"])
    # what could not be recorded is counted, with the reason
    un = {u["symbol"]: u["reason"] for u in ids.unrecordable}
    assert set(un) == {"MSFT", "AVGO"}
    assert "no control" in un["MSFT"] and "incomplete" in un["AVGO"]
    # the only writes are under <store>/ledger/
    new = sorted(set(_tree(world)) - set(before))
    assert new and all(str(Path(world["store"]) / "ledger") in f for f in new)
    assert ledger.verify_chain(world["store"]) == []


def test_record_skips_rows_the_search_did_not_pass(world):
    _fact(world["mem"], "overwrite-entry-floor", "rent_floor_pct: 8.0 (pinned)")
    out = find(world, ["NVDA"], [K(107, E1, 0.30, price=0.40), K(105, E1, 0.36, price=3.6),
                                 K(103, E1, 0.45)])
    record(world["store"], out, made_at=AT)
    (p,) = ledger.read_proposals(world["store"])
    assert [r["strike"] for r in p["rows"]] == [105.0]           # under-floor and out-of-band rows are not proposals
    assert p["default_label"] == f"NVDA {E1} 105C"
    assert p["controls"]["mechanical"]["strike"] == 107.0        # the mechanical pick stays mechanical
    assert p["context"]["not_proposed"] == [f"NVDA {E1} 107C"]


def test_a_gate_reject_is_recorded_only_when_a_control_could_be_priced(world):
    plain = find(world, ["MSFT"], CHAIN)
    assert plain["_chain_calls"] == [] and plain["by_symbol"]["MSFT"]["mechanical_control"] is None
    assert record(world["store"], plain, made_at=AT) == []
    assert ledger.read_proposals(world["store"]) == []

    priced = find(world, ["MSFT"], CHAIN, control_for_rejects=True)
    assert priced["_chain_calls"] == ["MSFT"]
    assert rows(priced, "MSFT", "pass") == []                    # pricing the control passes nothing
    assert [r["status"] for r in rows(priced, "MSFT")] == ["rejected"]
    ids = record(world["store"], priced, made_at=AT)
    assert ids == ["20261124-MSFT-1"] and ids.unrecordable == []
    (p,) = ledger.read_proposals(world["store"])
    assert p["kind"] == "gate_reject" and p["gate"]["verdict"] == "reject"
    assert p["gate"]["reasons"] == priced["by_symbol"]["MSFT"]["gate"]["raw"]["reasons"]
    assert [(r["strike"], r["expiry"]) for r in p["rows"]] == [(107.0, E1)]
    assert p["default_label"] is None


def test_a_reject_with_no_band_or_no_chain_stays_unrecordable(world):
    s = scan_of(entry("INTC", price_regime="downtrend", return_20d=0.02))
    s["ranked"] = []
    s["overwrite_lens"]["candidates"] = [{"symbol": "INTC", "price_regime": "downtrend",
                                          "iv_regime": "normal", "return_20d": 0.02}]
    s["excluded"] = [{"symbol": "INTC", "reason": "downtrend — default no-write"}]
    out = find(world, ["INTC", "MSFT"], {"INTC": CHAIN, "MSFT": []}, scan=s | {
        "ranked": [entry("MSFT")]}, control_for_rejects=True)
    ids = record(world["store"], out, made_at=AT)
    assert ids == [] and {u["symbol"] for u in ids.unrecordable} == {"INTC", "MSFT"}
    assert ledger.read_proposals(world["store"]) == []


def test_record_for_a_put_structure_carries_no_no_write_control(world):
    puts = [K(95, E1, -0.30, kind="put", price=2.5)]
    _snap(world, "fidelity", 100000, cash=50000)       # pass 4: a put row is tested against cash
    out = find(world, ["NVDA"], puts, structure="cash_secured_put")
    record(world["store"], out, made_at=AT)
    (p,) = ledger.read_proposals(world["store"])
    assert p["rows"][0]["type"] == "put" and p["rows"][0]["delta"] == -0.30
    assert p["controls"]["no_write"] is None


def test_record_refuses_a_stamp_that_is_not_explicit_utc_and_writes_nothing(world):
    out = find(world, ["NVDA"], CHAIN)
    for bad in ("2026-11-24T15:00:00", "2026-11-24T10:00:00-05:00", "yesterday", 20261124):
        with pytest.raises(ValueError, match="made_at"):
            record(world["store"], out, made_at=bad)
    assert ledger.read_proposals(world["store"]) == []
    assert not (Path(world["store"]) / "ledger" / "proposals.jsonl").exists()


def test_record_never_backdates_and_numbers_a_second_proposal_the_same_day(world):
    out = find(world, ["NVDA"], CHAIN)
    assert record(world["store"], out, made_at=AT) == ["20261124-NVDA-1"]
    assert record(world["store"], out, made_at="2026-11-24T16:30:00Z") == ["20261124-NVDA-2"]
    with pytest.raises(ValueError, match="backdated"):
        record(world["store"], out, made_at="2026-11-24T09:00:00Z")
    assert len(ledger.read_proposals(world["store"])) == 2
    assert ledger.verify_chain(world["store"]) == []


def test_record_defaults_the_stamp_to_now_in_utc(world):
    ids = record(world["store"], find(world, ["NVDA"], CHAIN))
    (p,) = ledger.read_proposals(world["store"])
    assert p["made_at"].endswith("Z") and ids[0].endswith("-NVDA-1")


def test_record_takes_one_gate_result_with_a_chosen_contract(world):
    chosen = {"strike": 107.0, "expiration": E1, "listed_expirations": [E1, E2], "delta": 0.30,
              "credit_est": 3.0, "credit_basis": "stated", "p_itm": 0.24}
    g = gate(world, build(world), contract=chosen)
    ids = record(world["store"], g, made_at=AT)
    assert ids == ["20261124-NVDA-1"]
    (p,) = ledger.read_proposals(world["store"])
    assert p["kind"] == "proposal" and p["default_label"] == f"NVDA {E1} 107C"
    assert p["rows"] == [{"label": f"NVDA {E1} 107C", "type": "call", "side": "short",
                          "strike": 107.0, "expiry": E1, "delta": 0.30, "p_itm": 0.24,
                          "credit_est": 3.0, "credit_basis": "stated", "rent_ann_pct": None}]
    assert p["controls"] == {"mechanical": None, "no_write": True}
    # a rejected candidate with a chosen contract is a gate_reject; nothing is filled in
    g = gate(world, build(world, "MSFT", scan_entry=entry("MSFT")),
             contract={"strike": 110.0, "expiration": E2})
    assert record(world["store"], g, made_at=AT) == ["20261124-MSFT-1"]
    p = ledger.read_proposals(world["store"])[-1]
    assert p["kind"] == "gate_reject"
    assert (p["rows"][0]["credit_est"], p["rows"][0]["credit_basis"], p["rows"][0]["delta"]) == \
        (None, None, None)


def test_record_cannot_freeze_a_gate_result_with_no_contract_or_no_verdict(world):
    ids = record(world["store"], gate(world, build(world)), made_at=AT)
    assert ids == [] and "no contract" in ids.unrecordable[0]["reason"]
    ids = record(world["store"], gate(world, build(world, "AVGO"),
                                             contract={"strike": 107.0, "expiration": E1}), made_at=AT)
    assert ids == [] and "incomplete" in ids.unrecordable[0]["reason"]
    assert ledger.read_proposals(world["store"]) == []
    with pytest.raises(ValueError):
        record(world["store"], {"neither": "kind"}, made_at=AT)


def test_every_other_function_in_advise_still_writes_nothing(world):
    _book(world)
    hold_shares(world, ["NVDA", "MSFT", "AVGO"])           # the fixture's holdings, before the look
    before = _tree(world)
    b = build(world)
    gate(world, b, prices={"NVDA": 100.0}, account_value=1e5, available_cash=1e4,
         contract={"strike": 107.0, "expiration": E1, "listed_expirations": [E1, E2]})
    find(world, ["NVDA", "MSFT", "AVGO"], CHAIN, control_for_rejects=True)
    advise.scan_entry_for(scan_of(entry("NVDA")), "NVDA")
    advise.parse_assignment_rulings("fidelity NVDA: yes")
    assert _tree(world) == before


# =================================================================== pass 3
#
# An independent review (2026-11-24) reproduced each gap below on synthetic
# data. Every test in this section was written before the code and seen
# failing, except the few marked "guard": those pin behaviour that must NOT
# change (no caution on an issuer's date, a page that does reach the money)
# and held from the start.

# ---------------------------------------------- 3. scan loading, self-fetch

def _stamp(world, as_of=TODAY, **over):
    d = Path(world["store"]) / "scan"
    d.mkdir(parents=True, exist_ok=True)
    s = scan_of(entry("NVDA"), entry("AAPL", spot=50.0), **over)
    s["as_of"] = as_of
    (d / "last_scan.json").write_text(json.dumps(s))
    return s


def _context(sym, **over):
    c = {"symbol": sym, "as_of": TODAY, "spot": 120.0, "price_regime": "uptrend",
         "iv_regime": "normal", "chain_liquid": True, "atm_iv": 0.35, "realized_vol_12m": 0.30,
         "return_20d": 0.03}
    c.update(over)
    return c


def test_load_scan_returns_the_days_scan_or_none(world):
    assert advise.load_scan(world["store"], today=TODAY) is None           # nothing on file
    _stamp(world)
    s = advise.load_scan(world["store"], today=TODAY)
    assert s["as_of"] == TODAY and advise.scan_entry_for(s, "NVDA")["spot"] == 100.0
    assert advise.load_scan(world["store"], today="2026-11-25") is None    # yesterday's: stale
    (Path(world["store"]) / "scan" / "last_scan.json").write_text("{not json")
    assert advise.load_scan(world["store"], today=TODAY) is None           # unreadable: not a scan


def test_load_scan_uses_the_screeners_own_staleness_rule(world, monkeypatch):
    _stamp(world)
    seen = []
    monkeypatch.setattr(screener, "scan_is_stale",
                        lambda store, today=None: seen.append((store, today)) or True)
    assert advise.load_scan(world["store"], today=TODAY) is None
    assert seen == [(world["store"], TODAY)]


def test_without_a_scan_entry_the_market_context_is_fetched_not_asked_of_her(world):
    calls = []
    b = advise.build_candidate("NVDA", "covered_call", memory_dir=world["mem"],
                               store_dir=world["store"], today=TODAY,
                               context_for=lambda s: calls.append(s) or _context(s))
    assert calls == ["NVDA"]
    c = b["candidate"]
    assert (c["price_regime"], c["iv_regime"], c["return_20d"], c["chain_liquid"]) == \
        ("uptrend", "normal", 0.03, True)
    assert not [m for m in b["missing"] if m["source"] == "auto"]
    assert b["context"]["spot"] == 120.0
    assert any("market context" in s for s in b["context"]["scan_sources"])
    assert gate(world, b)["verdict"] == "trade"


def test_the_default_fetch_is_marketdatas_own_context(world, monkeypatch):
    import marketdata
    seen = []
    monkeypatch.setattr(marketdata, "build_market_context",
                        lambda sym, **k: seen.append(sym) or _context(sym))
    b = advise.build_candidate("nvda", "covered_call", scan_entry=None, memory_dir=world["mem"],
                               store_dir=world["store"], today=TODAY)
    assert seen == ["NVDA"] and b["candidate"]["price_regime"] == "uptrend"


def test_a_scan_entry_on_hand_is_never_refetched(world):
    def never(sym):
        raise AssertionError("fetched a context although the scan entry was supplied")
    assert build(world, context_for=never)["candidate"]["price_regime"] == "sideways"


def test_a_failed_fetch_reads_market_data_unavailable_never_a_question_to_her(world):
    def down(sym):
        raise RuntimeError("feed down")
    b = advise.build_candidate("NVDA", "covered_call", memory_dir=world["mem"],
                               store_dir=world["store"], today=TODAY, context_for=down)
    auto = [m for m in b["missing"] if m["source"] == "auto"]
    assert {m["field"] for m in auto} == {"price_regime", "iv_regime", "return_20d", "chain_liquid"}
    for m in auto:
        assert m["detail"].startswith("market data unavailable: ") and "feed down" in m["detail"]
        assert "?" not in m["detail"]
    assert not [a for a in b["asked"] if a["field"] in {m["field"] for m in auto}]
    g = gate(world, b)
    assert g["verdict"] == "incomplete"
    text = " ".join(g["plain"])
    assert text.count("Not available from market data: ") == 1             # said once, not per field
    assert text.count("feed down") == 1                                    # (pass 4 heading for the line)
    assert "?" not in text and not re.search(r"20-session|trend label|trend reading", text)


def test_a_fetched_context_that_lacks_a_reading_says_it_is_unavailable(world):
    b = advise.build_candidate("NVDA", "covered_call", memory_dir=world["mem"],
                               store_dir=world["store"], today=TODAY,
                               context_for=lambda s: _context(s, price_regime=None))
    (m,) = [m for m in b["missing"] if m["source"] == "auto"]
    assert m["field"] == "price_regime" and m["detail"].startswith("market data unavailable: ")
    assert "?" not in m["detail"]


def test_find_trades_without_a_scan_fetches_each_context(world):
    hold_shares(world, ["NVDA"])
    out = advise.find_trades(["NVDA"], "covered_call", scan=None, memory_dir=world["mem"],
                             store_dir=world["store"], chain_for=lambda s: CHAIN, today=TODAY,
                             context_for=lambda s: _context(s, price_regime="sideways", spot=100.0),
                             overrides={"iv_percentile": IVP_READ})     # pass 5: read first
    assert len(rows(out, "NVDA", "pass")) == 4
    assert out["by_symbol"]["NVDA"]["band"]["delta"] == \
        regime.recommend("sideways", "normal")["delta_range"]


# ------------------------------------------------- 9. the chain adapter, said

def _deep_page(n=250, spot=100.0):
    """A FULL page of deep in-the-money calls: strikes lowest-first, none near the share price."""
    return [dict(_polygon(40.0 + i * 0.1, E1, 0.99), underlying_asset={"price": spot})
            for i in range(n)]


def test_a_full_page_that_never_reaches_the_money_is_no_chain_with_the_reason(world):
    chain_for = advise.chain_from_marketdata("covered_call", today=TODAY,
                                             client=_StubClient(_deep_page()))
    with pytest.raises(advise.ChainUnusable, match="full page"):
        chain_for("NVDA")
    hold_shares(world, ["NVDA"])
    out = advise.find_trades(["NVDA"], "covered_call",
                             scan=with_views(world, scan_of(entry("NVDA"))),
                             memory_dir=world["mem"], store_dir=world["store"],
                             chain_for=chain_for, today=TODAY)
    r = rows(out, "NVDA")
    assert [x["status"] for x in r] == ["no_chain"] and r[0]["contract"] is None
    assert "full page" in r[0]["reason"] and "spot_for" in r[0]["reason"]


def test_a_full_page_with_no_share_price_to_judge_it_by_is_refused_too():
    page = [_polygon(40.0 + i * 0.1, E1, 0.99) for i in range(250)]    # no underlying price on the rows
    with pytest.raises(advise.ChainUnusable):
        advise.chain_from_marketdata("covered_call", today=TODAY, client=_StubClient(page))("NVDA")


def test_a_full_page_that_does_reach_the_money_is_returned_flagged_clipped():      # guard
    page =[dict(_polygon(60.0 + i * 0.2, E1, 0.5), underlying_asset={"price": 100.0})
            for i in range(250)]                                           # 60.0 … 109.8
    contracts, clipped = advise.chain_from_marketdata(
        "covered_call", today=TODAY, client=_StubClient(page))("NVDA")
    assert clipped is True and len(contracts) == 250


def test_the_adapter_docstring_names_its_arguments_and_shows_the_call():
    doc = advise.chain_from_marketdata.__doc__
    for word in ("structure", "today", "client", "spot_for", "REQUIRED"):
        assert word in doc, word
    assert "chain_from_marketdata(" in doc and "find_trades(" in doc


# ------------------------------------- 1. her call-writing rules bind a row
#
# The search returned "pass" for contracts that broke three of her rules: a
# new ticket over a pacing cap, an add-on while an open call sat past her loss
# line, and a strike under the breakeven of an underwater long call.

LEAP = "2028-01-21"
CAPS = "rent_floor_pct: 1.0 (pinned)\nweekly_new_ticket_cap: 3 (one name + expiry each)\n" \
       "daily_new_ticket_cap: 2\nopen_ticket_cap: 6 (all accounts)"


def _sto(world, sym, when=TODAY, expiry=E1, strike=250.0):
    save_trade({"broker": "fidelity", "symbol": sym, "action": "sell_to_open",
                "instrument": "option", "quantity": 1, "price": 3.0, "timestamp": when,
                "option": {"type": "call", "strike": strike, "expiration": expiry, "side": "short"}},
               world["store"])


def _call(world, sym, strike, expiry, side, qty=1, broker="fidelity", **over):
    rec = {"broker": broker, "symbol": sym, "instrument": "option", "quantity": qty, "as_of": TODAY,
           "option": {"type": "call", "strike": float(strike), "expiration": expiry, "side": side}}
    rec.update(over)
    save_position(rec, world["store"])


def _statuses(out, sym="NVDA"):
    return {(r["contract"]["strike"], r["contract"]["expiry"]): r["status"]
            for r in rows(out, sym) if r["contract"]}


# Review pass 4 (2026-11-25): a call on a name that already has a short call open (at
# any account, since pass 5) is an ADD-ON, and her IV-percentile rule binds an add-on at the first
# tranche unless the reading is at or above its floor. The tests below that are about
# another rule (pacing, the loss line) supply a reading at the gate module's own
# general floor, so the rule they test is the one that decides the row.
ADD_ON_IVP = {"iv_percentile": gatefilter._IVP_FLOOR_DEFAULT}


def test_a_new_ticket_over_the_weekly_cap_is_not_a_pass(world):
    _fact(world["mem"], "overwrite-entry-floor", CAPS)
    for sym in ("AAPL", "MSFT", "GOOG"):
        _sto(world, sym, when="2026-11-23")                      # Monday: three tickets this week
    out = find(world, ["NVDA"], CHAIN)
    assert rows(out, "NVDA", "pass") == []
    over = rows(out, "NVDA", "over_pacing_cap")
    assert len(over) == 4 and all(r["contract"] for r in over)
    assert all(re.search(r"3 of 3 call-writing tickets.*this week", r["reason"]) for r in over)
    assert all(r["checks"]["pacing"] == "ran" for r in over)
    assert "over_pacing_cap" in out["statuses"]
    ids = record(world["store"], out, made_at=AT)
    assert ids == [] and "limit" in ids.unrecordable[0]["reason"]
    assert ledger.read_proposals(world["store"]) == []


def test_the_daily_and_open_caps_bind_the_same_way(world):
    _fact(world["mem"], "overwrite-entry-floor", CAPS)
    _sto(world, "AAPL")
    _sto(world, "MSFT")                                           # two today: the daily cap is at its line
    out = find(world, ["NVDA"], CHAIN)
    assert rows(out, "NVDA", "pass") == []
    assert all(re.search(r"2 of 2.*today", r["reason"]) for r in rows(out, "NVDA", "over_pacing_cap"))


def test_the_open_cap_leaves_out_legacy_tickets_and_the_cluster_cap_names_its_cluster(world):
    _fact(world["mem"], "overwrite-entry-floor",
          "open_ticket_cap: 2\ncluster_open_ticket_cap: 1\n"
          "legacy_tickets_excluded: AAPL Dec-18-2026 300C (fidelity) | MSFT Dec-18-2026 400C (fidelity)")
    _fact(world["mem"], "book-risk-params", "loss_trigger_multiple: 1.5\ncluster_semis: NVDA, AMD")
    for sym, strike in (("AAPL", 300), ("MSFT", 400), ("GOOG", 200)):
        _call(world, sym, strike, E1, "short", cost_basis=300.0, mark=200.0)
    out = find(world, ["NVDA"], CHAIN)
    assert len(rows(out, "NVDA", "pass")) == 4                    # 1 of 2 open once legacy is left out
    _call(world, "AMD", 150, E1, "short", cost_basis=300.0, mark=200.0)
    out = find(world, ["NVDA"], CHAIN)
    over = rows(out, "NVDA", "over_pacing_cap")
    assert len(over) == 4 and all("2 of 2" in r["reason"] and "open" in r["reason"] for r in over)
    _fact(world["mem"], "overwrite-entry-floor", "cluster_open_ticket_cap: 1")
    out = find(world, ["NVDA"], CHAIN)
    over = rows(out, "NVDA", "over_pacing_cap")
    assert len(over) == 4 and all("semis" in r["reason"] for r in over)


def test_an_add_on_to_an_open_ticket_is_not_a_new_ticket(world):
    _fact(world["mem"], "overwrite-entry-floor", CAPS)
    _fact(world["mem"], "book-risk-params", "loss_trigger_multiple: 1.5")
    for sym in ("AAPL", "MSFT"):
        _sto(world, sym, when="2026-11-23")
    _sto(world, "NVDA", when="2026-11-23", expiry=E1, strike=120.0)   # the third ticket: NVDA, E1
    _call(world, "NVDA", 120, E1, "short", cost_basis=300.0, mark=200.0)
    # (pass 4: with a ticket open on the name, an add-on is offered only on an IV
    # percentile at or above its floor — the reading is supplied so pacing is what is tested)
    st = _statuses(find(world, ["NVDA"], CHAIN, overrides=ADD_ON_IVP))
    assert st[(107.0, E1)] == "pass" and st[(110.0, E1)] == "pass" and st[(105.0, E1)] == "pass"
    assert st[(108.0, E2)] == "over_pacing_cap"                   # a new expiry IS a new ticket
    out = find(world, ["NVDA"], CHAIN, overrides=ADD_ON_IVP)
    addon = [r for r in rows(out, "NVDA", "pass") if r["contract"]["expiry"] == E1][0]
    assert addon["checks"]["pacing"].startswith("ran") and "add-on" in addon["checks"]["pacing"]


def test_pacing_reads_not_run_when_its_input_is_missing_never_cleared(world):
    out = find(world, ["NVDA"], CHAIN)                            # no overwrite-entry-floor fact
    p = rows(out, "NVDA", "pass")
    assert len(p) == 4
    assert all(r["checks"]["pacing"].startswith("not run: ") and "overwrite-entry-floor"
               in r["checks"]["pacing"] for r in p)
    _fact(world["mem"], "overwrite-entry-floor", "rent_floor_pct: 1.0 (pinned)")   # the fact, no cap
    out = find(world, ["NVDA"], CHAIN)
    assert all(r["checks"]["pacing"].startswith("not run: ") for r in rows(out, "NVDA", "pass"))
    _fact(world["mem"], "overwrite-entry-floor", "weekly_new_ticket_cap: 3")       # one cap of four
    out = find(world, ["NVDA"], CHAIN)
    assert all(r["checks"]["pacing"] == "ran" for r in rows(out, "NVDA", "pass"))
    assert out["by_symbol"]["NVDA"]["call_rules"]["pacing"]["not_on_file"] == [
        "daily_new_ticket_cap", "open_ticket_cap", "cluster_open_ticket_cap"]
    _snap(world, "fidelity", 100000, cash=50000)       # pass 4: a put row is tested against cash
    puts = find(world, ["NVDA"], [K(95, E1, -0.30, kind="put", price=2.5)], structure="cash_secured_put")
    assert rows(puts, "NVDA", "pass")[0]["checks"]["pacing"].startswith("not run: ")


def _open_call_at(world, ratio, sym="NVDA"):
    _fact(world["mem"], "book-risk-params", "loss_trigger_multiple: 1.5")
    _call(world, sym, 120, E1, "short", cost_basis=500.0, mark=500.0 * ratio)


def test_an_open_call_past_her_loss_line_blocks_every_row_for_the_name(world):
    _open_call_at(world, 3.0)
    out = find(world, ["NVDA", "INTC"], CHAIN)
    r = rows(out, "NVDA")
    assert [x["status"] for x in r] == ["blocked_open_loss_line"] and r[0]["contract"] is None
    assert re.search(r"3\.00× its credit.*1\.5× loss line", r[0]["reason"])
    assert out["_chain_calls"] == ["INTC"]                        # nothing is added: no chain is read
    assert len(rows(out, "INTC", "pass")) == 4                    # another name is untouched
    (first,) = out["decisions_first"]
    assert first["symbol"] == "NVDA"
    assert re.search(r"clos\w+.*roll\w*.*accept\w*.*comes first", first["plain"])
    ids = record(world["store"], out, made_at=AT)
    assert ids == ["20261124-INTC-1"]
    assert [u["symbol"] for u in ids.unrecordable] == ["NVDA"]


def test_the_line_itself_blocks_and_a_call_inside_it_does_not(world):
    _open_call_at(world, 1.5)                                     # at the line is past it
    assert [r["status"] for r in rows(find(world, ["NVDA"], CHAIN), "NVDA")] == ["blocked_open_loss_line"]
    _call(world, "NVDA", 120, E1, "short", cost_basis=500.0, mark=600.0)      # re-marked to 1.2x
    # (pass 4: an add-on needs an IV percentile at or above its floor — ADD_ON_IVP — or
    # her coverage rule binds it; without one this test's last line held of no row at all)
    out = find(world, ["NVDA"], CHAIN, overrides=ADD_ON_IVP)
    assert rows(out, "NVDA", "blocked_open_loss_line") == []
    assert out["decisions_first"] == []
    assert rows(out, "NVDA", "pass")
    assert all(r["checks"]["open_loss_line"] == "ran" for r in rows(out, "NVDA", "pass"))


def test_the_loss_line_guard_reads_not_run_without_its_inputs(world):
    _call(world, "NVDA", 120, E1, "short", cost_basis=500.0, mark=1500.0)
    # no book-risk-params: no line of hers to apply, so the rows still stand
    out = find(world, ["NVDA"], CHAIN, overrides=ADD_ON_IVP)
    p = rows(out, "NVDA", "pass")
    assert p and all(r["checks"]["open_loss_line"].startswith("not run: ")
                     and "book-risk-params" in r["checks"]["open_loss_line"] for r in p)
    _fact(world["mem"], "book-risk-params", "loss_trigger_multiple: 1.5")
    Path(world["store"], "positions").joinpath(
        "fidelity__NVDA__option__call120.0_2026-12-18_short.json").unlink()
    _call(world, "NVDA", 120, E1, "short", cost_basis=500.0)      # an open call with no mark
    out = find(world, ["NVDA"], CHAIN, overrides=ADD_ON_IVP)
    # Pass 4 (2026-11-25): her line IS on file here and could not be applied to the open
    # call, so the add-on rows are no longer `pass` — they are `not_tested_loss_line`.
    # The check text this test pinned is unchanged; the status it rides on is the fix.
    assert rows(out, "NVDA", "pass") == []
    p = rows(out, "NVDA", "not_tested_loss_line")
    assert p and all(r["checks"]["open_loss_line"].startswith("not run: ")
                     and "no mark" in r["checks"]["open_loss_line"] for r in p)


def _underwater(world, mark=2000.0, basis=3000.0, **over):
    """One NVDA 80 long call at fidelity, cost 30 a share; closed calls there netted +3 a share."""
    _call(world, "NVDA", 80, LEAP, "long", cost_basis=basis, mark=mark, **over)
    _call(world, "NVDA", 130, "2026-10-16", "short", qty=0, closed_on="2026-10-10",
          cost_basis=500.0, realized_pnl=400.0)
    _call(world, "NVDA", 125, "2026-11-20", "short", qty=0, closed_on="2026-11-12",
          cost_basis=400.0, realized_pnl=-100.0)
    _call(world, "NVDA", 140, "2026-11-20", "short", qty=0, closed_on="2026-11-12",
          broker="robinhood", cost_basis=400.0, realized_pnl=-5000.0)      # another account: not counted


def test_a_strike_under_the_breakeven_of_an_underwater_long_call_is_not_a_pass(world):
    _underwater(world)                       # effective basis 30 - 3 = 27; breakeven 80 + 27 = 107
    out = find(world, ["NVDA"], CHAIN, structure="pmcc")
    st = _statuses(out)
    assert st[(105.0, E1)] == "below_breakeven"
    assert st[(107.0, E1)] == "pass"                              # AT the breakeven is allowed
    assert st[(110.0, E1)] == "pass" and st[(108.0, E2)] == "pass"
    low = rows(out, "NVDA", "below_breakeven")[0]
    assert re.search(r"105.*under the 107\.00 breakeven", low["reason"])
    assert re.search(r"80.*27\.00", low["reason"])                # strike + effective basis, shown
    be = out["by_symbol"]["NVDA"]["call_rules"]["breakeven"]
    assert be["status"] == "ran" and be["floor"] == pytest.approx(107.0)
    (leg,) = be["legs"]
    assert leg["effective_basis_per_share"] == pytest.approx(27.0)
    assert leg["realized_per_share"] == pytest.approx(3.0) and leg["underwater"] is True
    ids = record(world["store"], out, made_at=AT)
    (p,) = ledger.read_proposals(world["store"])
    assert 105.0 not in [r["strike"] for r in p["rows"]] and len(p["rows"]) == 3
    assert f"NVDA {E1} 105C" in p["context"]["not_proposed"]


def test_a_realized_loss_raises_the_basis_and_a_long_call_above_it_binds_nothing(world):
    _call(world, "NVDA", 80, LEAP, "long", cost_basis=2500.0, mark=2000.0)
    _call(world, "NVDA", 130, "2026-10-16", "short", qty=0, closed_on="2026-10-10",
          cost_basis=500.0, realized_pnl=-400.0)                  # 25 + 4 = 29 a share; breakeven 109
    out = find(world, ["NVDA"], CHAIN, structure="pmcc")
    st = _statuses(out)
    assert st[(107.0, E1)] == "below_breakeven" and st[(108.0, E2)] == "below_breakeven"
    assert st[(110.0, E1)] == "pass"
    _call(world, "NVDA", 80, LEAP, "long", cost_basis=2500.0, mark=3500.0)     # marked above its basis
    out = find(world, ["NVDA"], CHAIN, structure="pmcc")
    assert rows(out, "NVDA", "below_breakeven") == [] and len(rows(out, "NVDA", "pass")) == 4
    assert all(r["checks"]["breakeven"] == "ran" for r in rows(out, "NVDA", "pass"))
    assert out["by_symbol"]["NVDA"]["call_rules"]["breakeven"]["floor"] is None


@pytest.mark.parametrize("over,word", [
    (dict(cost_basis=None), "cost basis"), (dict(mark=None), "mark")], ids=["no basis", "no mark"])
def test_the_breakeven_check_reads_not_run_without_a_cost_basis_or_a_mark(world, over, word):
    rec = dict(cost_basis=3000.0, mark=2000.0)
    rec.update(over)
    _call(world, "NVDA", 80, LEAP, "long", **{k: v for k, v in rec.items() if v is not None})
    out = find(world, ["NVDA"], CHAIN, structure="pmcc")
    # review pass 6: her breakeven rule had something to apply and could not run — that
    # is its own status, never a pass (these four rows used to read `pass`)
    p = rows(out, "NVDA", "not_tested_breakeven")
    assert len(p) == 4 and rows(out, "NVDA", "pass") == []
    assert all(r["checks"]["breakeven"].startswith("not run: ") and word in r["checks"]["breakeven"]
               and word in r["reason"] for r in p)


def test_the_breakeven_check_reads_not_run_for_the_other_gaps(world):
    out = find(world, ["NVDA"], CHAIN, structure="pmcc")          # a PMCC with no long call on file
    assert rows(out, "NVDA", "pass") == []                        # review pass 6: never a pass
    assert all(r["checks"]["breakeven"].startswith("not run: ") and "long call" in r["checks"]["breakeven"]
               for r in rows(out, "NVDA", "not_tested_breakeven"))
    _call(world, "NVDA", 80, LEAP, "long", cost_basis=3000.0, mark=2000.0)
    _call(world, "NVDA", 130, "2026-10-16", "short", qty=0, closed_on="2026-10-10", cost_basis=500.0)
    out = find(world, ["NVDA"], CHAIN, structure="pmcc")          # a closed call with no realized figure
    untested = rows(out, "NVDA", "not_tested_breakeven")
    assert untested and rows(out, "NVDA", "pass") == []
    assert all(r["checks"]["breakeven"].startswith("not run: ") and "realized" in r["checks"]["breakeven"]
               for r in untested)
    save_position({"broker": "fidelity", "symbol": "AAPL", "instrument": "equity", "quantity": 300,
                   "as_of": TODAY}, world["store"])
    _fact(world["mem"], "assignment-rulings", "fidelity AAPL: yes")
    _fact(world["mem"], "earnings-calendar", "AAPL: 2027-01-28, confirmed, issuer notice")
    out = find(world, ["AAPL"], CHAIN)                            # a call against shares: not this rule
    assert all(r["checks"]["breakeven"].startswith("not run: ") for r in rows(out, "AAPL", "pass"))


def test_the_reviewers_case_yields_no_pass_row_at_all(world):
    """An underwater long call, an open short call at 3.0x against a 1.5x line, and the weekly
    and daily caps at their line: the search used to return two pass rows under the breakeven."""
    _fact(world["mem"], "overwrite-entry-floor", CAPS)
    _underwater(world)
    _open_call_at(world, 3.0)
    for sym in ("AAPL", "MSFT"):
        _sto(world, sym)
    _sto(world, "GOOG", when="2026-11-23")
    out = find(world, ["NVDA"], CHAIN, structure="pmcc")
    assert rows(out, "NVDA", "pass") == []
    assert {r["status"] for r in rows(out, "NVDA")} == {"blocked_open_loss_line"}
    assert record(world["store"], out, made_at=AT) == []
    # with the open call's decision made (closed), the other two rules still bind
    _call(world, "NVDA", 120, E1, "short", qty=0, closed_on=TODAY, realized_pnl=0.0)
    out = find(world, ["NVDA"], CHAIN, structure="pmcc")
    assert rows(out, "NVDA", "pass") == []
    assert {r["status"] for r in rows(out, "NVDA") if r["contract"] and r["status"] != "outside_band"} \
        == {"below_breakeven", "over_pacing_cap"}
    low = rows(out, "NVDA", "below_breakeven")
    assert low and all(any(a["status"] == "over_pacing_cap" for a in r["also"]) for r in low)


def test_one_gate_result_with_a_chosen_contract_runs_the_same_three_rules(world):
    _underwater(world)
    b = build(world, "NVDA", "pmcc")
    g = gate(world, b, contract={"strike": 105.0, "expiration": E1})
    assert [x["status"] for x in g["call_rule_breaks"]] == ["below_breakeven"]
    assert any("107.00 breakeven" in p for p in g["plain"])
    assert g["checks"]["breakeven"]["status"] == "ran"
    assert g["checks"]["pacing"]["status"].startswith("not run: ")
    ids = record(world["store"], g, made_at=AT)
    assert ids == [] and "breakeven" in ids.unrecordable[0]["reason"]
    assert ledger.read_proposals(world["store"]) == []
    # (a named strike now goes through the bands too, so it carries its delta)
    ok = gate(world, b, contract={"strike": 110.0, "expiration": E1, "delta": 0.24})
    assert ok["call_rule_breaks"] == []
    assert record(world["store"], ok, made_at=AT) == ["20261124-NVDA-1"]


# ------------------------------------------- 8. two rows per name: the shield end
#
# Her rule is two rows per name — a far "shield" strike and a band strike. The
# search picked only the contracts nearest the band midpoint.

LADDER = [K(105, E1, 0.36), K(106, E1, 0.33), K(107, E1, 0.30), K(108, E1, 0.28),
          K(109, E1, 0.26), K(111, E1, 0.225, price=1.5), K(116, E1, 0.12),
          K(112, E2, 0.22)]


def _shield(out, sym="NVDA"):
    return [r for r in rows(out, sym) if r.get("shield_end")]


def test_the_shield_end_is_the_lowest_delta_in_band_on_the_nearest_expiry(world):
    out = find(world, ["NVDA"], CHAIN)
    (s,) = _shield(out)
    assert (s["contract"]["strike"], s["contract"]["expiry"], s["contract"]["delta"]) == (110.0, E1, 0.24)
    assert s["status"] == "pass"
    assert len(rows(out, "NVDA", "pass")) == 4          # already one of the four: tagged, not doubled
    assert out["by_symbol"]["NVDA"]["shield_end"]["label"] == f"NVDA {E1} 110C"


def test_the_shield_end_is_one_extra_row_when_the_midpoint_rows_leave_it_out(world):
    out = find(world, ["NVDA"], LADDER, max_per_symbol=2)
    passes = rows(out, "NVDA", "pass")
    assert [r["contract"]["strike"] for r in passes if not r.get("shield_end")] == [107.0, 108.0]
    (s,) = _shield(out)
    assert (s["contract"]["strike"], s["contract"]["expiry"]) == (111.0, E1)   # E2's 0.22 is a later expiry
    assert s["status"] == "pass" and "shield" in s["reason"]
    assert passes[-1] is s                                # the band rows still come first
    band = out["by_symbol"]["NVDA"]["band"]["delta"]
    assert band[0] <= s["contract"]["delta"] <= band[1]   # nothing is widened to reach it
    assert {r["contract"]["strike"] for r in rows(out, "NVDA", "outside_band")} >= {116.0}
    keys = [(r["contract"]["strike"], r["contract"]["expiry"]) for r in rows(out, "NVDA")]
    assert len(keys) == len(set(keys))                    # still exactly one row per contract


def test_the_shield_end_row_obeys_the_same_rules_as_any_row(world):
    _fact(world["mem"], "overwrite-entry-floor", "rent_floor_pct: 8.0 (pinned)")
    thin = [K(107, E1, 0.30), K(108, E1, 0.28), K(111, E1, 0.225, price=0.30)]   # 0.30 pays 4.6% a year
    (s,) = _shield(find(world, ["NVDA"], thin, max_per_symbol=2))
    assert s["contract"]["strike"] == 111.0 and s["status"] == "rejected" and "floor" in s["reason"]


def test_a_delta_ceiling_under_the_band_floor_yields_no_shield_row_and_says_so(world):
    s = scan_of(entry("INTC", return_20d=-0.2, iv_regime="high"))
    out = find(world, ["INTC"], [K(107, E1, 0.30), K(112, E1, 0.19), K(110, E1, 0.23)], scan=s)
    assert _shield(out, "INTC") == [] and rows(out, "INTC", "pass") == []
    info = out["by_symbol"]["INTC"]
    assert info["shield_end"] is None
    assert re.search(r"0\.20.*below.*0\.22", info["shield_note"])
    inside = [r for r in rows(out, "INTC", "outside_band") if r["contract"]["delta"] >= 0.22]
    assert len(inside) == 2 and all("shield" in r["reason"] for r in inside)


def test_a_put_search_carries_no_shield_row(world):
    out = find(world, ["NVDA"], [K(95, E1, -0.30, kind="put", price=2.5)],
               structure="cash_secured_put")
    assert _shield(out) == [] and out["by_symbol"]["NVDA"]["shield_end"] is None
    assert "call" in out["by_symbol"]["NVDA"]["shield_note"]


def test_record_keeps_the_midpoint_row_as_the_default_beside_the_shield_row(world):
    out = find(world, ["NVDA"], LADDER, max_per_symbol=2)
    record(world["store"], out, made_at=AT)
    (p,) = ledger.read_proposals(world["store"])
    assert [r["strike"] for r in p["rows"]] == [107.0, 108.0, 111.0]
    assert p["default_label"] == f"NVDA {E1} 107C"
    assert p["context"]["shield_end"] == f"NVDA {E1} 111C"


# ------------------------------- 2. the gate loads its own size and book inputs
#
# `gate(bundle, store_dir=..., memory_dir=...)` ran none of the size or book
# checks unless the caller passed prices, account value and cash: the verdict
# read "trade" with every book check "not run", and a cash-secured put was
# never tested against buying power.

def _snap(world, broker, total, cash=None, as_of=TODAY):
    rec = {"broker": broker, "as_of": as_of, "total_value": float(total), "source": "synthetic"}
    if cash is not None:
        rec["components"] = {"cash": float(cash), "securities": float(total - cash)}
    save_snapshot(rec, world["store"])


def _did_not_run(g):
    return [p for p in g["plain"] if p.startswith("Did not run")]


def test_the_plain_call_loads_prices_account_value_and_cash_itself(world):
    _book(world)                       # NVDA and AAPL shares at fidelity; AMD and INTC short puts at robinhood
    _stamp(world)                      # today's scan prices NVDA and AAPL
    _snap(world, "fidelity", 100000, cash=20000)
    _snap(world, "robinhood", 50000, cash=9000)
    _fact(world["mem"], "book-risk-params",
          "loss_trigger_multiple: 1.5\ncluster_shortput_cap_pct: 20\ncap_basis: household\n"
          "cluster_semis: NVDA, AMD, INTC")
    g = gate(world, build(world, "NVDA", "cash_secured_put"),
             contract={"strike": 90.0, "expiration": E1})
    size, cash, cluster = (g["checks"][k] for k in ("size_caps", "assignment_cash", "cluster_caps"))
    assert (size["status"], cash["status"], cluster["status"]) == ("ran", "ran", "ran")
    assert size["unpriced"] == ["AMD", "INTC"] and any(w["symbol"] == "NVDA" for w in size["warnings"])
    assert g["inputs"]["prices"]["source"].startswith("today's scan")
    assert g["inputs"]["account_value"]["value"] == 150000.0
    assert "snapshot" in g["inputs"]["account_value"]["source"]
    assert cluster["exposure"]["by_cluster"]["semis"] == 100 * (100.0 + 30.0 + 90.0)
    # no account was named for the put: each account is tested on its own cash
    by = cash["by_account"]
    assert by["fidelity"]["covered"] is True and by["fidelity"]["worst_expiration_obligation"] == 9000.0
    assert by["robinhood"]["covered"] is False
    assert by["robinhood"]["worst_expiration_obligation"] == 100 * (100.0 + 30.0 + 90.0)
    text = " ".join(cash["plain"])
    assert "fidelity" in text and "robinhood" in text and "snapshot" in text
    assert not any(n in g["skipped"] for n in ("size_caps", "assignment_cash", "cluster_caps"))
    assert not any("buying-power" in p for p in _did_not_run(g))


def test_a_named_account_is_tested_against_its_own_cash_only(world):
    _book(world)
    _snap(world, "fidelity", 100000, cash=20000)
    _snap(world, "robinhood", 50000, cash=9000)
    b = advise.build_candidate("NVDA", "cash_secured_put", scan_entry=entry("NVDA"),
                               memory_dir=world["mem"], store_dir=world["store"], today=TODAY,
                               broker="robinhood",
                               overrides={"assignment_acceptable": True})
    g = gate(world, b, contract={"strike": 90.0, "expiration": E1})
    chk = g["checks"]["assignment_cash"]
    assert chk["status"] == "ran" and list(chk["by_account"]) == ["robinhood"]
    assert chk["result"]["covered"] is False and chk["result"]["available_cash"] == 9000.0
    assert any("shortfall" in p.lower() for p in chk["plain"])


@pytest.mark.parametrize("snapshots", [[], [("fidelity", 100000, None)]],
                         ids=["no snapshot", "a snapshot with no cash figure"])
def test_a_put_with_no_cash_figure_says_the_buying_power_check_did_not_run(world, snapshots):
    _book(world)
    for broker, total, cash in snapshots:
        _snap(world, broker, total, cash=cash)
    g = gate(world, build(world, "NVDA", "cash_secured_put"),
             contract={"strike": 90.0, "expiration": E1})
    assert g["verdict"] == "trade"
    assert g["checks"]["assignment_cash"]["status"].startswith("not run: ")
    (line,) = _did_not_run(g)
    assert "buying-power check" in line
    assert "not cleared" in line
    assert "cash" in " ".join(g["checks"]["assignment_cash"]["plain"])
    # (review pass 5: the closing line lists her rules that were NOT applied, "yours to
    # apply before calling this cleared" — the opposite of a claim that it is; it is
    # left out here exactly as "not cleared" is)
    assert g["plain"][-1].startswith("Not applied by these checks")
    text = " ".join(g["plain"][:-1]).replace("not cleared", "")
    assert not re.search(r"(?i)\bcovered\b|\bcleared\b", text)   # it must never read as cleared


def test_one_line_says_which_checks_did_not_run_and_leaves_out_the_ones_that_do_not_apply(world):
    g = gate(world, build(world), hold=False)     # a call, an empty store, no facts for the rules
    (line,) = _did_not_run(g)
    for label in ("size check", "roll-path check", "open-loss-line guard", "ticket-cap check"):
        assert label in line, label
    for label in ("buying-power check", "cluster check", "breakeven check"):
        assert label not in line, label           # a put-only check, and a rule with nothing to apply to
    done = gate(world, build(world, "MSFT", scan_entry=entry("MSFT")))     # a reject: nothing to list
    assert _did_not_run(done) == []


def test_the_size_check_never_runs_on_one_price_alone(world):
    _book(world)                                  # four names held, no scan on file today
    g = gate(world, build(world))
    st = g["checks"]["size_caps"]["status"]
    assert st.startswith("not run: ") and "scan" in st
    assert "portfolio.check_caps" not in g["ran"]
    _stamp(world)
    g = gate(world, build(world))
    assert g["checks"]["size_caps"]["status"] == "ran"
    assert any("today's scan" in p for p in g["checks"]["size_caps"]["plain"])


def test_what_the_caller_supplies_still_wins(world):
    _book(world)
    _snap(world, "robinhood", 50000, cash=9000)
    # (review pass 5: a cash figure handed in is for a named account)
    g = gate(world, build(world, "NVDA", "cash_secured_put", broker="fidelity"),
             available_cash=5000.0, account_value=70000.0, prices={"NVDA": 100.0},
             contract={"strike": 90.0, "expiration": E1})
    assert g["checks"]["assignment_cash"]["result"]["available_cash"] == 5000.0
    assert "by_account" not in g["checks"]["assignment_cash"]
    assert {k: v["source"] for k, v in g["inputs"].items()} == {
        "prices": "supplied", "account_value": "supplied", "available_cash": "supplied"}


# --------------------------------------------------- 5. earnings provenance

def _relayed(g):
    return [p for p in g["plain"] if "company's own notice" in p]


@pytest.mark.parametrize("source", ["", ", Robinhood relay", ", broker", ", Fidelity calendar",
                                    ", TRADESTATION", ", issuer notice, relayed by fidelity"])
def test_a_confirmed_date_that_did_not_come_from_the_issuer_is_said_once(world, source):
    _fact(world["mem"], "earnings-calendar", f"NVDA: 2027-02-24, confirmed{source}")
    b = build(world)
    assert b["candidate"]["event_within_15d"] is False       # the window is still computed
    g = gate(world, b)
    assert g["verdict"] == "trade"
    q = [q for q in g["open_questions"] if q["field"] == "event_within_15d"]
    assert len(q) == 1 and "2027-02-24" in q[0]["detail"]
    (line,) = _relayed(g)
    assert "before a write" in line and "2027-02-24" in line
    if source:
        assert "broker" in line


@pytest.mark.parametrize("source", ["issuer notice", "company IR page", "press release",
                                    "8-K filed 2026-11-20", "IR"])
def test_a_confirmed_date_from_the_issuer_carries_no_caution(world, source):      # guard
    _fact(world["mem"], "earnings-calendar", f"NVDA: 2027-02-24, confirmed, {source}")
    g = gate(world, build(world))
    assert _relayed(g) == [] and g["open_questions"] == []


def test_a_past_or_estimated_date_gets_its_own_line_not_the_provenance_one(world):      # guard
    _fact(world["mem"], "earnings-calendar", "NVDA: 2026-11-19, confirmed, broker relay")
    assert _relayed(gate(world, build(world))) == []          # already said: nothing beyond it is cleared
    assert _relayed(gate(world, build(world, "AVGO"))) == []  # an estimate is incomplete, as before


# ------------------------------------------------------- 6. IV percentile

def test_a_call_against_a_holding_with_no_iv_percentile_says_it_is_not_read_yet(world):
    save_position({"broker": "fidelity", "symbol": "NVDA", "instrument": "equity",
                   "quantity": 300, "as_of": TODAY}, world["store"])
    g = gate(world, build(world), ivp=None)
    assert g["verdict"] == "trade"                            # an open question, never "incomplete"
    assert [q["field"] for q in g["open_questions"]] == ["iv_percentile"]
    assert sum("IV percentile not read yet — it sizes the trade" in p for p in g["plain"]) == 1
    # (review pass 5: said, never stalled on — and not shown as passing until it is read)
    assert g["presentable"] is False and "IV percentile" in g["presentable_reason"]
    read = gate(world, build(world, overrides={"iv_percentile": 55}))
    assert read["open_questions"] == [] and "not read yet" not in " ".join(read["plain"])
    put = gate(world, build(world, "NVDA", "cash_secured_put"))
    assert "not read yet" not in " ".join(put["plain"])       # the line is for a call against a holding


def test_the_chain_reader_takes_its_share_price_from_the_scan_when_given_one():
    """Found on the first live run: with no share price the page for
    a liquid name is 250 deep in-the-money contracts and is refused, so the
    plain call the skill shows returned `no_chain` for two liquid names. The day's
    scan already knows the price — passing `scan=` is enough."""
    client = _StubClient([_polygon(100.0 + i, E1, 0.3) for i in range(5)])
    scan_ = {"as_of": TODAY, "ranked": [{"symbol": "NVDA", "spot": 155.38}]}
    assert advise.scan_entry_for(scan_, "NVDA").get("spot") == 155.38
    advise.chain_from_marketdata("covered_call", today=TODAY, client=client, scan=scan_)("NVDA")
    assert client.calls[0][1].get("strike_gte") == 155.38
    # an explicit spot_for still wins, and a name the scan does not know falls back to no bound
    client2 = _StubClient([])
    advise.chain_from_marketdata("covered_call", today=TODAY, client=client2, scan=scan_,
                                 spot_for=lambda s: 200.0)("NVDA")
    assert client2.calls[0][1].get("strike_gte") == 200.0
    client3 = _StubClient([])
    advise.chain_from_marketdata("covered_call", today=TODAY, client=client3, scan=scan_)("ZZZZ")
    assert "strike_gte" not in client3.calls[0][1]


# =================================================================== pass 4
#
# A second independent review (2026-11-24) reproduced four ways the wiring
# could report a trade as passing when one of her rules was never applied:
# a put never tested against cash, a structure the gate does not cover read
# on the covered-call table, a strike she names skipping the rent floor, and
# a broker-sourced earnings date said only under the gate result. Every test
# below was written before the code and seen failing, except those marked
# "guard" (behaviour that must not change).

PUTS = [K(95, E1, -0.30, kind="put", price=2.5), K(94, E1, -0.28, kind="put", price=2.2),
        K(93, E2, -0.27, kind="put", price=2.6)]
CSP = "cash_secured_put"
YES = {"assignment_acceptable": True, "own_business_6_18mo": True, "event_within_15d": False}


# ---------------------------------- B2. a put is tested against buying power

def test_a_put_row_over_the_accounts_cash_is_not_a_pass_and_is_never_recorded(world):
    _snap(world, "fidelity", 100000, cash=2000)          # each put obligates several times this
    out = find(world, ["NVDA"], PUTS, structure=CSP)
    assert rows(out, "NVDA", "pass") == []
    over = rows(out, "NVDA", "over_buying_power")
    assert [r["contract"]["strike"] for r in over] == [95.0, 94.0, 93.0]
    for r in over:
        bp = r["buying_power"]
        assert r["checks"]["buying_power"] == "ran" and bp["funded"] is False and bp["funded_at"] == []
        assert bp["obligation"] == r["contract"]["strike"] * 100
        acct = bp["by_account"]["fidelity"]
        assert (acct["cash"], acct["needed"]) == (2000.0, bp["obligation"])
        assert acct["shortfall"] == bp["obligation"] - 2000.0
        assert "fidelity" in r["reason"] and "short by" in r["reason"]
        assert f"{bp['obligation']:,.0f}" in r["reason"] and f"{acct['shortfall']:,.0f}" in r["reason"]
        assert not IDS.search(r["reason"])
    assert "over_buying_power" in out["statuses"] and "not_tested_buying_power" in out["statuses"]
    ids = record(world["store"], out, made_at=AT)
    assert ids == [] and [u["symbol"] for u in ids.unrecordable] == ["NVDA"]
    assert ledger.read_proposals(world["store"]) == []


def test_cash_is_tested_per_account_and_never_pooled(world):
    _snap(world, "fidelity", 100000, cash=6000)
    _snap(world, "robinhood", 50000, cash=6000)           # pooled, the two would fund a 95 put
    out = find(world, ["NVDA"], PUTS[:1], structure=CSP)
    (r,) = rows(out, "NVDA")
    assert r["status"] == "over_buying_power"
    assert set(r["buying_power"]["by_account"]) == {"fidelity", "robinhood"}
    assert "fidelity" in r["reason"] and "robinhood" in r["reason"]
    _snap(world, "fidelity", 100000, cash=10000)          # one account alone can fund it
    out = find(world, ["NVDA"], PUTS[:1], structure=CSP)
    (r,) = rows(out, "NVDA")
    assert r["status"] == "pass" and r["buying_power"]["funded_at"] == ["fidelity"]
    assert r["checks"]["buying_power"] == "ran"


def test_a_named_account_is_the_only_one_a_put_row_is_tested_against(world):
    _fact(world["mem"], "assignment-rulings", "fidelity NVDA: yes\nrobinhood NVDA: yes")
    _snap(world, "fidelity", 100000, cash=20000)
    _snap(world, "robinhood", 50000, cash=2000)
    out = find(world, ["NVDA"], PUTS[:1], structure=CSP, broker="robinhood")
    (r,) = rows(out, "NVDA")
    assert r["status"] == "over_buying_power" and list(r["buying_power"]["by_account"]) == ["robinhood"]
    assert "fidelity" not in r["reason"]
    out = find(world, ["NVDA"], PUTS[:1], structure=CSP, broker="fidelity")
    (r,) = rows(out, "NVDA")
    assert r["status"] == "pass" and r["buying_power"]["funded_at"] == ["fidelity"]


@pytest.mark.parametrize("snapshots", [[], [("fidelity", 100000, None)]],
                         ids=["no snapshot", "a snapshot with no cash figure"])
def test_a_put_row_with_no_cash_figure_is_not_tested_which_is_not_a_pass(world, snapshots):
    for broker, total, cash in snapshots:
        _snap(world, broker, total, cash=cash)
    out = find(world, ["NVDA"], PUTS, structure=CSP)
    assert rows(out, "NVDA", "pass") == []
    untested = rows(out, "NVDA", "not_tested_buying_power")
    assert len(untested) == 3
    for r in untested:
        assert r["checks"]["buying_power"].startswith("not run: ")
        assert r["buying_power"]["funded"] is None
        assert "not tested against buying power" in r["reason"] and "cash" in r["reason"]
    ids = record(world["store"], out, made_at=AT)
    assert ids == [] and ledger.read_proposals(world["store"]) == []


def test_short_puts_already_open_at_the_account_count_against_the_same_cash(world):
    save_position({"broker": "robinhood", "symbol": "AMD", "instrument": "option", "quantity": 1,
                   "as_of": TODAY, "option": {"type": "put", "strike": 100.0, "expiration": E1,
                                              "side": "short"}}, world["store"])
    # (pass 4: a put is funded only at an account whose own assignment ruling is "yes",
    # so the account holding the cash here is one she has ruled on)
    _fact(world["mem"], "assignment-rulings", "fidelity NVDA: yes\nrobinhood NVDA: yes")
    _snap(world, "robinhood", 50000, cash=15000)

    def by_contract():
        return {(r["contract"]["strike"], r["contract"]["expiry"]): r
                for r in rows(find(world, ["NVDA"], PUTS, structure=CSP), "NVDA")}
    st = by_contract()
    assert st[(95.0, E1)]["status"] == "over_buying_power"        # both land on one day
    assert st[(95.0, E1)]["buying_power"]["by_account"]["robinhood"]["needed"] == 100 * (100.0 + 95.0)
    # Review pass 5 (2026-11-25): this row used to read `pass` — "another day: this put
    # alone". Her puts are cash-secured, so the put open on the OTHER expiry is
    # collateral at the same time and comes out of the same cash first.
    assert st[(93.0, E2)]["status"] == "over_buying_power"
    assert st[(93.0, E2)]["buying_power"]["by_account"]["robinhood"]["needed"] == 100 * (100.0 + 93.0)
    _snap(world, "robinhood", 50000, cash=19300)                  # enough for both at once
    st = by_contract()
    assert st[(93.0, E2)]["status"] == "pass" and st[(95.0, E1)]["status"] == "over_buying_power"


def test_a_cash_figure_the_caller_supplies_is_what_a_put_row_is_tested_against(world):
    _snap(world, "fidelity", 100000, cash=50000)
    # (review pass 5: a cash figure handed in is for a named account — two are on file)
    out = find(world, ["NVDA"], PUTS[:1], structure=CSP, available_cash=5000.0, broker="fidelity")
    (r,) = rows(out, "NVDA")
    assert r["status"] == "over_buying_power" and list(r["buying_power"]["by_account"]) == ["supplied"]
    out = find(world, ["NVDA"], PUTS[:1], structure=CSP, available_cash=50000.0, broker="fidelity")
    assert [r["status"] for r in rows(out, "NVDA")] == ["pass"]


def test_a_call_row_carries_no_buying_power_test(world):                      # guard
    r = rows(find(world, ["NVDA"], CHAIN), "NVDA", "pass")[0]
    assert r["checks"]["buying_power"].startswith("not run: ") and "put" in r["checks"]["buying_power"]


def _after_the_verdict(g):
    """The first plain line after the verdict block (the head and the gate's own reasons)."""
    n = len(g["checks"]["gates"]["plain"])
    return g["plain"][n if g["verdict"] == "trade" else n + 1]


@pytest.mark.parametrize("over,verdict", [({}, "trade"), ({"iv_percentile": 20}, "modify")])
def test_a_put_gated_with_no_strike_says_first_that_the_put_itself_is_untested(world, over, verdict):
    _snap(world, "fidelity", 100000, cash=50000)          # cash on file; still no strike to test
    g = gate(world, build(world, "NVDA", CSP, overrides=over))
    assert g["verdict"] == verdict                         # the engine's verdict is kept …
    assert g["presentable"] is False                       # … and is not presentable on its own
    assert "no strike" in g["presentable_reason"]
    line = _after_the_verdict(g)
    assert re.search(r"new put itself has not been tested against buying power.*no strike", line), line
    assert g["buying_power"]["tested"] is False
    ids = record(world["store"], g, made_at=AT)
    assert ids == [] and ledger.read_proposals(world["store"]) == []


def test_record_refuses_a_gate_result_that_is_not_presentable(world):
    b = build(world, "NVDA", CSP)
    put = {"strike": 95.0, "expiration": E1, "delta": -0.30, "credit_est": 2.5,
           "credit_basis": "stated"}
    untested = gate(world, b, contract=put)                # a strike, but no cash figure on file
    assert untested["verdict"] == "trade" and untested["presentable"] is False
    assert "not been tested against buying power" in untested["presentable_reason"]
    ids = record(world["store"], untested, made_at=AT)
    assert ids == [] and "buying power" in ids.unrecordable[0]["reason"]
    _snap(world, "fidelity", 100000, cash=2000)
    short = gate(world, b, contract=put)
    assert short["presentable"] is False and short["buying_power"]["funded"] is False
    assert re.search(r"(?i)over buying power.*short", _after_the_verdict(short))
    ids = record(world["store"], short, made_at=AT)
    assert ids == [] and "buying power" in ids.unrecordable[0]["reason"]
    assert ledger.read_proposals(world["store"]) == []
    # a hand-made result that only says presentable False is refused just the same
    ok_call = gate(world, build(world), contract={"strike": 107.0, "expiration": E1, "delta": 0.30})
    assert ok_call["presentable"] is True
    ids = record(world["store"], dict(ok_call, presentable=False,
                                             presentable_reason="held back by hand"), made_at=AT)
    assert ids == [] and "held back by hand" in ids.unrecordable[0]["reason"]
    _snap(world, "fidelity", 100000, cash=50000)
    funded = gate(world, b, contract=put)
    assert funded["presentable"] is True and funded["presentable_reason"] is None
    assert funded["buying_power"] == {"applies": True, "tested": True, "funded": True,
                                      "funded_at": ["fidelity"], "reason": None}
    assert record(world["store"], funded, made_at=AT) == ["20261124-NVDA-1"]


def test_presentable_is_false_for_every_verdict_that_is_not_a_clean_trade_or_modify(world):
    named = {"strike": 107.0, "expiration": E1, "delta": 0.30, "credit_est": 3.0,
             "credit_basis": "delayed"}
    assert gate(world, build(world), contract=named)["presentable"] is True
    bare = gate(world, build(world))                 # the name clears; no strike was tested
    assert bare["verdict"] == "trade" and bare["presentable"] is False
    rej = gate(world, build(world, "MSFT", scan_entry=entry("MSFT")))
    assert (rej["verdict"], rej["presentable"]) == ("reject", False) and rej["presentable_reason"]
    inc = gate(world, build(world, "AVGO"))
    assert (inc["verdict"], inc["presentable"]) == ("incomplete", False) and inc["presentable_reason"]
    _underwater(world)
    low = gate(world, build(world, "NVDA", "pmcc"), contract={"strike": 105.0, "expiration": E1})
    assert low["presentable"] is False and "breakeven" in low["presentable_reason"]


# ------------------------- B3. a structure the gate does not cover never passes

UNSUPPORTED = ["leap", "long_call", "long-dated call", "buy_write", "roll", "put_credit_spread",
               "protective put", "iron_condor", "", None]


def test_the_supported_structures_are_the_gate_modules_own_alias_sets():
    assert advise.SUPPORTED_STRUCTURES == (set(gatefilter._COVERED_CALL_ALIASES)
                                           | set(gatefilter._CSP_ALIASES)
                                           | {"pmcc", "poor_mans_covered_call"})


@pytest.mark.parametrize("structure", UNSUPPORTED, ids=[repr(s) for s in UNSUPPORTED])
def test_an_unsupported_structure_is_never_a_trade(world, structure, monkeypatch):
    def never(*a, **k):
        raise AssertionError("something ran for a structure the gate does not cover")
    monkeypatch.setattr(gatefilter, "evaluate_candidate", never)
    monkeypatch.setattr(regime, "recommend", never)
    b = advise.build_candidate("NVDA", structure, memory_dir=world["mem"], store_dir=world["store"],
                               today=TODAY, context_for=never)
    assert b["unsupported"] is True
    assert "covered call" in b["reason"] and "cash-secured put" in b["reason"]
    assert not IDS.search(b["reason"])
    g = gate(world, b, contract={"strike": 107.0, "expiration": E1, "credit_est": 3.0})
    assert g["verdict"] == "unsupported" and g["unsupported"] is True and g["presentable"] is False
    assert g["plain"][0] == b["reason"] and g["presentable_reason"] == b["reason"]
    # review pass 6: nothing ran, and the result says so instead of carrying an empty list
    assert len(g["plain"]) == 2 and g["plain"][1].startswith("Not applied by these checks")
    assert g["ran"] == [] and g["checks"] == {}
    out = find(world, ["NVDA", "INTC", "nvda"], CHAIN + PUTS, structure=structure)
    assert [(r["symbol"], r["status"], r["contract"]) for r in out["evaluated"]] == \
        [("NVDA", "unsupported", None), ("INTC", "unsupported", None)]
    assert all(r["reason"] and "covered call" in r["reason"] for r in out["evaluated"])
    assert out["_chain_calls"] == [] and "unsupported" in out["statuses"]
    assert out["by_symbol"]["NVDA"]["gate"]["verdict"] == "unsupported"
    ids = record(world["store"], out, made_at=AT)
    assert ids == [] and {u["symbol"] for u in ids.unrecordable} == {"NVDA", "INTC"}
    ids = record(world["store"], g, made_at=AT)
    assert ids == [] and "covered call" in ids.unrecordable[0]["reason"]
    assert ledger.read_proposals(world["store"]) == []


def test_a_hand_built_bundle_with_an_unsupported_structure_is_refused_by_the_gate_too(world):
    b = build(world)
    b["candidate"]["structure"] = "put_credit_spread"      # the flag is not what the gate trusts
    g = gate(world, b)
    assert g["verdict"] == "unsupported" and g["presentable"] is False and g["ran"] == []


@pytest.mark.parametrize("structure,kind", [
    ("covered_call", "call"), ("Covered Call", "call"), ("CC", "call"), ("coveredcall", "call"),
    ("pmcc", "call"), ("poor-mans covered call", "call"),
    ("cash_secured_put", "put"), ("cash-secured put", "put"), ("CSP", "put"), ("short put", "put")])
def test_every_supported_alias_still_reaches_the_gate(world, structure, kind):        # guard
    _snap(world, "fidelity", 100000, cash=50000)
    b = build(world, "NVDA", structure)
    assert b["unsupported"] is False
    assert gate(world, b)["verdict"] == "trade"
    if kind == "call" and _norm(structure) not in _COVERED:
        # a PMCC is written against a long call — one whose breakeven can be computed
        _call(world, "NVDA", 60, LEAP, "long", cost_basis=4500.0, mark=4800.0)
    out = find(world, ["NVDA"], CHAIN + PUTS, structure=structure)
    assert out["contract_type"] == kind
    assert {r["contract"]["type"] for r in rows(out, "NVDA", "pass")} == {kind}


# ------------------------------ B4. a strike she names meets the same rent floor

FLOOR8 = "rent_floor_multiple: 2\ncash_yield_reference: SPAXX 4.0%"


def test_a_named_strike_under_her_rent_floor_is_a_break_and_is_not_recorded(world):
    _fact(world["mem"], "overwrite-entry-floor", FLOOR8)
    thin = {"strike": 107.0, "expiration": E1, "credit_est": 0.40}       # 0.40/100*365/24 = 6.1%
    g = gate(world, build(world), contract=thin)
    assert [b["status"] for b in g["call_rule_breaks"]] == ["under_rent_floor"]
    assert re.search(r"6\.1% a year.*8% floor", g["call_rule_breaks"][0]["reason"])
    assert g["checks"]["rent_floor"]["status"] == "ran"
    assert any(re.search(r"6\.1% a year.*8% floor", p) for p in g["plain"])
    assert g["presentable"] is False
    ids = record(world["store"], g, made_at=AT)
    assert ids == [] and "floor" in ids.unrecordable[0]["reason"]
    assert ledger.read_proposals(world["store"]) == []
    # the search turns the very same contract down with the very same figure
    (row,) = rows(find(world, ["NVDA"], [K(107, E1, 0.30, price=0.40)]), "NVDA")
    assert row["status"] == "rejected" and re.search(r"6\.1% a year.*8% floor", row["reason"])


@pytest.mark.parametrize("contract", [
    {"strike": 107.0, "expiry": E1, "price": 0.40},
    {"strike": 107.0, "expiration": E1, "credit": 0.40},
    {"strike": 107.0, "expiry": E1, "bid": 0.30, "ask": 0.50}], ids=["price", "credit", "bid-ask"])
def test_the_rent_check_reads_the_credit_under_the_names_a_chain_row_uses(world, contract):
    _fact(world["mem"], "overwrite-entry-floor", FLOOR8)
    g = gate(world, build(world), contract=contract)
    assert [b["status"] for b in g["call_rule_breaks"]] == ["under_rent_floor"]


def test_a_named_strike_at_or_over_the_floor_says_so_and_is_presentable(world):
    _fact(world["mem"], "overwrite-entry-floor", FLOOR8)
    g = gate(world, build(world), contract={"strike": 105.0, "expiration": E1, "delta": 0.36,
                                            "credit_est": 3.6})
    assert g["call_rule_breaks"] == [] and g["checks"]["rent_floor"]["status"] == "ran"
    assert g["checks"]["rent_floor"]["rent_ann_pct"] == pytest.approx(3.6 / 100 * 365 / 24 * 100)
    assert any(re.search(r"54\.8% a year.*8% floor", p) for p in g["plain"])     # the rent line is said
    assert g["presentable"] is True


def test_the_rent_check_reads_not_run_when_it_cannot_run_never_passed(world):
    _fact(world["mem"], "overwrite-entry-floor", FLOOR8)
    g = gate(world, build(world), contract={"strike": 107.0, "expiration": E1})
    assert g["checks"]["rent_floor"]["status"] == "not run: no credit on the contract"
    assert "rent_floor" in g["skipped"]
    assert "rent-floor check" in _did_not_run(g)[0]
    assert any(p == "Rent-floor check not run: no credit on the contract." for p in g["plain"])
    none = gate(world, build(world))                          # no contract at all
    assert none["checks"]["rent_floor"]["status"].startswith("not run: ")
    Path(world["mem"], "overwrite-entry-floor.md").unlink()
    g = gate(world, build(world), contract={"strike": 107.0, "expiration": E1, "credit_est": 0.40})
    st = g["checks"]["rent_floor"]["status"]
    assert st.startswith("not run: ") and "overwrite-entry-floor" in st and g["call_rule_breaks"] == []
    _snap(world, "fidelity", 100000, cash=50000)
    put = gate(world, build(world, "NVDA", CSP), contract={"strike": 95.0, "expiration": E1,
                                                          "credit_est": 0.01})
    assert put["checks"]["rent_floor"]["applies"] is False and put["call_rule_breaks"] == []
    assert "ent-floor" not in " ".join(put["plain"])


def test_a_floor_on_file_that_could_not_be_applied_is_not_a_pass(world):
    """The same class as the buying-power gap: her floor is ON FILE, and the
    contract simply carries nothing to test it with. Saying "not run" is not
    enough to show it as passing or to freeze it."""
    _fact(world["mem"], "overwrite-entry-floor", FLOOR8)
    g = gate(world, build(world), contract={"strike": 107.0, "expiration": E1, "delta": 0.30})
    assert g["verdict"] == "trade" and g["presentable"] is False
    assert "rent floor" in g["presentable_reason"] and "no credit on the contract" in g["presentable_reason"]
    ids = record(world["store"], g, made_at=AT)
    assert ids == [] and "rent floor" in ids.unrecordable[0]["reason"]
    # a chain row with no price cannot be tested either
    out = find(world, ["NVDA"], [K(107, E1, 0.30, price=None), K(105, E1, 0.36, price=3.6)])
    by = {r["contract"]["strike"]: r for r in rows(out, "NVDA")}
    assert by[107.0]["status"] == "not_tested_rent_floor" and by[105.0]["status"] == "pass"
    assert "not tested against your rent floor" in by[107.0]["reason"]
    assert by[107.0]["checks"]["rent_floor"].startswith("not run: ")
    assert "not_tested_rent_floor" in out["statuses"]
    record(world["store"], out, made_at=AT)
    (p,) = ledger.read_proposals(world["store"])
    assert [r["strike"] for r in p["rows"]] == [105.0]
    assert p["context"]["not_proposed"] == [f"NVDA {E1} 107C"]


def test_with_no_floor_on_file_an_unpriced_contract_is_said_and_still_stands(world):       # guard
    """No floor of hers is on file: there is no rule to apply, so the check says
    it did not run and the result stands as before (pass 3 behaviour)."""
    g = gate(world, build(world), contract={"strike": 107.0, "expiration": E1, "delta": 0.30})
    assert g["presentable"] is True and "rent-floor check" in _did_not_run(g)[0]
    (row,) = rows(find(world, ["NVDA"], [K(107, E1, 0.30, price=None)]), "NVDA")
    assert row["status"] == "pass" and row["checks"]["rent_floor"].startswith("not run: ")


def test_an_expiry_on_the_contract_runs_the_roll_path_check(world):
    _fact(world["mem"], "earnings-calendar", "NVDA: 2026-12-22, confirmed, issuer notice")
    b = build(world)
    # the expiry runs through the print: every later expiry does too — decidable with no list
    g = gate(world, b, contract={"strike": 108.0, "expiry": E2})
    chk = g["checks"]["roll_path"]
    assert chk["status"] == "ran" and chk["result"]["one_way_door"] is True
    assert any("closed or accepted" in p for p in chk["plain"])
    # the key a chain row uses is read, with the listed expiries
    g = gate(world, b, contract={"strike": 107.0, "expiry": TOO_SOON,
                                 "listed_expirations": [TOO_SOON, E1, E2]})
    assert g["checks"]["roll_path"]["status"] == "ran"
    assert g["checks"]["roll_path"]["result"]["clean"] == [E1]
    assert g["contract"]["expiration"] == TOO_SOON
    # an expiry before the print and no list: said, and never "no expiry chosen yet"
    g = gate(world, b, contract={"strike": 107.0, "expiry": E1})
    st = g["checks"]["roll_path"]["status"]
    assert st.startswith("not run: ") and "no expiry chosen" not in st and "later expiries" in st
    assert any("2026-12-22" in p for p in g["checks"]["roll_path"]["plain"])
    # no confirmed date ahead: the check runs and says it cannot be assessed
    _fact(world["mem"], "earnings-calendar", "NVDA: 2026-11-19, confirmed, issuer notice")
    g = gate(world, build(world), contract={"strike": 107.0, "expiry": E1, "delta": 0.30})
    assert g["checks"]["roll_path"]["status"] == "ran"
    assert g["checks"]["roll_path"]["result"]["has_clean_path"] is None
    # a gate result given `expiry` is recorded under the same label as one given `expiration`
    assert record(world["store"], g, made_at=AT) == ["20261124-NVDA-1"]
    assert ledger.read_proposals(world["store"])[0]["rows"][0]["expiry"] == E1
    # and the credit the rent check read is the credit that is frozen, whatever it was called
    g = gate(world, build(world), contract={"strike": 108.0, "expiry": E1, "delta": 0.28,
                                            "price": 3.1, "credit_basis": "delayed"})
    assert record(world["store"], g, made_at=AT) == ["20261124-NVDA-2"]
    row = ledger.read_proposals(world["store"])[-1]["rows"][0]
    assert (row["label"], row["credit_est"], row["credit_basis"]) == (f"NVDA {E1} 108C", 3.1, "delayed")


# ------------------------- B1. the broker-sourced date is said on the row itself

def test_a_pass_row_carries_the_broker_sourced_date_caution_itself(world):
    _fact(world["mem"], "earnings-calendar", "NVDA: 2027-02-24, confirmed, Robinhood relay\n"
                                             "INTC: 2027-01-28, confirmed, issuer notice")
    out = find(world, ["NVDA", "INTC"], CHAIN)
    nvda = rows(out, "NVDA", "pass")
    assert len(nvda) == 4
    for r in nvda:
        (c,) = r["cautions"]
        assert "2027-02-24" in c and "broker" in c and "company" in c and not IDS.search(c)
    assert all(r["cautions"] == [] for r in rows(out, "INTC", "pass"))     # the issuer's own date
    q = [q for q in out["by_symbol"]["NVDA"]["gate"]["open_questions"]
         if q["field"] == "event_within_15d"]
    assert [x["detail"] for x in q] == nvda[0]["cautions"]                # the same flag, both places


# ----------------------------------- S1. pacing across the whole of one answer

FOUR = ["NVDA", "INTC", "GOOG", "TSLA"]


def test_pacing_room_says_how_many_new_tickets_fit_across_the_whole_answer(world):
    _fact(world["mem"], "overwrite-entry-floor", CAPS)
    for sym in ("AAPL", "MSFT"):
        _sto(world, sym, when="2026-11-23")                       # two of three used this week
    out = find(world, FOUR, CHAIN, overrides={s: YES for s in FOUR})      # her answers, per name
    assert [len(rows(out, s, "pass")) for s in FOUR] == [4, 4, 4, 4]      # each true alone: unchanged
    room = out["pacing_room"]
    assert room["status"] == "ran"
    assert room["week"] == {"used": 2, "cap": 3, "left": 1}
    assert room["today"] == {"used": 0, "cap": 2, "left": 2}
    assert room["open"] == {"used": 0, "cap": 6, "left": 6}
    assert room["new_tickets_left"] == 1
    assert re.search(r"(?i)room for 1 more new ticket this week", room["plain"])
    assert re.search(r"8 new tickets.*4 names", room["plain"])            # two expiries a name
    assert room["new_tickets_in_passing_rows"] == 8
    assert all(r["new_ticket"] is True for s in FOUR for r in rows(out, s, "pass"))
    assert not IDS.search(room["plain"])


def test_pacing_room_names_the_cap_that_binds_and_each_cluster(world):
    _fact(world["mem"], "overwrite-entry-floor", CAPS + "\ncluster_open_ticket_cap: 2")
    _fact(world["mem"], "book-risk-params", "loss_trigger_multiple: 1.5\ncluster_semis: NVDA, AMD, INTC")
    _sto(world, "AAPL")                                           # one today, of two
    _call(world, "AMD", 150, E1, "short", cost_basis=300.0, mark=200.0)
    room = find(world, ["NVDA"], CHAIN)["pacing_room"]
    assert room["today"] == {"used": 1, "cap": 2, "left": 1} and room["week"]["left"] == 2
    assert room["new_tickets_left"] == 1
    assert re.search(r"(?i)room for 1 more new ticket today", room["plain"])
    assert room["clusters"] == {"semis": {"used": 1, "cap": 2, "left": 1}}
    for sym in ("MSFT", "GOOG"):
        _sto(world, sym, when="2026-11-23")
    room = find(world, ["NVDA"], CHAIN)["pacing_room"]            # three of three this week
    assert room["new_tickets_left"] == 0
    assert re.search(r"(?i)no room for a new ticket this week", room["plain"])


def test_an_add_on_row_is_marked_as_not_a_new_ticket(world):
    _fact(world["mem"], "overwrite-entry-floor", CAPS)
    _fact(world["mem"], "book-risk-params", "loss_trigger_multiple: 1.5")
    _call(world, "NVDA", 120, E1, "short", cost_basis=300.0, mark=200.0)
    out = find(world, ["NVDA"], CHAIN, overrides=ADD_ON_IVP)      # (pass 4: see ADD_ON_IVP)
    by = {r["contract"]["expiry"]: r["new_ticket"] for r in rows(out, "NVDA", "pass")}
    assert by == {E1: False, E2: True}
    assert out["pacing_room"]["new_tickets_in_passing_rows"] == 1


def test_pacing_room_reads_not_run_without_her_caps_and_does_not_apply_to_puts(world):
    out = find(world, ["NVDA"], CHAIN)                            # no overwrite-entry-floor fact
    room = out["pacing_room"]
    assert room["status"].startswith("not run: ") and room["new_tickets_left"] is None
    assert "overwrite-entry-floor" in room["status"] and "room for" not in room["plain"].lower()
    assert all(r["new_ticket"] is True for r in rows(out, "NVDA", "pass"))
    _snap(world, "fidelity", 100000, cash=50000)
    out = find(world, ["NVDA"], PUTS, structure=CSP)
    assert out["pacing_room"]["applies"] is False and out["pacing_room"]["new_tickets_left"] is None
    assert all(r["new_ticket"] is None for r in rows(out, "NVDA", "pass"))


# --------------------------------------------- S2. is the risk level this week's

@pytest.mark.parametrize("updated,this_week,text", [
    ("2026-11-24", True, "Level 3, declared this week"),
    ("2026-11-23", True, "Level 3, declared this week"),                      # Monday of the week
    ("2026-11-20", False, "Level 3, last declared 2026-11-20 — not declared this week"),
    ("2026-07-06", False, "Level 3, last declared 2026-07-06 — not declared this week")])
def test_the_risk_level_says_whether_it_was_declared_this_week(world, updated, this_week, text):
    _fact(world["mem"], "weekly-risk-level", "notes", description="CURRENT: Level 3",
          updated=updated)
    b = build(world)
    a = [x for x in b["assumed"] if x["field"] == "risk_level"][0]
    assert a["declared_this_week"] is this_week and a["text"] == text and a["updated"] == updated
    line = [p for p in gate(world, b)["plain"] if p.startswith("Assuming, as before")][0]
    assert text in line


# --------------------------------------------------- S3. missing vs asked

def test_every_missing_entry_says_whether_it_is_hers_to_supply(world):
    def down(sym):
        raise RuntimeError("feed down")
    b = advise.build_candidate("TSLA", "covered_call", memory_dir=world["mem"],
                               store_dir=world["store"], today=TODAY, context_for=down)
    assert {m["field"]: m["ask_her"] for m in b["missing"]} == {
        "price_regime": False, "iv_regime": False, "return_20d": False, "chain_liquid": False,
        "event_within_15d": True}                                  # a date only she can confirm
    est = build(world, "AVGO")                                     # an estimated date on file
    assert [(m["field"], m["ask_her"]) for m in est["missing"]] == [("event_within_15d", True)]
    e = entry()
    del e["chain_liquid"]                                          # the scan did not confirm it
    assert [(m["field"], m["ask_her"]) for m in build(world, scan_entry=e)["missing"]] == \
        [("chain_liquid", False)]


def test_the_gate_lists_what_to_ask_her_apart_from_what_the_data_lacks(world):
    def down(sym):
        raise RuntimeError("feed down")
    b = advise.build_candidate("TSLA", "covered_call", memory_dir=world["mem"],
                               store_dir=world["store"], today=TODAY, context_for=down)
    g = gate(world, b)
    assert g["verdict"] == "incomplete"
    (hers,) = [p for p in g["plain"] if p.startswith("Ask her: ")]
    (data,) = [p for p in g["plain"] if p.startswith("Not available from market data: ")]
    assert "feed down" in data and "feed down" not in hers
    assert "earnings date" in hers and "called away" in hers and "6–18 months" in hers
    assert "earnings" not in data and "?" not in data
    assert all(isinstance(a["ask_her"], bool) for a in g["ask"])
    assert {a["field"] for a in g["ask"] if a["ask_her"]} == {
        "event_within_15d", "assignment_acceptable", "own_business_6_18mo"}
    assert {a["field"] for a in g["ask"] if not a["ask_her"]} == {
        "price_regime", "iv_regime", "return_20d", "chain_liquid"}
    # only one kind missing: only that line is printed
    only_hers = gate(world, build(world, "AVGO"))
    assert [p for p in only_hers["plain"] if p.startswith("Ask her: ")]
    assert not [p for p in only_hers["plain"] if p.startswith("Not available from market data")]
    only_data = gate(world, build(world, scan_entry=entry(iv_regime="mid")))
    assert [p for p in only_data["plain"] if p.startswith("Not available from market data: ")]
    assert not [p for p in only_data["plain"] if p.startswith("Ask her")]


# ------------------------------------------ S4. a search for one account

def test_find_trades_takes_the_account_and_reads_that_accounts_ruling(world):
    _fact(world["mem"], "assignment-rulings", "fidelity NVDA: yes\nrobinhood NVDA: no")
    _snap(world, "fidelity", 100000, cash=50000)
    _snap(world, "robinhood", 50000, cash=50000)
    plain = find(world, ["NVDA"], PUTS, structure=CSP)             # the accounts differ: asked
    assert [r["status"] for r in rows(plain, "NVDA")] == ["incomplete"]
    fid = find(world, ["NVDA"], PUTS, structure=CSP, broker="fidelity")
    assert len(rows(fid, "NVDA", "pass")) == 3
    a = [x for x in fid["by_symbol"]["NVDA"]["gate"]["assumed"]
         if x["field"] == "assignment_acceptable"][0]
    assert a["accounts"] == ["fidelity"]
    rh = find(world, ["NVDA"], PUTS, structure=CSP, broker="robinhood")
    assert [r["status"] for r in rows(rh, "NVDA")] == ["rejected"]


def test_a_standing_level_does_not_lapse_into_not_declared_this_week(world):
    """A level can be declared the standing level, for every week until
    she says otherwise. A fact that says so (a `STANDING DEFAULT` marker in the
    description) must not read "not declared this week" once its date is a week
    old — that wording would send the agent back to the ladder's resting level."""
    _fact(world["mem"], "weekly-risk-level", "notes",
          description="CURRENT: Level 3. STANDING DEFAULT since 2026-11-24: Level 3 every week until she says 4 or 2",
          updated="2026-07-06")
    a = [x for x in build(world)["assumed"] if x["field"] == "risk_level"][0]
    assert a["value"] == 3 and a["standing"] is True
    assert a["text"] == "Level 3, her standing level since 2026-11-24"      # the ruling's date, not the file's
    assert "not declared this week" not in a["text"]
    # without the marker the weekly wording is unchanged
    _fact(world["mem"], "weekly-risk-level", "notes", description="CURRENT: Level 3", updated="2026-07-06")
    a = [x for x in build(world)["assumed"] if x["field"] == "risk_level"][0]
    assert a["standing"] is False and "not declared this week" in a["text"]


@pytest.mark.parametrize("description", [
    # she moved to 4 for a while and the default clause was left in place — the natural edit
    "CURRENT: Level 4 (her word, this week). STANDING DEFAULT since 2026-11-24: Level 3 every week",
    # a negation that merely contains the words
    "CURRENT: Level 3. No longer a standing default - declare weekly again",
    # the marker with no level of its own
    "CURRENT: Level 3. STANDING DEFAULT applies",
])
def test_the_standing_marker_counts_only_for_the_level_it_names(world, description):
    """Review of 2026-11-24: the marker was a bare substring, so a temporary
    Level 4 beside the default clause read as her standing level and never
    lapsed. Standing means the marker names the same level as CURRENT."""
    _fact(world["mem"], "weekly-risk-level", "notes", description=description, updated="2026-07-06")
    a = [x for x in build(world)["assumed"] if x["field"] == "risk_level"][0]
    assert a["standing"] is False
    assert "not declared this week" in a["text"] and "standing" not in a["text"]


# ====================================================== advise-rebuild (2026-11-24)
#
# Three reviews in a row found `find_trades` and `gate` holding their own copy
# of eligibility rules the daily scan and `readout.render_scan` already get
# right — each review found one more rule the copy missed, so a trade could
# read `pass` / `presentable` that the readout, on the same data, shows as
# unavailable. The owner's decision: the search is rebuilt ON TOP of the
# readout's own eligibility (`readout.eligibility`, `income_for`, `put_for`).
# Every test in this section was written before the code and seen failing.
#
# The fixture is a real scan (`screener.run_scan`) over a synthetic book with
# one name for each case the reviews reproduced.

RB_SYMBOLS = ["NVDA", "MSFT", "GOOG", "AAPL", "AVGO", "INTC", "TSLA", "MU", "AMZN", "META",
              "AMD", "NFLX", "ORCL", "CRM", "SHOP", "COST", "QCOM", "IBM"]
RB_CTX = {"INTC": {"price_regime": "downtrend"}, "MU": {"iv_regime": "low"},
          "AMZN": {"price_regime": "strong_uptrend"}, "GOOG": {"spot": 40.0},
          "NFLX": {"atm_iv": 0.95, "spot": 30.0}, "ORCL": {"spot": 30.0},
          "CRM": {"spot": 30.0, "return_20d": -0.15}, "COST": {"chain_liquid": False},
          # held and falling with rich premium: "a small defensive call only" in the readout
          "QCOM": {"return_20d": -0.15, "iv_regime": "high"},                       # falling fast
          "IBM": {"price_regime": "downtrend", "return_20d": -0.05, "iv_regime": "high"}}
RB_DEFENSIVE = {"QCOM", "IBM"}
RB_CALLS = [K(107, E1, 0.30, price=3.0), K(110, E1, 0.24, price=2.2), K(115, E1, 0.12, price=0.9)]
RB_PUTS = {None: [K(95, E1, -0.30, kind="put", price=2.5), K(93, E1, -0.25, kind="put", price=2.0)],
           "GOOG": [K(37, E1, -0.30, kind="put", price=1.0), K(36, E1, -0.25, kind="put", price=0.8)],
           "NFLX": [K(28, E1, -0.30, kind="put", price=0.8)]}


def _rb_scan(store, mem):
    def context(symbol):
        c = {"symbol": symbol, "as_of": TODAY, "spot": 100.0, "price_regime": "sideways",
             "iv_regime": "normal", "chain_liquid": True, "atm_iv": 0.40, "realized_vol": 0.30,
             "realized_vol_12m": 0.32, "return_20d": 0.02, "source": "synthetic"}
        c.update(RB_CTX.get(symbol, {}))
        return c
    screener.run_scan(RB_SYMBOLS, store_dir=store, memory_dir=mem, context_fn=context, today=TODAY,
                      news_fn=lambda *a, **k: [], option_quote_fn=lambda *a, **k: None)
    return advise.load_scan(store, TODAY)          # the stamp, as an advise turn reads it


@pytest.fixture
def rb(tmp_path):
    store, mem = str(tmp_path / "store"), str(tmp_path / "mem")

    def hold(broker, sym, qty):
        save_position({"broker": broker, "symbol": sym, "instrument": "equity", "quantity": qty,
                       "as_of": TODAY}, store)
    hold("fidelity", "NVDA", 300)                  # free: three covered calls
    hold("fidelity", "MSFT", 100)                  # fully written: one lot, one short call open
    save_position({"broker": "fidelity", "symbol": "MSFT", "instrument": "option", "quantity": 1,
                   "as_of": TODAY, "cost_basis": 300.0, "mark": 200.0,
                   "option": {"type": "call", "strike": 120.0, "expiration": E1, "side": "short"}},
                  store)
    hold("robinhood", "AAPL", 200)                 # held only where no approval is on file
    save_position({"broker": "fidelity", "symbol": "AVGO", "instrument": "option", "quantity": 1,
                   "as_of": TODAY, "cost_basis": 4500.0, "mark": 4800.0,       # a long call: PMCC
                   "option": {"type": "call", "strike": 60.0, "expiration": LEAP, "side": "long"}},
                  store)
    hold("fidelity", "INTC", 100)                  # downtrend
    hold("fidelity", "TSLA", 200)                  # earnings in 8 days
    hold("fidelity", "MU", 100)                    # thin premium: the size that fits is under one
    hold("fidelity", "AMZN", 400)                  # strong uptrend: a small defensive call, two
    hold("fidelity", "META", 100)                  # free: one covered call
    hold("fidelity", "QCOM", 300)                  # falling fast, rich premium: defensive, one
    hold("fidelity", "IBM", 300)                   # slow downtrend, rich premium: defensive, one
    save_snapshot({"broker": "fidelity", "as_of": TODAY, "total_value": 500000.0,
                   "source": "synthetic", "components": {"cash": 100000.0, "securities": 400000.0}},
                  store)
    far = {s: "2027-02-10" for s in RB_SYMBOLS}
    far.update(TSLA="2026-12-02", ORCL="2026-12-02")
    _fact(mem, "earnings-calendar",
          "\n".join(f"{s}: {d}, confirmed, issuer notice" for s, d in far.items()))
    _fact(mem, "assignment-rulings",
          "\n".join(f"fidelity {s}: yes" for s in RB_SYMBOLS)
          + "\nrobinhood AAPL: yes\nrobinhood GOOG: yes")
    _fact(mem, "csp-lens-params",
          "own_worthy: AMD, GOOG, NFLX, ORCL, CRM, COST\ncap_usd: 5000\niv_ceiling_pct: 80")
    _fact(mem, "weekly-risk-level", "Declared each week.", description="CURRENT: Level 3")
    _fact(mem, "book-risk-params",
          "loss_trigger_multiple: 1.5\ncluster_ai_semis: NVDA, AMD, AVGO, MU, INTC")
    _fact(mem, "account-approvals", "fidelity: yes")
    _fact(mem, "overwrite-entry-floor", "rent_floor_pct: 8.0 (pinned)\nweekly_new_ticket_cap: 10\n"
                                        "daily_new_ticket_cap: 10\nopen_ticket_cap: 10")
    return {"store": store, "mem": mem, "scan": _rb_scan(store, mem)}


def rb_find(rb, symbols, structure="covered_call", chain=None, ivp=IVP_READ, **kw):
    kw["overrides"] = _read_for(symbols, structure, kw.get("overrides"), ivp)
    calls = []

    def chain_for(symbol):
        calls.append(symbol)
        if chain is not None:
            return chain
        if structure == CSP:
            return RB_PUTS.get(symbol, RB_PUTS[None])
        return RB_CALLS
    out = advise.find_trades(symbols, structure, scan=rb["scan"], memory_dir=rb["mem"],
                             store_dir=rb["store"], chain_for=chain_for, today=TODAY, **kw)
    out["_chain_calls"] = calls
    return out


def rb_build(rb, sym, structure="covered_call", **kw):
    return advise.build_candidate(sym, structure, scan_entry=advise.scan_entry_for(rb["scan"], sym),
                                  memory_dir=rb["mem"], store_dir=rb["store"], today=TODAY, **kw)


def rb_gate(rb, bundle, ivp=IVP_READ, **kw):
    return advise.gate(_read_on(bundle, ivp), store_dir=rb["store"], memory_dir=rb["mem"], **kw)


# ---- the design rule: the search passes what the readout lists, and nothing else

def _listed(text, head, nxt):
    """The names the default readout lists under one objective of "Available today"."""
    body = text.split("## Available today")[1].split("\n## ")[0]
    part = body.split(f"**{head}**")[1].split(f"**{nxt}**")[0]
    names = set(re.findall(r"- \*\*([A-Z.]+)\*\*", part))
    for more in re.findall(r"- \d+ more[^:]*: ([A-Z., ]+)\.", part):
        names |= {s.strip() for s in more.split(",")}
    return names


def test_the_search_passes_exactly_the_names_the_readout_lists_as_available(rb):
    import readout
    text = readout.render_scan(rb["scan"], memory_dir=rb["mem"], store_dir=rb["store"], today=TODAY)
    income = _listed(text, "Income on what you already hold", "Cash-secured puts that fit")
    puts = _listed(text, "Cash-secured puts that fit", "Long-dated call entries")
    assert income == {"NVDA", "AVGO", "AMZN", "META"} | RB_DEFENSIVE and puts == {"GOOG"}   # a real mix

    def passing(structure):
        out = rb_find(rb, RB_SYMBOLS, structure=structure)
        assert {r["symbol"] for r in out["evaluated"]} == set(RB_SYMBOLS)       # nobody dropped
        return {r["symbol"] for r in out["evaluated"] if r["status"] == "pass"}, out
    (cc, cc_out), (pmcc, _), (csp, _) = passing("covered_call"), passing("pmcc"), passing(CSP)
    assert cc | pmcc <= income and csp <= puts          # THE RULE: never a pass the readout lacks
    assert (cc, pmcc) == ({"NVDA", "AMZN", "META"}, {"AVGO"})
    assert csp == puts
    # ... and it is the same set, but for the one case the readout itself words as a
    # by-hand call ("a small defensive call only", no more than 0.20 delta): the regime
    # table has no band at or under that ceiling, the search never stretches a band to
    # reach one, and it says so instead of passing or dropping the name.
    assert income - (cc | pmcc) == RB_DEFENSIVE
    el = readout.eligibility(rb["scan"], rb["mem"], rb["store"], today=TODAY)
    for sym in RB_DEFENSIVE:
        assert el["income"]["names"][sym]["posture"] == "defensive_partial"
        mine = rows(cc_out, sym)
        assert mine and {r["status"] for r in mine} == {"outside_band"}
        assert any(re.search(r"by-hand|not stretched", r["reason"]) for r in mine)
    # and the count the readout offers is the count on the row
    for sym in cc:
        offered = el["income"]["names"][sym]["contracts"]
        assert {r["contracts_available"] for r in rows(cc_out, sym, "pass")} == {offered}


# ---- 1. nothing to cover

@pytest.mark.parametrize("sym,broker,status,word", [
    ("GOOG", "fidelity", "no_capacity", "no round lot of GOOG"),                # (a) not held at all
    ("MSFT", "fidelity", "no_capacity", "already has a call written"),          # (b) one lot, one call
    ("AAPL", "fidelity", "no_capacity", "robinhood"),                           # (c) held elsewhere
    ("AAPL", None, "not_approved_account", "no options approval on file"),
    ("AAPL", "robinhood", "not_approved_account", "no options approval on file"),
    ("MU", "fidelity", "no_capacity", "under one contract"),                    # the readout's size
], ids=["not-held", "fully-written", "held-elsewhere", "unapproved", "unapproved-named", "thin"])
def test_a_call_with_nothing_free_to_cover_it_is_never_a_pass_and_never_recorded(
        rb, sym, broker, status, word):
    out = rb_find(rb, [sym], broker=broker)
    (row,) = rows(out, sym)
    assert row["status"] == status and row["contract"] is None and word in row["reason"]
    assert status in out["statuses"] and out["_chain_calls"] == []      # no chain is even read
    g = out["by_symbol"][sym]["gate"]
    assert g["presentable"] is False and word in g["presentable_reason"]
    assert g["contracts_available"] == 0 and g["eligibility"]["status"] == "ran"
    ids = record(rb["store"], out, made_at=AT)
    assert ids == [] and ids.unrecordable[0]["symbol"] == sym
    # a strike she names goes the same way
    named = rb_gate(rb, rb_build(rb, sym, broker=broker), contract={
        "strike": 107.0, "expiration": E1, "delta": 0.30, "credit_est": 3.0, "credit_basis": "delayed"})
    assert named["verdict"] in ("trade", "modify")                       # the NAME passes its checks
    assert named["presentable"] is False and word in named["presentable_reason"]
    assert record(rb["store"], named, made_at=AT) == []
    assert ledger.read_proposals(rb["store"]) == []
    assert not IDS.search(row["reason"]) and not IDS.search(named["presentable_reason"])


def test_the_contracts_on_offer_are_capped_at_what_is_free_and_stated_on_the_row(rb):
    out = rb_find(rb, ["NVDA", "AMZN", "META"])
    for sym, n in (("NVDA", 3), ("AMZN", 2), ("META", 1)):
        passes = rows(out, sym, "pass")
        assert passes and all(r["contracts_available"] == n for r in passes)
        assert out["by_symbol"][sym]["eligibility"]["contracts_available"] == n
        assert out["by_symbol"][sym]["gate"]["contracts_available"] == n
    assert any("up to 3 covered calls" in p for p in out["by_symbol"]["NVDA"]["gate"]["plain"])
    # a call against the long call she holds is its own structure
    pm = rb_find(rb, ["AVGO", "NVDA"], structure="pmcc")
    assert [r["contracts_available"] for r in rows(pm, "AVGO", "pass")] == [1, 1]
    assert [r["status"] for r in rows(pm, "NVDA")] == ["no_capacity"]
    assert "long call" in rows(pm, "NVDA")[0]["reason"]
    assert [r["status"] for r in rows(rb_find(rb, ["AVGO"]), "AVGO")] == ["no_capacity"]
    # the one free lot is written after the scan: the positions on file win over the scan
    save_position({"broker": "fidelity", "symbol": "META", "instrument": "option", "quantity": 1,
                   "as_of": TODAY, "cost_basis": 300.0, "mark": 200.0,
                   "option": {"type": "call", "strike": 110.0, "expiration": E2, "side": "short"}},
                  rb["store"])
    again = rb_find(rb, ["META"])
    assert [r["status"] for r in rows(again, "META")] == ["no_capacity"]


def test_with_no_scan_on_file_the_same_decision_is_built_from_the_store_and_a_fetched_context(rb):
    (Path(rb["store"]) / "scan" / "last_scan.json").unlink()

    def context(symbol):
        return {"symbol": symbol, "as_of": TODAY, "spot": 100.0, "price_regime": "sideways",
                "iv_regime": "normal", "chain_liquid": True, "atm_iv": 0.40, "realized_vol": 0.30,
                "realized_vol_12m": 0.32, "return_20d": 0.02}
    out = advise.find_trades(["NVDA", "MSFT", "GOOG"], "covered_call", scan=None,
                             memory_dir=rb["mem"], store_dir=rb["store"],
                             chain_for=lambda s: RB_CALLS, today=TODAY, context_for=context,
                             overrides={"NVDA": {"iv_percentile": IVP_READ}})   # pass 5: read first
    assert len(rows(out, "NVDA", "pass")) == 2
    assert {r["contracts_available"] for r in rows(out, "NVDA", "pass")} == {3}
    assert [r["status"] for r in rows(out, "MSFT")] == ["no_capacity"]
    assert [r["status"] for r in rows(out, "GOOG")] == ["no_capacity"]
    assert "no scan" in out["by_symbol"]["NVDA"]["eligibility"]["source"]
    # a bundle built from a scan entry, with no scan to read what is free from: not run, not passed
    g = rb_gate(rb, rb_build(rb, "NVDA"))
    assert g["eligibility"]["status"].startswith("not run: ") and g["presentable"] is False
    assert any(p.startswith("Did not run") and "free-capacity check" in p for p in g["plain"])
    # ... unless the caller hands the scan over
    assert rb_gate(rb, rb_build(rb, "NVDA"), scan=rb["scan"],
                   contract=NAMED_CALL)["presentable"] is True


# ---- 2. a named strike is tested against the bands

def _named(rb, bundle, **c):
    c = dict({"credit_est": 3.0, "credit_basis": "delayed"}, **c)
    return rb_gate(rb, bundle, contract=c)


def test_a_named_strike_is_tested_against_the_same_bands_the_search_uses(rb):
    b = rb_build(rb, "AMZN")                                   # strong uptrend
    g = rb_gate(rb, b)
    assert g["verdict"] == "modify" and g["structure"]["gate_limits"]["delta_max"] == 0.15
    assert tuple(g["structure"]["dte_band"]) == (21, 45)
    cases = {
        "delta 0.45 is outside": _named(rb, b, strike=105.0, expiration=E1, delta=0.45),
        "5 days": _named(rb, b, strike=105.0, expiration="2026-11-29", delta=0.45),
        "300 days": _named(rb, b, strike=105.0, expiration="2027-09-20", delta=0.60),
        "share price": _named(rb, b, strike=90.0, expiration=E1, delta=0.12),
    }
    for word, res in cases.items():
        breaks = [x for x in res["call_rule_breaks"] if x["status"] == "outside_band"]
        assert breaks and word in " ".join(x["reason"] for x in breaks), (word, res["call_rule_breaks"])
        assert res["rule_breaks"] == res["call_rule_breaks"]
        assert res["presentable"] is False and word in res["presentable_reason"]
        assert record(rb["store"], res, made_at=AT) == []
        assert not IDS.search(" ".join(res["plain"]))
    assert ledger.read_proposals(rb["store"]) == []
    # inside both bands, at or over her rent floor: presentable, and recordable
    ok = _named(rb, b, strike=115.0, expiration=E1, delta=0.12, credit_est=0.9)
    assert ok["presentable"] is True, ok["presentable_reason"]
    assert ok["checks"]["band"]["status"] == "ran" and ok["call_rule_breaks"] == []
    assert record(rb["store"], ok, made_at=AT) == ["20261124-AMZN-1"]
    # the search and the gate agree contract for contract
    out = rb_find(rb, ["AMZN"])
    assert {r["contract"]["strike"]: r["status"] for r in rows(out, "AMZN")} == \
        {107.0: "outside_band", 110.0: "outside_band", 115.0: "pass"}
    for r in rows(out, "AMZN"):
        c = r["contract"]
        named = _named(rb, b, strike=c["strike"], expiration=c["expiry"], delta=c["delta"],
                       credit_est=c["price"])
        assert named["presentable"] is (r["status"] == "pass")


def test_a_named_strikes_delta_comes_from_the_contract_or_its_iv_or_the_check_does_not_run(rb):
    b = rb_build(rb, "AMZN")
    from_iv = _named(rb, b, strike=113.0, expiration=E1, iv=0.40, credit_est=1.0)
    want = optmath.delta(100.0, 113.0, 0.40, optmath.year_fraction(24, "calendar"), 0.0, kind="call")
    assert 0.10 <= want <= 0.15
    band = from_iv["checks"]["band"]
    assert band["status"] == "ran" and band["delta"] == pytest.approx(want)
    assert "computed" in band["delta_from"] and "IV" in band["delta_from"]
    assert from_iv["presentable"] is True, from_iv["presentable_reason"]
    far = _named(rb, b, strike=103.0, expiration=E1, iv=0.40)          # about 0.42 delta
    assert [x["status"] for x in far["call_rule_breaks"]] == ["outside_band"]
    bare = _named(rb, b, strike=115.0, expiration=E1, credit_est=0.9)
    assert bare["checks"]["band"]["status"] == "not run: no delta or IV on the contract"
    assert bare["presentable"] is False and "no delta or IV" in bare["presentable_reason"]
    assert bare["call_rule_breaks"] == []                              # untested, not broken
    assert any(p.startswith("Did not run") and "band check" in p for p in bare["plain"])
    assert record(rb["store"], bare, made_at=AT) == []
    # no expiry: the days band cannot be tested either
    nodate = rb_gate(rb, b, contract={"strike": 115.0, "delta": 0.12})
    assert nodate["presentable"] is False and nodate["checks"]["band"]["status"].startswith("not run: ")


@pytest.mark.parametrize("sym", sorted(RB_DEFENSIVE))
def test_a_named_defensive_call_is_held_to_the_gates_own_ceiling_and_the_days_band(rb, sym):
    """Where the regime band does not reach down to the ceiling the pre-trade checks set
    (no band at all in a downtrend; a band that starts above it on a fast fall) the search
    offers nothing — and a strike she names by hand is held to that ceiling."""
    b = rb_build(rb, sym)
    g = rb_gate(rb, b)
    assert g["verdict"] == "modify" and g["structure"]["gate_limits"]["delta_max"] == 0.20
    assert g["contracts_available"] == 1               # 40% of three lots: one contract
    ok = _named(rb, b, strike=112.0, expiration=E1, delta=0.15, credit_est=1.0)
    assert ok["presentable"] is True, ok["presentable_reason"]
    assert any("by-hand" in p and "0.20" in p for p in ok["checks"]["band"]["plain"])
    over = _named(rb, b, strike=107.0, expiration=E1, delta=0.30)
    assert [x["status"] for x in over["call_rule_breaks"]] == ["outside_band"]
    assert "above the 0.20 ceiling" in over["call_rule_breaks"][0]["reason"]
    soon = _named(rb, b, strike=112.0, expiration="2026-11-29", delta=0.15)
    assert "5 days" in soon["call_rule_breaks"][0]["reason"]
    bare = _named(rb, b, strike=112.0, expiration=E1)
    assert bare["presentable"] is False and "no delta or IV" in bare["presentable_reason"]
    for res in (over, soon, bare):
        assert res["presentable"] is False and record(rb["store"], res, made_at=AT) == []
    assert not IDS.search(" ".join(ok["plain"] + over["plain"]))


def test_a_named_put_goes_through_the_same_bands(rb):
    b = rb_build(rb, "GOOG", CSP)
    ok = rb_gate(rb, b, contract={"strike": 37.0, "expiration": E1, "delta": -0.30})
    assert ok["presentable"] is True, ok["presentable_reason"]
    deep = rb_gate(rb, b, contract={"strike": 39.0, "expiration": E1, "delta": -0.45})
    assert [x["status"] for x in deep["rule_breaks"]] == ["outside_band"] and not deep["presentable"]
    itm = rb_gate(rb, b, contract={"strike": 45.0, "expiration": E1, "delta": -0.30})
    assert "share price" in itm["rule_breaks"][0]["reason"] and not itm["presentable"]
    bare = rb_gate(rb, b, contract={"strike": 37.0, "expiration": E1})
    assert bare["presentable"] is False and "no delta or IV" in bare["presentable_reason"]
    assert bare["buying_power"]["funded"] is True                       # funded is not enough
    for res in (deep, itm, bare):
        assert record(rb["store"], res, made_at=AT) == []


# ---- 3. her per-name cash limit on puts, and the put view's own status

def test_a_put_over_her_per_name_cash_limit_is_not_a_pass_and_names_the_strike_that_fits(rb):
    import readout
    text = readout.render_scan(rb["scan"], memory_dir=rb["mem"], store_dir=rb["store"], today=TODAY)
    assert "Cash-secured put over your per-name cash limit: AMD (50 strike fits)" in text
    out = rb_find(rb, ["AMD"], structure=CSP)
    assert rows(out, "AMD", "pass") == []
    over = rows(out, "AMD", "over_name_cap")
    assert len(over) == 2 and "over_name_cap" in out["statuses"]
    assert all(re.search(r"over your per-name cash limit of \$5,000.*at or below the 50 strike",
                         r["reason"]) for r in over)
    assert all(r["buying_power"]["funded"] is True for r in over)       # funded, and still not a pass
    ids = record(rb["store"], out, made_at=AT)
    assert ids == [] and ledger.read_proposals(rb["store"]) == []
    g = rb_gate(rb, rb_build(rb, "AMD", CSP),
                contract={"strike": 95.0, "expiration": E1, "delta": -0.30})
    assert [x["status"] for x in g["rule_breaks"]] == ["over_name_cap"]
    assert g["presentable"] is False and "50 strike" in g["presentable_reason"]
    assert record(rb["store"], g, made_at=AT) == []


def test_a_name_over_the_limit_at_the_money_passes_only_at_the_strike_the_readout_says_fits(rb):
    import readout
    _fact(rb["mem"], "csp-lens-params", "own_worthy: AMD, GOOG\ncap_usd: 9500\niv_ceiling_pct: 80")
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])
    text = readout.render_scan(rb["scan"], memory_dir=rb["mem"], store_dir=rb["store"], today=TODAY)
    assert "AMD (95 strike fits)" in text
    out = rb_find(rb, ["AMD"], structure=CSP, chain=[
        K(97, E1, -0.36, kind="put", price=3.2), K(95, E1, -0.30, kind="put", price=2.5),
        K(93, E1, -0.25, kind="put", price=2.0)])
    assert {r["contract"]["strike"]: r["status"] for r in rows(out, "AMD")} == \
        {97.0: "over_name_cap", 95.0: "pass", 93.0: "pass"}
    for r in rows(out, "AMD", "pass"):
        assert any("over your per-name cash limit at the current share price" in c
                   and "95 strike" in c for c in r["cautions"])


def test_a_name_over_her_iv_ceiling_or_off_the_put_list_takes_the_put_views_status(rb):
    out = rb_find(rb, ["NFLX", "NVDA"], structure=CSP)
    (nflx,), (nvda,) = rows(out, "NFLX"), rows(out, "NVDA")
    assert nflx["status"] == "over_iv_ceiling" and "ceiling" in nflx["reason"]
    assert nvda["status"] == "not_in_put_view" and "own-worthy" in nvda["reason"]
    assert out["_chain_calls"] == [] and {"over_iv_ceiling", "not_in_put_view"} <= set(out["statuses"])
    assert record(rb["store"], out, made_at=AT) == []
    g = rb_gate(rb, rb_build(rb, "NFLX", CSP),
                contract={"strike": 28.0, "expiration": E1, "delta": -0.30})
    assert g["presentable"] is False and "ceiling" in g["presentable_reason"]
    assert g["buying_power"]["funded"] is True
    assert record(rb["store"], g, made_at=AT) == []
    assert ledger.read_proposals(rb["store"]) == []


# ---- 4. the IV percentile, read per name and against the right floor

def test_the_semiconductor_floor_comes_from_her_cluster_map_and_is_said(rb):
    def bundle(sym, **ov):
        return rb_build(rb, sym, overrides=dict({"iv_percentile": 60}, **ov))

    def semi(b):
        return [a for a in b["assumed"] if a["field"] == "is_semi"]
    nvda = bundle("NVDA")
    assert nvda["candidate"]["is_semi"] is True
    (a,) = semi(nvda)
    assert (a["value"], a["floor"], a["fact"]) == (True, gatefilter._IVP_FLOOR_SEMIS, "book-risk-params")
    assert "ai-semis" in a["text"] and str(gatefilter._IVP_FLOOR_SEMIS) in a["text"]
    g = rb_gate(rb, nvda)
    assert any("IV Percentile 60 below 66" in r for r in g["raw"]["reasons"])
    assert any("Assuming" in p and "66" in p and "ai-semis" in p for p in g["plain"])
    meta = bundle("META")                                      # not in the cluster: the general floor
    assert not meta["candidate"].get("is_semi")
    (a,) = semi(meta)
    assert (a["value"], a["floor"]) == (False, gatefilter._IVP_FLOOR_DEFAULT) and "general" in a["text"]
    assert not any("IV Percentile" in r for r in rb_gate(rb, meta)["raw"]["reasons"])
    # Review pass 5 (2026-11-25): which floor applies is read from her cluster map and
    # is NOT hers to set per ask — an override of it was a way to pick the kinder
    # floor, so it is refused (it used to win and drop the assumption)
    with pytest.raises(ValueError) as exc:
        bundle("META", is_semi=True)
    assert "is_semi" in str(exc.value)
    # an unreadable cluster map: the general floor, labelled as such
    _fact(rb["mem"], "book-risk-params", "these are the clusters I care about")
    blind = bundle("NVDA")
    assert not blind["candidate"].get("is_semi")
    (a,) = semi(blind)
    assert a["floor"] == gatefilter._IVP_FLOOR_DEFAULT and "could not be read" in a["text"]
    assert "general" in a["text"]
    g = rb_gate(rb, blind, scan=rb["scan"])
    assert any("Assuming" in p and "could not be read" in p for p in g["plain"])
    assert not IDS.search(" ".join(g["plain"]))
    # with no percentile read, the floor is not part of what is said
    quiet = rb_gate(rb, rb_build(rb, "META"), ivp=None)
    assert not any("floor" in p for p in quiet["plain"] if p.startswith("Assuming"))


@pytest.mark.parametrize("field,value", [
    ("iv_percentile", 58), ("iv_rank", 40), ("assignment_acceptable", True),
    ("own_business_6_18mo", True), ("event_within_15d", False)])
def test_one_names_answer_passed_flat_to_a_search_of_several_names_is_refused(rb, field, value):
    with pytest.raises(ValueError) as exc:
        rb_find(rb, ["NVDA", "META"], overrides={field: value})
    assert field in str(exc.value)
    assert f'{{"NVDA": {{"{field}": {value!r}}}}}' in str(exc.value)       # the per-symbol form


def test_a_flat_answer_is_for_exactly_one_name_and_a_per_symbol_one_reaches_only_its_name(rb):
    one = rb_find(rb, ["NVDA"], overrides={"iv_percentile": 58})
    assert any("IV Percentile 58 below 66" in r
               for r in one["by_symbol"]["NVDA"]["gate"]["raw"]["reasons"])
    assert rb_find(rb, ["NVDA", "nvda"], overrides={"iv_percentile": 58})["by_symbol"].keys() == {"NVDA"}
    per = rb_find(rb, ["NVDA", "META"], overrides={"NVDA": {"iv_percentile": 58}}, ivp=None)

    def unread(sym):
        return [q["field"] for q in per["by_symbol"][sym]["gate"]["open_questions"]]
    assert "iv_percentile" not in unread("NVDA") and "iv_percentile" in unread("META")
    assert "not read yet" in " ".join(per["by_symbol"]["META"]["gate"]["plain"])
    # (review pass 5: and the name it was never read for is not offered until it is)
    assert {r["status"] for r in rows(per, "META") if r["status"] != "outside_band"} == \
        {"not_tested_iv_percentile"}
    # her risk level is one answer for the whole search
    both = rb_find(rb, ["NVDA", "META"], overrides={"risk_level": 2, "NVDA": {"iv_percentile": 58}})
    assert len(rows(both, "META", "pass")) == 2


# ---- 7. the position-ruling helpers

def _long_call(**over):
    p = {"broker": "fidelity", "symbol": "NVDA", "instrument": "option", "quantity": 2,
         "as_of": "2026-11-20", "mark": 6000.0,
         "option": {"type": "call", "strike": 80.0, "expiration": LEAP, "side": "long"}}
    p.update(over)
    return p


def test_long_call_premium_split_cuts_her_mark_into_intrinsic_carry_and_volatility():
    s = advise.long_call_premium_split(_long_call(), 100.0, 0.04, today=TODAY)
    # By hand (a synthetic record). The mark on it is a position total: 6,000 divided by
    # (100 x the fixture's quantity of two) = 30.00 a share.
    #   intrinsic   = max(0, 100 - 80)                       = 20.00
    #   extrinsic   = 30.00 - 20.00                          = 10.00
    #   T           = 423 days (2026-11-24 to 2028-01-21) / 365.25 = 1.158111 years
    #   carry       = 80 x (1 - exp(-0.04 x 1.158111)) = 80 x 0.045268 = 3.6214
    #   volatility  = 10.00 - 3.6214                         = 6.3786
    assert (s["mark_per_share"], s["days_to_expiry"], s["mark_as_of"]) == (30.0, 423, "2026-11-20")
    assert (s["intrinsic"], s["extrinsic"]) == (20.0, 10.0)
    assert s["interest_carry"] == pytest.approx(3.6214, abs=5e-4)
    assert s["volatility_premium"] == pytest.approx(6.3786, abs=5e-4)
    assert s["interest_carry"] == pytest.approx(80.0 * (1 - __import__("math").exp(-0.04 * 423 / 365.25)))
    # each as a share of the mark: 20/30, 10/30, 3.6214/30, 6.3786/30
    assert s["intrinsic_share"] == pytest.approx(0.66667, abs=1e-4)
    assert s["extrinsic_share"] == pytest.approx(0.33333, abs=1e-4)
    assert s["interest_carry_share"] == pytest.approx(0.12071, abs=1e-4)
    assert s["volatility_premium_share"] == pytest.approx(0.21262, abs=1e-4)
    assert s["reason"] is None and (s["symbol"], s["strike"], s["expiration"]) == ("NVDA", 80.0, LEAP)
    assert "30.00" in s["plain"] and not IDS.search(s["plain"])
    # a per-share mark on the option record reads the same
    nested = _long_call(mark=None)
    nested["option"]["mark"] = 30.0
    assert advise.long_call_premium_split(nested, 100.0, 0.04, today=TODAY)["volatility_premium"] == \
        pytest.approx(s["volatility_premium"])
    # out of the money: no intrinsic, and the split still adds up
    otm = advise.long_call_premium_split(_long_call(mark=1000.0), 70.0, 0.04, today=TODAY)
    assert otm["intrinsic"] == 0.0 and otm["extrinsic"] == 5.0
    assert otm["interest_carry"] + otm["volatility_premium"] == pytest.approx(5.0)


@pytest.mark.parametrize("pos,spot,r,none,kept,word", [
    (_long_call(mark=None), 100.0, 0.04,
     ("mark_per_share", "intrinsic", "extrinsic", "interest_carry", "volatility_premium"), (), "mark"),
    (_long_call(), None, 0.04,
     ("intrinsic", "extrinsic", "interest_carry", "volatility_premium"), ("mark_per_share",),
     "share price"),
    (_long_call(), 100.0, None, ("interest_carry", "volatility_premium"),
     ("mark_per_share", "intrinsic", "extrinsic"), "rate"),
], ids=["no-mark", "no-spot", "no-rate"])
def test_the_split_leaves_a_field_empty_and_says_why_rather_than_model_it(pos, spot, r, none, kept, word):
    s = advise.long_call_premium_split(pos, spot, r, today=TODAY)
    assert all(s[k] is None for k in none) and all(s[k] is not None for k in kept)
    assert all(s[k + "_share"] is None for k in none if k != "mark_per_share")
    assert word in s["reason"] and not IDS.search(s["reason"])


def test_the_split_is_for_a_long_call_she_holds_and_nothing_else():
    short = _long_call()
    short["option"]["side"] = "short"
    for pos in (short, {"symbol": "NVDA", "instrument": "equity", "quantity": 100}, None):
        s = advise.long_call_premium_split(pos, 100.0, 0.04, today=TODAY)
        assert s["volatility_premium"] is None and "long call" in s["reason"]
    expired = advise.long_call_premium_split(_long_call(), 100.0, 0.04, today="2028-02-01")
    assert expired["interest_carry"] is None and "expir" in expired["reason"]


def test_record_ruling_freezes_a_position_ruling_in_the_ledgers_one_row_shape(world):
    pid = advise.record_ruling(world["store"], "nvda", "hold", ref_price=101.5,
                               review_date="2026-12-15", structure="pmcc", model="test-model",
                               made_at=AT)
    (p,) = ledger.read_proposals(world["store"])
    assert pid == p["proposal_id"] == "20261124-NVDA-1"
    assert (p["kind"], p["structure"], p["model"]) == ("ruling", "pmcc", "test-model")
    assert p["rows"] == [{"label": "hold", "ref_price": 101.5, "review_date": "2026-12-15",
                          "ref_kind": None, "type": None, "side": None, "strike": None,
                          "expiry": None}]
    for label in ledger.RULING_LABELS:                         # hold / exit / roll / close
        advise.record_ruling(world["store"], "MSFT", label, ref_price=400.0, made_at=AT)
    assert [q["structure"] for q in ledger.read_proposals(world["store"])[1:]] == ["position"] * 4
    before = len(ledger.read_proposals(world["store"]))
    for bad in ({"label": "buy", "ref_price": 100.0}, {"label": "exit", "ref_price": None},
                {"label": "exit", "ref_price": 100.0, "review_date": "next week"}):
        with pytest.raises(ValueError):
            advise.record_ruling(world["store"], "NVDA", bad.pop("label"), **bad)
    assert len(ledger.read_proposals(world["store"])) == before and ledger.verify_chain(world["store"]) == []


def test_resolve_records_what_she_did_with_the_latest_unresolved_proposal(world):
    store = world["store"]
    assert advise.resolve(store, "NVDA", "declined") is None             # nothing on the ledger
    first = advise.record_ruling(store, "NVDA", "hold", ref_price=100.0, made_at=AT)
    second = advise.record_ruling(store, "NVDA", "exit", ref_price=101.0,
                                  made_at="2026-11-24T16:00:00Z")
    other = advise.record_ruling(store, "MSFT", "hold", ref_price=400.0,
                                 made_at="2026-11-24T16:30:00Z")
    got = advise.resolve(store, "nvda", "followed", label="exit",
                         fill={"price": 2.5, "quantity": 1, "date": TODAY},
                         at="2026-11-24T17:00:00Z")
    assert got == second
    assert (ledger.status_of(store, second), ledger.status_of(store, first)) == ("followed", "unresolved")
    (res,) = ledger.read_resolutions(store)
    assert (res["label"], res["fill"]["price"], res["at"]) == ("exit", 2.5, "2026-11-24T17:00:00Z")
    assert advise.resolve(store, "NVDA", "declined") == first            # the next one back
    assert advise.resolve(store, "NVDA", "declined") is None             # none left unresolved
    assert ledger.status_of(store, other) == "unresolved"
    with pytest.raises(ValueError):
        advise.resolve(store, "MSFT", "maybe")
    assert ledger.status_of(store, other) == "unresolved" and ledger.verify_chain(store) == []


# ---- 8. smaller, same pass

def test_a_pass_row_that_spans_its_own_earnings_date_says_so_in_its_cautions(rb):
    cal = {s: "2027-02-10" for s in RB_SYMBOLS}
    cal["NVDA"] = "2026-12-22"                                  # 28 days out: past the entry window
    _fact(rb["mem"], "earnings-calendar",
          "\n".join(f"{s}: {d}, confirmed, issuer notice" for s, d in cal.items()))
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])
    out = rb_find(rb, ["NVDA"], chain=[K(107, E1, 0.30), K(108, E2, 0.29)])
    by = {r["contract"]["expiry"]: r for r in rows(out, "NVDA", "pass")}
    assert set(by) == {E1, E2}
    assert not any("2026-12-22" in c for c in by[E1]["cautions"])       # expires before the print
    (said,) = [c for c in by[E2]["cautions"] if "2026-12-22" in c]
    assert "earnings" in said and "expir" in said and not IDS.search(said)
    assert by[E2]["own_print_inside_expiry"] == {"date": "2026-12-22", "status": "confirmed"}


def test_find_trades_takes_a_cash_figure_and_says_where_one_comes_from(rb):
    doc = advise.find_trades.__doc__
    assert "available_cash" in doc and "deployable-cash" in doc
    _fact(rb["mem"], "account-approvals", "fidelity: yes\nrobinhood: yes")   # pass 6: a put needs one
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])
    out = rb_find(rb, ["GOOG"], structure=CSP, broker="robinhood")       # no snapshot there
    assert {r["status"] for r in rows(out, "GOOG")} == {"not_tested_buying_power"}
    out = rb_find(rb, ["GOOG"], structure=CSP, broker="robinhood", available_cash=20000.0)
    assert len(rows(out, "GOOG", "pass")) == 2


def test_an_unsupported_search_names_the_structures_it_does_accept(rb):
    out = rb_find(rb, ["NVDA"], structure="long_call")
    assert out["unsupported"] is True and out["supported_structures"] == sorted(advise.SUPPORTED_STRUCTURES)
    for s in advise.SUPPORTED_STRUCTURES:
        assert s in out["unsupported_reason"]
    assert out["evaluated"][0]["reason"] == out["unsupported_reason"]
    assert not IDS.search(out["unsupported_reason"])
    ok = rb_find(rb, ["NVDA"])
    assert ok["unsupported_reason"] is None
    assert ok["supported_structures"] == sorted(advise.SUPPORTED_STRUCTURES)


def test_record_freezes_only_the_rows_she_was_shown(rb):
    out = rb_find(rb, ["NVDA", "META"])
    assert len(rows(out, "NVDA", "pass")) == 2 and len(rows(out, "META", "pass")) == 2
    ids = record(rb["store"], out, shown=[("nvda", 110, E1)], made_at=AT)
    (p,) = ledger.read_proposals(rb["store"])
    assert ids == [p["proposal_id"]]
    assert [r["label"] for r in p["rows"]] == [f"NVDA {E1} 110C"] == [p["default_label"]]
    assert p["context"]["not_shown"] == [f"NVDA {E1} 107C"]
    assert [u["symbol"] for u in ids.unrecordable] == ["META"] and "shown" in ids.unrecordable[0]["reason"]
    # a row that did not pass is never frozen, whether or not it was shown
    ids = record(rb["store"], out, shown=[("NVDA", 115.0, E1)], made_at=AT)
    assert ids == [] and any("115" in u["reason"] and "not a passing row" in u["reason"]
                             for u in ids.unrecordable)
    assert len(ledger.read_proposals(rb["store"])) == 1
    # shown=None is unchanged: every pass row of every name
    ids = record(rb["store"], out, made_at=AT)
    assert len(ids) == 2
    last = ledger.read_proposals(rb["store"])[-2:]
    assert [len(q["rows"]) for q in last] == [2, 2] and all("not_shown" not in q["context"] for q in last)


def test_a_name_with_nothing_to_write_against_is_said_so_and_never_turned_into_a_question(world):
    # Seen on a real book: a call search over a name she does not hold came back
    # "incomplete — ask her whether assignment is acceptable". There is nothing to
    # assign. What the readout says about the name comes before any question.
    out = find(world, ["GOOG"], CHAIN, hold=False)             # neither held nor ruled on
    (row,) = rows(out, "GOOG")
    assert row["status"] == "no_capacity" and "no round lot of GOOG" in row["reason"]
    assert not row.get("ask") and row["contracts_available"] == 0
    assert out["_chain_calls"] == []
    assert out["by_symbol"]["GOOG"]["eligibility"]["ok"] is False
    ids = record(world["store"], out, made_at=AT)
    assert ids == []
    # a strike she names on it: the gate says the same thing first, and asks nothing
    g = gate(world, build(world, "GOOG"), hold=False, contract={
        "strike": 107.0, "expiration": E1, "delta": 0.30, "credit_est": 3.0, "credit_basis": "delayed"})
    assert g["presentable"] is False and "no round lot of GOOG" in g["presentable_reason"]
    assert "no round lot of GOOG" in g["plain"][0] and g["ask"] == []


def _also_at(rb, broker, sym, qty, written=0):
    save_position({"broker": broker, "symbol": sym, "instrument": "equity", "quantity": qty,
                   "as_of": TODAY}, rb["store"])
    if written:
        save_position({"broker": broker, "symbol": sym, "instrument": "option", "quantity": written,
                       "as_of": TODAY, "cost_basis": 300.0, "mark": 200.0,
                       "option": {"type": "call", "strike": 130.0, "expiration": E1, "side": "short"}},
                      rb["store"])
    _fact(rb["mem"], "account-approvals", f"fidelity: yes\n{broker}: yes")
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])


def test_with_no_account_named_the_search_uses_the_account_that_has_shares_free(rb):
    # Seen on a real book: a name was free to write at one account, ruled on there,
    # and the search still asked about three other accounts that hold it with
    # nothing free. The account that matters is the one the readout offers.
    _also_at(rb, "tradestation", "NVDA", 100, written=1)       # held there too, fully written, no ruling
    out = rb_find(rb, ["NVDA"])
    assert rows(out, "NVDA", "pass") and not rows(out, "NVDA", "incomplete")
    assert out["by_symbol"]["NVDA"]["account_searched"] == "fidelity"
    assert out["by_symbol"]["NVDA"]["also_free_at"] == []


def test_free_at_two_accounts_and_ruled_on_at_one_searches_that_one_and_names_the_other(rb):
    _also_at(rb, "tradestation", "META", 100)                  # free there too, but never ruled on
    out = rb_find(rb, ["META"])
    passes = rows(out, "META", "pass")
    assert passes and not rows(out, "META", "incomplete")
    info = out["by_symbol"]["META"]
    assert info["account_searched"] == "fidelity" and info["also_free_at"] == ["tradestation"]
    assert all(any("tradestation" in c and "ruling" in c for c in r["cautions"]) for r in passes)
    # an account she names is still the account used
    named = rb_find(rb, ["META"], broker="tradestation")
    assert [r["status"] for r in rows(named, "META")] == ["incomplete"]


# ====================================================== review pass 4 (2026-11-25)
#
# A fresh-context review of the prompt that will drive this module found five
# ways a trade could still read `pass` / `presentable` while one of her rules
# was never applied: a named strike tested for one contract whatever count was
# asked for; a put funded at one account on another account's assignment
# ruling; an add-on whose loss-line guard could not run; the cluster-peer
# earnings line missing from a named strike; an add-on inside a ticket whose
# coverage her IV-percentile rule binds at the first tranche. Each is fixed in
# the result itself. Every test below was written first and seen failing.

NAMED_CALL = {"strike": 107.0, "expiration": E1, "delta": 0.30, "credit_est": 3.0,
              "credit_basis": "delayed"}
NAMED_PUT = {"strike": 37.0, "expiration": E1, "delta": -0.30}
RB_OWN_WORTHY = "own_worthy: AMD, GOOG, NFLX, ORCL, CRM, COST"


def _rb_snap(rb, broker, cash, total=200000.0):
    save_snapshot({"broker": broker, "as_of": TODAY, "total_value": total, "source": "synthetic",
                   "components": {"cash": float(cash), "securities": total - cash}}, rb["store"])


def _rb_cash_limit(rb, cap):
    _fact(rb["mem"], "csp-lens-params", f"{RB_OWN_WORTHY}\ncap_usd: {cap}\niv_ceiling_pct: 80")
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])


def _rb_open_call(rb, sym, **over):
    """One short call open on the name at fidelity, marked inside her loss line."""
    rec = {"broker": "fidelity", "symbol": sym, "instrument": "option", "quantity": 1,
           "as_of": TODAY, "cost_basis": 300.0, "mark": 200.0,
           "option": {"type": "call", "strike": 130.0, "expiration": E1, "side": "short"}}
    rec.update(over)
    save_position({k: v for k, v in rec.items() if v is not None}, rb["store"])
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])


# ---- B1. a named strike is tested for the contracts asked for

def test_a_named_call_is_tested_for_the_count_asked_for_and_not_for_one(rb):
    b = rb_build(rb, "NVDA")                                   # three lots, none written
    over = rb_gate(rb, b, contract=dict(NAMED_CALL, contracts=5))
    assert (over["contracts"], over["contracts_available"]) == (5, 3)
    assert over["verdict"] == "trade" and over["presentable"] is False
    (brk,) = over["rule_breaks"]
    assert brk["status"] == "over_contracts_available" and over["call_rule_breaks"] == [brk]
    assert re.search(r"\b5\b.*\b3\b", brk["reason"]) and "free to write" in brk["reason"]
    assert re.search(r"\b5\b.*\b3\b", over["presentable_reason"])
    assert any(brk["reason"] in p for p in over["plain"]) and not IDS.search(brk["reason"])
    assert record(rb["store"], over, made_at=AT) == []
    fits = rb_gate(rb, b, contract=dict(NAMED_CALL, contracts=3))
    assert fits["presentable"] is True and fits["rule_breaks"] == []
    assert (fits["contracts"], fits["contracts_defaulted"]) == (3, False)
    assert not any("one contract" in p for p in fits["plain"])
    # no count given: one contract is what was tested, and the result says so
    one = rb_gate(rb, b, contract=NAMED_CALL)
    assert one["presentable"] is True and (one["contracts"], one["contracts_defaulted"]) == (1, True)
    assert any("checked for one contract" in p.lower() for p in one["plain"])
    # no strike named: there is no count to speak of
    bare = rb_gate(rb, b)
    assert bare["contracts"] is None and not any("one contract" in p for p in bare["plain"])


def test_a_named_put_is_funded_for_every_contract_asked_for(rb):
    _rb_cash_limit(rb, 20000)                                  # her cash limit is out of the way
    _rb_snap(rb, "fidelity", 9000)
    b = rb_build(rb, "GOOG", CSP)
    three = rb_gate(rb, b, contract=dict(NAMED_PUT, contracts=3))      # 37 x 100 x 3 = 11,100
    assert three["verdict"] == "trade" and three["presentable"] is False
    assert three["buying_power"]["funded"] is False and three["rule_breaks"] == []
    cash = three["checks"]["assignment_cash"]["by_account"]["fidelity"]
    owed = NAMED_PUT["strike"] * 100 * 3
    assert (cash["worst_expiration_obligation"], cash["available_cash"]) == (owed, 9000.0)
    assert f"${owed:,.0f}" in three["presentable_reason"]              # all three, not one
    assert f"${owed - 9000:,.0f}" in three["presentable_reason"]       # and the shortfall on all three
    assert record(rb["store"], three, made_at=AT) == []
    two = rb_gate(rb, b, contract=dict(NAMED_PUT, contracts=2))        # 7,400 against 9,000
    assert two["presentable"] is True, two["presentable_reason"]
    assert two["checks"]["assignment_cash"]["by_account"]["fidelity"]["worst_expiration_obligation"] == 7400.0
    one = rb_gate(rb, b, contract=NAMED_PUT)
    assert one["presentable"] is True and one["contracts_defaulted"] is True
    assert any("checked for one contract" in p.lower() for p in one["plain"])


def test_her_per_name_cash_limit_binds_on_every_contract_asked_for(rb):
    _rb_cash_limit(rb, 9000)                                   # cash on file is ample
    b = rb_build(rb, "GOOG", CSP)
    three = rb_gate(rb, b, contract=dict(NAMED_PUT, contracts=3))
    assert [x["status"] for x in three["rule_breaks"]] == ["over_name_cap"]
    assert three["presentable"] is False and three["buying_power"]["funded"] is True
    reason = three["rule_breaks"][0]["reason"]
    assert f"${NAMED_PUT['strike'] * 100 * 3:,.0f}" in reason and "$9,000" in reason
    assert re.search(r"\b3\b.*30 strike", reason)              # 9,000 / (100 x 3): the strike that fits three
    assert record(rb["store"], three, made_at=AT) == []
    assert rb_gate(rb, b, contract=dict(NAMED_PUT, contracts=2))["presentable"] is True


@pytest.mark.parametrize("count", [0, -1, 1.5, "2", True, float("nan")])
def test_a_contract_count_that_is_not_a_positive_whole_number_is_refused(rb, count):
    with pytest.raises(ValueError) as exc:
        rb_gate(rb, rb_build(rb, "NVDA"), contract=dict(NAMED_CALL, contracts=count))
    assert "contracts" in str(exc.value) and "whole number" in str(exc.value)


def test_record_freezes_the_contract_count_beside_the_row(rb):
    g = rb_gate(rb, rb_build(rb, "NVDA"), contract=dict(NAMED_CALL, contracts=2))
    assert record(rb["store"], g, made_at=AT) == ["20261124-NVDA-1"]
    (p,) = ledger.read_proposals(rb["store"])
    assert (p["context"]["contracts"], p["context"]["contracts_defaulted"]) == (2, False)
    assert set(p["rows"][0]) == set(ledger._ROW_KEYS)          # the row shape is the ledger's own
    g = rb_gate(rb, rb_build(rb, "META"), contract=NAMED_CALL)
    record(rb["store"], g, made_at=AT)
    last = ledger.read_proposals(rb["store"])[-1]
    assert (last["context"]["contracts"], last["context"]["contracts_defaulted"]) == (1, True)
    assert ledger.verify_chain(rb["store"]) == []


def test_a_put_search_row_says_its_figures_are_for_one_contract(rb):
    out = rb_find(rb, ["GOOG"], structure=CSP)
    passes = rows(out, "GOOG", "pass")
    assert len(passes) == 2
    for r in passes:
        assert "one contract" in r["buying_power"]["plain"] and "one contract" in r["reason"]
        assert "fidelity" in r["reason"]                       # and where it is funded
    _rb_snap(rb, "fidelity", 1000)
    short = rows(rb_find(rb, ["GOOG"], structure=CSP), "GOOG", "over_buying_power")
    assert len(short) == 2 and all("one contract" in r["reason"] for r in short)


# ---- B2. a put is funded only where assignment is ruled acceptable

def _rb_goog_ruled_at_robinhood_only(rb, robinhood_cash):
    _fact(rb["mem"], "assignment-rulings",
          "\n".join(f"fidelity {s}: yes" for s in RB_SYMBOLS if s != "GOOG") + "\nrobinhood GOOG: yes")
    _rb_snap(rb, "fidelity", 30000)
    _rb_snap(rb, "robinhood", robinhood_cash, total=20000.0)
    # review pass 6: a put is funded only at an account approved for options
    _fact(rb["mem"], "account-approvals", "fidelity: yes\nrobinhood: yes")
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])


def test_a_named_put_is_not_funded_on_another_accounts_assignment_ruling(rb):
    _rb_goog_ruled_at_robinhood_only(rb, 3000)                 # a 37 put obligates 3,700
    at_rh = rb_gate(rb, rb_build(rb, "GOOG", CSP, broker="robinhood"), contract=NAMED_PUT)
    assert at_rh["verdict"] == "trade" and at_rh["presentable"] is False
    assert at_rh["buying_power"]["funded"] is False
    at_fid = rb_gate(rb, rb_build(rb, "GOOG", CSP, broker="fidelity"), contract=NAMED_PUT)
    assert at_fid["verdict"] == "incomplete"                   # no ruling line for that account
    (asked,) = at_fid["ask"]
    assert asked["field"] == "assignment_acceptable" and "fidelity" in asked["question"]
    # no account named: the ruling is robinhood's and the cash is fidelity's
    g = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    assert g["verdict"] == "incomplete" and g["presentable"] is False
    assert g["buying_power"]["funded"] is False and g["buying_power"]["funded_at"] == []
    (ask,) = g["ask"]                                          # one question, naming the account
    assert ask["field"] == "assignment_acceptable" and ask["ask_her"] is True
    assert ask["question"] == asked["question"] and ask["accounts"] == ["fidelity"]
    assert g["plain"][:2] == at_fid["plain"][:2]
    assert g["also_free_at"] == ["fidelity"]
    text = " ".join(g["plain"])
    assert "robinhood" in text and "no assignment ruling" in text and not IDS.search(text)
    assert not any(a.get("accounts") == ["fidelity"] for a in g["assumed"])       # never assumed
    ids = record(rb["store"], g, made_at=AT)
    assert ids == [] and ledger.read_proposals(rb["store"]) == []


def test_a_put_search_is_not_funded_on_another_accounts_assignment_ruling(rb):
    _rb_goog_ruled_at_robinhood_only(rb, 3000)
    out = rb_find(rb, ["GOOG"], structure=CSP)
    mine = rows(out, "GOOG")
    assert [r["status"] for r in mine] == ["incomplete", "incomplete"] and all(r["contract"] for r in mine)
    for r in mine:
        (ask,) = r["ask"]
        assert ask["field"] == "assignment_acceptable" and "fidelity" in ask["question"]
        assert "fidelity" in r["reason"] and "no assignment ruling" in r["reason"]
        bp = r["buying_power"]
        assert bp["funded"] is False and bp["funded_at"] == [] and bp["cash_but_no_ruling"] == ["fidelity"]
        assert not IDS.search(r["reason"])
    info = out["by_symbol"]["GOOG"]
    assert info["also_free_at"] == ["fidelity"]
    ids = record(rb["store"], out, made_at=AT)
    assert ids == [] and ledger.read_proposals(rb["store"]) == []
    # the account she names is still the account used, as before
    assert {r["status"] for r in rows(rb_find(rb, ["GOOG"], structure=CSP, broker="robinhood"),
                                      "GOOG")} == {"over_buying_power"}
    assert [r["status"] for r in rows(rb_find(rb, ["GOOG"], structure=CSP, broker="fidelity"),
                                      "GOOG")] == ["incomplete"]


def test_a_put_the_ruled_account_can_fund_names_that_account_and_the_unruled_one(rb):
    _rb_goog_ruled_at_robinhood_only(rb, 5000)
    g = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    assert g["presentable"] is True, g["presentable_reason"]
    assert g["buying_power"]["funded_at"] == ["robinhood"]
    assert (g["account_searched"], g["also_free_at"]) == ("robinhood", ["fidelity"])
    assert any("robinhood" in p and "fidelity" in p and "no assignment ruling" in p for p in g["plain"])
    out = rb_find(rb, ["GOOG"], structure=CSP)
    passes = rows(out, "GOOG", "pass")
    assert len(passes) == 2
    for r in passes:
        assert r["buying_power"]["funded_at"] == ["robinhood"] and "robinhood" in r["reason"]
        assert any("fidelity" in c and "ruling" in c for c in r["cautions"])
    info = out["by_symbol"]["GOOG"]
    assert (info["account_searched"], info["also_free_at"]) == ("robinhood", ["fidelity"])
    # what she answers in this conversation is hers for this ask, at whichever account
    said = rb_find(rb, ["GOOG"], structure=CSP, overrides={"assignment_acceptable": True})
    assert rows(said, "GOOG", "pass")[0]["buying_power"]["funded_at"] == ["fidelity", "robinhood"]


# ---- B3. an add-on whose loss-line guard could not run is not a pass

def test_an_add_on_whose_open_call_cannot_be_compared_with_her_loss_line_is_not_a_pass(rb):
    _rb_open_call(rb, "NVDA", cost_basis=None)                 # open, and no cost basis on the record
    high = {"iv_percentile": gatefilter._IVP_FLOOR_SEMIS + 4}  # her coverage rule is out of the way
    out = rb_find(rb, ["NVDA", "META"], overrides={"NVDA": high})
    assert {r["contract"]["strike"]: r["status"] for r in rows(out, "NVDA")} == \
        {107.0: "not_tested_loss_line", 110.0: "not_tested_loss_line", 115.0: "outside_band"}
    for r in rows(out, "NVDA", "not_tested_loss_line"):
        assert "loss line" in r["reason"] and "no cost basis" in r["reason"]
        assert r["checks"]["open_loss_line"].startswith("not run: ") and not IDS.search(r["reason"])
    assert "not_tested_loss_line" in out["statuses"] and "not_tested_loss_line" in advise._STATUSES
    assert len(rows(out, "META", "pass")) == 2                 # a new ticket on another name stands
    ids = record(rb["store"], out, made_at=AT)
    assert ids == ["20261124-META-1"] and [u["symbol"] for u in ids.unrecordable] == ["NVDA"]
    assert "loss line" in ids.unrecordable[0]["reason"]
    # a strike she names goes the same way
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=high), contract=NAMED_CALL)
    assert g["verdict"] == "trade" and g["presentable"] is False
    assert "loss line" in g["presentable_reason"] and "no cost basis" in g["presentable_reason"]
    assert any(p.startswith("Did not run") and "open-loss-line guard" in p for p in g["plain"])
    assert record(rb["store"], g, made_at=AT) == []
    # with no contract either: nothing is added to the name until the line can be read
    assert rb_gate(rb, rb_build(rb, "NVDA", overrides=high))["presentable"] is False
    # an open call with no MARK is the same gap
    Path(rb["store"], "positions").joinpath(
        "fidelity__NVDA__option__call130.0_2026-12-18_short.json").unlink()
    _rb_open_call(rb, "NVDA", mark=None)
    out = rb_find(rb, ["NVDA"], overrides=high)
    assert [r["status"] for r in rows(out, "NVDA")][:2] == ["not_tested_loss_line"] * 2
    assert all("no mark" in r["reason"] for r in rows(out, "NVDA", "not_tested_loss_line"))


def test_a_loss_line_that_cannot_be_read_blocks_an_add_on_and_no_line_on_file_does_not(rb):
    _rb_open_call(rb, "NVDA")
    high = {"iv_percentile": gatefilter._IVP_FLOOR_SEMIS + 4}
    assert len(rows(rb_find(rb, ["NVDA"], overrides=high), "NVDA", "pass")) == 2     # readable, inside it
    _fact(rb["mem"], "book-risk-params", "these are the clusters I care about")       # on file, unreadable
    # (review pass 5: `is_semi` can no longer be overridden — with the cluster map
    # unreadable the general floor applies, and the reading here clears either floor)
    out = rb_find(rb, ["NVDA", "META"], overrides={"NVDA": high})
    assert len(rows(out, "NVDA", "not_tested_loss_line")) == 2
    assert all("could not be read" in r["reason"] for r in rows(out, "NVDA", "not_tested_loss_line"))
    assert len(rows(out, "META", "pass")) == 2                 # no open call there: unaffected
    Path(rb["mem"], "book-risk-params.md").unlink()             # no loss line of hers on file at all
    out = rb_find(rb, ["NVDA"], overrides=high)
    assert len(rows(out, "NVDA", "pass")) == 2


# ---- B4. the cluster-peer earnings line is on a named strike too

def _peer_line(g):
    return [p for p in g["plain"] if p.startswith("Peer earnings")]


def test_a_named_strike_names_its_cluster_peers_earnings_inside_the_expiry(world):
    _fact(world["mem"], "book-risk-params",
          "loss_trigger_multiple: 1.5\ncluster_semis: NVDA, AMD, AVGO, INTC, QCOM")
    _fact(world["mem"], "earnings-calendar",
          "NVDA: 2027-02-24, confirmed, issuer notice\nAMD: 2026-12-15, confirmed, issuer notice\n"
          "AVGO: 2026-12-11, estimated, broker relay\nINTC: 2027-01-28, confirmed, issuer notice")
    b = build(world)
    g = gate(world, b, contract={"strike": 107.0, "expiration": E1, "delta": 0.30})
    assert g["peer_prints"] == [{"symbol": "AVGO", "date": "2026-12-11", "status": "estimated"},
                                {"symbol": "AMD", "date": "2026-12-15", "status": "confirmed"}]
    (line,) = _peer_line(g)
    assert line == g["peer_prints_plain"] and E1 in line and not IDS.search(line)
    assert re.search(r"AVGO on 2026-12-11 \(an estimate\).*AMD on 2026-12-15 \(confirmed\)", line)
    assert "No date is on the calendar for QCOM" in line       # a peer with no date is said, not dropped
    assert g["presentable"] is True                            # a readout line: it gates nothing
    # the search row for the same expiry says the same sentence
    out = find(world, ["NVDA"], CHAIN)
    for r in rows(out, "NVDA", "pass"):
        assert r["peer_prints_plain"].startswith("Peer earnings")
        if r["contract"]["expiry"] == E1:
            assert r["peer_prints_plain"] == line and r["peer_prints"] == g["peer_prints"]
    # none inside the expiry's life: said, never silently empty
    early = gate(world, b, contract={"strike": 107.0, "expiration": "2026-12-05", "delta": 0.30})
    assert early["peer_prints"] == []
    (line,) = _peer_line(early)
    assert "none on the calendar inside this expiry" in line and "2026-12-05" in line
    # no contract, or no expiry on it: nothing to read the calendar against
    assert gate(world, b)["peer_prints"] is None and _peer_line(gate(world, b)) == []


def test_peer_earnings_that_cannot_be_read_are_said_so_never_shown_as_none(world):
    g = gate(world, build(world), contract={"strike": 107.0, "expiration": E1, "delta": 0.30})
    assert g["peer_prints"] is None                            # no cluster map on file
    (line,) = _peer_line(g)
    assert "could not be read" in line and line == g["peer_prints_plain"]
    for r in rows(find(world, ["NVDA"], CHAIN), "NVDA", "pass"):
        assert r["peer_prints"] is None and "could not be read" in r["peer_prints_plain"]
    # a name in no cluster of hers has no peers to name, and the line says that
    _fact(world["mem"], "book-risk-params", "loss_trigger_multiple: 1.5\ncluster_semis: AMD, AVGO")
    g = gate(world, build(world), contract={"strike": 107.0, "expiration": E1, "delta": 0.30})
    assert g["peer_prints"] == [] and "in no cluster" in g["peer_prints_plain"]


# ---- B5. her IV-percentile coverage rule binds an add-on at the first tranche

def test_an_add_on_is_coverage_bound_when_the_iv_percentile_reads_under_its_floor(rb):
    _rb_open_call(rb, "NVDA")                                  # a ticket open at fidelity, inside her line
    floor = gatefilter._IVP_FLOOR_SEMIS
    low = {"iv_percentile": floor - 11}
    out = rb_find(rb, ["NVDA", "META"], overrides={"NVDA": low, "META": {"iv_percentile": 20}})
    assert {r["contract"]["strike"]: r["status"] for r in rows(out, "NVDA")} == \
        {107.0: "coverage_bound", 110.0: "coverage_bound", 115.0: "outside_band"}
    for r in rows(out, "NVDA", "coverage_bound"):
        assert re.search(rf"IV percentile {floor - 11} is under the {floor} floor", r["reason"])
        assert "first tranche" in r["reason"] and "above the floor" in r["reason"]
        assert "closes" in r["reason"] and not IDS.search(r["reason"])
        assert r["contracts_available"] == 2                   # free, and still not offered
    assert "coverage_bound" in out["statuses"] and "coverage_bound" in advise._STATUSES
    assert out["by_symbol"]["NVDA"]["gate"]["presentable"] is False
    # a NEW ticket under its floor is the first tranche: unaffected (sized down, as before)
    assert len(rows(out, "META", "pass")) == 2
    ids = record(rb["store"], out, made_at=AT)
    assert ids == ["20261124-META-1"] and [u["symbol"] for u in ids.unrecordable] == ["NVDA"]
    assert "first tranche" in ids.unrecordable[0]["reason"]
    # a strike she names
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=low), contract=NAMED_CALL)
    assert [x["status"] for x in g["rule_breaks"]] == ["coverage_bound"]
    assert g["presentable"] is False and "first tranche" in g["presentable_reason"]
    assert g["checks"]["coverage_binding"]["status"] == "ran"
    assert record(rb["store"], g, made_at=AT) == []
    # a reading at or above the floor lifts it
    ok = rb_find(rb, ["NVDA"], overrides={"iv_percentile": floor})
    assert len(rows(ok, "NVDA", "pass")) == 2


def test_an_add_on_with_no_iv_percentile_read_is_coverage_bound_too(rb):
    _rb_open_call(rb, "NVDA")
    out = rb_find(rb, ["NVDA"], ivp=None)
    bound = rows(out, "NVDA", "coverage_bound")
    assert len(bound) == 2 and rows(out, "NVDA", "pass") == []
    assert all("has not been read" in r["reason"] and "first tranche" in r["reason"] for r in bound)
    g = rb_gate(rb, rb_build(rb, "NVDA"), ivp=None, contract=NAMED_CALL)
    assert [x["status"] for x in g["rule_breaks"]] == ["coverage_bound"] and g["presentable"] is False


def test_her_word_overrides_the_coverage_binding_and_is_said(rb):
    _rb_open_call(rb, "NVDA")
    hers = {"iv_percentile": gatefilter._IVP_FLOOR_SEMIS - 11, "coverage_bound_override": True}
    out = rb_find(rb, ["NVDA", "META"], overrides={"NVDA": hers})
    passes = rows(out, "NVDA", "pass")
    assert len(passes) == 2
    for r in passes:
        (said,) = [c for c in r["cautions"] if "overridden" in c]
        assert "your word" in said and "first tranche" in said and not IDS.search(said)
    g = out["by_symbol"]["NVDA"]["gate"]
    (a,) = [x for x in g["assumed"] if x["field"] == "coverage_bound_override"]
    assert a["value"] is True and "this ask" in a["source"]
    assert not any("coverage_bound_override" in p for p in g["plain"])        # said in words, not by key
    assert any("overridden" in p and "your word" in p for p in g["plain"])
    assert not any(x["field"] == "coverage_bound_override"
                   for x in out["by_symbol"]["META"]["gate"]["assumed"])     # one name's answer
    # the flat single-name form, for a strike she names
    named = rb_gate(rb, rb_build(rb, "NVDA", overrides=hers), contract=NAMED_CALL)
    assert named["presentable"] is True and named["rule_breaks"] == []
    record(rb["store"], named, made_at=AT)
    (p,) = ledger.read_proposals(rb["store"])
    assert any(x["field"] == "coverage_bound_override" for x in p["context"]["assumed"])
    with pytest.raises(ValueError):                            # one name's word, never a search's
        rb_find(rb, ["NVDA", "META"], overrides={"coverage_bound_override": True})
    with pytest.raises(ValueError):
        rb_build(rb, "NVDA", overrides={"coverage_bound_override": "yes"})


def test_a_call_open_at_another_account_binds_the_name_at_every_account(rb):
    # Review pass 5 (2026-11-25): this test pinned the opposite — "a call open at
    # another account does not bind the account searched" — and that reading is how an
    # add-on at a second account escaped her coverage rule. The rule is about the
    # NAME's coverage: a call open on it anywhere makes the next one an add-on.
    _also_at(rb, "tradestation", "NVDA", 100, written=1)       # the open call is there, not at fidelity
    out = rb_find(rb, ["NVDA"], ivp=None)
    assert out["by_symbol"]["NVDA"]["account_searched"] == "fidelity"
    bound = rows(out, "NVDA", "coverage_bound")
    assert len(bound) == 2 and rows(out, "NVDA", "pass") == []
    assert all("tradestation" in r["reason"] and "has not been read" in r["reason"] for r in bound)
    low = rb_find(rb, ["NVDA"], overrides={"iv_percentile": gatefilter._IVP_FLOOR_SEMIS - 11})
    assert len(rows(low, "NVDA", "coverage_bound")) == 2
    # a reading at or above its floor lifts it, as it does at the account the call is open at
    ok = rb_find(rb, ["NVDA"], overrides={"iv_percentile": gatefilter._IVP_FLOOR_SEMIS})
    assert len(rows(ok, "NVDA", "pass")) == 2 and rows(ok, "NVDA", "coverage_bound") == []


# ---- smaller, same pass

def test_a_credit_that_cannot_be_a_per_share_figure_is_refused(rb):
    b = rb_build(rb, "NVDA")                                   # the share price is 100
    for credit in ({"credit_est": 300.0}, {"credit_est": 100.0}, {"price": 250.0},
                   {"bid": 290.0, "ask": 310.0}):
        named = {k: v for k, v in NAMED_CALL.items() if k != "credit_est"}
        with pytest.raises(ValueError) as exc:
            rb_gate(rb, b, contract=dict(named, **credit))
        assert "per share" in str(exc.value) and "share price" in str(exc.value)
    with pytest.raises(ValueError) as exc:                     # a put: at or above its strike
        rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=dict(NAMED_PUT, credit_est=250.0))
    assert "per share" in str(exc.value) and "strike" in str(exc.value)
    assert rb_gate(rb, b, contract=NAMED_CALL)["presentable"] is True       # a per-share credit stands


def test_a_missing_or_unknown_credit_basis_names_the_ones_the_ledger_accepts(rb):
    b = rb_build(rb, "NVDA")
    with pytest.raises(ValueError) as exc:
        rb_gate(rb, b, contract=dict(NAMED_CALL, credit_basis="per_contract"))
    assert "credit_basis" in str(exc.value)
    assert all(basis in str(exc.value) for basis in ledger.CREDIT_BASES)
    # a credit with no basis is still gated — it is the record that needs one, and says which
    g = rb_gate(rb, b, contract={k: v for k, v in NAMED_CALL.items() if k != "credit_basis"})
    assert g["presentable"] is True
    ids = record(rb["store"], g, made_at=AT)
    assert ids == [] and ledger.read_proposals(rb["store"]) == []
    why = ids.unrecordable[0]["reason"]
    assert "credit_basis" in why and all(basis in why for basis in ledger.CREDIT_BASES)


def test_the_roll_path_line_says_what_to_pass_when_no_listing_was_given(world):
    _fact(world["mem"], "earnings-calendar", "NVDA: 2026-12-22, confirmed, issuer notice")
    g = gate(world, build(world), contract={"strike": 107.0, "expiry": E1})
    chk = g["checks"]["roll_path"]
    assert chk["status"].startswith("not run: ")
    assert any("listed_expirations=[" in p for p in chk["plain"])


def test_the_scan_is_no_longer_described_as_never_scheduled():
    for fn in (screener.run_scan, screener.scan_is_stale):
        assert "never scheduled" not in fn.__doc__ and "never background" not in fn.__doc__
        assert "premarket" in fn.__doc__
    setup = (Path(__file__).resolve().parents[1] / "reference" / "CLAUDE-CODE-SETUP.md").read_text()
    (row,) = [line for line in setup.splitlines() if line.startswith("| Scheduled work |")]
    # "none" is the old sandbox's column; this machine's column names the job that is switched on
    assert "pre-market job" in row.split("|")[3]


# ====================================================== review pass 5 (2026-11-25)
#
# A fifth fresh-context review found six more ways a result read `pass` /
# `presentable` while one of her rules was not applied: a put over her per-name
# limit and over her cash once the puts already open are counted; a put that
# takes a cluster over her short-put cap; an add-on at a second account that
# escaped both the ticket caps and the coverage binding; a first call offered
# with its IV percentile never read; a put funded on a cash figure that belongs
# to no named account; and a roll's new short leg that could not be gated at
# all. Each is fixed in the result itself, and — so the class stops recurring —
# every result now says which of her rules it did not apply (`not_applied`).
# Every test below was written first and seen failing.

READ = {"iv_percentile": 70}                 # a reading at or above both floors
ROLL_TO = {"strike": 110.0, "expiration": E2, "delta": 0.28, "credit_est": 3.0,
           "credit_basis": "delayed"}
MSFT_OPEN = {"strike": 120.0, "expiration": E1}      # the call open on MSFT in the `rb` book


def _rb_open_put(rb, sym, strike, expiry, broker="fidelity", qty=1):
    save_position({"broker": broker, "symbol": sym, "instrument": "option", "quantity": qty,
                   "as_of": TODAY, "option": {"type": "put", "strike": float(strike),
                                              "expiration": expiry, "side": "short"}}, rb["store"])
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])


def _status_by_strike(out, sym):
    return {r["contract"]["strike"]: r["status"] for r in rows(out, sym) if r["contract"]}


# ---- F1. the puts already open count against her per-name limit and her cash

def test_her_per_name_cash_limit_counts_every_put_already_open_on_the_name(rb):
    _rb_cash_limit(rb, 6000)
    _rb_open_put(rb, "GOOG", 30.0, E2, broker="robinhood")     # another expiry, another account
    b = rb_build(rb, "GOOG", CSP)
    g = rb_gate(rb, b, contract=NAMED_PUT)                     # 3,700 new beside 3,000 open
    assert [x["status"] for x in g["rule_breaks"]] == ["over_name_cap"]
    assert g["verdict"] == "trade" and g["presentable"] is False
    reason = g["rule_breaks"][0]["reason"]
    assert "$6,700" in reason and "$6,000" in reason
    assert "30 put" in reason and E2 in reason and "robinhood" in reason     # the open put is named
    assert not IDS.search(reason)
    assert record(rb["store"], g, made_at=AT) == []
    out = rb_find(rb, ["GOOG"], structure=CSP)
    assert _status_by_strike(out, "GOOG") == {37.0: "over_name_cap", 36.0: "over_name_cap"}
    assert all("30 put" in r["reason"] for r in rows(out, "GOOG"))
    # a strike that fits beside the open one passes, and says what was counted
    fits = rb_gate(rb, b, contract=dict(NAMED_PUT, strike=30.0))
    assert fits["presentable"] is True, fits["presentable_reason"]
    assert any("30 put" in p and "robinhood" in p and "already open" in p for p in fits["plain"])
    el = fits["eligibility"]
    assert el["fit_strike"] == 30 and el["open_put_obligation"] == 3000.0


def test_a_new_put_is_funded_only_after_every_put_open_at_that_account(rb):
    _rb_cash_limit(rb, 20000)                                  # her per-name limit is out of the way
    _rb_snap(rb, "fidelity", 5000)
    _rb_open_put(rb, "ORCL", 30.0, E2)                         # a LATER expiry, same account
    b = rb_build(rb, "GOOG", CSP)
    g = rb_gate(rb, b, contract=NAMED_PUT)                     # 3,700 new; 5,000 less 3,000 is left
    assert g["verdict"] == "trade" and g["presentable"] is False
    assert g["buying_power"]["funded"] is False and g["rule_breaks"] == []
    acct = g["checks"]["assignment_cash"]["by_account"]["fidelity"]
    assert (acct["open_put_obligation"], acct["new_put_obligation"]) == (3000.0, 3700.0)
    assert acct["covered"] is False and acct["shortfall"] == 1700.0
    assert acct["cash_basis"] == "cash"
    text = " ".join(g["plain"])
    assert "$1,700" in g["presentable_reason"] and "ORCL" in text and "30" in text
    assert "snapshot cash" in text and not IDS.search(text)
    assert record(rb["store"], g, made_at=AT) == []
    out = rb_find(rb, ["GOOG"], structure=CSP)
    assert set(_status_by_strike(out, "GOOG").values()) == {"over_buying_power"}
    for r in rows(out, "GOOG"):
        assert "ORCL" in r["reason"] and "already open" in r["reason"]
        assert r["buying_power"]["by_account"]["fidelity"]["needed"] == 3000.0 + r["contract"]["strike"] * 100
    # a put open at ANOTHER account is that account's collateral, not this one's
    Path(rb["store"], "positions").joinpath(
        "fidelity__ORCL__option__put30.0_2026-12-24_short.json").unlink()
    _rb_open_put(rb, "ORCL", 30.0, E2, broker="robinhood")
    assert rb_gate(rb, rb_build(rb, "GOOG", CSP, broker="fidelity"),
                   contract=NAMED_PUT)["presentable"] is True


def test_a_cash_figure_handed_in_is_read_as_cash_unless_it_is_said_to_be_buying_power(rb):
    _rb_cash_limit(rb, 20000)
    _rb_open_put(rb, "ORCL", 30.0, E2)
    b = rb_build(rb, "GOOG", CSP, broker="fidelity")
    g = rb_gate(rb, b, contract=NAMED_PUT, available_cash=5000.0)
    assert g["presentable"] is False and g["buying_power"]["funded"] is False
    res = g["checks"]["assignment_cash"]["result"]
    assert (res["cash_basis"], res["open_put_obligation"], res["shortfall"]) == ("cash", 3000.0, 1700.0)
    assert any("read as cash" in p for p in g["plain"])        # the basis used is said
    net = rb_gate(rb, b, contract=NAMED_PUT, available_cash=5000.0, cash_basis="buying_power")
    assert net["presentable"] is True, net["presentable_reason"]
    assert net["checks"]["assignment_cash"]["result"]["cash_basis"] == "buying_power"
    assert any("buying power" in p and "already net" in p for p in net["plain"])
    with pytest.raises(ValueError) as exc:
        rb_gate(rb, b, contract=NAMED_PUT, available_cash=5000.0, cash_basis="margin")
    assert "cash_basis" in str(exc.value)
    out = rb_find(rb, ["GOOG"], structure=CSP, broker="fidelity", available_cash=5000.0)
    assert set(_status_by_strike(out, "GOOG").values()) == {"over_buying_power"}
    out = rb_find(rb, ["GOOG"], structure=CSP, broker="fidelity", available_cash=5000.0,
                  cash_basis="buying_power")
    assert set(_status_by_strike(out, "GOOG").values()) == {"pass"}


def test_new_put_cash_check_takes_every_open_put_out_of_the_cash_first():
    import bookrisk

    def put(sym, strike, expiry):
        return {"symbol": sym, "instrument": "option", "quantity": 1,
                "option": {"type": "put", "side": "short", "strike": strike, "expiration": expiry}}
    held, new = [put("ORCL", 30.0, E2), put("CRM", 20.0, E3)], [put("GOOG", 37.0, E1)]
    res = bookrisk.new_put_cash_check(held, new, 8000.0)
    assert (res["open_put_obligation"], res["new_put_obligation"]) == (5000.0, 3700.0)
    assert (res["cash_after_open_puts"], res["needed"], res["shortfall"]) == (3000.0, 8700.0, 700.0)
    assert res["covered"] is False and res["cash_basis"] == "cash"
    assert [p["symbol"] for p in res["open_puts"]] == ["ORCL", "CRM"]
    assert res["worst_expiration_obligation"] == 3700.0        # the old headline: it alone would pass
    assert "shortfall" in res["warnings"][0]["message"].lower()
    net = bookrisk.new_put_cash_check(held, new, 8000.0, cash_is_net_of_collateral=True)
    assert net["covered"] is True and net["cash_basis"] == "buying_power" and net["needed"] == 3700.0
    assert bookrisk.new_put_cash_check(held, new, 8700.0)["covered"] is True


# ---- F2. a put that takes a cluster over her short-put cap is a rule break

def _rb_cluster_cap(rb, pct):
    # `cap_basis: household` — every account together — is the basis these tests
    # measure on; with no basis line the cap is unavailable (tested further down)
    _fact(rb["mem"], "book-risk-params",
          f"loss_trigger_multiple: 1.5\ncluster_shortput_cap_pct: {pct}\ncap_basis: household\n"
          "cluster_ai_semis: NVDA, AMD, AVGO, MU, INTC")
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])


AMD_PUT = {"strike": 95.0, "expiration": E1, "delta": -0.30}


def test_a_put_that_takes_its_cluster_over_her_cap_is_a_rule_break_not_a_line(rb):
    _rb_cash_limit(rb, 20000)
    _rb_cluster_cap(rb, 1)                                     # 1% of 500,000 is 5,000
    b = rb_build(rb, "AMD", CSP)
    new_usd = AMD_PUT["strike"] * 100                          # what one new put obligates
    g = rb_gate(rb, b, contract=AMD_PUT)                       # one put in ai-semis, over that 1%
    assert [x["status"] for x in g["rule_breaks"]] == ["over_cluster_cap"]
    assert g["verdict"] == "trade" and g["presentable"] is False
    reason = g["rule_breaks"][0]["reason"]
    assert "ai-semis" in reason and f"${new_usd:,.0f}" in reason and "1%" in reason
    assert not IDS.search(reason)
    assert "cluster" in g["presentable_reason"]
    assert record(rb["store"], g, made_at=AT) == []
    out = rb_find(rb, ["AMD"], structure=CSP)
    assert _status_by_strike(out, "AMD") == {95.0: "over_cluster_cap", 93.0: "over_cluster_cap"}
    assert all(r["checks"]["cluster_caps"] == "ran" for r in rows(out, "AMD"))
    assert "over_cluster_cap" in out["statuses"] and "over_cluster_cap" in advise._STATUSES
    ids = record(rb["store"], out, made_at=AT)
    assert ids == [] and ledger.read_proposals(rb["store"]) == []
    # the count she names is the count tested: one fits under 2%, two do not
    _rb_cluster_cap(rb, 2)                                     # 10,000
    assert rb_gate(rb, b, contract=AMD_PUT)["presentable"] is True
    two = rb_gate(rb, b, contract=dict(AMD_PUT, contracts=2))
    assert "over_cluster_cap" in [x["status"] for x in two["rule_breaks"]]
    assert set(_status_by_strike(rb_find(rb, ["AMD"], structure=CSP), "AMD").values()) == {"pass"}
    # a put already open in the cluster is counted with the new one, and named
    _rb_open_put(rb, "INTC", 20.0, E2)
    g = rb_gate(rb, b, contract=AMD_PUT)                       # the two together are over the 2%
    assert [x["status"] for x in g["rule_breaks"]] == ["over_cluster_cap"]
    together = f"${new_usd + 20.0 * 100:,.0f}"                 # the new put and the open one
    assert "INTC" in g["rule_breaks"][0]["reason"] and together in g["rule_breaks"][0]["reason"]
    # with no strike named, the line no longer reads as if the new put were counted
    bare = rb_gate(rb, b)
    assert any("already open" in p and "strike" in p for p in bare["checks"]["cluster_caps"]["plain"])


def test_a_cluster_cap_on_file_that_could_not_be_applied_is_not_a_pass(world):
    _fact(world["mem"], "book-risk-params",
          "loss_trigger_multiple: 1.5\ncluster_shortput_cap_pct: 20\ncap_basis: household\n"
          "cluster_semis: NVDA, AMD")
    # a cash figure for the account, and no snapshot to read the account value from
    out = find(world, ["NVDA"], PUTS, structure=CSP, broker="fidelity", available_cash=50000.0)
    assert rows(out, "NVDA", "pass") == []
    untested = rows(out, "NVDA", "not_tested_cluster_cap")
    assert len(untested) == 3 and "not_tested_cluster_cap" in advise._STATUSES
    assert all("cluster cap" in r["reason"] and "account value" in r["reason"] for r in untested)
    assert all(r["checks"]["cluster_caps"].startswith("not run: ") for r in untested)
    b = build(world, "NVDA", CSP, broker="fidelity")
    put = {"strike": 95.0, "expiration": E1, "delta": -0.30}
    g = gate(world, b, contract=put, available_cash=50000.0)
    assert g["presentable"] is False and g["rule_breaks"] == []
    assert "cluster cap" in g["presentable_reason"]
    assert gate(world, b, contract=put, available_cash=50000.0,
                account_value=100000.0)["presentable"] is True
    # an account value of zero measures nothing: untested, never "no cluster is over the cap"
    zero = gate(world, b, contract=put, available_cash=50000.0, account_value=0.0)
    assert zero["presentable"] is False and "cluster cap" in zero["presentable_reason"]
    assert zero["checks"]["cluster_caps"]["status"].startswith("not run: ")
    out = find(world, ["NVDA"], PUTS, structure=CSP, broker="fidelity", available_cash=50000.0,
               account_value=0.0)
    assert {r["status"] for r in rows(out, "NVDA")} == {"not_tested_cluster_cap"}


# ---- F3. one definition of an open ticket, read the careful way by each rule

def _rb_second_account_ticket(rb):
    """NVDA is free at fidelity; a call is open on it at robinhood (same expiry)."""
    _also_at(rb, "robinhood", "NVDA", 100, written=1)
    save_trade({"broker": "robinhood", "symbol": "NVDA", "action": "sell_to_open",
                "instrument": "option", "quantity": 1, "price": 3.0, "timestamp": TODAY,
                "option": {"type": "call", "strike": 130.0, "expiration": E1, "side": "short"}},
               rb["store"])


def _rb_ticket_caps(rb, weekly, daily):
    _fact(rb["mem"], "overwrite-entry-floor",
          f"rent_floor_pct: 8.0 (pinned)\nweekly_new_ticket_cap: {weekly}\n"
          f"daily_new_ticket_cap: {daily}\nopen_ticket_cap: 10")


def test_an_add_on_at_a_second_account_is_bound_by_coverage_and_counted_as_a_new_ticket(rb):
    _rb_second_account_ticket(rb)
    _rb_ticket_caps(rb, 1, 1)                                  # this week's and today's caps are full
    low = {"iv_percentile": gatefilter._IVP_FLOOR_SEMIS - 36}
    out = rb_find(rb, ["NVDA"], overrides=low)
    assert out["by_symbol"]["NVDA"]["account_searched"] == "fidelity"
    in_band = [r for r in rows(out, "NVDA") if r["status"] != "outside_band"]
    assert len(in_band) == 2 and rows(out, "NVDA", "pass") == []
    for r in in_band:
        assert r["status"] == "coverage_bound" and "robinhood" in r["reason"]
        assert [a["status"] for a in r["also"]] == ["over_pacing_cap"]
        assert r["new_ticket"] is True                         # new AT THIS ACCOUNT
    g = rb_gate(rb, rb_build(rb, "NVDA", broker="fidelity", overrides=low), contract=NAMED_CALL)
    assert [x["status"] for x in g["rule_breaks"]] == ["coverage_bound", "over_pacing_cap"]
    chk = g["checks"]["coverage_binding"]
    assert (chk["add_on"], chk["bound"]) == (True, True) and g["presentable"] is False
    assert record(rb["store"], g, made_at=AT) == []
    assert record(rb["store"], out, made_at=AT) == []
    # read above its floor, the ticket caps still count it: a new ticket at fidelity
    out = rb_find(rb, ["NVDA"], overrides=READ)
    over = [r for r in rows(out, "NVDA") if r["status"] != "outside_band"]
    assert {r["status"] for r in over} == {"over_pacing_cap"}
    assert all(re.search(r"1 of 1 call-writing tickets", r["reason"]) for r in over)
    # with room under the caps it passes — still as a new ticket, never as an add-on
    _rb_ticket_caps(rb, 10, 10)
    out = rb_find(rb, ["NVDA"], overrides=READ)
    passes = rows(out, "NVDA", "pass")
    assert len(passes) == 2 and all(r["new_ticket"] is True for r in passes)
    assert all(r["checks"]["pacing"] == "ran" for r in passes)
    assert out["pacing_room"]["new_tickets_in_passing_rows"] == 1
    doc = advise._open_ticket.__doc__
    assert "ANY account" in doc and "NEW ticket" in doc        # both readings are written down


# ---- F4. a call is not offered until the IV percentile has been read

def test_a_call_whose_iv_percentile_was_never_read_is_not_a_pass(rb):
    out = rb_find(rb, ["NVDA", "META"], ivp=None)              # first calls: nothing open on either
    for sym in ("NVDA", "META"):
        in_band = [r for r in rows(out, sym) if r["status"] != "outside_band"]
        assert len(in_band) == 2 and {r["status"] for r in in_band} == {"not_tested_iv_percentile"}
        for r in in_band:
            assert r["contract"] and "IV percentile" in r["reason"] and "read" in r["reason"]
            assert "comes first" in r["reason"] and not IDS.search(r["reason"])
    assert "not_tested_iv_percentile" in out["statuses"]
    assert "not_tested_iv_percentile" in advise._STATUSES
    assert out["by_symbol"]["NVDA"]["gate"]["presentable"] is False
    ids = record(rb["store"], out, made_at=AT)
    assert ids == [] and sorted(u["symbol"] for u in ids.unrecordable) == ["META", "NVDA"]
    assert all("IV percentile" in u["reason"] for u in ids.unrecordable)
    # a strike she names
    g = rb_gate(rb, rb_build(rb, "NVDA"), ivp=None, contract=dict(NAMED_CALL, contracts=3))
    assert g["verdict"] == "trade" and g["presentable"] is False and g["rule_breaks"] == []
    assert "IV percentile" in g["presentable_reason"] and "comes first" in g["presentable_reason"]
    assert rb_gate(rb, rb_build(rb, "NVDA"), ivp=None)["presentable"] is False   # no strike either
    assert g["checks"]["iv_percentile"]["status"].startswith("not run: ")
    assert any(p.startswith("Did not run") and "IV-percentile read" in p for p in g["plain"])
    assert record(rb["store"], g, made_at=AT) == []
    # read, it passes
    read = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=dict(NAMED_CALL, contracts=3))
    assert read["presentable"] is True and read["checks"]["iv_percentile"]["status"] == "ran"
    assert len(rows(rb_find(rb, ["NVDA"], overrides=READ), "NVDA", "pass")) == 2
    # a put is not a call-writing name: the read is not asked of it
    put = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    assert put["presentable"] is True and put["checks"]["iv_percentile"]["applies"] is False


def test_a_reading_under_its_floor_on_a_first_call_is_said_on_the_row_and_no_size_is_invented(rb):
    low = {"iv_percentile": 20}
    out = rb_find(rb, ["META"], overrides=low)
    passes = rows(out, "META", "pass")
    assert len(passes) == 2
    for r in passes:
        (said,) = [c for c in r["cautions"] if "smaller size" in c]
        assert "IV percentile 20" in said and str(gatefilter._IVP_FLOOR_DEFAULT) in said
        assert "no figure" in said and not IDS.search(said)    # no number exists, and it says so
        assert r["contracts_available"] == 1                   # so nothing is cut to an invented one
    g = rb_gate(rb, rb_build(rb, "META", overrides=low), contract=NAMED_CALL)
    assert g["presentable"] is True and any("smaller size" in c for c in g["cautions"])
    ok = rb_gate(rb, rb_build(rb, "META", overrides=READ), contract=NAMED_CALL)
    assert ok["cautions"] == [] and not any(
        "smaller size" in c for r in rows(rb_find(rb, ["META"], overrides=READ), "META", "pass")
        for c in r["cautions"])


# ---- F5. a cash figure handed in belongs to an account

def test_a_cash_figure_with_no_account_named_is_asked_about_not_tested(rb):
    b = rb_build(rb, "GOOG", CSP)
    cash = 20000.0                                             # a figure handed in, no account
    g = rb_gate(rb, b, contract=NAMED_PUT, available_cash=cash)
    assert g["verdict"] == "incomplete" and g["presentable"] is False
    (ask,) = g["ask"]
    assert ask["field"] == "cash_account" and ask["ask_her"] is True
    assert "which account" in ask["question"].lower() and f"${cash:,.0f}" in ask["question"]
    assert ask["accounts"] == ["fidelity", "robinhood"]
    assert g["buying_power"]["funded"] is None and g["buying_power"]["funded_at"] == []
    assert g["plain"][0].startswith("Not checked yet") and not IDS.search(" ".join(g["plain"]))
    assert record(rb["store"], g, made_at=AT) == []
    out = rb_find(rb, ["GOOG"], structure=CSP, available_cash=20000.0)
    (row,) = rows(out, "GOOG")
    assert row["status"] == "incomplete" and row["contract"] is None
    assert row["ask"][0]["field"] == "cash_account" and out["_chain_calls"] == []
    assert record(rb["store"], out, made_at=AT) == []
    # with the account named, that account's ruling and that account's open puts are read
    named = rb_gate(rb, rb_build(rb, "GOOG", CSP, broker="fidelity"), contract=NAMED_PUT,
                    available_cash=20000.0)
    assert named["presentable"] is True and named["account_searched"] == "fidelity"
    assert len(rows(rb_find(rb, ["GOOG"], structure=CSP, broker="fidelity",
                            available_cash=20000.0), "GOOG", "pass")) == 2


def test_with_one_account_on_file_the_cash_figure_can_only_be_that_accounts(world):
    _fact(world["mem"], "account-approvals", "fidelity: yes")  # the only account anywhere on file
    out = find(world, ["NVDA"], PUTS[:1], structure=CSP, available_cash=50000.0)
    (r,) = rows(out, "NVDA")
    assert r["status"] == "pass" and "fidelity" in r["reason"]
    assert out["by_symbol"]["NVDA"]["account_searched"] == "fidelity"


# ---- F6. a roll's new short leg is tested as a replacement, not as an add-on

def _rb_msft_call(rb, mark):
    save_position({"broker": "fidelity", "symbol": "MSFT", "instrument": "option", "quantity": 1,
                   "as_of": TODAY, "cost_basis": 300.0, "mark": float(mark),
                   "option": {"type": "call", "strike": 120.0, "expiration": E1, "side": "short"}},
                  rb["store"])
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])


def test_a_rolls_new_leg_is_gated_against_the_capacity_the_old_call_uses(rb):
    b = rb_build(rb, "MSFT", overrides=READ)                   # one lot, one call written against it
    stuck = rb_gate(rb, b, contract=ROLL_TO)
    assert stuck["presentable"] is False and "already has a call written" in stuck["presentable_reason"]
    g = rb_gate(rb, b, contract=dict(ROLL_TO, replaces=MSFT_OPEN))
    assert g["verdict"] == "trade" and g["presentable"] is True, g["presentable_reason"]
    assert g["rule_breaks"] == [] and g["contracts_available"] == 1
    rep = g["replaces"]
    assert (rep["strike"], rep["expiration"], rep["broker"], rep["contracts"]) == (120.0, E1, "fidelity", 1)
    assert g["account_searched"] == "fidelity"
    text = " ".join(g["plain"])
    assert "replacement" in text and "120 call" in text and "buy" in text and "net debit or credit" in text
    assert "not computed" in text and not IDS.search(text)
    assert g["checks"]["coverage_binding"]["add_on"] is False  # coverage does not rise
    assert "not a new ticket" in g["checks"]["pacing"]["ticket"]
    assert "roll_budget" in [x["rule"] for x in g["not_applied"]]
    # more than the count being replaced is an add-on, and is not on offer here
    two = rb_gate(rb, b, contract=dict(ROLL_TO, replaces=MSFT_OPEN, contracts=2))
    assert [x["status"] for x in two["rule_breaks"]] == ["over_contracts_available"]
    # everything else still binds the new leg
    low = rb_gate(rb, b, contract=dict(ROLL_TO, strike=95.0, replaces=MSFT_OPEN))
    assert "outside_band" in [x["status"] for x in low["rule_breaks"]]
    thin = rb_gate(rb, b, contract=dict(ROLL_TO, credit_est=0.05, replaces=MSFT_OPEN))
    assert "under_rent_floor" in [x["status"] for x in thin["rule_breaks"]]
    unread = rb_gate(rb, rb_build(rb, "MSFT"), ivp=None, contract=dict(ROLL_TO, replaces=MSFT_OPEN))
    assert unread["presentable"] is False and "IV percentile" in unread["presentable_reason"]
    ids = record(rb["store"], g, made_at=AT)
    assert ids == ["20261124-MSFT-1"]
    (p,) = ledger.read_proposals(rb["store"])
    assert "120" in p["context"]["replaces"] and "roll_budget" in p["context"]["not_applied"]


def test_a_roll_is_the_decision_on_a_call_past_her_loss_line_and_is_not_blocked_by_it(rb):
    _rb_msft_call(rb, 600.0)                                   # 2.0x its credit: past her 1.5x line
    b = rb_build(rb, "MSFT", overrides=READ)
    blocked = rb_gate(rb, b, contract=ROLL_TO)
    assert "blocked_open_loss_line" in [x["status"] for x in blocked["rule_breaks"]]
    g = rb_gate(rb, b, contract=dict(ROLL_TO, replaces=MSFT_OPEN))
    assert g["presentable"] is True, g["presentable_reason"]
    assert g["rule_breaks"] == [] and g["contracts_available"] == 1
    assert any("loss line" in p and "replace" in p for p in g["plain"])
    # the search, for the same roll
    out = rb_find(rb, ["MSFT"], chain=[K(110, E2, 0.28, price=3.0), K(109, E2, 0.30, price=3.3)],
                  overrides=READ, replaces={"MSFT": MSFT_OPEN})
    passes = rows(out, "MSFT", "pass")
    assert len(passes) == 2 and out["decisions_first"] == []
    for r in passes:
        assert r["contracts_available"] == 1 and r["new_ticket"] is False
        assert any("replacement" in c and "not computed" in c for c in r["cautions"])
        assert "roll_budget" in [x["rule"] for x in r["not_applied"]]
    assert out["by_symbol"]["MSFT"]["replaces"]["broker"] == "fidelity"
    # without it, the search still stops at the open call
    assert [r["status"] for r in rows(rb_find(rb, ["MSFT"], overrides=READ), "MSFT")] == \
        ["blocked_open_loss_line"]


def test_replaces_must_name_a_call_that_is_open(rb):
    b = rb_build(rb, "MSFT", overrides=READ)
    with pytest.raises(ValueError) as exc:
        rb_gate(rb, b, contract=dict(ROLL_TO, replaces={"strike": 125.0, "expiration": E1}))
    assert "MSFT 120 call" in str(exc.value) and E1 in str(exc.value)      # what IS open is named
    with pytest.raises(ValueError) as exc:
        rb_gate(rb, rb_build(rb, "NVDA", overrides=READ),
                contract=dict(ROLL_TO, replaces=MSFT_OPEN))
    assert "no short call is open on NVDA" in str(exc.value)
    with pytest.raises(ValueError):                            # the account named is not where it sits
        rb_gate(rb, rb_build(rb, "MSFT", broker="robinhood", overrides=READ),
                contract=dict(ROLL_TO, replaces=MSFT_OPEN))
    with pytest.raises(ValueError) as exc:
        rb_gate(rb, b, contract=dict(ROLL_TO, replaces={"strike": 120.0}))
    assert "replaces" in str(exc.value) and "expiration" in str(exc.value)
    with pytest.raises(ValueError):                            # a put replaces no call
        rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=dict(NAMED_PUT, replaces=MSFT_OPEN))
    with pytest.raises(ValueError) as exc:
        rb_find(rb, ["NVDA"], overrides=READ, replaces={"MSFT": MSFT_OPEN})
    assert "MSFT" in str(exc.value) and "not in this search" in str(exc.value)


# ---- F7. a result says which of her rules it did not apply

def _rules(result):
    return [x["rule"] for x in result["not_applied"]]


def test_every_gate_result_lists_the_rules_of_hers_it_did_not_apply(rb):
    call = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    put = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    assert call["presentable"] is True and put["presentable"] is True
    for g in (call, put):
        assert g["not_applied"] and all(set(x) == {"rule", "source", "plain", "how"}
                                        for x in g["not_applied"])
        assert all(x["rule"] and x["source"] and x["plain"] and x["how"] for x in g["not_applied"])
        last = g["plain"][-1]
        assert last.startswith("Not applied by these checks — yours to apply before calling this "
                               "cleared: ")
        assert all(x["plain"] in last for x in g["not_applied"])
        assert not IDS.search(last)
    both = {"risk_off_day", "gap_day_first_30_minutes", "auto_demotion"}
    assert both <= set(_rules(call)) and both <= set(_rules(put))
    # at her Level 3 the concentration line is Level 3's own; Level 2's semis line
    # does not bind there (tested with the level, below)
    assert {"total_put_collateral_cap", "full_size_names_and_small_sleeve",
            "sector_concentration"} <= set(_rules(put))
    assert "resting_buy_back" in _rules(call) and "resting_buy_back" not in _rules(put)
    assert "total_put_collateral_cap" not in _rules(call)
    assert "roll_budget" not in _rules(call)                   # only a replacement spends a roll
    # the table is built in one place, keyed by the kind of structure
    assert set(advise._NOT_APPLIED) == {"put", "call", "both"}
    names = {x["rule"] for rules in advise._NOT_APPLIED.values() for x in rules}
    assert set(_rules(call)) | set(_rules(put)) <= names
    sources = " ".join(x["source"] for rules in advise._NOT_APPLIED.values() for x in rules)
    assert "RISK-LEVELS" in sources and "csp-cap-structure" in sources
    # a result that is not presentable carries it too; nothing was run for an unsupported one
    unread = rb_gate(rb, rb_build(rb, "NVDA"), ivp=None, contract=NAMED_CALL)
    assert unread["presentable"] is False and unread["not_applied"]
    assert _rules(rb_gate(rb, rb_build(rb, "NVDA", "long_call"))) == ["no_check_ran_for_this_structure"]
    doc = advise.gate.__doc__
    assert "not_applied" in doc and "every check that ran" in doc


def test_an_expiry_that_spans_the_names_own_earnings_says_the_level_rule_was_not_applied(rb):
    cal = {s: "2027-02-10" for s in RB_SYMBOLS}
    cal["NVDA"] = "2026-12-22"                                  # past the entry window, before E2
    _fact(rb["mem"], "earnings-calendar",
          "\n".join(f"{s}: {d}, confirmed, issuer notice" for s, d in cal.items()))
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])
    b = rb_build(rb, "NVDA", overrides=READ)
    before = rb_gate(rb, b, contract=NAMED_CALL)                # expires before the print
    assert "earnings_within_expiry" not in _rules(before)       # tested: the date is outside it
    spans = rb_gate(rb, b, contract=dict(NAMED_CALL, expiration=E2))
    (x,) = [x for x in spans["not_applied"] if x["rule"] == "earnings_within_expiry"]
    assert "2026-12-22" in x["plain"] and "one level" in x["plain"] and "RISK-LEVELS" in x["source"]
    bare = rb_gate(rb, b)                                       # no expiry named: it cannot be told
    assert "earnings_within_expiry" in _rules(bare)
    out = rb_find(rb, ["NVDA"], chain=[K(107, E1, 0.30), K(108, E2, 0.29)], overrides=READ)
    by = {r["contract"]["expiry"]: r for r in rows(out, "NVDA", "pass")}
    assert "earnings_within_expiry" not in _rules(by[E1])
    assert "earnings_within_expiry" in _rules(by[E2])


def test_a_search_result_and_its_ledger_record_carry_what_was_not_applied(rb):
    out = rb_find(rb, ["NVDA", "META"], overrides={"NVDA": READ, "META": READ})
    assert {"resting_buy_back", "risk_off_day"} <= set(_rules(out))
    passes = rows(out, status="pass")
    assert passes and all(set(_rules(out)) - {"earnings_within_expiry"} <= set(_rules(r))
                          for r in passes)
    assert out["not_applied_plain"].startswith("Not applied by these checks")
    ids = record(rb["store"], out, made_at=AT)
    assert len(ids) == 2
    for p in ledger.read_proposals(rb["store"]):
        assert "resting_buy_back" in p["context"]["not_applied"]
        assert all(isinstance(x, str) for x in p["context"]["not_applied"])
    g = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=dict(NAMED_PUT, credit_est=1.0,
                                                             credit_basis="delayed"))
    record(rb["store"], g, made_at=AT)
    assert ledger.read_proposals(rb["store"])[-1]["context"]["not_applied"] == _rules(g)
    puts = rb_find(rb, ["GOOG"], structure=CSP)
    assert "total_put_collateral_cap" in _rules(puts) and "resting_buy_back" not in _rules(puts)
    # an unsupported search ran nothing — and says exactly that (review pass 6)
    assert _rules(rb_find(rb, ["NVDA"], structure="long_call")) == ["no_check_ran_for_this_structure"]


# ---- smaller, same pass

@pytest.mark.parametrize("value", ["70", 0.7, 0.01, 101, -1, True, float("nan"), None])
def test_an_iv_percentile_that_is_not_a_number_from_0_to_100_is_refused(rb, value):
    with pytest.raises(ValueError) as exc:
        rb_build(rb, "NVDA", overrides={"iv_percentile": value})
    assert "iv_percentile" in str(exc.value)
    if isinstance(value, float) and 0 < value < 1:
        assert "0–100" in str(exc.value)
    with pytest.raises(ValueError):
        rb_find(rb, ["NVDA"], overrides={"iv_percentile": value})


@pytest.mark.parametrize("value", ["70", 0.7, 250])
def test_a_hand_built_bundle_is_held_to_the_same_iv_percentile_range(rb, value):
    b = rb_build(rb, "NVDA")
    b["candidate"]["iv_percentile"] = value            # never went through `overrides`
    with pytest.raises(ValueError) as exc:
        rb_gate(rb, b, contract=NAMED_CALL)
    assert "iv_percentile" in str(exc.value)


@pytest.mark.parametrize("value", [0, 1, 55.5, 100])
def test_an_iv_percentile_from_0_to_100_is_accepted(rb, value):
    assert rb_build(rb, "NVDA", overrides={"iv_percentile": value})["candidate"]["iv_percentile"] == value


def test_whether_a_name_is_a_semiconductor_name_cannot_be_overridden(rb):
    for value in (True, False):
        with pytest.raises(ValueError) as exc:
            rb_build(rb, "NVDA", overrides={"is_semi": value})
        assert "is_semi" in str(exc.value) and "cluster" in str(exc.value)
    assert rb_build(rb, "NVDA")["candidate"]["is_semi"] is True       # still read from her map


def test_loss_side_review_for_reads_its_inputs_from_the_record_and_her_fact(rb):
    from datastore import load_positions
    (pos,) = [p for p in load_positions(rb["store"])
              if p["symbol"] == "MSFT" and p["instrument"] == "option"]
    res = advise.loss_side_review_for(pos, rb["store"], rb["mem"])
    assert res["reason"] is None
    assert (res["credit"], res["mark"], res["contracts"], res["trigger_multiple"]) == (3.0, 2.0, 1, 1.5)
    assert res["triggered"] is False and res["mark_multiple"] == pytest.approx(2 / 3)
    _rb_msft_call(rb, 600.0)                                   # the record on file is what is read
    assert advise.loss_side_review_for(pos, rb["store"], rb["mem"])["triggered"] is True
    # a missing input is said, and nothing is computed from a guess
    bare = dict(pos, cost_basis=None)
    Path(rb["store"], "positions").joinpath(
        "fidelity__MSFT__option__call120.0_2026-12-18_short.json").unlink()
    res = advise.loss_side_review_for(bare, rb["store"], rb["mem"])
    assert res["triggered"] is None and res["credit"] is None and "cost basis" in res["reason"]
    Path(rb["mem"], "book-risk-params.md").unlink()
    res = advise.loss_side_review_for(pos, rb["store"], rb["mem"])
    assert res["triggered"] is None and res["mark_multiple"] == pytest.approx(2 / 3)
    assert "book-risk-params" in res["reason"]
    long_leg = [p for p in load_positions(rb["store"]) if p["symbol"] == "AVGO"][0]
    assert "short" in advise.loss_side_review_for(long_leg, rb["store"], rb["mem"])["reason"]


def test_a_call_row_says_how_the_contracts_on_offer_split_between_accounts(rb):
    _also_at(rb, "tradestation", "META", 200)                  # free at two accounts now
    _fact(rb["mem"], "assignment-rulings",
          "\n".join(f"fidelity {s}: yes" for s in RB_SYMBOLS) + "\ntradestation META: yes")
    out = rb_find(rb, ["META"], overrides=READ)
    passes = rows(out, "META", "pass")
    assert passes and out["by_symbol"]["META"]["account_searched"] is None
    for r in passes:
        assert r["contracts_by_account"] == {"fidelity": 1, "tradestation": 2}
        assert r["contracts_available"] == 3
    g = out["by_symbol"]["META"]["gate"]
    assert g["contracts_by_account"] == {"fidelity": 1, "tradestation": 2}
    one = rb_find(rb, ["META"], overrides=READ, broker="fidelity")
    assert all(r["contracts_by_account"] == {"fidelity": 1} for r in rows(one, "META", "pass"))
    assert rows(rb_find(rb, ["GOOG"], structure=CSP), "GOOG", "pass")[0]["contracts_by_account"] is None


# ======================================================================
# Review pass 6 (2026-11-25, five blocking) — judged against "code enforces or
# declares every rule". Each test below was written to fail on the code the
# reviewer read.

def _find_statuses(out, sym):
    """The statuses of a name's rows, leaving out the contracts that were outside the band."""
    return sorted({r["status"] for r in rows(out, sym)} - {"outside_band"})


# ---- 1. a rule that had something to apply and could not run is not a pass

def test_a_pmcc_call_whose_breakeven_could_not_be_computed_is_not_a_pass(rb):
    # a second long call at the same account: the closed calls' results cannot be split
    # between the two by rule, so the breakeven cannot be computed
    save_position({"broker": "fidelity", "symbol": "AVGO", "instrument": "option", "quantity": 1,
                   "as_of": TODAY, "cost_basis": 4000.0, "mark": 4200.0,
                   "option": {"type": "call", "strike": 65.0, "expiration": LEAP, "side": "long"}},
                  rb["store"])
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])
    g = rb_gate(rb, rb_build(rb, "AVGO", "pmcc", overrides=READ), contract=NAMED_CALL)
    assert g["checks"]["breakeven"]["status"].startswith("not run: ")
    assert g["presentable"] is False and "breakeven" in g["presentable_reason"]
    assert g["rule_breaks"] == []                              # untested, not broken
    assert advise.record(rb["store"], g, made_at=AT) == []
    out = rb_find(rb, ["AVGO"], structure="pmcc")
    assert _find_statuses(out, "AVGO") == ["not_tested_breakeven"]
    assert "not_tested_breakeven" in advise._STATUSES
    assert advise.record(rb["store"], out, made_at=AT) == []


def test_a_ticket_cap_on_file_that_could_not_be_counted_is_not_a_pass(rb, monkeypatch):
    import readout

    def unreadable(*a, **k):
        raise OSError("trades unreadable")
    monkeypatch.setattr(readout, "load_trades", unreadable)
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert g["checks"]["pacing"]["status"].startswith("not run: ")
    assert g["presentable"] is False and "ticket" in g["presentable_reason"]
    out = rb_find(rb, ["NVDA"])
    assert _find_statuses(out, "NVDA") == ["not_tested_pacing"]
    # with no cap of hers on file there is nothing to apply, as before
    _fact(rb["mem"], "overwrite-entry-floor", "rent_floor_pct: 8.0 (pinned)")
    assert rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)["presentable"] is True


def test_a_cluster_ticket_cap_whose_cluster_map_cannot_be_read_is_not_a_pass(rb):
    _fact(rb["mem"], "overwrite-entry-floor", "rent_floor_pct: 8.0 (pinned)\n"
                                              "cluster_open_ticket_cap: 2")
    _fact(rb["mem"], "book-risk-params", "this is not a key value body")
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert g["presentable"] is False
    assert "cluster" in g["presentable_reason"] and "ticket" in g["presentable_reason"]


# ---- 2. three rules that were neither tested nor declared

def _level(rb, n):
    _fact(rb["mem"], "weekly-risk-level", "Declared.", description=f"CURRENT: Level {n}")


def test_a_declared_level_1_takes_no_new_trade(rb):
    _level(rb, 1)
    call = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    put = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    for g in (call, put):
        assert g["rule_breaks"][0]["status"] == "level_1_no_new_trades"
        assert g["presentable"] is False and "Level 1" in g["presentable_reason"]
        assert not IDS.search(" ".join(g["plain"]))
        assert advise.record(rb["store"], g, made_at=AT) == []
    bare = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ))    # no strike named: still said
    assert bare["rule_breaks"][0]["status"] == "level_1_no_new_trades"
    out = rb_find(rb, ["NVDA", "META"])
    assert _find_statuses(out, "NVDA") == ["level_1_no_new_trades"] and out["_chain_calls"] == []
    assert rb_find(rb, ["GOOG"], structure=CSP)["_chain_calls"] == []
    # her word in this conversation counts the same way
    said = rb_gate(rb, rb_build(rb, "NVDA", overrides=dict(READ, risk_level=1)), contract=NAMED_CALL)
    _level(rb, 3)
    said = rb_gate(rb, rb_build(rb, "NVDA", overrides=dict(READ, risk_level=1)), contract=NAMED_CALL)
    assert said["rule_breaks"][0]["status"] == "level_1_no_new_trades"
    # managing what is open is what Level 1 allows: a roll's new leg is not a new trade
    _level(rb, 1)
    roll = rb_gate(rb, rb_build(rb, "MSFT", overrides=READ),
                   contract=dict(ROLL_TO, replaces=MSFT_OPEN))
    assert roll["presentable"] is True, roll["presentable_reason"]
    assert any("Level 1" in p and "roll" in p for p in roll["plain"])


def test_a_put_is_not_funded_at_an_account_that_is_not_approved_for_options(rb):
    _rb_snap(rb, "robinhood", 50000, total=60000.0)             # the cash is there
    named = rb_gate(rb, rb_build(rb, "GOOG", CSP, broker="robinhood"), contract=NAMED_PUT)
    assert "not_approved_account" in [x["status"] for x in named["rule_breaks"]]
    assert named["presentable"] is False and "approv" in named["presentable_reason"]
    out = rb_find(rb, ["GOOG"], structure=CSP, broker="robinhood")
    assert _find_statuses(out, "GOOG") == ["not_approved_account"]
    # with no account named it is funded only where options are approved, and says so
    g = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    assert g["presentable"] is True and g["buying_power"]["funded_at"] == ["fidelity"]
    assert any("robinhood" in p.lower() and "approv" in p for p in g["plain"])
    out = rb_find(rb, ["GOOG"], structure=CSP)
    assert all(r["checks"]["buying_power"] == "ran" for r in rows(out, "GOOG", "pass"))
    assert all("robinhood" in " ".join(r["cautions"]).lower() for r in rows(out, "GOOG", "pass"))
    # only the unapproved account can fund it: not funded, and the reason is the approval
    _rb_snap(rb, "fidelity", 100)
    g = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    assert g["presentable"] is False and "approv" in g["presentable_reason"]
    assert _find_statuses(rb_find(rb, ["GOOG"], structure=CSP), "GOOG") == ["not_approved_account"]
    # an account she has ruled "yes" on funds it
    _fact(rb["mem"], "account-approvals", "fidelity: yes\nrobinhood: yes")
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])
    g = rb_gate(rb, rb_build(rb, "GOOG", CSP, broker="robinhood"), contract=NAMED_PUT)
    assert g["presentable"] is True, g["presentable_reason"]


def test_a_roll_declares_the_no_buy_back_on_a_panic_day_rule(rb):
    roll = rb_gate(rb, rb_build(rb, "MSFT", overrides=READ),
                   contract=dict(ROLL_TO, replaces=MSFT_OPEN))
    assert "panic_day_no_buy_back" in _rules(roll)
    new = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert "panic_day_no_buy_back" not in _rules(new)          # nothing is bought back


# ---- 3. the account value her cluster cap is measured against

def _rb_cap_basis(rb, pct, basis=None):
    _fact(rb["mem"], "book-risk-params",
          f"loss_trigger_multiple: 1.5\ncluster_shortput_cap_pct: {pct}\n"
          "cluster_ai_semis: NVDA, AMD, AVGO, MU, INTC"
          + (f"\ncap_basis: {basis}" if basis else ""))
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])


def test_the_cluster_cap_is_measured_against_the_account_her_fact_names(rb):
    import bookrisk
    assert bookrisk.parse_book_risk_params("cap_basis: Robinhood")["cap_basis"] == "robinhood"
    assert bookrisk.parse_book_risk_params("loss_trigger_multiple: 1.5")["cap_basis"] is None
    _rb_cash_limit(rb, 20000)
    _rb_snap(rb, "robinhood", 1000, total=30000.0)              # beside fidelity's 500,000
    b = rb_build(rb, "AMD", CSP)
    # 9,500 of put: 1.8% of the two together, 31.7% of the robinhood account alone
    _rb_cap_basis(rb, 25, "household")
    g = rb_gate(rb, b, contract=AMD_PUT)
    assert g["presentable"] is True and "cluster_cap_basis" not in _rules(g)
    assert g["inputs"]["account_value"]["value"] == 530000.0
    _rb_cap_basis(rb, 25, "robinhood")
    g = rb_gate(rb, b, contract=AMD_PUT)
    assert [x["status"] for x in g["rule_breaks"]] == ["over_cluster_cap"]
    assert g["inputs"]["account_value"]["value"] == 30000.0
    assert "robinhood" in g["inputs"]["account_value"]["source"]
    assert "cluster_cap_basis" not in _rules(g)
    assert set(_status_by_strike(rb_find(rb, ["AMD"], structure=CSP), "AMD").values()) == {
        "over_cluster_cap"}
    # a basis that names an account with no snapshot: on file and not applicable — untested
    _rb_cap_basis(rb, 25, "tradestation")
    g = rb_gate(rb, b, contract=AMD_PUT)
    assert g["presentable"] is False and "tradestation" in g["presentable_reason"]
    # no basis on file: the cap is unavailable and declared (its own test, below)
    _rb_cap_basis(rb, 25)
    g = rb_gate(rb, b, contract=AMD_PUT)
    assert g["presentable"] is True and "cluster_cap_basis" in _rules(g)


# ---- 4. a put roll is gated as a replacement

GOOG_OPEN = {"strike": 37.0, "expiration": E1}
GOOG_ROLL_TO = {"strike": 36.0, "expiration": E2, "delta": -0.28}


def test_a_put_rolls_new_leg_is_gated_as_a_replacement(rb):
    _rb_open_put(rb, "GOOG", 37.0, E1)                          # 3,700 of her 5,000 per-name limit
    _rb_snap(rb, "fidelity", 5000)                              # and of the 5,000 of cash there
    b = rb_build(rb, "GOOG", CSP)
    stuck = rb_gate(rb, b, contract=GOOG_ROLL_TO)               # as a NEW put it fits nowhere
    assert stuck["presentable"] is False
    g = rb_gate(rb, b, contract=dict(GOOG_ROLL_TO, replaces=GOOG_OPEN))
    assert g["presentable"] is True, g["presentable_reason"]
    rep = g["replaces"]
    assert (rep["strike"], rep["expiration"], rep["broker"], rep["contracts"]) == (37.0, E1, "fidelity", 1)
    text = " ".join(g["plain"])
    assert "replacement" in text and "37 put" in text and "not computed" in text
    assert "panic_day_no_buy_back" in _rules(g)
    # more than the count being replaced is new exposure, and is not offered as a roll
    two = rb_gate(rb, b, contract=dict(GOOG_ROLL_TO, replaces=GOOG_OPEN, contracts=2))
    assert "over_contracts_available" in [x["status"] for x in two["rule_breaks"]]
    # the bands still bind the new leg, and a put that is not open cannot be replaced
    wide = rb_gate(rb, b, contract=dict(GOOG_ROLL_TO, delta=-0.60, replaces=GOOG_OPEN))
    assert "outside_band" in [x["status"] for x in wide["rule_breaks"]]
    with pytest.raises(ValueError, match="put"):
        rb_gate(rb, b, contract=dict(GOOG_ROLL_TO, replaces={"strike": 30.0, "expiration": E1}))
    out = rb_find(rb, ["GOOG"], structure=CSP, replaces={"GOOG": GOOG_OPEN},
                  chain=[K(36, E2, -0.28, kind="put", price=0.9)])
    assert _find_statuses(out, "GOOG") == ["pass"]
    assert out["by_symbol"]["GOOG"]["replaces"]["strike"] == 37.0


# ---- 5. every declared rule says how to settle it, and nothing is ever silent

def test_every_declared_rule_says_how_to_settle_it(rb):
    call = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    put = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    roll = rb_gate(rb, rb_build(rb, "MSFT", overrides=READ),
                   contract=dict(ROLL_TO, replaces=MSFT_OPEN))
    for g in (call, put, roll):
        for x in g["not_applied"]:
            assert set(x) == {"rule", "source", "plain", "how"}, x
            assert len(x["how"]) > 30 and not IDS.search(x["how"])
    table = [x for rules in advise._NOT_APPLIED.values() for x in rules]
    assert all(x.get("how") for x in table)
    # the wording of the earnings rule is hers: one level above the TRADE's own level
    gen = next(x for x in advise._NOT_APPLIED["both"] if x["rule"] == "earnings_within_expiry")
    assert "level declared" not in gen["plain"]


def test_an_unsupported_structure_declares_that_nothing_was_applied(rb):
    g = rb_gate(rb, rb_build(rb, "NVDA", "long_call"))
    assert g["verdict"] == "unsupported" and g["presentable"] is False
    (only,) = g["not_applied"]
    assert only["rule"] == "no_check_ran_for_this_structure" and "RISK-LEVELS" in only["source"]
    assert only["how"] and g["plain"][-1].startswith("Not applied by these checks")
    out = rb_find(rb, ["NVDA"], structure="long_call")
    assert [x["rule"] for x in out["not_applied"]] == ["no_check_ran_for_this_structure"]
    assert out["not_applied_plain"]


# ---- the reviewer's second ask: the verdict on each declared rule is recorded

def test_a_proposal_is_not_recorded_until_every_declared_rule_has_a_verdict(rb):
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert g["presentable"] is True and g["not_applied"]
    none = advise.record(rb["store"], g, made_at=AT, verdicts=None)
    assert none == [] and "verdict" in none.unrecordable[0]["reason"]
    assert all(x["rule"] in none.unrecordable[0]["reason"] for x in g["not_applied"])
    holds = {x["rule"]: {"verdict": "holds", "basis": "read from her file today"}
             for x in g["not_applied"]}
    first = g["not_applied"][0]["rule"]
    with pytest.raises(ValueError, match="verdict"):
        advise.record(rb["store"], g, made_at=AT, verdicts=dict(holds, **{first: {"verdict": "fine"}}))
    with pytest.raises(ValueError, match="basis"):
        advise.record(rb["store"], g, made_at=AT,
                      verdicts=dict(holds, **{first: {"verdict": "holds", "basis": " "}}))
    broken = advise.record(rb["store"], g, made_at=AT, verdicts=dict(
        holds, **{first: {"verdict": "broken", "basis": "it is a risk-off day"}}))
    assert broken == [] and first in broken.unrecordable[0]["reason"]
    assert ledger.read_proposals(rb["store"]) == []
    ids = advise.record(rb["store"], g, made_at=AT, verdicts=dict(
        holds, **{first: {"verdict": "open", "basis": "asked her; no answer yet"}}))
    assert ids == ["20261124-NVDA-1"]
    (p,) = ledger.read_proposals(rb["store"])
    frozen = p["context"]["not_applied_verdicts"]
    assert set(frozen) == {x["rule"] for x in g["not_applied"]}
    assert frozen[first] == {"verdict": "open", "basis": "asked her; no answer yet"}
    assert advise.VERDICTS == ("holds", "broken", "open")
    # a search result is held to the same thing, for the rules on the rows frozen
    out = rb_find(rb, ["META"])
    assert advise.record(rb["store"], out, made_at="2026-11-24T16:00:00Z", verdicts=None) == []
    names = {x["rule"] for r in rows(out, "META", "pass") for x in r["not_applied"]}
    ok = advise.record(rb["store"], out, made_at="2026-11-24T16:00:00Z", verdicts={
        n: {"verdict": "holds", "basis": "checked"} for n in names})
    assert len(ok) == 1


def test_an_earnings_window_cleared_on_her_word_is_said(rb):
    g = rb_gate(rb, rb_build(rb, "TSLA", overrides=dict(READ, event_within_15d=False)),
                contract=NAMED_CALL)
    assert any("earnings window" in p.lower() and "her word" in p.lower() for p in g["plain"])


# ======================================================================
# The rule inventory (2026-11-27). After pass 6 every standing rule of hers that
# bears on a new call, put or roll was listed against the code (85 rules). The
# tests below are for the ones that were neither tested nor declared, and for
# the inputs that could go unread and still leave a result reading as passing.

def _plain_of(result, rule):
    return next(x for x in result["not_applied"] if x["rule"] == rule)["plain"]


def test_with_no_basis_on_file_her_cluster_cap_is_unavailable_and_declared(rb):
    # her own note: until the cap is re-picked for a stated basis it is reported as
    # unavailable — never as a breach and never as a pass
    _rb_cash_limit(rb, 20000)
    _fact(rb["mem"], "book-risk-params",
          "loss_trigger_multiple: 1.5\ncluster_shortput_cap_pct: 1\n"
          "cluster_ai_semis: NVDA, AMD, AVGO, MU, INTC")
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])
    g = rb_gate(rb, rb_build(rb, "AMD", CSP), contract=AMD_PUT)   # far over 1% on any basis
    assert g["rule_breaks"] == [] and g["presentable"] is True, g["presentable_reason"]
    assert g["checks"]["cluster_caps"]["status"].startswith("not run: ")
    assert "cluster_cap_basis" in _rules(g)
    assert "unavailable" in _plain_of(g, "cluster_cap_basis")
    assert any("cluster" in p.lower() and "unavailable" in p for p in g["plain"])
    out = rb_find(rb, ["AMD"], structure=CSP)
    assert set(_status_by_strike(out, "AMD").values()) == {"pass"}
    assert all("cluster_cap_basis" in _rules(r) for r in rows(out, "AMD", "pass"))
    # a figure the caller hands in is the caller's statement of the basis: tested
    held = rb_gate(rb, rb_build(rb, "AMD", CSP), contract=AMD_PUT, account_value=500000.0)
    assert [x["status"] for x in held["rule_breaks"]] == ["over_cluster_cap"]


def test_the_level_decides_which_concentration_line_is_hers(rb):
    at3 = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    assert "sector_concentration" in _rules(at3)
    assert "no_new_semis_while_a_semis_put_is_in_the_money" not in _rules(at3)   # Level 2's line only
    assert "panic_day_no_new_premium_below_level_3" not in _rules(at3)
    _level(rb, 2)
    at2 = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    assert "no_new_semis_while_a_semis_put_is_in_the_money" in _rules(at2)
    assert "sector_concentration" not in _rules(at2)
    assert "panic_day_no_new_premium_below_level_3" in _rules(at2)
    call2 = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert "panic_day_no_new_premium_below_level_3" in _rules(call2)


def test_a_put_and_a_roll_declare_the_rules_that_were_missing_for_them(rb):
    put = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    assert {"exit_rules_before_entry", "campaign_cash_first"} <= set(_rules(put))
    call = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert not {"exit_rules_before_entry", "campaign_cash_first", "roll_terms",
                "pmcc_recap_rule_as_amended"} & set(_rules(call))
    roll = rb_gate(rb, rb_build(rb, "MSFT", overrides=READ),
                   contract=dict(ROLL_TO, replaces=MSFT_OPEN))
    assert {"roll_budget", "roll_terms", "panic_day_no_buy_back"} <= set(_rules(roll))
    _rb_open_put(rb, "GOOG", 37.0, E1)
    _rb_snap(rb, "fidelity", 5000)
    put_roll = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=dict(GOOG_ROLL_TO, replaces=GOOG_OPEN))
    assert {"roll_budget", "roll_terms"} <= set(_rules(put_roll))     # her budget covers puts too
    pmcc = rb_gate(rb, rb_build(rb, "AVGO", "pmcc", overrides=READ), contract=NAMED_CALL)
    assert "pmcc_recap_rule_as_amended" in _rules(pmcc)


def test_the_facts_that_name_the_symbol_are_listed_for_her_standing_rules(rb):
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert "No fact on file names NVDA" in _plain_of(g, "standing_rules_for_this_name")
    _fact(rb["mem"], "nvda-no-calls-above-a-delta", "her cap", description="NVDA: her delta cap")
    _fact(rb["mem"], "overwrite-delta-preferences", "bands", description="per-name bands: NVDA, COHR")
    _fact(rb["mem"], "envda-thesis", "x", description="about ENVDA and NVDAX, another name")
    mem = Path(rb["mem"]) / "nvda-old-analysis.md"
    mem.write_text("---\nname: nvda-old-analysis\ndescription: NVDA read\ntype: analysis\n"
                   f"source: inferred\ncreated: {TODAY}\nupdated: {TODAY}\n---\n\nx\n")
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    said = _plain_of(g, "standing_rules_for_this_name")
    assert "nvda-no-calls-above-a-delta" in said and "overwrite-delta-preferences" in said
    assert "envda-thesis" not in said and "nvda-old-analysis" not in said
    assert "earnings-calendar" not in said          # a registry the checks read themselves
    out = rb_find(rb, ["NVDA"])
    assert all("standing_rules_for_this_name" in _rules(r) for r in rows(out, "NVDA", "pass"))


def test_a_rule_line_on_file_that_cannot_be_read_is_not_a_pass(rb):
    b = rb_build(rb, "NVDA", overrides=READ)
    # a ticket cap whose line is there and is not a number
    _fact(rb["mem"], "overwrite-entry-floor", "rent_floor_pct: 8.0 (pinned)\n"
                                              "weekly_new_ticket_cap: three\nopen_ticket_cap: 10")
    g = rb_gate(rb, b, contract=NAMED_CALL)
    assert g["presentable"] is False and "weekly_new_ticket_cap" in g["presentable_reason"]
    assert _find_statuses(rb_find(rb, ["NVDA"]), "NVDA") == ["not_tested_pacing"]
    # her rent floor: the line is there and is not a number
    _fact(rb["mem"], "overwrite-entry-floor", "rent_floor_pct: eight\nweekly_new_ticket_cap: 10")
    g = rb_gate(rb, b, contract=NAMED_CALL)
    assert g["presentable"] is False and "rent floor" in g["presentable_reason"]
    assert _find_statuses(rb_find(rb, ["NVDA"]), "NVDA") == ["not_tested_rent_floor"]
    # with no floor line at all there is nothing to apply, as before
    _fact(rb["mem"], "overwrite-entry-floor", "weekly_new_ticket_cap: 10")
    assert rb_gate(rb, b, contract=NAMED_CALL)["presentable"] is True
    # her account approvals: on file and unreadable
    _fact(rb["mem"], "account-approvals", "fidelity is approved, the others are not")
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert g["presentable"] is False and "approval" in g["presentable_reason"]
    assert _find_statuses(rb_find(rb, ["NVDA"]), "NVDA") == ["not_approved_account"]
    put = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    assert put["presentable"] is False and "approval" in put["presentable_reason"]


def test_a_name_with_no_strike_tested_is_never_presentable(rb):
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ))
    assert g["verdict"] == "trade" and g["presentable"] is False
    assert "strike" in g["presentable_reason"] and "name" in g["presentable_reason"]


def test_a_call_under_the_floor_says_her_re_write_exemption_was_not_tested(rb):
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=dict(NAMED_CALL, credit_est=0.05))
    (b,) = [x for x in g["rule_breaks"] if x["status"] == "under_rent_floor"]
    assert "re-write" in b["reason"] and "not tested" in b["reason"]


# ======================================================================
# Review pass 7 (2026-11-27, five blocking). Each test failed on the code reviewed.

def _row_rules_of(found, sym):
    return sorted({x["rule"] for r in rows(found, sym, "pass") for x in r["not_applied"]})


def test_a_searchs_verdicts_are_given_per_name_and_never_shared(rb):
    _fact(rb["mem"], "nvda-rule", "x", description="NVDA: delta cap of its own")
    _fact(rb["mem"], "meta-rule", "x", description="META: leave it idle, no calls")
    found = rb_find(rb, ["NVDA", "META"])
    hold = lambda sym, why: {r: {"verdict": "holds", "basis": why} for r in _row_rules_of(found, sym)}
    flat = advise.record(rb["store"], found, made_at=AT, verdicts=hold("NVDA", "read fact nvda-rule"))
    assert flat == [] and all("per name" in u["reason"] for u in flat.unrecordable)
    one = advise.record(rb["store"], found, made_at=AT, verdicts={"NVDA": hold("NVDA", "read nvda-rule")})
    assert one == ["20261124-NVDA-1"]                         # META has no verdicts: not recorded
    assert [u["symbol"] for u in one.unrecordable] == ["META"]
    both = advise.record(rb["store"], found, made_at="2026-11-24T16:00:00Z", verdicts={
        "nvda": hold("NVDA", "read nvda-rule"), "META": hold("META", "read meta-rule: idle")})
    frozen = {p["symbol"]: p["context"]["not_applied_verdicts"] for p in ledger.read_proposals(rb["store"])}
    assert frozen["META"]["standing_rules_for_this_name"]["basis"] == "read meta-rule: idle"
    assert frozen["NVDA"]["standing_rules_for_this_name"]["basis"] == "read nvda-rule"
    # a search of one name may be given flat, as its overrides may
    solo = rb_find(rb, ["META"])
    ok = advise.record(rb["store"], solo, made_at="2026-11-24T17:00:00Z",
                       verdicts=hold("META", "read meta-rule"))
    assert len(ok) == 1
    with pytest.raises(ValueError, match="XYZ"):
        advise.record(rb["store"], found, made_at="2026-11-24T18:00:00Z", verdicts={"XYZ": {}})


def test_a_fact_whose_line_is_keyed_by_the_symbol_is_listed_and_none_is_cut(rb):
    _fact(rb["mem"], "overwrite-delta-preferences",
          "META: a band of its own\nNVDA: shield end only - never above\nplan-nvda: not a key",
          description="per-name delta preferences for covered-call strikes: META band")
    _fact(rb["mem"], "monthly-target", "x", description="a figure net of fees, for nvdax")
    for i in range(14):
        _fact(rb["mem"], f"nvda-note-{i:02d}", "x", description="NVDA")
    _fact(rb["mem"], "nvda-zero-calls-ruling", "x", description="no covered calls on NVDA")
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    said = _plain_of(g, "standing_rules_for_this_name")
    assert "overwrite-delta-preferences" in said and "nvda-zero-calls-ruling" in said
    assert all(f"nvda-note-{i:02d}" in said for i in range(14)) and " more" not in said
    assert "monthly-target" not in said
    assert advise._facts_naming(rb["mem"], "NET") == []       # the word "net" is not the ticker
    # the entry is always there — her account's role binds even when no fact names the symbol
    other = rb_gate(rb, rb_build(rb, "META", overrides=READ), contract=NAMED_CALL)
    assert "overwrite-delta-preferences" in _plain_of(other, "standing_rules_for_this_name")
    _fact(rb["mem"], "overwrite-delta-preferences", "NVDA: shield end only", description="bands")
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])
    bare = _plain_of(rb_gate(rb, rb_build(rb, "META", overrides=READ), contract=NAMED_CALL),
                     "standing_rules_for_this_name")
    assert "No fact on file names META" in bare and "account-roles" in next(
        x["how"] for x in advise._NOT_APPLIED["both"] if x["rule"] == "standing_rules_for_this_name")


@pytest.mark.parametrize("desc", ["CURRENT: L1 for the day", "CURRENT LEVEL: 1", "CURRENT: level one"])
def test_a_risk_level_on_file_that_cannot_be_read_is_not_a_pass(rb, desc):
    _fact(rb["mem"], "weekly-risk-level", "x", description=desc)
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert g["presentable"] is False and "risk level" in g["presentable_reason"]
    assert "Level 1" in g["presentable_reason"]
    assert advise.record(rb["store"], g, made_at=AT, verdicts={
        x["rule"]: {"verdict": "holds", "basis": "read"} for x in g["not_applied"]}) == []
    assert _find_statuses(rb_find(rb, ["NVDA"]), "NVDA") == ["not_tested_risk_level"]
    # her word in this conversation settles it
    said = rb_gate(rb, rb_build(rb, "NVDA", overrides=dict(READ, risk_level=3)), contract=NAMED_CALL)
    assert said["presentable"] is True


def test_a_risk_level_that_is_not_one_of_her_five_is_refused(rb):
    for bad in (0, 6, "1", 1.5, True, None):
        with pytest.raises(ValueError, match="risk_level"):
            rb_build(rb, "NVDA", overrides=dict(READ, risk_level=bad))
    Path(rb["mem"], "weekly-risk-level.md").unlink()             # no level on file at all
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert g["presentable"] is False and "risk level" in g["presentable_reason"]
    assert "this week" not in " ".join(g["plain"])               # she is never asked weekly


def test_at_level_1_a_put_roll_that_adds_obligation_is_new_risk(rb):
    _rb_open_put(rb, "GOOG", 36.0, E1)
    _rb_snap(rb, "fidelity", 5000)
    _level(rb, 1)
    b = rb_build(rb, "GOOG", CSP)
    same = rb_gate(rb, b, contract={"strike": 36.0, "expiration": E2, "delta": -0.28,
                                    "replaces": {"strike": 36.0, "expiration": E1}})
    assert same["presentable"] is True, same["presentable_reason"]
    up = rb_gate(rb, b, contract={"strike": 37.0, "expiration": E2, "delta": -0.30,
                                  "replaces": {"strike": 36.0, "expiration": E1}})
    assert up["rule_breaks"][0]["status"] == "level_1_no_new_trades"
    assert "adds" in up["rule_breaks"][0]["reason"]


# ======================================================================
# Review pass 8 (2026-11-27, nine blocking). Each test failed on the code reviewed.

def _goog_put_open(rb, strike=36.0):
    _rb_open_put(rb, "GOOG", strike, E1)
    _rb_snap(rb, "fidelity", 5000)


def test_a_put_roll_that_adds_obligation_is_held_to_level_1_on_every_path(rb):
    _goog_put_open(rb)
    old = {"strike": 36.0, "expiration": E1}
    chain = [K(37, E2, -0.30, kind="put", price=1.0), K(36, E2, -0.28, kind="put", price=0.9),
             K(35, E2, -0.26, kind="put", price=0.8)]
    # the level cannot be read: a roll that adds nothing is managing what is open; one
    # that adds obligation would be new risk under Level 1, which was never applied
    _fact(rb["mem"], "weekly-risk-level", "x", description="CURRENT: L1 (risk-off week)")
    b = rb_build(rb, "GOOG", CSP)
    same = rb_gate(rb, b, contract={"strike": 36.0, "expiration": E2, "delta": -0.28, "replaces": old})
    assert same["presentable"] is True, same["presentable_reason"]
    up = rb_gate(rb, b, contract={"strike": 37.0, "expiration": E2, "delta": -0.30, "replaces": old})
    assert up["presentable"] is False and "risk level" in up["presentable_reason"]
    found = rb_find(rb, ["GOOG"], structure=CSP, replaces={"GOOG": old}, chain=chain)
    assert _status_by_strike(found, "GOOG") == {37.0: "not_tested_risk_level", 36.0: "pass", 35.0: "pass"}
    # Level 1 declared: the search holds each row to it, as the single check does
    _level(rb, 1)
    found = rb_find(rb, ["GOOG"], structure=CSP, replaces={"GOOG": old}, chain=chain)
    assert _status_by_strike(found, "GOOG") == {37.0: "level_1_no_new_trades", 36.0: "pass", 35.0: "pass"}
    assert all("adds" in r["reason"] for r in rows(found, "GOOG", "level_1_no_new_trades"))


def test_a_level_fact_that_states_two_levels_is_not_read_as_either(rb):
    _fact(rb["mem"], "weekly-risk-level", "current_level: 1\nher words: 'Level 1 this week'",
          description="CURRENT: Level 3. STANDING DEFAULT since 2026-11-24: Level 3 every week")
    b = rb_build(rb, "NVDA", overrides=READ)
    assert b["risk_level"] is None
    assert any("two different levels" in str(a.get("note")) for a in b["asked"])
    g = rb_gate(rb, b, contract=NAMED_CALL)
    assert g["presentable"] is False and "risk level" in g["presentable_reason"]
    _fact(rb["mem"], "weekly-risk-level", "x",
          description="CURRENT: Level 3 until Friday. CURRENT: Level 1 from Monday")
    assert rb_build(rb, "NVDA", overrides=READ)["risk_level"] is None
    # the same level said twice is one level
    _fact(rb["mem"], "weekly-risk-level", "current_level: 3", description="CURRENT: Level 3")
    assert rb_build(rb, "NVDA", overrides=READ)["risk_level"] == 3


def test_the_gap_day_rule_is_always_declared_whatever_the_clock_says(rb):
    # no clock here knows a market holiday or an early close, so nothing is settled by it
    assert not hasattr(advise, "_gap_rule_settled") and not hasattr(advise, "_now_eastern")
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert "gap_day_first_30_minutes" in _rules(g)
    how = next(x["how"] for x in g["not_applied"] if x["rule"] == "gap_day_first_30_minutes")
    assert "holiday" in how or "session" in how


def test_put_rows_of_several_names_say_they_were_tested_one_at_a_time(rb):
    _rb_cash_limit(rb, 20000)
    _rb_snap(rb, "fidelity", 12000)
    found = rb_find(rb, ["AMD", "GOOG"], structure=CSP)
    assert rows(found, "AMD", "pass") and rows(found, "GOOG", "pass")
    assert all("rows_tested_one_at_a_time" in _rules(r) for r in rows(found, status="pass"))
    assert "rows_tested_one_at_a_time" in _rules(found)
    said = next(x for x in found["not_applied"] if x["rule"] == "rows_tested_one_at_a_time")
    assert "together" in said["plain"] and "together" in said["how"]
    one = rb_find(rb, ["GOOG"], structure=CSP)
    assert all("rows_tested_one_at_a_time" not in _rules(r) for r in rows(one, "GOOG", "pass"))
    calls = rb_find(rb, ["NVDA", "META"])
    assert "rows_tested_one_at_a_time" not in _rules(calls)      # calls have the ticket room


def test_the_put_cap_entry_says_the_per_name_limit_is_a_pinned_figure(rb):
    g = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=NAMED_PUT)
    said = next(x for x in g["not_applied"] if x["rule"] == "total_put_collateral_cap")
    assert "pinned" in said["plain"] and "per-name" in said["plain"]
    assert "csp-lens-params" in said["how"] and "load_snapshots" in said["how"]


def test_a_rule_judged_broken_drops_only_the_rows_that_carry_it(rb):
    cal = "\n".join(f"{s}: 2027-02-10, confirmed, issuer notice" for s in RB_SYMBOLS if s != "NVDA")
    _fact(rb["mem"], "earnings-calendar", cal + "\nNVDA: 2026-12-22, confirmed, issuer notice")
    rb["scan"] = _rb_scan(rb["store"], rb["mem"])
    chain = [K(110, E1, 0.24, price=2.2), K(110, E2, 0.26, price=2.6)]
    found = rb_find(rb, ["NVDA"], chain=chain)
    by_exp = {r["contract"]["expiry"]: _rules(r) for r in rows(found, "NVDA", "pass")}
    assert "earnings_within_expiry" in by_exp[E2] and "earnings_within_expiry" not in by_exp[E1]
    v = {r: {"verdict": "holds", "basis": "read"} for rules_ in by_exp.values() for r in rules_}
    v["earnings_within_expiry"] = {"verdict": "broken", "basis": "the later expiry spans the date"}
    ids = advise.record(rb["store"], found, made_at=AT, verdicts=v)
    assert ids == ["20261124-NVDA-1"]
    (p,) = ledger.read_proposals(rb["store"])
    assert [r["expiry"] for r in p["rows"]] == [E1]             # the row the rule breaks is not frozen
    assert any(E2 in x for x in p["context"]["not_proposed"])
    by_row = p["context"]["not_applied_by_row"]
    assert list(by_row) == [p["rows"][0]["label"]] and "earnings_within_expiry" not in by_row[p["rows"][0]["label"]]
    assert "earnings_within_expiry" not in p["context"]["not_applied_verdicts"]
    # broken on a rule every row carries: nothing is recorded
    v["risk_off_day"] = {"verdict": "broken", "basis": "a risk-off day"}
    none = advise.record(rb["store"], found, made_at="2026-11-24T16:00:00Z", verdicts=v)
    assert none == [] and "risk_off_day" in none.unrecordable[0]["reason"]


def test_a_fact_that_mentions_the_symbol_anywhere_is_listed_in_a_second_tier(rb):
    _fact(rb["mem"], "call-delta-caps", "NVDA, AMD: never above the shield end\nMETA = shield end only",
          description="Per-name delta caps she stated for covered calls")
    _fact(rb["mem"], "ira-call-rule", "Do not write calls on NVDA in the IRA while the campaign runs",
          description="Her rule for calls in the rollover IRA")
    _fact(rb["mem"], "nvda-idle-ruling", "x", description="leave it idle")
    _fact(rb["mem"], "unrelated", "nothing about it, only nvda in lower case", description="other")
    assert advise._facts_naming(rb["mem"], "NVDA") == ["nvda-idle-ruling"]
    assert advise._facts_mentioning(rb["mem"], "NVDA") == ["call-delta-caps", "ira-call-rule"]
    assert advise._facts_mentioning(rb["mem"], "META") == ["call-delta-caps"]
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    said = _plain_of(g, "standing_rules_for_this_name")
    assert "nvda-idle-ruling" in said and "call-delta-caps" in said and "ira-call-rule" in said
    assert said.index("nvda-idle-ruling") < said.index("call-delta-caps") and "unrelated" not in said
    how = next(x["how"] for x in g["not_applied"] if x["rule"] == "standing_rules_for_this_name")
    assert "search" in how.lower()


def test_a_put_states_its_expected_move_and_collateral(rb):
    g = rb_gate(rb, rb_build(rb, "GOOG", CSP), contract=dict(NAMED_PUT, contracts=1))
    line = next(p for p in g["plain"] if "30-day" in p)
    # GOOG: spot 40, IV 0.40 -> 40 x 0.40 x sqrt(30/365) = 4.59; one sigma down = 35.41
    assert "4.59" in line and "35.41" in line and "$3,700" in line and "IV 40%" in line
    found = rb_find(rb, ["GOOG"], structure=CSP)
    assert all(any("30-day" in c for c in r["cautions"]) for r in rows(found, "GOOG", "pass"))
    call = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert not any("30-day" in p for p in call["plain"])


def test_a_call_opening_trade_with_an_unreadable_date_leaves_the_ticket_caps_untested(rb):
    _rb_ticket_caps(rb, 1, 1)
    save_trade({"broker": "fidelity", "symbol": "META", "action": "sell_to_open",
                "instrument": "option", "quantity": 1, "price": 3.0, "timestamp": "11/24/2026",
                "option": {"type": "call", "strike": 250.0, "expiration": E1, "side": "short"}},
               rb["store"])
    g = rb_gate(rb, rb_build(rb, "NVDA", overrides=READ), contract=NAMED_CALL)
    assert g["presentable"] is False and "date" in g["presentable_reason"]
    assert _find_statuses(rb_find(rb, ["NVDA"]), "NVDA") == ["not_tested_pacing"]
