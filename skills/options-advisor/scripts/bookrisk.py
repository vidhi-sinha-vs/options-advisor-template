"""Book-level risk: exit feasibility, loss-side review, cluster concentration,
stress, and bear-sleeve accounting (B-008, FW-8.x).

WHY THIS MODULE EXISTS. The rest of the engine is position-level: it decides
whether a *trade* is good. Nothing looked at the *book* as a book. Several
short-put positions can move against her simultaneously — because they are
functionally one trade — while every per-name cap reads compliant. A 20%-per-name
cap across names that are ~0.9 correlated reports diversification it does not
have. These checks close that gap, plus three exit-feasibility holes.

TWO HARD PROPERTIES, both tested:

1. **No invented thresholds.** Every cap, trigger, and cluster map here is a
   caller-supplied USER PARAMETER (memory facts), never a constant authored in
   this file. Omit the parameter and the function REPORTS rather than inventing a
   verdict — `None` means "not set", never "passed". This module deliberately
   contains no AUTHOR-invented strategy constants; the one default it carries —
   `leap_harvest_check`'s 0.92 (FW-5.7) — is an OWNER parameter, carried in
   `UPDATING.md`'s provenance map.
2. **Never guess data.** Missing greeks / prices / event dates are reported as
   skipped-with-reason. An unconfirmed earnings date is NOT a clean roll path.

Everything here WARNS and REPORTS. Nothing blocks, nothing places an order.
"""
import re
from datetime import date


def _d(value):
    return date.fromisoformat(value) if isinstance(value, str) else value


# Canonical definition lives in datastore.is_open — kept as an alias so both
# portfolio and bookrisk cannot drift apart again (audit F-A10b).
from datastore import is_open as _is_open
from datastore import option_side, signed_contracts  # B-019 canonical long/short


# ---------------------------------------------------------------- FW-8.1

def roll_path_feasibility(current_expiration, event_date, candidate_expirations):
    """Is there anywhere to roll to that does not cross a known event? (FW-8.1)

    Answers, at ENTRY, the question that otherwise only gets asked when it is
    already unanswerable: a short put can have no roll target, because every
    listed expiry after it sits past the next earnings print and FW-1.2
    rejects each. That is knowable on the day the position is opened.

    An expiry is CLEAN iff the event falls strictly after it. Same-day is blocked:
    an AMC print lands after that session's close, so an expiry dated the day of
    the print still carries the event.

    `event_date=None` returns has_clean_path=None — unconfirmed is not clean
    (FW-1.2: never assume no event).

    ONE-WAY DOOR: the current expiry is the last clean one. That is a sizing and
    strike input, not a reject — it means the position can only be closed or
    accepted, never repaired.
    """
    ev = _d(event_date)
    cands = sorted(candidate_expirations or [])
    if ev is None:
        return {"clean": [], "blocked": [], "has_clean_path": None,
                "one_way_door": None, "event_date": None,
                "note": ("earnings/event date UNCONFIRMED — roll-path feasibility "
                         "cannot be assessed; confirm the date (FW-1.2 never assumes "
                         "no event). Unconfirmed is not the same as clean.")}

    clean, blocked = [], []
    for c in cands:
        if _d(c) < ev:
            clean.append(c)
        else:
            blocked.append({"expiration": c,
                            "reason": f"event {ev.isoformat()} falls on/before this expiry "
                                      f"— FW-1.2 rejects a roll into it"})
    has_clean = bool(clean)
    return {"clean": clean, "blocked": blocked, "has_clean_path": has_clean,
            "one_way_door": not has_clean, "event_date": ev.isoformat(),
            "note": ("NO ROLL PATH — this expiry is a one-way door: the position can be "
                     "closed or accepted, never rolled. Size and strike it accordingly."
                     if not has_clean else
                     f"{len(clean)} clean roll target(s) before {ev.isoformat()}.")}


# ---------------------------------------------------------------- FW-8.2

def assignment_cash_check(positions, available_cash):
    """Could short puts assign, and could she fund it? (FW-8.2)

    Uses GROSS short-put obligation, deliberately NOT net of long protective legs.
    A vertical is defined *risk* but not defined *cash need*: a short leg pennies
    ITM at expiry assigns while the long leg, further OTM, expires worthless. A
    narrow put spread can carry potential delivery worth more than twice the buying
    power on hand — defined risk on paper, a funding problem in practice.

    GROUPED BY EXPIRATION, and the headline is the WORST SINGLE EXPIRY, not the
    book-wide sum. Only same-expiry positions can be delivered on the same day, so
    summing across expiries invents a scenario that cannot happen and would cry
    wolf on a book that is actually fine.

    Long puts, calls, equity and closed rows are out of scope.
    """
    rows, by_exp = [], {}
    for p in positions:
        if p.get("instrument") != "option" or not _is_open(p):
            continue
        o = p.get("option") or {}
        if o.get("type") != "put" or option_side(p) != "short":
            continue
        obligation = abs(p["quantity"]) * 100 * o["strike"]
        exp = o.get("expiration")
        row = {"symbol": p["symbol"], "strike": o["strike"], "expiration": exp,
               "contracts": abs(p["quantity"]), "obligation": obligation}
        rows.append(row)
        by_exp[exp] = by_exp.get(exp, 0.0) + obligation

    gross = sum(r["obligation"] for r in rows)
    worst_exp, worst = (max(by_exp.items(), key=lambda kv: kv[1]) if by_exp else (None, 0.0))
    cash = available_cash or 0.0
    shortfall = max(0.0, worst - cash)

    warnings = []
    if shortfall > 0:
        same_day = [r for r in rows if r["expiration"] == worst_exp]
        names = ", ".join(f"{r['symbol']} {r['contracts']}x{r['strike']:.0f}P" for r in same_day)
        warnings.append({
            "symbol": same_day[0]["symbol"], "expiration": worst_exp,
            "obligation": worst,
            "message": (f"expiry {worst_exp}: {names} could require ${worst:,.0f} of delivery "
                        f"on one day against ${cash:,.0f} available (shortfall ${shortfall:,.0f}). "
                        f"Defined risk is not defined cash — a short leg can assign while the "
                        f"long leg expires worthless.")})
    return {"gross_obligation": gross, "by_expiration": by_exp,
            "worst_expiration": worst_exp, "worst_expiration_obligation": worst,
            "available_cash": cash, "shortfall": shortfall, "covered": shortfall == 0.0,
            "positions": rows, "warnings": warnings,
            "note": ("headline is the worst single expiry; book-wide gross "
                     f"(${gross:,.0f}) spans multiple expiries and cannot all land at once")}


def new_put_cash_check(positions, new_puts, available_cash, cash_is_net_of_collateral=False):
    """Is a NEW short put cash-secured, with every short put already open? (review pass 5)

    `assignment_cash_check` asks about the worst single EXPIRY: right for "what
    could be delivered on one day", wrong for "is there cash for one more put".
    Her puts are cash-secured — RISK-LEVELS Level 2: "CSPs are cash-secured, so
    the caps never exceed free cash" — so every open short put is collateral AT
    THE SAME TIME, whatever its expiry. A new put on a nearer expiry than one
    already open read as funded on cash the open put had already taken.

    `positions` are the positions of ONE account (the caller filters — cash is
    per account and never pooled), `new_puts` the put(s) being considered,
    `available_cash` that account's figure. The figure is read as CASH, before
    collateral: the obligation of every open short put, all expiries, comes out
    of it first, and the new put must fit in what is left. Only when the caller
    states the figure is buying power already net of that collateral
    (`cash_is_net_of_collateral=True`) is nothing taken out — this module
    cannot tell the two apart, so it never assumes the kinder reading.

    Returns `assignment_cash_check`'s own result for the book with the new
    put(s) in it (the per-expiry figures stay available), with the verdict
    replaced by her rule: "open_puts", "open_put_obligation",
    "new_put_obligation", "cash_basis" ("cash" | "buying_power"),
    "cash_after_open_puts", "needed", "shortfall", "covered", "warnings".
    """
    positions, new_puts = list(positions or []), list(new_puts or [])
    held = assignment_cash_check(positions, available_cash)
    res = assignment_cash_check(positions + new_puts, available_cash)
    open_usd = held["gross_obligation"]
    new_usd = res["gross_obligation"] - open_usd
    cash = available_cash or 0.0
    net = bool(cash_is_net_of_collateral)
    free = cash if net else cash - open_usd
    needed = new_usd if net else open_usd + new_usd
    shortfall = max(0.0, new_usd - free)
    warnings = []
    if shortfall > 0:
        names = ", ".join(f"{r['symbol']} {r['contracts']}x{r['strike']:g}P ({r['expiration']})"
                          for r in held["positions"])
        taken = (f"the puts already open ({names}) obligate ${open_usd:,.0f} at the same time, "
                 f"leaving ${free:,.0f} of ${cash:,.0f}" if held["positions"] and not net
                 else f"${cash:,.0f} is available")
        new = new_puts[0] if new_puts else (held["positions"][0] if held["positions"] else {})
        warnings.append({
            "symbol": new.get("symbol"), "expiration": res["worst_expiration"],
            "obligation": needed,
            "message": (f"{taken}; the new put needs ${new_usd:,.0f} (shortfall "
                        f"${shortfall:,.0f}). Puts are cash-secured: every open put is "
                        "collateral at once, whatever its expiry.")})
    return dict(res, open_puts=held["positions"], open_put_obligation=open_usd,
                new_put_obligation=new_usd, cash_basis="buying_power" if net else "cash",
                cash_after_open_puts=free, needed=needed, shortfall=shortfall,
                covered=shortfall == 0.0, warnings=warnings,
                note=("every open short put is collateral at once (cash-secured); the "
                      "per-expiry figures are kept for the delivery-day view"))


def short_put_assignment_notional(positions):
    """Worst-case delivery obligation from short puts, per symbol.

    NOT the same as broker-held collateral, and the names must not be conflated:
    A broker secures a VERTICAL with the spread width, so the collateral it reports
    as held can be well under half of the gross assignment notional across the same
    book (the difference is the protected part of the spreads). Use this for
    "what could I be forced to buy"; use the broker's figure for "what is tied up".

    This is also a third basis distinct from `portfolio.summarize_portfolio`, which
    values LEAPs at full underlying notional — right for exposure, wrong for capital
    at risk. Always state which basis a cap is written against.
    """
    out = {}
    for p in positions:
        if p.get("instrument") != "option" or not _is_open(p):
            continue
        o = p.get("option") or {}
        if o.get("type") == "put" and option_side(p) == "short":
            out[p["symbol"]] = out.get(p["symbol"], 0.0) + abs(p["quantity"]) * 100 * o["strike"]
    return out


# ---------------------------------------------------------------- FW-8.3

def loss_side_review(credit, mark, contracts=1, trigger_multiple=None):
    """The mirror of the capture bands: a written protocol for LOSERS. (FW-8.3)

    Exits were documented only for winners (50-60% / 60-70% capture). Every loss
    decision was improvised in conversation — which is how one position ran to a
    large open loss with no line to cross.

    `trigger_multiple` is HER parameter, in HER convention: MARK as a multiple of
    credit received (line fires when mark >= trigger x credit). QF-030:
    this function originally read the FW-8.3 text literally (LOSS/credit) while the
    QF-016 sweep and every written 1.5x line (e.g. "mark 7.50" on a 5.00
    credit) use mark/credit — so a leg fired the
    written line at 1.80x while this reported 0.80x "inside the band". The
    mark/credit convention governs; `loss_multiple` stays reported for context.
    Omitted -> triggered=None: reports the arithmetic, refuses to invent a level.
    """
    credit = float(credit)
    open_pl = (credit - float(mark)) * 100 * abs(contracts)
    mark_multiple = float(mark) / credit if credit else None
    loss_multiple = (float(mark) - credit) / credit if credit else None

    if trigger_multiple is None:
        triggered, note = None, ("reporting only — no trigger_multiple supplied; set a "
                                 "loss-side trigger in memory to make this a verdict")
    else:
        triggered = mark_multiple is not None and mark_multiple >= trigger_multiple
        note = (f"mark is {mark_multiple:.2f}x credit vs your {trigger_multiple:.2f}x line "
                f"(loss {loss_multiple:.2f}x credit) — "
                f"{'WRITTEN REVIEW DUE' if triggered else 'inside the band'}")

    return {"credit": credit, "mark": float(mark), "contracts": abs(contracts),
            "open_pl": open_pl, "mark_multiple": mark_multiple, "loss_multiple": loss_multiple,
            "trigger_multiple": trigger_multiple, "triggered": triggered,
            "required_paths": ["close now", "hold to expiry / accept assignment", "roll (FW-8.1)"],
            "note": note}


def _time_value(quote_fn, ident, credit_per_ct):
    """QF-039: time value on an open short leg from an
    injected quote — TV = quote mark − intrinsic at the quote's spot. READOUT
    ONLY: the store-mark `ratio`/`fired` stay authoritative (her convention);
    no quote or no spot → None with the reason, never a guessed number.
    Origin: a re-open trigger written in time-value terms ('TV <= a level')
    that nothing in the scan could read."""
    try:
        q = quote_fn(ident["symbol"], ident["expiration"], ident["type"], ident["strike"])
    except Exception as exc:  # one bad quote never kills the sweep
        return {"time_value_per_contract": None, "time_value_note": f"quote failed: {exc}"}
    if not q or q.get("mark") is None or q.get("spot") is None:
        return {"time_value_per_contract": None,
                "time_value_note": "no quote/spot for the leg — time value unavailable, never guessed"}
    k, s, m = float(ident["strike"]), float(q["spot"]), float(q["mark"])
    intrinsic = max(0.0, s - k) if ident["type"] == "call" else max(0.0, k - s)
    return {"quote_mark_per_contract": round(m, 2), "quote_spot": round(s, 2),
            "quote_ratio": round(m / credit_per_ct, 3), "intrinsic_per_contract": round(intrinsic, 2),
            "time_value_per_contract": round(m - intrinsic, 2),
            "time_value_note": q.get("source", "quote basis unstated")}


def _remaining_rent(entry, ident, credit_per_ct, today, rent_floor_pct):
    """QF-040 (both rules kept side by side): the rent still
    on the table, annualized, beside the resting 40/50% order. Time value only
    (intrinsic is not rent) over days left, on SPOT for calls (her rent-floor
    definition) and on STRIKE (collateral) for puts. `under_rent_floor` compares
    to the floor she already set (2x cash); None when no floor is supplied.
    READOUT ONLY — no order, no gate; the 40/50% resting orders stay as they are."""
    from datetime import date as _d
    days = (_d.fromisoformat(ident["expiration"]) - _d.fromisoformat(str(today))).days
    if days <= 0:
        return {"days_left": days, "remaining_rent_ann_pct": None,
                "remaining_rent_note": "expired or expiring today — no days to annualize over"}
    tv = float(entry["time_value_per_contract"])
    denom, label = (float(entry["quote_spot"]), "spot") if ident["type"] == "call" else (float(ident["strike"]), "strike")
    ann = tv / denom * 365.0 / days * 100.0
    out = {"days_left": days, "capture_pct": round((1 - float(entry["quote_mark_per_contract"]) / credit_per_ct) * 100, 1),
           "remaining_rent_ann_pct": round(ann, 2), "rent_denominator": label,
           "rent_floor_pct": rent_floor_pct,
           "under_rent_floor": (ann < float(rent_floor_pct)) if rent_floor_pct is not None else None}
    return out


def loss_trigger_sweep(positions, loss_trigger_multiple, quote_fn=None, today=None, rent_floor_pct=None):
    """Sweep every OPEN short option's mark against credit x multiple (QF-016).

    The 1.5x rule lived in her params and in `loss_side_review`, which only ran
    inside a full per-name gate run — a short call once fired its trigger
    intraday, was RECORDED in the re-mark note, and was never raised until
    a day and a half later. This sweep runs from every scan session so a
    fired trigger becomes a mandatory readout line, like freshness warnings.

    Spread legs are read LEG-LEVEL (her 1.5x band is applied to spread NET in
    practice — a leg-level fire on a spread is a prompt to check the net, not a
    verdict). A record missing cost_basis or any mark is reported unevaluable,
    never skipped silently.
    """
    fired, watch, unevaluable, quote_fired = [], [], [], []
    for p in positions:
        if p.get("instrument") != "option" or not _is_open(p):
            continue
        qty = abs(p.get("quantity") or 0)
        if not qty or option_side(p) != "short":
            continue
        o = p.get("option") or {}
        ident = {"symbol": p.get("symbol"), "broker": p.get("broker"),
                 "type": o.get("type"), "strike": o.get("strike"),
                 "expiration": o.get("expiration")}
        basis = p.get("cost_basis")
        # QF-018: the record carries the mark twice (top-level total dollars,
        # option.mark per-contract). The top-level field is the one apply_ingest
        # validates, so it is authoritative; a re-mark that updates only it must
        # not leave the sweep reading the stale nested copy (every ratio at
        # one broker stayed stale and a fired leg was invisible). Disagreement
        # is surfaced on the entry, never silently resolved.
        per_ct_mark, mark_conflict = None, None
        top_mark, nested_mark = p.get("mark"), o.get("mark")
        if top_mark is not None:
            per_ct_mark = abs(float(top_mark)) / (100.0 * qty)
            if nested_mark is not None and abs(float(nested_mark) - per_ct_mark) > max(0.01 * per_ct_mark, 0.01):
                mark_conflict = (f"two marks on the record disagree: top-level {per_ct_mark:.2f}/ct "
                                 f"vs option.mark {float(nested_mark):.2f}/ct — top-level (the "
                                 "ingest-validated field) used; re-mark both fields")
        elif nested_mark is not None:
            per_ct_mark = float(nested_mark)
        if basis in (None, 0) or per_ct_mark is None:
            missing = "cost_basis" if basis in (None, 0) else "mark"
            unevaluable.append({**ident, "reason": f"no {missing} on the record — "
                                "cannot compare to the trigger; fix the record, never guess"})
            continue
        credit_per_ct = abs(float(basis)) / (100.0 * qty)
        ratio = float(per_ct_mark) / credit_per_ct
        entry = {**ident, "credit_per_contract": round(credit_per_ct, 2),
                 "mark_per_contract": round(float(per_ct_mark), 2),
                 "ratio": round(ratio, 3),
                 "fired": ratio >= float(loss_trigger_multiple)}
        if mark_conflict:
            entry["mark_conflict"] = mark_conflict
        if quote_fn is not None:  # QF-039: time value on the leg, readout only
            entry.update(_time_value(quote_fn, ident, credit_per_ct))
            if today is not None and entry.get("time_value_per_contract") is not None:
                entry.update(_remaining_rent(entry, ident, credit_per_ct, today, rent_floor_pct))
        # QF-043: a leg the store never re-marks (a broker with no mark
        # feed) sits at ratio ~1.0 forever while the scan's own DELAYED
        # quote reads past the line — two such legs read ~2x and
        # were listed under "watch". Readout only: the store ratio stays hers.
        qr = entry.get("quote_ratio")
        entry["quote_fired"] = bool(qr is not None and qr >= float(loss_trigger_multiple))
        if entry["quote_fired"] and not entry["fired"]:
            quote_fired.append(entry)
        (fired if entry["fired"] else watch).append(entry)
    fired.sort(key=lambda e: -e["ratio"])
    quote_fired.sort(key=lambda e: -e["quote_ratio"])
    return {"multiple": float(loss_trigger_multiple), "fired": fired, "watch": watch,
            "quote_fired": quote_fired, "unevaluable": unevaluable,
            "notes": "QF-016 sweep: fired entries need the FW-8.3 written review "
                     "(close / roll per FW-8.1 / accept — a decision, not drift); "
                     "leg-level read on spread legs, check the net before acting."}


# ---------------------------------------------------------------- FW-8.4

def cluster_exposure(summary, clusters):
    """Group per-name exposure into correlated clusters. (FW-8.4)

    `clusters` is HER map ({name: [symbols]}) from memory — correlation groupings
    are a judgment about her book, not something this file should author.
    Unmapped symbols are returned visibly, never silently dropped: a name missing
    from the map is an ASK, not a zero.
    """
    by_symbol = dict(summary.get("by_symbol") or {})
    by_cluster, claimed = {}, set()
    for name, syms in (clusters or {}).items():
        total = 0.0
        for s in syms:
            if s in by_symbol:
                total += by_symbol[s]
                claimed.add(s)
        by_cluster[name] = total
    unmapped = {s: v for s, v in by_symbol.items() if s not in claimed}
    return {"by_cluster": by_cluster, "unmapped": unmapped,
            "basis": summary.get("basis", "unspecified"),
            "note": (f"{len(unmapped)} symbol(s) not in any cluster — map them or "
                     f"confirm they are genuinely uncorrelated" if unmapped else "")}


def check_cluster_caps(exposure, account_value, cap_pct=None):
    """Warn where one correlated cluster exceeds its cap. Returns [] if no cap set.

    The cap must be written against the SAME basis the exposure was built on
    (notional vs collateral) — a 20% cap means nothing until that is stated, so
    the basis is echoed into every warning.
    """
    if cap_pct is None or not account_value:
        return []
    basis = exposure.get("basis", "unspecified")
    out = []
    for name, value in (exposure.get("by_cluster") or {}).items():
        pct = value / account_value
        if pct > cap_pct:
            out.append({"cluster": name, "exposure": value, "pct": pct, "cap_pct": cap_pct,
                        "basis": basis,
                        "message": (f"cluster '{name}' is ${value:,.0f} = {pct:.1%} of the account "
                                    f"on a {basis} basis, over your {cap_pct:.0%} cluster cap. "
                                    f"Per-name caps can all pass while one factor carries the "
                                    f"whole book.")})
    return out


# ---------------------------------------------------------------- FW-8.5

def stress_book(positions, prices, shocks):
    """One number: what a shock does to the book. (FW-8.5)

    Delta-based and therefore FIRST-ORDER ONLY — it ignores gamma and vega, so it
    understates a large move in either direction. State that whenever you quote it.

    Positions whose delta is not stored are SKIPPED WITH A REASON rather than
    assigned a guessed delta (SKILL.md: never invent greeks).
    """
    total, rows, skipped = 0.0, [], []
    for p in positions:
        sym = p.get("symbol")
        shock = (shocks or {}).get(sym)
        price = (prices or {}).get(sym)
        if shock is None or price is None:
            if shock is not None:
                skipped.append({"symbol": sym, "reason": "no price supplied"})
            continue
        if not _is_open(p):
            continue

        if p.get("instrument") == "equity":
            change = p["quantity"] * price * shock
        else:
            delta = (p.get("option") or {}).get("delta")
            if delta is None:
                skipped.append({"symbol": sym,
                                "reason": "no stored delta — not guessed; re-mark the position"})
                continue
            # B-019: signed_contracts, NOT the raw quantity. The store carries two
            # conventions for a short leg, so a positive-quantity short call used to
            # stress as if it were LONG — a wrong number in a live book-risk report.
            change = signed_contracts(p) * delta * 100 * price * shock

        total += change
        rows.append({"symbol": sym, "shock": shock, "change": change})

    return {"total_change": total, "positions": rows, "skipped": skipped,
            "note": ("first-order (delta) estimate only — ignores gamma and vega, so it "
                     "understates large moves; skipped rows have no stored delta")}


# ---------------------------------------------------------------- FW-8.6

def _uncovered_short_calls(positions):
    """Short calls with no cover, counted CONTRACT BY CONTRACT inside one broker.

    Cover is physical, so it is matched where it can actually be delivered:
    one round lot of shares covers one short call, and a long call covers one short call that
    expires on or before it — same symbol, same broker account. A long call
    that expires first leaves the short naked for the days after it, and a
    holding at another broker cannot be delivered against this one.

    This was symbol-level originally: one long call or one round lot of shares
    anywhere "covered" every short call on the symbol, in any quantity.

    Returns `[(position, uncovered_contracts)]` for each open short call with
    at least one uncovered contract. Shorts are matched latest-expiry first,
    long calls before shares, so the cover that fits fewest shorts is spent
    where it is the only fit and shares (which fit anything) go last.
    """
    shares, long_calls, short_calls = {}, {}, {}
    for p in positions:
        if not _is_open(p):
            continue
        key = (p.get("broker"), p.get("symbol"))
        if p.get("instrument") == "equity":
            shares[key] = shares.get(key, 0.0) + float(p.get("quantity") or 0)
        elif p.get("instrument") == "option":
            o = p.get("option") or {}
            if o.get("type") != "call":
                continue
            if option_side(p) == "long" and signed_contracts(p) > 0:
                long_calls.setdefault(key, []).append(
                    [o.get("expiration"), signed_contracts(p)])
            elif option_side(p) == "short":
                short_calls.setdefault(key, []).append(p)

    uncovered = []
    for key, shorts in short_calls.items():
        lots = int(max(shares.get(key, 0.0), 0.0) // 100)
        longs = long_calls.get(key, [])
        for p in sorted(shorts, key=lambda q: str((q.get("option") or {}).get("expiration") or ""),
                        reverse=True):
            exp = (p.get("option") or {}).get("expiration")
            need = abs(p.get("quantity") or 0)
            for lc in longs:
                # An undated leg on either side proves no cover — never assumed.
                if need <= 0 or not exp or not lc[0] or str(lc[0]) < str(exp):
                    continue
                used = min(need, lc[1])
                lc[1] -= used
                need -= used
            used = min(need, lots)
            lots -= used
            need -= used
            if need > 0:
                uncovered.append((p, need))
    return uncovered


def bear_sleeve(positions, account_value, max_loss_cap_pct=None, single_cap_pct=None):
    """Sleeve accounting for deliberately SHORT-DELTA positions. (FW-8.6)

    A bear position is short delta and NOT an overwrite against something held: a
    long put, or a short call with no covering long. An overwrite is a management
    action on an existing holding and belongs to FW-5.5, not here. Cover is
    matched contract by contract inside one broker (`_uncovered_short_calls`).

    MAX LOSS is measured conservatively and never guessed:
      * long put + short put (same symbol/expiry, long strike above short) = debit
        spread -> width x 100 is used as an UPPER BOUND when the net debit is not
        stored. Over-stating risk is the safe direction for a cap.
      * lone long put -> its cost basis if stored, else reported unknown.
      * short call with no cover -> UNDEFINED risk, flagged hard. Sizing caps
        cannot express an unbounded loss.

    Caps are HER parameters. Both omitted -> within_caps=None (report only).
    `max_loss_cap_pct` bounds the sleeve's total; `single_cap_pct` bounds EACH
    position (a debit spread or a lone long put), with a warning naming the
    symbol. A cap set with no account value cannot be evaluated: within_caps is
    None with the reason, never True.
    """
    uncovered = _uncovered_short_calls(positions)
    uncovered_ids = {id(p) for p, _ in uncovered}
    bear, warnings = [], []

    # A long put sitting UNDER a short put of the same symbol/expiry is the
    # protective leg of a CREDIT spread — a component of an income trade, not a
    # directional bet. A long put ABOVE a short put is a
    # DEBIT spread and is genuinely bearish.
    short_puts = [q for q in positions
                  if q.get("instrument") == "option" and _is_open(q)
                  and (q.get("option") or {}).get("type") == "put"
                  and option_side(q) == "short"]

    def _is_protective_leg(lp):
        lo = lp["option"]
        return any(s["symbol"] == lp["symbol"]
                   and s["option"].get("expiration") == lo.get("expiration")
                   and s["option"]["strike"] > lo["strike"]
                   for s in short_puts)

    longs, shorts = [], []
    for p in positions:
        if p.get("instrument") != "option" or not _is_open(p):
            continue
        o = p.get("option") or {}
        if o.get("type") == "put" and option_side(p) == "long" and signed_contracts(p) > 0:
            if _is_protective_leg(p):
                continue          # income-spread hedge, not a bear position
            longs.append(p); bear.append(p)
        elif id(p) in uncovered_ids:
            bear.append(p)
        elif o.get("type") == "put" and option_side(p) == "short":
            shorts.append(p)

    for p, naked in uncovered:
        o = p.get("option") or {}
        total = abs(p.get("quantity") or 0)
        count = "" if naked == total else f" — {naked:g} of {total:g} contracts"
        warnings.append({"kind": "undefined_risk", "symbol": p["symbol"],
                         "message": (f"{p['symbol']} short {o['strike']:.0f}C has no covering "
                                     f"long at {p.get('broker') or 'its broker'}{count} — loss is "
                                     f"unbounded and cannot be capped. "
                                     f"Defined-risk structures only in this sleeve.")})

    max_loss, defined_risk, unknown = 0.0, True, []
    by_position = []            # one row per bear position, for the single cap
    paired_shorts = set()
    for lp in longs:
        lo = lp["option"]
        mate = next((s for s in shorts
                     if s["symbol"] == lp["symbol"]
                     and s["option"].get("expiration") == lo.get("expiration")
                     and s["option"]["strike"] < lo["strike"]
                     and id(s) not in paired_shorts), None)
        if mate is not None:
            paired_shorts.add(id(mate))
            if mate not in bear:
                bear.append(mate)
            width = lo["strike"] - mate["option"]["strike"]
            loss = width * 100 * min(abs(lp["quantity"]), abs(mate["quantity"]))
        elif lp.get("cost_basis") is not None:
            loss = float(lp["cost_basis"])
        else:
            unknown.append(lp["symbol"])
            defined_risk = False
            continue
        max_loss += loss
        by_position.append({"symbol": lp["symbol"], "max_loss": loss})

    if any(w["kind"] == "undefined_risk" for w in warnings):
        defined_risk = False

    if max_loss_cap_pct is None and single_cap_pct is None:
        within, note = None, ("reporting only — no cap supplied; set bear-sleeve caps in "
                              "memory to make this a verdict")
    elif not account_value:
        # A cap is a fraction OF the account: with no account value there is
        # nothing to compare to, and "not compared" must never read "passed".
        within = False if not defined_risk else None
        note = (f"max loss ${max_loss:,.0f} — cap(s) set but no account value supplied, "
                "so the caps cannot be evaluated; supply the account value")
    else:
        within = True
        if max_loss_cap_pct is not None:
            if max_loss > max_loss_cap_pct * account_value:
                within = False
                warnings.append({"kind": "sleeve_cap", "symbol": None,
                                 "message": (f"bear-sleeve max loss ${max_loss:,.0f} exceeds your "
                                             f"{max_loss_cap_pct:.0%} cap "
                                             f"(${max_loss_cap_pct * account_value:,.0f}).")})
        if single_cap_pct is not None:
            limit = single_cap_pct * account_value
            for row in by_position:
                if row["max_loss"] > limit:
                    within = False
                    warnings.append({"kind": "single_cap", "symbol": row["symbol"],
                                     "message": (f"{row['symbol']} bear position max loss "
                                                 f"${row['max_loss']:,.0f} exceeds your "
                                                 f"{single_cap_pct:.1%} single-position cap "
                                                 f"(${limit:,.0f}).")})
        if not defined_risk:
            within = False
        note = f"max loss ${max_loss:,.0f} vs account ${account_value:,.0f}"

    return {"positions": bear, "max_loss": max_loss, "defined_risk": defined_risk,
            "unknown_max_loss": unknown, "within_caps": within,
            "by_position": by_position,
            "max_loss_cap_pct": max_loss_cap_pct, "single_cap_pct": single_cap_pct,
            "warnings": warnings, "note": note}


# ------------------------------------------------------- params (memory-driven)

_BOOK_RISK_KEYS = ("cluster_shortput_cap_pct", "cluster_leap_cap_pct",
                   "loss_trigger_multiple", "bear_total_max_loss_pct",
                   "bear_single_max_loss_pct", "bear_defined_risk_only",
                   "bear_venue", "bear_max_round_trips_per_year",
                   # which account value her cluster caps are measured against: an
                   # account name, or "household" (every account added together)
                   "cap_basis")


# A cluster member is a ticker: starts with a letter (so a bare number — a cap
# value — can never pass), optional class suffix (BRK.B).
_CLUSTER_MEMBER = re.compile(r"^[A-Z][A-Z0-9]{0,5}(?:[.-][A-Z0-9]{1,4})?$")


def parse_book_risk_params(body):
    """Parse the `book-risk-params` fact: pure `key: value` lines.

    Same contract as `screener.parse_csp_lens_params` — raises ValueError naming
    exactly what is malformed so a caller reports itself unavailable rather than
    running on guessed parameters. The BODY MUST STAY PURE key:value: appending
    prose to `csp-lens-params` once silently disabled that lens for days, and this
    fact would fail the same way.

    `cluster_<name>: SYM, SYM` lines become {"clusters": {name: [syms]}}.
    Percentages are given as whole numbers (25 = 25%) and returned as fractions.

    `#` comments and blanks are skipped (audit 2026-08-07, F-B5 — one comment
    dialect across every fact parser; the split dialect caused an outage).
    """
    fields, clusters = {}, {}
    for i, line in enumerate(body.splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if not sep or not key or " " in key:
            raise ValueError(f"line {i} is not a 'key: value' line: {line.strip()!r}")
        if key.startswith("cluster_") and key not in _BOOK_RISK_KEYS:
            # A cluster line lists SYMBOLS. A value that is not symbols is a
            # mistyped cap (`cluster_shortput_cap: 25` used to become a cluster
            # named "shortput-cap" holding "25", and the cap was never set).
            members = [s.strip().upper() for s in value.split(",") if s.strip()]
            bad = [m for m in members if not _CLUSTER_MEMBER.match(m)]
            if bad:
                raise ValueError(
                    f"line {i}: unknown key '{key}' — its value ({', '.join(bad)}) is "
                    f"not a list of symbols, so it is not a cluster_<name> line; the "
                    f"cluster cap keys are cluster_shortput_cap_pct and "
                    f"cluster_leap_cap_pct")
            name = key[len("cluster_"):].replace("_", "-")
            clusters[name] = members
        else:
            fields[key] = value

    unknown = sorted(k for k in fields if k not in _BOOK_RISK_KEYS)
    if unknown:
        raise ValueError(f"unknown key(s): {', '.join(unknown)} — expected one of "
                         f"{', '.join(_BOOK_RISK_KEYS)} or a cluster_<name> line")

    def _pct(k):
        return float(fields[k]) / 100.0 if k in fields else None

    return {
        "clusters": clusters or None,
        "cluster_shortput_cap_pct": _pct("cluster_shortput_cap_pct"),
        "cluster_leap_cap_pct": _pct("cluster_leap_cap_pct"),
        "loss_trigger_multiple": (float(fields["loss_trigger_multiple"])
                                  if "loss_trigger_multiple" in fields else None),
        "bear_total_max_loss_pct": _pct("bear_total_max_loss_pct"),
        "bear_single_max_loss_pct": _pct("bear_single_max_loss_pct"),
        "bear_defined_risk_only": fields.get("bear_defined_risk_only", "").lower() == "true",
        "bear_venue": fields.get("bear_venue"),
        "cap_basis": (fields["cap_basis"].strip().lower() or None) if "cap_basis" in fields else None,
        "bear_max_round_trips_per_year": (int(fields["bear_max_round_trips_per_year"])
                                          if "bear_max_round_trips_per_year" in fields else None),
    }


def bear_turnover_check(trades, year, limit=None):
    """Round trips used against the annual turnover budget. (FW-8.6)

    Turnover is the sleeve's decisive variable — not structure, not strike. With
    gross edge indistinguishable from zero in both directions
    (research/2026-07-28-bear-sleeve-entry-rules.md §6), the sleeve's expected
    return IS its transaction cost, and cost scales ~linearly with round trips:
    at her caps, 6 trips/yr costs ~0.5% of the account and 24 costs ~2%. Same caps,
    same structures, 4x the bill.

    A round trip is counted at the CLOSING leg, so a position opened in December and
    closed in January counts against the year it is closed in — the year the cost
    is actually paid.

    `limit=None` -> over_budget None (report only; the module never invents a cap).
    """
    closes = [t for t in (trades or [])
              if str(t.get("action", "")).endswith("_to_close")
              and str(t.get("timestamp", "")).startswith(str(year))]
    n = len(closes)
    if limit is None:
        return {"round_trips": n, "limit": None, "remaining": None, "over_budget": None,
                "year": year, "note": "no limit set — reporting only"}
    return {"round_trips": n, "limit": limit, "remaining": max(0, limit - n),
            "over_budget": n > limit, "year": year,
            "note": (f"{n} of {limit} round trips used in {year}"
                     + (" — BUDGET SPENT; each further trip is pure friction against no "
                        "demonstrated edge" if n >= limit else ""))}


# ---------------------------------------------------------------- FW-5.7

def leap_harvest_check(positions, threshold=0.92):
    """Held-LEAP appreciation check → harvest / roll-up / trim CONVERSATION. (FW-5.7)

    The upside mirror of FW-5.5: that check watches a held long delta breaking
    DOWN; this one watches it appreciating until the option stops being an
    option. Roll-up harvesting is a common winning behavior that had no
    system sleeve, and an appreciated LEAP can drift over the 25%
    single-LEAP cap with nothing prompting anyone.

    `threshold` default 0.92 is an OWNER parameter (raised from an
    earlier 0.90 to restore separation from
    the QF-019 entry-search ceiling at 0.90 — an extended-band entry no longer
    prompts harvest on day one). NOT hard evidence: the practitioner vectors
    sit at 0.90 (RESEARCH.md §4f LEAP-3 "delta >= 0.90 -> roll-up candidate";
    keeper LEAP-7 "roll up at >= 0.90, reset to 0.75-0.82") — her line
    deliberately sits ABOVE them. Present it as her parameter with
    PRACTITIONER-HEURISTIC backing at 0.90.

    REPORT-ONLY, like every check in this module: a flag raises a structured
    conversation (the four `conversation` items below), never an order and never
    an auto-action. Held long calls only — short calls are FW-5.5/8.x turf, long
    puts are the bear sleeve's, equity has no delta band. A long call whose delta
    is not stored is reported UNAVAILABLE with the reason — never guessed, never
    silently skipped (the FW-8.5 property).
    """
    flagged, watch, unavailable = [], [], []
    for p in positions:
        if p.get("instrument") != "option" or not _is_open(p):
            continue
        o = p.get("option") or {}
        # B-019: side via option_side, never the raw quantity sign.
        if o.get("type") != "call" or option_side(p) != "long" or signed_contracts(p) <= 0:
            continue
        ident = {"symbol": p.get("symbol"), "broker": p.get("broker"),
                 "strike": o.get("strike"), "expiration": o.get("expiration"),
                 "contracts": signed_contracts(p)}
        delta = o.get("delta")
        if delta is None:
            unavailable.append({**ident, "reason": "no stored delta — not guessed; "
                                "re-mark the position, then re-run this check"})
            continue
        entry = {**ident, "delta": float(delta), "threshold": float(threshold)}
        (flagged if float(delta) >= float(threshold) else watch).append(entry)
    flagged.sort(key=lambda e: -e["delta"])

    return {
        "threshold": float(threshold),
        "flagged": flagged, "watch": watch, "unavailable": unavailable,
        "conversation": [
            ("re-gate any roll target — B-007 vol-only extrinsic <=12% of premium "
             "on the TARGET contract (run the extrinsic filter on roll targets, "
             "not just new entries) and re-entry into the 0.75-0.85 delta band "
             "(owner parameters, source of truth RISK-LEVELS.md)"),
            ("sleeve-cap recheck against the core-leap-sleeve fact (single LEAP "
             "<=25%, total <=60% of account) — appreciation drifts a compliant "
             "position over a cap with no trade ever occurring"),
            ("tax advisory flag: realizing gains has tax consequences — consult "
             "tax guidance (advisory only; never compute or assert tax — the "
             "LTCG-clock mechanism was refuted 0-3, RESEARCH.md §4f LEAP-9)"),
            ("roll economics computed with optmath at decision time on live marks "
             "(§4k precedent, opposite sign: this is the LONG leg, not §4k's "
             "deep-ITM short call) — compute, never assert a direction"),
        ],
        "note": ("FW-5.7 report only — a flag raises the harvest / roll-up / trim "
                 "conversation, never an order; threshold 0.92 default is an "
                 "owner parameter (set above 0.90 "
                 "to clear the QF-019 entry ceiling), "
                 "practitioner-heuristic backing sits at 0.90 "
                 "(RESEARCH.md §4f LEAP-3/LEAP-7) — label it as such"),
    }


def leap_mark_by_symbol(positions):
    """Long-call MARK per symbol — the basis [[core-leap-sleeve]]'s caps are written
    against. Distinct from assignment notional and from underlying notional (FW-8.4)."""
    out = {}
    for p in positions:
        if p.get("instrument") != "option" or not _is_open(p):
            continue
        o = p.get("option") or {}
        if o.get("type") == "call" and option_side(p) == "long" and p.get("mark"):
            out[p["symbol"]] = out.get(p["symbol"], 0.0) + float(p["mark"])
    return out
