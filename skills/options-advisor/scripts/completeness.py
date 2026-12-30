"""Data-completeness check — tell the user exactly what data is still needed.

When a dropped screenshot/CSV gives only partial data — e.g. a portfolio list
without per-option greeks — we don't silently proceed or guess. We report:
  - what's REQUIRED (can't store / can't advise without it), and
  - what's RECOMMENDED (greeks, IV, cost basis, marks) that makes advice sound,
and hand back a ready-to-show prompt asking for the gaps.

Pure functions, no I/O. Pairs with datastore validation (which hard-fails on
required fields) by adding the softer "please also send X" layer the user sees.
"""

REQUIRED = "required"
RECOMMENDED = "recommended"

# (dotted key, human label, tier, why it matters, applies_to)
#   applies_to: "all" | "option" | "equity"
_POSITION_SPEC = [
    ("broker",            "broker / account",         REQUIRED,    "which account this is",            "all"),
    ("symbol",            "ticker symbol",            REQUIRED,    "identifies the underlier",         "all"),
    ("instrument",        "instrument (stock/option)",REQUIRED,    "stock vs option changes the advice","all"),
    ("quantity",          "quantity (shares/contracts)",REQUIRED,  "position size",                    "all"),
    ("as_of",             "as-of date",               REQUIRED,    "how fresh the snapshot is",        "all"),
    ("cost_basis",        "cost basis / avg price",   RECOMMENDED, "P&L, breakeven, and roll math",    "all"),
    ("mark",              "current price / mark",      RECOMMENDED, "current value and moneyness",      "all"),
    ("option.type",       "option type (call/put)",   REQUIRED,    "defines the contract",             "option"),
    ("option.strike",     "strike",                   REQUIRED,    "defines the contract",             "option"),
    ("option.expiration", "expiration date",          REQUIRED,    "defines the contract",             "option"),
    ("option.side",       "side (long/short)",        REQUIRED,    "a covered call is a SHORT call",   "option"),
    ("option.delta",      "delta",                    RECOMMENDED, "core to ~30-delta targeting and assignment risk", "option"),
    ("option.iv",         "implied volatility (IV)",  RECOMMENDED, "IV regime and whether premium is rich/cheap",     "option"),
    ("option.theta",      "theta",                    RECOMMENDED, "the daily decay you're collecting", "option"),
    ("option.gamma",      "gamma",                    RECOMMENDED, "how fast delta will move",          "option"),
    ("option.vega",       "vega",                     RECOMMENDED, "sensitivity to IV changes",         "option"),
    ("option.open_interest","open interest / volume", RECOMMENDED, "liquidity — feeds the chain_liquid gate","option"),
    ("option.bid",        "bid",                      RECOMMENDED, "bid/ask spread and mid-fill quality","option"),
    ("option.ask",        "ask",                      RECOMMENDED, "bid/ask spread and mid-fill quality","option"),
]

# Trade records, with delta and IV at entry. The
# required rows mirror datastore._REQUIRED_TRADE so a report has the same
# three tiers a position report has. The three ENTRY-greeks rows are asked
# ONLY on an option fill that OPENS (see _OPEN_ACTIONS): that is the fill
# whose delta the FW-2.6 0.80–0.85 LEAP gate and FW-5.7's 0.92 line judge, and
# the IV she actually sold/bought at. A close, assignment, expiry or equity
# fill is silent — there is no entry greek to ask for. `iv_percentile` is
# deliberately absent: she cannot answer it from a fill card.
_OPEN_ACTIONS = ("sell_to_open", "buy_to_open")
_TRADE_SPEC = [
    ("broker",            "broker / account",         REQUIRED,    "which account this is",            "all"),
    ("symbol",            "ticker symbol",            REQUIRED,    "identifies the underlier",         "all"),
    ("action",            "action (sell_to_open / buy_to_close / …)", REQUIRED, "opens vs closes the leg", "all"),
    ("instrument",        "instrument (stock/option)",REQUIRED,    "stock vs option changes the advice","all"),
    ("quantity",          "quantity (shares/contracts)",REQUIRED,  "fill size",                        "all"),
    ("price",             "fill price",               REQUIRED,    "the premium / price actually paid or collected", "all"),
    ("timestamp",         "fill timestamp",           REQUIRED,    "orders the ledger",                "all"),
    ("option.type",       "option type (call/put)",   REQUIRED,    "defines the contract",             "option"),
    ("option.strike",     "strike",                   REQUIRED,    "defines the contract",             "option"),
    ("option.expiration", "expiration date",          REQUIRED,    "defines the contract",             "option"),
    ("option.side",       "side (long/short)",        REQUIRED,    "a covered call is a SHORT call",   "option"),
]
_TRADE_ENTRY_SPEC = [
    ("option.delta",         "entry delta",                     RECOMMENDED, "the delta you opened AT — a LEAP's entry delta is what the FW-2.6 0.80–0.85 gate and FW-5.7's 0.92 harvest line are judged against; a short call's anchors the ~30-delta target", "option"),
    ("option.iv",            "entry implied volatility (IV)",   RECOMMENDED, "the IV you sold or bought at — the baseline every later IV-crush / expansion readout compares to", "option"),
    ("option.greeks_source", "greeks source (broker / delayed / stated / model)", RECOMMENDED, "provenance for the two numbers above — required whenever either is stated, never guessed", "option"),
]

# Advise candidate inputs. source: "auto" = marketdata can fill it (if a key is
# available); "user" = only the user knows it. Earnings is never auto-fetched.
_CANDIDATE_SPEC = [
    ("symbol",               "ticker symbol",                  REQUIRED, "which name",                         "user"),
    ("price_regime",         "price regime",                   REQUIRED, "trend gate + strike/DTE defaults",   "auto"),
    ("iv_regime",            "IV regime",                      REQUIRED, "IV gate + sizing",                   "auto"),
    ("chain_liquid",         "options-chain liquidity",        REQUIRED, "liquidity gate",                     "auto"),
    # REQUIRED, not optional. filter.evaluate_candidate's FW-1.5
    # decline-speed gate only fires when this is supplied — deliberately, since
    # missing data is not a crash. But that makes an ABSENT value silently
    # disable the gate, and this checker used to certify such a candidate
    # COMPLETE: two names down more than 40% both read `trade` and were one
    # confirmation from being sold, each labelled `sideways` by the SMA-crossover
    # artifact. marketdata.build_market_context already returns `return_20d`, so
    # "auto" is real — the value was always available and simply never copied in.
    ("return_20d",           "trailing 20-session return",     REQUIRED, "decline-speed gate (FW-1.5) — a reading below −10% is crash speed and a hard reject for new capital, whatever the trend label says", "auto"),
    ("iv_percentile",        "IV percentile (52-wk, Barchart)",RECOMMENDED,"advisory selectivity — is premium rich vs the name's own year?","browser"),
    # REQUIRED, not optional (QF-025). `structure` selects a BRANCH in
    # two filter gates, and absent it they fail in OPPOSITE directions. FW-1.5
    # crash-speed is fail-SAFE ("unknown/absent structure -> hard reject"). The
    # G-011 IV-percentile branch is fail-OPEN: absent, it falls through to the
    # COVERED-CALL advice (size_down) rather than the CSP advice (prefer_wait).
    # Four CSP candidates were once gated with the field omitted and all
    # four reported size_down; prefer_wait was correct, and was the same verdict
    # that had parked a name the day before — so two names were recommended on a
    # milder reading than the one used to park a third, purely from a missing
    # field. Same class as `return_20d` above; unlike it, this one is "user" —
    # only she knows which structure she intends, so it can never be auto-filled.
    ("structure",            "structure (covered call / CSP / …)",REQUIRED,"selects the gate BRANCH — a CSP at low IV-percentile is 'prefer wait', a covered call is 'size down'; and FW-1.5 hard-rejects a CSP on crash speed where it only clamps a covered call", "user"),
    ("own_business_6_18mo",  "willing to own it 6–18 months?", REQUIRED, "core thesis gate",                   "user"),
    ("assignment_acceptable","is assignment an acceptable outcome?",REQUIRED,"assignment gate",                "user"),
    ("event_within_15d",     "earnings/major event within 15 days?",REQUIRED,"event gate — never assume 'no'", "user"),
]


def _get(rec, dotted):
    cur = rec
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _applies(applies_to, instrument):
    if applies_to == "all":
        return True
    if applies_to == "option":
        return instrument == "option"
    if applies_to == "equity":
        return instrument != "option"
    return True


def _scan(rec, spec, instrument):
    present, req_missing, rec_missing = [], [], []
    for key, label, tier, why, applies in spec:
        if not _applies(applies, instrument):
            continue
        item = {"field": key, "label": label, "why": why, "source": applies if applies in ("auto", "user") else None}
        val = _get(rec, key)
        if val is None or val == "":
            (req_missing if tier == REQUIRED else rec_missing).append(item)
        else:
            present.append(key)
    return present, req_missing, rec_missing


def check_sign_conventions(rec):
    """Flag stored values whose SIGN contradicts this store's conventions.

    Added after records were found carrying a positive delta on a
    PUT. Robinhood's position card reports POSITION delta (positive for a short
    put); this store's convention is the OPTION delta (negative for any put), which
    datastore / portfolio / bookrisk all assume. Transcribing the platform value
    verbatim silently inverted the sign, and a down-shock stress test then reported
    a GAIN on a short put. Missing data is loud; wrong-signed data was silent.

    Returns a list of dicts (empty = consistent). Warn-only, never raises.
    """
    out = []
    if rec.get("instrument") != "option":
        return out
    o = rec.get("option") or {}
    d = o.get("delta")
    if d is not None:
        if o.get("type") == "put" and d > 0:
            out.append({"field": "option.delta", "value": d,
                        "message": ("put delta is positive — this store uses OPTION delta "
                                    "(negative for puts), not the broker's POSITION delta. "
                                    f"Expected {-d:+.4f}.")})
        elif o.get("type") == "call" and d < 0:
            out.append({"field": "option.delta", "value": d,
                        "message": f"call delta is negative — expected {-d:+.4f}."})
    return out


def check_position(rec):
    """Completeness of one normalized position record."""
    present, req, rec_ = _scan(rec, _POSITION_SPEC, rec.get("instrument"))
    inconsistent = check_sign_conventions(rec)
    return {
        "kind": "position",
        "symbol": rec.get("symbol"),
        "present": present,
        "required_missing": req,
        "recommended_missing": rec_,
        "inconsistent": inconsistent,
        "storable": not req,            # datastore will accept it
        "complete": not req and not rec_ and not inconsistent,
    }


def check_trade(rec):
    """Completeness of one normalized trade record — same shape as check_position.

    Asks for entry `delta` / `iv` / `greeks_source` ONLY on an option fill
    whose action opens a leg (sell_to_open / buy_to_open); silent on closes,
    assignments, expiries, equity and anything else. A stated delta or IV with
    no `greeks_source` is `inconsistent` (datastore refuses it outright), and a
    put with a positive delta gets the same sign warning a position gets.
    `greeks_source == "model"` values are ESTIMATES — the rendered prompt says
    so, and a readout quoting one must carry that label.
    """
    instrument = rec.get("instrument")
    spec = list(_TRADE_SPEC)
    if instrument == "option" and rec.get("action") in _OPEN_ACTIONS:
        spec += _TRADE_ENTRY_SPEC
    present, req, rec_ = _scan(rec, spec, instrument)
    inconsistent = check_sign_conventions(rec)
    o = rec.get("option") if instrument == "option" else None
    if isinstance(o, dict) and o.get("greeks_source") is None:
        stated = [k for k in ("delta", "iv") if o.get(k) is not None]
        if stated:
            inconsistent.append({
                "field": "option.greeks_source", "value": None,
                "message": (f"option.{' and option.'.join(stated)} stated with no "
                            "greeks_source — provenance is required (broker / "
                            "delayed / stated / model); the store refuses the "
                            "record until it is named.")})
    return {
        "kind": "trade",
        "symbol": rec.get("symbol"),
        "action": rec.get("action"),
        "present": present,
        "required_missing": req,
        "recommended_missing": rec_,
        "inconsistent": inconsistent,
        "storable": not req and not any(m["field"] == "option.greeks_source"
                                        for m in inconsistent),
        "complete": not req and not rec_ and not inconsistent,
    }


def check_candidate(candidate):
    """Completeness of an advise candidate. `source` says where to get each gap:
    'auto' -> marketdata (if a key is set), 'user' -> ask the user."""
    spec = [(k, l, t, w, "all") for (k, l, t, w, _src) in _CANDIDATE_SPEC]
    present, req, rec_ = _scan(candidate, spec, instrument=None)
    # re-attach the real source for each missing item
    src = {k: s for (k, _l, _t, _w, s) in _CANDIDATE_SPEC}
    for item in req + rec_:
        item["source"] = src.get(item["field"])
    return {
        "kind": "candidate",
        "symbol": candidate.get("symbol"),
        "present": present,
        "required_missing": req,
        "recommended_missing": rec_,
        "storable": not req,
        "complete": not req and not rec_,
    }


def missing_data_prompt(report):
    """Render a report into a message to show the user. Empty string if complete.

    Renders position, candidate AND trade reports (a check that is computed but
    never rendered is the F-A5 failure). A trade prompt names the fill it is
    asking about and carries the provenance note: a `greeks_source` of `model`
    is an estimate, and any readout quoting that delta/IV labels it as one.
    """
    sym = report.get("symbol") or "this item"
    is_trade = report.get("kind") == "trade"
    if is_trade and report.get("action"):
        sym = f"{sym} {report['action']}"
    blocks = []
    req = report["required_missing"]
    rec_ = report["recommended_missing"]
    if req:
        lines = [f"I need a bit more before I can proceed on **{sym}**:"]
        for m in req:
            where = _where(m.get("source"))
            lines.append(f"  • {m['label']} — {m['why']}{where}")
        blocks.append("\n".join(lines))
    if rec_:
        if is_trade:
            lines = [f"To record the entry on **{sym}** fully, please also share "
                     "from the fill card (or say \"skip\"):"]
        else:
            lines = [f"To advise well on **{sym}**, please also share (or say \"skip\"):"]
        for m in rec_:
            where = _where(m.get("source"))
            lines.append(f"  • {m['label']} — {m['why']}{where}")
        if is_trade and any(m["field"] == "option.greeks_source" for m in rec_):
            lines.append("  _(greeks_source is one of broker / delayed / stated / "
                         "model; model = estimate — any readout quoting a "
                         "model-sourced delta or IV is labelled as an estimate.)_")
        blocks.append("\n".join(lines))

    # Sign inconsistencies were computed by check_position and then dropped here,
    # so the validator built after five wrong-signed put deltas was invisible in
    # the ONLY rendering path the docs prescribe (audit 2026-07-29, F-A5).
    # These lead, because wrong-signed data is worse than missing data: it is
    # silent, and a down-shock stress test reported a GAIN on a short put.
    bad = report.get("inconsistent") or []
    if bad:
        lines = [f"⚠️ **{sym}** — stored value(s) look wrong-signed, please confirm:"]
        for m in bad:
            lines.append(f"  • {m['field']} = {m['value']} — {m['message']}")
        blocks.insert(0, "\n".join(lines))

    return "\n\n".join(blocks)


def _where(source):
    if source == "auto":
        return "  _(I can auto-fetch this if market data is available.)_"
    if source == "browser":
        return "  _(I can scrape this from Barchart's IV-percentile field via the browser.)_"
    return ""
