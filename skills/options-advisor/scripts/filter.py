"""Pre-trade decision-tree filter.

Encodes the pre-trade gatekeeping tree from the research framework
(reference/FRAMEWORK.md). Pure function, no I/O.

A candidate is a dict with keys:
    own_business_6_18mo: bool   -- durable thesis to own the underlier 6-18mo
    event_within_15d:    bool | None -- own/peer earnings or major event within 15 days;
                         None = date UNCONFIRMED -> reject (FW-1.2 never assumes 'no', QF-062)
    event_vol_sale:      bool   -- the trade is explicitly an event-volatility sale
    chain_liquid:        bool   -- options chain liquid enough to enter/exit near mid
    iv_regime:           "low" | "normal" | "high"   (vs the stock's own history)
    price_regime:        "strong_uptrend" | "uptrend" | "sideways" | "downtrend"
                         (canonical vocabulary, shared with regime.recommend)
    return_20d:          float (optional) -- trailing 20-session return (decimal).
                         CL-10 decline-speed gate (FW-1.5), REGIME-INDEPENDENT:
                         whenever it is supplied, < -10% over 20d is crash-speed,
                         whatever `price_regime` says. Absent, the speed gate
                         cannot fire (missing data is not a crash) -- except in a
                         "downtrend", which blanket-rejects.
                         The crash-speed ACTION is STRUCTURE-AWARE
                         (FW-1.5): a structure committing new capital (CSP) is
                         hard-rejected; a covered call on stock ALREADY HELD is
                         instead clamped to a defensive partial-only write when
                         VRP is positive (iv_regime "high"), and rejected when it
                         is not. Unknown/absent structure -> hard reject.
    assignment_acceptable: bool
    iv_percentile:       float 0-100 (optional)  -- 52-wk IV percentile, scraped
                         from Barchart (G-011). Advisory selectivity signal.
    iv_rank:             float 0-100 (optional)  -- 52-wk IV rank; used only as a
                         spike cross-check against iv_percentile.
    is_semi:             bool (optional)  -- raises the IV-percentile floor to the
                         more-selective semis default.
    structure:           "covered_call" | "cc" | "cash_secured_put" | ... (optional)
                         -- shapes the low-IV advice (CSP: wait; CC: size down)
                         and the crash-speed action (FW-1.5, above). Matched on
                         explicit alias sets (_CSP_ALIASES / _COVERED_CALL_ALIASES),
                         never a substring: an unrecognised or missing structure
                         earns neither the CSP waiver nor the covered-call
                         carve-out (a put credit spread or long put is not a CSP).

`iv_percentile_floor` (kwarg, optional): override the default floor (memory-tunable).

Returns a verdict dict:
    decision:    "trade" | "modify" | "reject"
    reasons:     list[str]
    adjustments: dict   (populated for "modify")
"""


# Canonical regime vocabulary, shared with regime.py.
PRICE_REGIMES = ("strong_uptrend", "uptrend", "sideways", "downtrend")
IV_REGIMES = ("low", "normal", "high")

# G-011 (CL-4): IV-percentile selectivity signal, scraped on-demand from Barchart.
# ADVISORY ONLY — these floors never reject; they flag thin premium and adjust
# sizing. Defaults are index-derived practitioner heuristics (LOW confidence), not
# single-stock-semis backtests, which is exactly why this is advisory + tunable.
_IVP_FLOOR_DEFAULT = 50   # FW-1.4 (G-011): general names
_IVP_FLOOR_SEMIS = 66     # FW-1.4 (G-011): semis - more selective (no single-name validation)
# IV Rank is range-based off two 52-wk extremes, so a single post-earnings IV spike
# distorts it for ~12 months. A wide IVP-vs-IVR gap means the read is spike-corrupted.
_IVP_IVR_DIVERGENCE = 30  # FW-1.4 (G-011): percentile points

# FW-1.2: the own/peer-earnings event window, in days. The gate itself reads the
# pre-computed `event_within_15d` boolean (the 15 was only ever encoded in that
# field name and this file's prose), so this constant changes NO gate math — it
# names the single source of truth so consumers (screener FW-7.11 event-window
# wiring, B-020) reference it instead of re-declaring a second 15 that could
# drift from the gate it mirrors (same posture as _CRASH_SPEED_20D below).
_EVENT_WINDOW_DAYS = 15  # FW-1.2

# CL-10 / G-010: decline-speed gate. A decline faster than this over 20 days is
# crash-speed -> reject outright, regardless of the trend label (FW-1.5). Inside a
# confirmed downtrend, a slower decline WITH positive VRP (high IV) is allowed as a
# partial-only defensive write rather than a blanket reject.
_CRASH_SPEED_20D = -0.10  # FW-1.5 (CL-10/G-010): crash-speed reject
_DOWNTREND_PARTIAL_COVERAGE_MAX = 0.4  # FW-1.5: slow-decline defensive partial
_DOWNTREND_PARTIAL_DELTA_MAX = 0.20  # FW-1.5


# Structure aliases, compared after lower-casing and folding "-" / " " to "_".
# A structure in NEITHER set is "unrecognised": it gets no CSP waiver and no
# covered-call carve-out (the fail-safe side of both).
# "buy-write" is deliberately in neither: it BUYS the stock, and the FW-1.5
# carve-out is for stock already held — whether a buy-write should share it is
# an open decision, pinned by test until she rules.
_CSP_ALIASES = frozenset({"cash_secured_put", "cashsecuredput", "csp", "short_put"})
_COVERED_CALL_ALIASES = frozenset({"covered_call", "coveredcall", "cc"})


def evaluate_candidate(candidate, iv_percentile_floor=None):
    if candidate["price_regime"] not in PRICE_REGIMES:
        raise ValueError(f"unknown price_regime: {candidate['price_regime']!r}")
    if candidate["iv_regime"] not in IV_REGIMES:
        raise ValueError(f"unknown iv_regime: {candidate['iv_regime']!r}")

    structure = (candidate.get("structure") or "").lower().replace("-", "_").replace(" ", "_")
    # Both branches match an EXPLICIT alias set, never a substring. `"put" in
    # structure` used to read a put credit spread, a long put and a protective
    # put as cash-secured puts (audit 2026-11-24), handing each the CSP-only
    # own-the-business waiver and the CSP "prefer wait" advice.
    is_csp = structure in _CSP_ALIASES
    # FW-1.5 structure split. Matched against an explicit alias
    # list rather than a substring test so that (a) a missing or unrecognised
    # structure falls through to the hard reject - absent data is not an exemption -
    # and (b) a PMCC, whose short call is written against a LEAP rather than against
    # stock already held, is NOT swept in by an "cc"/"call" substring.
    is_covered_call = structure in _COVERED_CALL_ALIASES

    reject_reasons = []
    advisory_notes = []  # surfaced as modify reasons if the trade isn't rejected

    if not candidate["own_business_6_18mo"]:  # FW-1.1 (CL-14: CC hard-reject, CSP advisory)
        # CL-14: own-the-business is a hard reject for covered calls only. A CSP
        # obligates *purchase*, not a 6-18mo hold, so the willingness test there is
        # assignment_acceptable (below), not this gate -> advisory for CSPs.
        if is_csp:
            advisory_notes.append(
                "No 6-18mo ownership thesis - advisory only for a CSP (the operative "
                "test is willingness to buy at the strike = assignment_acceptable; "
                "own-the-business is a hard gate for covered calls)."
            )
        else:
            reject_reasons.append("No durable 6-18mo thesis for the underlier")

    # QF-062: None means the event DATE IS UNCONFIRMED
    # (an estimate, or no calendar line). FW-1.2 never assumes "no event", so
    # None is a reject with its own reason - it used to fall through the
    # truthiness test as False and a re-cap read TRADE on an estimated
    # earnings date. Only a confirmed False clears the window.
    if candidate["event_within_15d"] is None:
        reject_reasons.append(
            "Earnings/event date UNCONFIRMED - FW-1.2 never assumes no event; "
            "confirm the date before entry (an estimate never clears the window)"
        )
    elif candidate["event_within_15d"] and not candidate.get("event_vol_sale", False):  # FW-1.2
        reject_reasons.append(
            "Earnings/peer/product event within 15 days (not an explicit "
            "event-volatility sale)"
        )

    if not candidate["chain_liquid"]:
        reject_reasons.append("Options chain not liquid enough to enter/exit near mid")

    # CL-10 / G-010: decline-speed gate (was a blanket downtrend reject).
    # FW-1.5: the speed check is REGIME-INDEPENDENT. `classify_price_regime` only
    # says "downtrend" once spot < sma50 AND sma50 < sma200, so the first hard break
    # of an uptrend is still labelled "sideways" while the name is collapsing -
    # nesting this check inside the downtrend branch made it unreachable exactly
    # then. Missing data is not a crash: with no return_20d the speed gate cannot
    # fire, except in a confirmed downtrend (blanket reject, conservative default).
    r20 = candidate.get("return_20d")
    crash_speed = r20 is not None and r20 < _CRASH_SPEED_20D

    downtrend_partial = False
    crash_speed_cc_partial = False
    if candidate["price_regime"] == "downtrend":
        slow_decline = r20 is not None and not crash_speed
        if slow_decline and candidate["iv_regime"] == "high":
            downtrend_partial = True  # defensive partial-only write, handled below
        else:
            reject_reasons.append(
                "Downtrend - reduce/hedge long exposure before selling calls for income"
                " (crash-speed or no positive-VRP edge to justify a defensive write)"
            )
    elif crash_speed:
        # FW-1.5 structure split. The reading means the same thing for every
        # structure; what it should DO does not. A CSP (or any unrecognised
        # structure) commits NEW capital into a falling knife -> hard reject,
        # unchanged. A covered call on stock ALREADY HELD adds no downside - the
        # exposure exists with or without the call - so the genuine objection is
        # capping the rebound, answered by the existing partial-only + low-delta
        # clamps rather than by a veto. Accurate wording throughout: this name is
        # NOT labelled a downtrend, so don't say it is.
        if is_covered_call and candidate["iv_regime"] == "high":
            crash_speed_cc_partial = True  # defensive partial-only write, handled below
        elif is_covered_call:
            reject_reasons.append(
                f"Crash-speed decline: 20-day return {r20:.1%} is below the "
                f"{_CRASH_SPEED_20D:.0%} decline-speed line (FW-1.5) - a covered call on "
                "stock already held avoids the hard reject only with positive VRP; at "
                f"'{candidate['iv_regime']}' IV there is none, and thin premium plus a "
                "capped rebound is the worst of both"
            )
        else:
            reject_reasons.append(
                f"Crash-speed decline: 20-day return {r20:.1%} is below the "
                f"{_CRASH_SPEED_20D:.0%} decline-speed line (FW-1.5) - reject regardless "
                f"of the '{candidate['price_regime']}' trend label"
            )

    if not candidate["assignment_acceptable"]:  # FW-1.6
        reject_reasons.append("Assignment is not an acceptable outcome on this name")

    if reject_reasons:
        return {"decision": "reject", "reasons": reject_reasons, "adjustments": {}}

    adjustments = {}
    modify_reasons = list(advisory_notes)

    if downtrend_partial:
        adjustments.update({
            "coverage_max": _DOWNTREND_PARTIAL_COVERAGE_MAX,
            "delta_max": _DOWNTREND_PARTIAL_DELTA_MAX,
        })
        modify_reasons.append(
            "Slow downtrend with positive VRP (high IV) - defensive partial-only write "
            f"(<= {_DOWNTREND_PARTIAL_COVERAGE_MAX:.0%} coverage, <= "
            f"{_DOWNTREND_PARTIAL_DELTA_MAX:.2f} delta); fix the long thesis first."
        )

    if crash_speed_cc_partial:
        # Same clamps as the slow-decline allowance above - no new constant. The
        # reason names the crash-speed decline (never a downtrend it cannot see) and
        # the rebound-capping rationale, and does not imply the write is endorsed.
        adjustments.update({
            "coverage_max": _DOWNTREND_PARTIAL_COVERAGE_MAX,
            "delta_max": _DOWNTREND_PARTIAL_DELTA_MAX,
        })
        modify_reasons.append(
            f"Crash-speed decline: 20-day return {r20:.1%} is below the "
            f"{_CRASH_SPEED_20D:.0%} decline-speed line (FW-1.5). Not a hard reject for a "
            "covered call on stock ALREADY HELD - the downside exposure exists with or "
            "without the call, so writing it adds no risk; the real objection is capping "
            f"the rebound. Defensive partial-only write instead (<= "
            f"{_DOWNTREND_PARTIAL_COVERAGE_MAX:.0%} coverage, <= "
            f"{_DOWNTREND_PARTIAL_DELTA_MAX:.2f} delta) against the elevated post-crash "
            "IV. Not an endorsement of the name: fix the long thesis, and do NOT buy "
            "collapsing stock in order to write against it - that is a new capital "
            "commitment and is not covered by this carve-out."
        )

    iv = candidate["iv_regime"]
    if iv == "high":
        # CL-7 (WEAKENED): high IV -> wider/lower-delta strike ONLY. The
        # smaller-size / partial-only clamp was inverted logic (VRP argues for more
        # notional at high IV) and is removed; size reduction belongs to the
        # earnings gate, not the IV level.
        adjustments.update({"strike": "wider/lower-delta"})
        modify_reasons.append(
            "High IV vs own history - widen strike (lower-delta end); do NOT shrink "
            "size on IV alone (size cut belongs to the earnings gate)"
        )
    elif iv == "low":
        # FW-1.4 v2.10 (RESEARCH §4p, VRP-T2/T7): a low VRP reading is a SIZING
        # input, never a no-write timing rule - no surveyed source supports a
        # per-name "do not write" rule, and the label now reads against 12-month
        # HV (VRP-T1) so it cannot flip by calendar aging.
        adjustments.update({"favor_stock_or_leap": True, "overwrite": "size_down"})
        modify_reasons.append(
            "Low IV vs the stock's own 12-month realized vol (FW-1.4) - size down / "
            "lighter delta on any overwrite; favor stock/LEAP for NEW exposure. This "
            "is a sizing input, NOT a no-write rule: no validated single-name timing "
            "rule exists either way (RESEARCH 4p)"
        )

    if candidate["price_regime"] == "strong_uptrend":
        # CL-1 (WEAKENED): no-write is the default; if writing, ceiling 0.15.
        adjustments.update({"coverage_max": 0.5, "delta_max": 0.15})  # FW-2.4 (CL-1)
        modify_reasons.append(
            "Strong uptrend - prefer no new write; if writing, partial coverage with "
            "lower-delta (<=0.15) calls only"
        )

    if crash_speed_cc_partial:
        # A later regime adjustment must never LOOSEN the defensive clamp: the
        # strong-uptrend coverage ceiling (0.5) is wider than the crash-speed partial.
        # Tighter always wins; no new number is introduced by taking the min.
        adjustments["coverage_max"] = min(
            adjustments["coverage_max"], _DOWNTREND_PARTIAL_COVERAGE_MAX)
        adjustments["delta_max"] = min(
            adjustments["delta_max"], _DOWNTREND_PARTIAL_DELTA_MAX)

    # G-011 (CL-4): IV-percentile selectivity. Advisory only — never a reject.
    ivp = candidate.get("iv_percentile")
    if ivp is not None:
        ivr = candidate.get("iv_rank")
        if ivr is not None and abs(ivp - ivr) > _IVP_IVR_DIVERGENCE:
            adjustments["iv_reading_unreliable"] = True
            modify_reasons.append(
                f"IV Percentile {ivp:.0f} vs IV Rank {ivr:.0f} diverge by >"
                f"{_IVP_IVR_DIVERGENCE}pts - likely a post-earnings IV spike distorting "
                "IV Rank; treat the IV reading as unreliable."
            )
        floor = iv_percentile_floor
        if floor is None:
            floor = _IVP_FLOOR_SEMIS if candidate.get("is_semi") else _IVP_FLOOR_DEFAULT
        if ivp < floor:
            adjustments["iv_selectivity"] = "thin_premium"
            adjustments["iv_percentile"] = ivp
            if is_csp:
                adjustments["iv_action"] = "prefer_wait"
                modify_reasons.append(
                    f"IV Percentile {ivp:.0f} below {floor:.0f} - premium is thin; for a "
                    "CSP prefer to WAIT for higher IV (cash is reserved, waiting is ~free). "
                    "Advisory, not a block (low-confidence index-derived threshold)."
                )
            else:
                adjustments["iv_action"] = "size_down"
                modify_reasons.append(
                    f"IV Percentile {ivp:.0f} below {floor:.0f} - premium is thin; keep "
                    "writing but SIZE DOWN (lower delta / partial / favor no-write). "
                    "Advisory, not a block (low-confidence index-derived threshold)."
                )

    if modify_reasons:
        return {
            "decision": "modify",
            "reasons": modify_reasons,
            "adjustments": adjustments,
        }

    # Reached only at normal IV in a sideways OR a plain uptrend regime — name
    # the one it actually is (it used to say "Sideways" for both).
    regime_label = candidate["price_regime"].replace("_", " ").capitalize()
    return {
        "decision": "trade",
        "reasons": [f"{regime_label}/normal regime, all gates pass - standard overwrite"],
        "adjustments": {},
    }
