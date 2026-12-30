"""The calls a prompt shows, run exactly as they are written (advise pass 4).

Each function in `advise` and `readout` has its own tests; what none of them
pinned is the CALL AS DOCUMENTED — the keyword names, the defaults, the plain
`today`-less form the skill prints. A signature drift there fails only in
front of her. This smoke test builds one synthetic store + memory + scan and
runs every documented call, in order, for a covered call and for a
cash-secured put, then checks three things across all of them:

* nothing that broke one of her rules, or was never tested against buying
  power, comes back `pass` (a row) or `presentable` (a gate result);
* nothing that is not presentable reaches the proposal ledger;
* no string meant for her — the `plain` fields, the rendered text, a row's
  `reason` — carries an internal id.

The calls take no `today=`: they read the wall clock, as the documented form
does, so every date in the fixture is set relative to today.

ALL fixtures are synthetic — invented holdings, prices, rulings and dates.
"""
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

import ingest
import ledger
import screener
from datastore import save_position, save_snapshot, save_trade

import advise
import readout

T = date.today()
TODAY = T.isoformat()
E1, E2 = (T + timedelta(days=24)).isoformat(), (T + timedelta(days=30)).isoformat()
IDS = re.compile(r"\b(QF|FW|B|G|CL|DR|RW|ST|E)-\d+|§\d")

def _verdicts(result):
    """A verdict on every rule a result declares it did not apply — what step 6 of
    the Advise workflow produces, and what `advise.record` now requires."""
    hold = {"verdict": "holds", "basis": "synthetic: read and applied"}
    if "evaluated" not in result:
        return {x["rule"]: dict(hold) for x in result.get("not_applied") or []}
    out = {}                                   # a search: per name, never shared
    for r in result["evaluated"]:
        for x in r.get("not_applied") or []:
            out.setdefault(r["symbol"], {})[x["rule"]] = dict(hold)
    return out


# the two documented structures: (symbol, structure, contract type)
CASES = [("NVDA", "covered_call", "call"), ("AMD", "cash_secured_put", "put")]
CAP_USD = 50000.0          # her per-name cash limit in the fixture's csp-lens-params


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    import marketdata

    def down(*a, **k):
        raise RuntimeError("market data is switched off in tests")
    monkeypatch.setattr(marketdata, "build_market_context", down)


def _fact(memory_dir, name, body, description="synthetic test fact"):
    memory_dir.mkdir(parents=True, exist_ok=True)
    (memory_dir / f"{name}.md").write_text(
        f"---\nname: {name}\ndescription: {description}\ntype: parameter\n"
        f"source: stated\ncreated: {TODAY}\nupdated: {TODAY}\n---\n\n{body}\n")


def _context(symbol):
    closes = [{"date": (T - timedelta(days=59 - i)).isoformat(), "close": 100.0, "volume": 1_000_000}
              for i in range(60)]
    return {"symbol": symbol, "as_of": TODAY, "spot": 100.0, "price_regime": "sideways",
            "iv_regime": "normal", "chain_liquid": True, "atm_iv": 0.40, "realized_vol": 0.30,
            "realized_vol_12m": 0.32, "return_20d": 0.02, "source": "synthetic",
            "daily_closes": closes, "bars": 60}


def K(strike, expiry, delta, price, kind):
    return {"strike": float(strike), "expiry": expiry, "type": kind, "delta": delta, "iv": 0.40,
            "price": price, "open_interest": 500}


# A call that pays under the rent floor sits beside one that clears it and one
# with no price at all; a put the account can fund sits beside one it cannot.
CHAIN = {"call": [K(107, E1, 0.30, 3.0, "call"), K(110, E1, 0.24, 0.20, "call"),
                  K(108, E2, 0.29, 3.3, "call"), K(109, E2, 0.27, None, "call")],
         "put": [K(95, E1, -0.30, 2.5, "put"), K(250, E1, -0.29, 6.0, "put"),
                 K(93, E2, -0.27, 2.6, "put")]}


@pytest.fixture
def world(tmp_path):
    store, memory = tmp_path / "store", tmp_path / "memory"
    save_position({"broker": "fidelity", "symbol": "NVDA", "instrument": "equity", "quantity": 300,
                   "as_of": TODAY}, str(store))
    save_snapshot({"broker": "fidelity", "as_of": TODAY, "total_value": 200000.0,
                   "source": "synthetic", "components": {"cash": 20000.0, "securities": 180000.0}},
                  str(store))
    _fact(memory, "earnings-calendar",       # NVDA: past the entry window, before both expiries
          f"NVDA: {(T + timedelta(days=20)).isoformat()}, confirmed, Robinhood relay\n"
          f"AMD: {(T + timedelta(days=80)).isoformat()}, confirmed, issuer notice")
    _fact(memory, "assignment-rulings",
          "fidelity NVDA: yes\nfidelity AMD: yes\nrobinhood AMD: yes")   # no robinhood snapshot
    _fact(memory, "csp-lens-params", f"own_worthy: AMD\ncap_usd: {CAP_USD:.0f}\niv_ceiling_pct: 80")
    _fact(memory, "weekly-risk-level", "Declared each week.", description="CURRENT: Level 3")
    _fact(memory, "book-risk-params", "loss_trigger_multiple: 1.5\ncluster_semis: NVDA, AMD")
    _fact(memory, "account-approvals", "fidelity: yes")
    _fact(memory, "dated-plans",
          f"amd-entry: due={(T + timedelta(days=10)).isoformat()}, action=re-read the AMD entry "
          "note, source=amd-plan")
    _fact(memory, "overwrite-entry-floor",
          "rent_floor_pct: 8.0 (pinned)\nweekly_new_ticket_cap: 3\ndaily_new_ticket_cap: 2\n"
          "open_ticket_cap: 6")
    screener.run_scan(["NVDA", "AMD"], store_dir=str(store), memory_dir=str(memory),
                      context_fn=_context, today=TODAY, news_fn=lambda *a, **k: [],
                      option_quote_fn=lambda *a, **k: None)
    return {"store": str(store), "memory": str(memory)}


_ENGINE_RECORDS = ("raw", "result", "by_account", "warnings", "exposure")
_WORDS_FOR_HER = ("plain", "reason", "detail", "question", "text", "status", "presentable_reason",
                  "cautions", "shield_note", "control_note")


def _strings(x, key=None):
    """Every plain-language string inside a nested result: the values under
    the keys that hold words for her, skipping the engine's own records."""
    if isinstance(x, str):
        if key in _WORDS_FOR_HER:
            yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            if k not in _ENGINE_RECORDS:
                yield from _strings(v, k if isinstance(v, (str, list, tuple)) else None)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _strings(v, key)


def _for_her(result):
    """The strings of a gate or find_trades result that are meant for her."""
    out = []
    if "evaluated" in result:
        for r in result["evaluated"]:
            out += [r["reason"]] + list(r.get("plain") or []) + list(r.get("cautions") or [])
            out += [a["reason"] for a in r.get("also") or []]
            out += [x["plain"] for x in r.get("not_applied") or []]        # review pass 5
        out += [_d["plain"] for _d in result.get("decisions_first") or []]
        out.append((result.get("pacing_room") or {}).get("plain") or "")
        out.append(result.get("not_applied_plain") or "")
        for info in result["by_symbol"].values():
            out += _for_her(info["gate"])
    else:
        out += list(result["plain"]) + [result.get("presentable_reason") or ""]
        out += list(result.get("cautions") or [])                          # review pass 5
        out += [x["plain"] for x in result.get("not_applied") or []]
        out += [b["reason"] for b in result.get("call_rule_breaks") or []]
        out += [q.get("detail") or "" for q in result.get("open_questions") or []]
        out += [a.get("detail") or "" for a in result.get("ask") or []]
        el = result.get("eligibility") or {}
        out += [el.get("reason") or ""] + list(el.get("cautions") or [])
    return out


def _gate_broke_or_untested(g, kind):
    """Did this gate result break a rule of hers, or leave untested a rule that
    is on file: what the readout makes available (free capacity at an approved
    account for a call, the put list for a put), the delta and days bands for a
    strike she named, buying power for a put, the rent floor for a chosen call?"""
    if g["verdict"] not in ("trade", "modify") or g["call_rule_breaks"] or g["rule_breaks"]:
        return True
    el = g["eligibility"]
    if not el or el["status"] != "ran" or el["ok"] is not True:
        return True                                   # not available in the readout, or not read
    if kind == "call" and g["contracts_available"] < 1:
        return True
    if g["contract"] and g["checks"]["band"]["status"] != "ran":
        return True                                   # a named strike the bands were not applied to
    if kind == "call" and g["checks"]["iv_percentile"]["status"] != "ran":
        return True                                   # review pass 5: the mandatory read was not done
    if kind == "put":
        if g["contract"] and g["call_rules"]["cluster_caps"]["untested"]:
            return True                               # review pass 5: her cluster cap, on file, not applied
        bp = g["buying_power"]
        return not (bp["tested"] and bp["funded"])
    rent = g["checks"]["rent_floor"]
    return bool(g["contract"]) and rent["floor"] is not None and rent["status"] != "ran"


def _row_broke_or_untested(r, floor, band=None, cap=None):
    """The same question for one search row, from the row's own evidence."""
    if r.get("contract") is None:
        return True                                   # a symbol-level row is never a pass
    c = r["contract"]
    if band is not None:                              # inside the band the search itself states
        (dlo, dhi), (tlo, thi) = band["delta"], band["dte"]
        if not (dlo <= abs(c["delta"]) <= dhi and tlo <= c["dte"] <= thi):
            return True
    if c["type"] == "put":
        if cap is not None and c["strike"] * 100 > cap:
            return True                               # over her per-name cash limit
        return r["buying_power"]["funded"] is not True
    if not r["contracts_available"] or r["contracts_available"] < 1:
        return True                                   # nothing free to write it against
    rent = r["ledger_row"]["rent_ann_pct"]
    return rent is None or rent < floor               # unpriced is untested, not cleared


@pytest.mark.parametrize("symbol,structure,kind", CASES, ids=[c[1] for c in CASES])
def test_every_documented_call_runs_and_nothing_untested_passes(world, symbol, structure, kind):
    store, memory = world["store"], world["memory"]
    said = []                                          # every string meant for her

    scan = advise.load_scan(store)
    assert scan is not None and scan["as_of"] == TODAY

    bundle = advise.build_candidate(
        symbol, structure, scan_entry=advise.scan_entry_for(scan, symbol) if scan else None,
        memory_dir=memory, store_dir=store, overrides={"iv_percentile": 30})
    assert bundle["unsupported"] is False and bundle["missing"] == [] and bundle["asked"] == []
    risk = [a for a in bundle["assumed"] if a["field"] == "risk_level"][0]
    assert risk["declared_this_week"] is True

    g = advise.gate(bundle, store_dir=store, memory_dir=memory)
    assert g["verdict"] in ("trade", "modify")
    assert g["presentable"] is False                   # no strike tested: the NAME cleared, no more
    assert "strike" in g["presentable_reason"]

    # the documented contract: a strike, an expiry, the credit a share and where that
    # credit came from (the ledger refuses a credit with no basis), the listed expiries
    best = CHAIN[kind][0]
    good = {"strike": best["strike"], "expiration": best["expiry"], "credit_est": best["price"],
            "credit_basis": "delayed", "delta": best["delta"], "listed_expirations": [E1, E2]}
    worse = CHAIN[kind][1]
    bad = {"strike": worse["strike"], "expiration": worse["expiry"], "credit_est": worse["price"],
           "credit_basis": "delayed", "delta": worse["delta"], "listed_expirations": [E1, E2]}
    g_good = advise.gate(bundle, store_dir=store, memory_dir=memory, contract=good)
    g_bad = advise.gate(bundle, store_dir=store, memory_dir=memory, contract=bad)
    # a strike named with nothing else — no delta, no IV, no credit: the bands cannot be
    # applied to it (advise-rebuild, 2026-11-24), so it is not shown as passing for either
    # structure. (Before, a put needed only its strike and read presentable.)
    g_bare = advise.gate(bundle, store_dir=store, memory_dir=memory,
                         contract={"strike": best["strike"], "expiration": best["expiry"]})
    assert g_good["presentable"] is True, g_good["presentable_reason"]
    assert g_bad["presentable"] is False and g_bad["presentable_reason"]
    assert g_bare["presentable"] is False and "no delta or IV" in " ".join(g_bare["plain"])
    gates = [g, g_good, g_bad, g_bare]
    for res in gates:
        assert res["presentable"] is not True or not _gate_broke_or_untested(res, kind)
        said += _for_her(res)

    calls = []

    def chain_for(sym):
        calls.append(sym)
        return CHAIN[kind]

    symbols = [symbol]
    result = advise.find_trades(symbols, structure, scan=scan, memory_dir=memory, store_dir=store,
                                chain_for=chain_for, overrides={"iv_percentile": 30})
    assert calls == [symbol]
    passes = [r for r in result["evaluated"] if r["status"] == "pass"]
    turned_down = [r for r in result["evaluated"] if r["contract"] and r["status"] != "pass"]
    assert passes and turned_down                      # the fixture holds both kinds
    floor = screener._rent_floor_from_memory(memory)[0]
    band = result["by_symbol"][symbol]["band"]
    for r in result["evaluated"]:
        assert r["status"] != "pass" or not _row_broke_or_untested(r, floor, band, CAP_USD), r
    assert result["pacing_room"]["plain"]
    assert result["unsupported_reason"] is None and "covered_call" in result["supported_structures"]
    if kind == "call":                                 # the count on offer is the readout's own
        assert {r["contracts_available"] for r in passes} == {3}
        assert re.search(r"NVDA\*\*: you could write up to 3 covered calls",
                         readout.render_scan(scan, memory_dir=memory, store_dir=store))
    said += _for_her(result)

    # the unsupported form of the same call: a status, never a trade
    other = advise.find_trades(symbols, "long_call", scan=scan, memory_dir=memory, store_dir=store,
                               chain_for=chain_for, overrides={"iv_percentile": 30})
    assert [r["status"] for r in other["evaluated"]] == ["unsupported"] and calls == [symbol]
    assert all(s in other["unsupported_reason"] for s in advise.SUPPORTED_STRUCTURES)
    said += _for_her(other) + [other["unsupported_reason"]]

    # the same search for ONE account (`broker=`): that account's ruling and cash only.
    # No options approval is on file for it, so a put there is not written at all
    # (review pass 6: it used to read "not tested against buying power").
    elsewhere = advise.find_trades(symbols, structure, scan=scan, memory_dir=memory,
                                   store_dir=store, chain_for=chain_for, broker="robinhood",
                                   overrides={"iv_percentile": 30})
    assert [r for r in elsewhere["evaluated"] if r["status"] == "pass"] == []
    if kind == "put":
        assert {r["status"] for r in elsewhere["evaluated"]} == {"not_approved_account"}
    said += _for_her(elsewhere)

    # ---- the ledger: only what is presentable is frozen — and only once every rule
    #      the checks declared and did not test has a verdict (review pass 6)
    none = advise.record(store, result)
    assert none == [] and "verdict" in none.unrecordable[0]["reason"]
    ids = advise.record(store, result, verdicts=_verdicts(result))
    assert len(ids) == 1
    for res in [g, g_bad, other, elsewhere] + ([g_bare] if kind == "call" else []):
        assert advise.record(store, res, verdicts=_verdicts(res)) == []
    assert len(advise.record(store, g_good, verdicts=_verdicts(g_good))) == 1
    frozen = [p for p in ledger.read_proposals(store)]
    assert [p["kind"] for p in frozen] == ["proposal", "proposal"]
    ok_labels = {r["ledger_row"]["label"] for r in passes}
    assert {row["label"] for row in frozen[0]["rows"]} == ok_labels
    bad_label = f"{symbol} {bad['expiration']} {bad['strike']:g}{'C' if kind == 'call' else 'P'}"
    assert all(bad_label != row["label"] for p in frozen for row in p["rows"])
    assert ledger.verify_chain(store) == []

    # ---- the readouts
    for text in (readout.render_scan(scan, memory_dir=memory, store_dir=store),
                 readout.render_scan(scan, memory_dir=memory, store_dir=store, detail=True)):
        assert "## Health" in text and "could not be rendered" not in text
        said.append(text)

    records = [
        {"record_type": "trade", "broker": "fidelity", "symbol": "NVDA", "action": "sell_to_open",
         "instrument": "option", "quantity": 1, "price": 3.0, "timestamp": TODAY,
         "option": {"type": "call", "strike": 107.0, "expiration": E1, "side": "short"}},
        {"record_type": "position", "broker": "fidelity", "symbol": "NVDA", "instrument": "option",
         "quantity": 1, "as_of": TODAY, "cost_basis": 300.0, "mark": 320.0,
         "option": {"type": "call", "strike": 107.0, "expiration": E1, "side": "short"}}]
    after = readout.render_after_ingest(store, memory, ingest.apply_ingest(records, store_dir=store))
    assert after.startswith("On file now: ") and "unavailable" not in after
    said.append(after)

    # the pre-flight: the four checks, led by the decision items (advise-rebuild, 2026-11-24)
    pre = readout.advise_preflight(store, memory)
    assert pre["failed"] == [] and len(pre["ran"]) == 5 and pre["ran"][0] == "readout.decision_items"
    items = readout.decision_items(scan, memory, store)
    assert pre["text"].startswith(items) and items.startswith("## Needs a decision today\n")
    said += [pre["text"], items]

    # the open call just ingested sits under NVDA's broker-sourced date: the readout says so
    again = readout.render_scan(scan, memory_dir=memory, store_dir=store)
    assert re.search(r"earnings date for NVDA on .* came from a broker, not the company", again)
    said.append(again)

    for s in said:
        assert not IDS.search(s), s


def test_the_strings_a_result_carries_hold_no_internal_id_anywhere(world):
    """A wider net than the fields above: every plain-language string anywhere
    in a search result, a check's status included (the engine's untouched
    text lives under `raw` and each check's `result`, which are for the
    record, not for her)."""
    store, memory = world["store"], world["memory"]
    scan = advise.load_scan(store)
    for symbol, structure, kind in CASES:
        result = advise.find_trades([symbol], structure, scan=scan, memory_dir=memory,
                                    store_dir=store, chain_for=lambda s: CHAIN[kind],
                                    overrides={"iv_percentile": 30})
        found = list(_strings(result))
        assert len(found) > 20
        for s in found:
            assert not IDS.search(s), s


# ------------------------------------------- advise-rebuild (2026-11-24)
#
# The same property — nothing untested or rule-breaking is presentable or
# recorded — over the cases three reviews reproduced: each one read `pass` /
# `presentable` and was frozen as a proposal while the readout, on the same
# scan and store, showed it as unavailable. Each case runs the documented
# calls as written (no `today=`) on the fixture above with ONE thing changed.

def _rescan(world):
    screener.run_scan(["NVDA", "AMD"], store_dir=world["store"], memory_dir=world["memory"],
                      context_fn=_context, today=TODAY, news_fn=lambda *a, **k: [],
                      option_quote_fn=lambda *a, **k: None)


def _write_every_lot(world):
    """Three short calls against her three NVDA lots: nothing is left to cover."""
    save_position({"broker": "fidelity", "symbol": "NVDA", "instrument": "option", "quantity": 3,
                   "as_of": TODAY, "cost_basis": 900.0, "mark": 600.0,
                   "option": {"type": "call", "strike": 120.0, "expiration": E2, "side": "short"}},
                  world["store"])


def _no_approval_where_it_is_held(world):
    _fact(Path(world["memory"]), "account-approvals", "robinhood: yes")     # fidelity: no line


def _cash_limit(world):
    _fact(Path(world["memory"]), "csp-lens-params", "own_worthy: AMD\ncap_usd: 5000\niv_ceiling_pct: 80")


def _iv_ceiling(world):
    _fact(Path(world["memory"]), "csp-lens-params", "own_worthy: AMD\ncap_usd: 50000\niv_ceiling_pct: 30")


SOON, FAR = (T + timedelta(days=5)).isoformat(), (T + timedelta(days=300)).isoformat()
# (id, symbol, structure, kind, what changes, the named contract's changes, the search's statuses)
NEW_CASES = [
    ("1a not held at all", "AMD", "covered_call", "call", None, {}, {"no_capacity"}),
    ("1b every lot already written", "NVDA", "covered_call", "call", _write_every_lot, {},
     {"no_capacity"}),
    ("1c held only where no approval is on file", "NVDA", "covered_call", "call",
     _no_approval_where_it_is_held, {}, {"not_approved_account"}),
    ("2 named strike outside the delta band", "NVDA", "covered_call", "call", None,
     {"delta": 0.45}, None),
    ("2 named strike outside the days band", "NVDA", "covered_call", "call", None,
     {"expiration": SOON}, None),
    ("2 named strike below the share price", "NVDA", "covered_call", "call", None,
     {"strike": 90.0}, None),
    ("2 named strike far out at a high delta", "NVDA", "covered_call", "call", None,
     {"expiration": FAR, "delta": 0.60, "credit_est": 12.0}, None),      # clears the rent floor
    ("3 put over her per-name cash limit", "AMD", "cash_secured_put", "put", _cash_limit, {},
     {"over_name_cap"}),
    ("3 put on a name over her IV ceiling", "AMD", "cash_secured_put", "put", _iv_ceiling, {},
     {"over_iv_ceiling"}),
]


@pytest.mark.parametrize("case", NEW_CASES, ids=[c[0] for c in NEW_CASES])
def test_what_the_readout_does_not_make_available_is_never_presentable_or_recorded(world, case):
    _name, symbol, structure, kind, change, named, statuses = case
    store, memory = world["store"], world["memory"]
    if change:
        change(world)
        _rescan(world)                                 # the morning's scan, over the changed book
    scan = advise.load_scan(store)
    bundle = advise.build_candidate(symbol, structure,
                                    scan_entry=advise.scan_entry_for(scan, symbol) if scan else None,
                                    memory_dir=memory, store_dir=store)
    assert bundle["missing"] == [] and bundle["asked"] == []

    # ---- a strike she names
    best = CHAIN[kind][0]
    contract = dict({"strike": best["strike"], "expiration": best["expiry"],
                     "credit_est": best["price"], "credit_basis": "delayed", "delta": best["delta"],
                     "listed_expirations": [E1, E2]}, **named)
    g = advise.gate(bundle, store_dir=store, memory_dir=memory, contract=contract)
    assert g["verdict"] in ("trade", "modify")         # the NAME clears its checks ...
    assert g["presentable"] is False and g["presentable_reason"]      # ... and this is no trade
    assert _gate_broke_or_untested(g, kind)
    if statuses is None:
        assert [b["status"] for b in g["rule_breaks"]] == ["outside_band"]

    # ---- the search
    result = advise.find_trades([symbol], structure, scan=scan, memory_dir=memory, store_dir=store,
                                chain_for=lambda s: CHAIN[kind])
    floor = screener._rent_floor_from_memory(memory)[0]
    band = result["by_symbol"][symbol]["band"]
    for r in result["evaluated"]:
        assert r["status"] != "pass" or not _row_broke_or_untested(r, floor, band, None), r
    if statuses is not None:
        assert {r["status"] for r in result["evaluated"]} == statuses
        # ... and the readout, on the same scan and store, does not list it as available
        text = readout.render_scan(scan, memory_dir=memory, store_dir=store)
        available = text.split("## Available today")[1].split("\n## ")[0]
        part = (available.split("**Cash-secured puts that fit**")[1 if kind == "put" else 0]
                .split("**Long-dated call entries**")[0])
        assert f"**{symbol}**" not in part
        assert advise.record(store, result) == []
    else:
        # the search never offers the strike she named: no row at that strike and expiry passes
        assert not [r for r in result["evaluated"] if r["status"] == "pass"
                    and (r["contract"]["strike"], r["contract"]["expiry"])
                    == (contract["strike"], contract["expiration"])
                    and abs(r["contract"]["delta"]) == abs(contract["delta"])]

    # ---- the ledger: nothing that is not presentable is frozen
    assert advise.record(store, g) == []
    assert ledger.read_proposals(store) == []
    for s in _for_her(g) + _for_her(result):
        assert not IDS.search(s), s


def test_the_review_pass_4_call_forms_run_as_documented(world):
    """The call forms review pass 4 (2026-11-25) added, as a prompt shows them (no `today=`):
    a count on a named strike, the peer-earnings line, and her coverage-binding override."""
    store, memory = world["store"], world["memory"]
    scan = advise.load_scan(store)
    said = []

    def bundle(symbol, structure, **overrides):
        return advise.build_candidate(symbol, structure, scan_entry=advise.scan_entry_for(scan, symbol),
                                      memory_dir=memory, store_dir=store,
                                      overrides=dict({"iv_percentile": 30}, **overrides))

    # ---- a call: the count she names is the count tested
    best = CHAIN["call"][0]
    named = {"strike": best["strike"], "expiration": best["expiry"], "credit_est": best["price"],
             "credit_basis": "delayed", "delta": best["delta"], "listed_expirations": [E1, E2]}
    call = bundle("NVDA", "covered_call")
    one = advise.gate(call, store_dir=store, memory_dir=memory, contract=named)
    assert one["presentable"] is True, one["presentable_reason"]
    assert (one["contracts"], one["contracts_defaulted"]) == (1, True)
    free = one["contracts_available"]
    most = advise.gate(call, store_dir=store, memory_dir=memory, contract=dict(named, contracts=free))
    over = advise.gate(call, store_dir=store, memory_dir=memory,
                       contract=dict(named, contracts=free + 1))
    assert most["presentable"] is True and most["contracts_defaulted"] is False
    assert over["presentable"] is False
    assert [b["status"] for b in over["rule_breaks"]] == ["over_contracts_available"]
    assert advise.record(store, over) == []
    # the cluster peers' earnings line is on the named strike, and never silently empty
    assert one["peer_prints"] == [] and one["peer_prints_plain"] in one["plain"]
    assert one["peer_prints_plain"].startswith("Peer earnings")

    # ---- a put: cash and her limit are tested for every contract asked for
    pbest = CHAIN["put"][0]
    pnamed = {"strike": pbest["strike"], "expiration": pbest["expiry"], "delta": pbest["delta"]}
    put = bundle("AMD", "cash_secured_put")
    two = advise.gate(put, store_dir=store, memory_dir=memory, contract=dict(pnamed, contracts=2))
    three = advise.gate(put, store_dir=store, memory_dir=memory, contract=dict(pnamed, contracts=3))
    assert two["presentable"] is True, two["presentable_reason"]
    assert three["presentable"] is False and three["buying_power"]["funded"] is False
    assert advise.record(store, three) == []
    with pytest.raises(ValueError):
        advise.gate(put, store_dir=store, memory_dir=memory, contract=dict(pnamed, contracts=0))

    # ---- an add-on: a ticket open on the name binds coverage while the reading is under its floor
    save_position({"broker": "fidelity", "symbol": "NVDA", "instrument": "option", "quantity": 1,
                   "as_of": TODAY, "cost_basis": 300.0, "mark": 200.0,
                   "option": {"type": "call", "strike": 120.0, "expiration": E2, "side": "short"}},
                  store)
    _rescan(world)
    scan = advise.load_scan(store)
    bound = advise.find_trades(["NVDA"], "covered_call", scan=scan, memory_dir=memory,
                               store_dir=store, chain_for=lambda s: CHAIN["call"],
                               overrides={"iv_percentile": 30})
    in_band = [r for r in bound["evaluated"] if r["contract"] and r["status"] != "outside_band"]
    assert in_band and {r["status"] for r in in_band} == {"coverage_bound"}
    assert advise.record(store, bound) == []
    hers = advise.find_trades(["NVDA"], "covered_call", scan=scan, memory_dir=memory,
                              store_dir=store, chain_for=lambda s: CHAIN["call"],
                              overrides={"NVDA": {"iv_percentile": 30,
                                                  "coverage_bound_override": True}})
    passes = [r for r in hers["evaluated"] if r["status"] == "pass"]
    assert passes and all(any("overridden" in c for c in r["cautions"]) for r in passes)
    floor = screener._rent_floor_from_memory(memory)[0]
    for r in passes:                                   # her word lifts that one rule and no other
        assert not _row_broke_or_untested(r, floor, hers["by_symbol"]["NVDA"]["band"], CAP_USD), r

    for res in (one, most, over, two, three):
        said += _for_her(res) + [res["peer_prints_plain"] or ""]
    for res in (bound, hers):
        said += _for_her(res) + [r.get("peer_prints_plain") or "" for r in res["evaluated"]]
    for s in said:
        assert not IDS.search(s), s
    assert ledger.read_proposals(store) == [] and ledger.verify_chain(store) == []


def test_the_review_pass_5_call_forms_run_as_documented(world):
    """The call forms review pass 5 (2026-11-25) added, as a prompt shows them (no `today=`):
    the IV percentile read first, what was not applied, a roll's new leg (`replaces`), a cash
    figure that belongs to an account (`broker=`, `cash_basis=`), and the loss-side review."""
    store, memory = world["store"], world["memory"]
    scan = advise.load_scan(store)
    said = []

    def bundle(symbol, structure, broker=None, **overrides):
        return advise.build_candidate(symbol, structure, scan_entry=advise.scan_entry_for(scan, symbol),
                                      memory_dir=memory, store_dir=store, broker=broker,
                                      overrides=overrides or None)

    def gate(b, **kw):
        return advise.gate(b, store_dir=store, memory_dir=memory, **kw)

    def find(symbols, structure, kind, **kw):
        return advise.find_trades(symbols, structure, scan=scan, memory_dir=memory, store_dir=store,
                                  chain_for=lambda s: CHAIN[kind], **kw)

    best = CHAIN["call"][0]
    named = {"strike": best["strike"], "expiration": best["expiry"], "credit_est": best["price"],
             "credit_basis": "delayed", "delta": best["delta"], "listed_expirations": [E1, E2]}

    # ---- a call is not offered until its IV percentile has been read
    unread = gate(bundle("NVDA", "covered_call"), contract=named)
    assert unread["verdict"] == "trade" and unread["presentable"] is False
    assert unread["rule_breaks"] == [] and "IV percentile" in unread["presentable_reason"]
    assert unread["checks"]["iv_percentile"]["status"].startswith("not run: ")
    search = find(["NVDA"], "covered_call", "call")
    in_band = [r for r in search["evaluated"] if r["contract"] and r["status"] != "outside_band"]
    assert in_band and {r["status"] for r in in_band} == {"not_tested_iv_percentile"}
    assert advise.record(store, unread) == [] and advise.record(store, search) == []
    for bad in ({"iv_percentile": "70"}, {"iv_percentile": 0.7}, {"is_semi": True}):
        with pytest.raises(ValueError):
            bundle("NVDA", "covered_call", **bad)

    # ---- read: presentable — and the result says which of her rules it did not apply
    read = bundle("NVDA", "covered_call", iv_percentile=70)
    ok = gate(read, contract=named)
    assert ok["presentable"] is True, ok["presentable_reason"]
    assert not _gate_broke_or_untested(ok, "call")
    rules = [x["rule"] for x in ok["not_applied"]]
    assert "resting_buy_back" in rules and "roll_budget" not in rules
    assert "earnings_within_expiry" in rules           # NVDA's own date falls inside this expiry
    assert ok["plain"][-1].startswith("Not applied by these checks")
    assert ok["contracts_by_account"] == {"fidelity": ok["contracts_available"]}
    assert len(advise.record(store, ok, verdicts=_verdicts(ok))) == 1
    assert ledger.read_proposals(store)[-1]["context"]["not_applied"] == rules
    assert set(ledger.read_proposals(store)[-1]["context"]["not_applied_verdicts"]) == set(rules)

    # ---- a roll's new short leg: every lot is written, and the new leg replaces that call
    _write_every_lot(world)
    _rescan(world)
    scan = advise.load_scan(store)
    read = bundle("NVDA", "covered_call", iv_percentile=70)
    open_call = {"strike": 120.0, "expiration": E2}
    stuck = gate(read, contract=named)
    assert stuck["presentable"] is False               # nothing free: it is not an add-on either
    roll = gate(read, contract=dict(named, contracts=3, replaces=open_call))
    assert roll["presentable"] is True, roll["presentable_reason"]
    assert (roll["replaces"]["contracts"], roll["contracts_available"]) == (3, 3)
    assert "roll_budget" in [x["rule"] for x in roll["not_applied"]]
    assert any("net debit or credit" in p and "not computed" in p for p in roll["plain"])
    over = gate(read, contract=dict(named, contracts=4, replaces=open_call))
    assert [b["status"] for b in over["rule_breaks"]] == ["over_contracts_available"]
    with pytest.raises(ValueError):                    # it must name a call that is open
        gate(read, contract=dict(named, replaces={"strike": 125.0, "expiration": E2}))
    rolled = find(["NVDA"], "covered_call", "call", overrides={"iv_percentile": 70},
                  replaces={"NVDA": open_call})
    passes = [r for r in rolled["evaluated"] if r["status"] == "pass"]
    assert passes and all(r["new_ticket"] is False and r["contracts_available"] == 3 for r in passes)
    assert "roll_budget" in [x["rule"] for x in rolled["not_applied"]]
    floor = screener._rent_floor_from_memory(memory)[0]
    for r in passes:                                   # a replacement lifts capacity and nothing else
        assert not _row_broke_or_untested(r, floor, rolled["by_symbol"]["NVDA"]["band"], CAP_USD), r

    # the loss-side review of that open call, with its inputs read from the record and her fact
    from datastore import load_positions
    (call,) = [p for p in load_positions(store) if p["symbol"] == "NVDA" and p["instrument"] == "option"]
    review = advise.loss_side_review_for(call, store, memory)
    assert review["reason"] is None and review["triggered"] is False and review["contracts"] == 3

    # ---- a put: a cash figure handed in belongs to an account
    pbest = CHAIN["put"][0]
    pnamed = {"strike": pbest["strike"], "expiration": pbest["expiry"], "delta": pbest["delta"]}
    asked = gate(bundle("AMD", "cash_secured_put"), contract=pnamed, available_cash=15000.0)
    assert asked["verdict"] == "incomplete" and asked["presentable"] is False
    assert [a["field"] for a in asked["ask"]] == ["cash_account"]
    at = bundle("AMD", "cash_secured_put", broker="fidelity")
    funded = gate(at, contract=pnamed, available_cash=15000.0)
    assert funded["presentable"] is True, funded["presentable_reason"]
    assert "total_put_collateral_cap" in [x["rule"] for x in funded["not_applied"]]
    # a put already open at the account comes out of that cash first — unless the caller
    # says the figure is the broker's buying power, already net of it
    save_position({"broker": "fidelity", "symbol": "AMD", "instrument": "option", "quantity": 1,
                   "as_of": TODAY, "option": {"type": "put", "strike": 90.0, "expiration": E2,
                                              "side": "short"}}, store)
    short = gate(at, contract=pnamed, available_cash=15000.0)
    assert short["presentable"] is False and short["buying_power"]["funded"] is False
    net = gate(at, contract=pnamed, available_cash=15000.0, cash_basis="buying_power")
    assert net["presentable"] is True, net["presentable_reason"]
    puts = find(["AMD"], "cash_secured_put", "put", broker="fidelity", available_cash=15000.0)
    assert {r["status"] for r in puts["evaluated"]} == {"over_buying_power"}
    assert all("already open" in r["reason"] for r in puts["evaluated"])
    nobody = find(["AMD"], "cash_secured_put", "put", available_cash=15000.0)
    assert [r["status"] for r in nobody["evaluated"]] == ["incomplete"]

    for res in (unread, ok, stuck, roll, over, asked, funded, short, net):
        said += _for_her(res)
    for res in (search, rolled, puts, nobody):
        said += _for_her(res)
    for s in said:
        assert not IDS.search(s), s
    assert ledger.verify_chain(store) == []


def test_the_position_ruling_calls_run_as_documented(world):
    """"Should I close this?" — the three calls that path uses, as a prompt shows them."""
    store, memory = world["store"], world["memory"]
    save_position({"broker": "fidelity", "symbol": "AMD", "instrument": "option", "quantity": 1,
                   "as_of": TODAY, "cost_basis": 2500.0, "mark": 3000.0,
                   "option": {"type": "call", "strike": 80.0, "side": "long",
                              "expiration": (T + timedelta(days=400)).isoformat()}}, store)
    from datastore import load_positions
    (position,) = [p for p in load_positions(store) if p["symbol"] == "AMD"]
    scan = advise.load_scan(store)
    spot = advise.scan_entry_for(scan, "AMD")["spot"]

    split = advise.long_call_premium_split(position, spot, 0.04)
    assert split["reason"] is None and split["mark_per_share"] == 30.0
    assert split["intrinsic"] + split["interest_carry"] + split["volatility_premium"] == pytest.approx(30.0)
    assert advise.long_call_premium_split(position, spot, None)["volatility_premium"] is None

    pid = advise.record_ruling(store, "AMD", "hold", ref_price=spot,
                               review_date=(T + timedelta(days=30)).isoformat(), structure="pmcc")
    assert ledger.status_of(store, pid) == "unresolved"
    assert advise.resolve(store, "AMD", "followed", label="hold") == pid
    assert ledger.status_of(store, pid) == "followed" and advise.resolve(store, "AMD", "declined") is None
    assert ledger.verify_chain(store) == []

    items = readout.decision_items(scan, memory, store)
    assert items.startswith("## Needs a decision today\n")
    for s in (split["plain"], items):
        assert not IDS.search(s), s
