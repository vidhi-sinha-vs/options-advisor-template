"""Normalized record storage layer.

Persists normalized position and trade records as JSON files under a store
directory:
    <store_dir>/positions/<key>.json   -- current holdings (re-dropping MERGES in place)
    <store_dir>/trades/<key>.json      -- trade history (append-only, deduped by content)

Positions are keyed by (broker, symbol, instrument, option-signature) so that
dropping a fresh snapshot of the same holding overwrites the stale one. Distinct
option legs (different strike/expiry/side) are distinct records.

Account-value snapshots (net-worth monitor, build 2026-08-02) live in
    <store_dir>/snapshots/<broker>__<as_of>.json  -- an append-forward SERIES
keyed by (broker, as_of): each dated snapshot is its own record so the series
accumulates history; re-dropping the same broker+date corrects in place.

Named `datastore` (not `store`) to avoid shadowing the store/ data directory.
"""
import hashlib
import json
import os
import re
from pathlib import Path

_REQUIRED_POSITION = ("broker", "symbol", "instrument", "quantity", "as_of")
_REQUIRED_TRADE = ("broker", "symbol", "action", "instrument", "quantity", "price", "timestamp")
_REQUIRED_OPTION = ("type", "strike", "expiration", "side")
_REQUIRED_SNAPSHOT = ("broker", "as_of", "total_value", "source")
# The net-worth series started with three brokers; audit F-B4 widened it to
# every live account identifier the position store actually uses — accounts
# outside the list could structurally never hold a snapshot, so the series could not
# represent the book it claims to measure. An unknown broker is still a typo
# until she says otherwise — reject rather than silently grow a new series.
_SNAPSHOT_BROKERS = ("fidelity", "fidelity-blink", "fidelity-hsa",
                     "fidelity-roth", "robinhood", "tradestation")
# Entry greeks on an option TRADE. The position
# store only ever holds the CURRENT greeks, so the delta she opened a LEAP at —
# the number the FW-2.6 0.80–0.85 gate and FW-5.7's 0.92 line are judged
# against — was never recorded. `delta` / `iv` / `greeks_source` are
# RECOMMENDED on the trade's option block, never required, never defaulted.
# Provenance is mandatory whenever a value is stated: "broker" = the broker's
# print on the fill card, "delayed" = a delayed quote read later, "stated" =
# her word, "model" = computed here — an ESTIMATE, and readouts label it so.
# Two fabricated numbers reached live advice in one week before memory facts
# carried a source; a trade's greeks get the same field from day one.
GREEKS_SOURCES = ("broker", "delayed", "stated", "model")


def is_open(rec):
    """True when a position still has exposure.

    Canonical home for this predicate. It used to live only in `bookrisk`, so
    `portfolio.check_freshness` had no access to it and warned about closed legs
    — 9 of 9 of its warnings were false positives (audit 2026-07-29, F-A10b).
    Quantity is the test, not `status`: only 7 of the 13 zero-quantity records in
    the live store carry a status marker.
    """
    return rec.get("quantity") not in (0, None)


def _slug(text):
    return re.sub(r"[^A-Za-z0-9.+-]", "_", str(text))


def _option_sig(rec):
    o = rec["option"]
    return f"{o['type']}{o['strike']}_{o['expiration']}_{o['side']}"


def _check_required(rec, required, label):
    missing = [f for f in required if f not in rec or rec[f] is None]
    if missing:
        raise ValueError(f"{label} missing required field(s): {', '.join(missing)}")
    if rec["instrument"] == "option":
        if "option" not in rec or not isinstance(rec["option"], dict):
            raise ValueError(f"{label} with instrument=option requires an 'option' block")
        # None-aware, matching the top-level check above. Membership alone let
        # `strike: None` through, which stored as `...putNone_None...json` and
        # collided two different null-strike legs onto one record — while
        # SKILL.md:82-83 says such a record cannot be stored at all
        # (audit 2026-07-29, F-A4).
        opt_missing = [f for f in _REQUIRED_OPTION
                       if f not in rec["option"] or rec["option"][f] is None]
        if opt_missing:
            raise ValueError(f"{label} option block missing: {', '.join(opt_missing)}")



# ---------------------------------------------------------------- B-019
# ONE canonical answer to "is this leg long or short, and how many contracts?"
#
# The store grew TWO conventions for a short option: a NEGATIVE quantity
# (-1) and a POSITIVE quantity with side="short".
# Consumers disagreed about which was authoritative, and the disagreement was
# silent: `screener._held_capacity` under-counted existing coverage, and
# `bookrisk.stress_book` multiplies by the SIGNED quantity, so a positive-quantity
# short call stressed as if it were LONG — a wrong number in a live book-risk
# report. Normalise on write (below), and resolve BOTH conventions on read so
# legacy records never need rewriting.


def option_side(rec):
    """"long" | "short" for an option leg, else None.

    A negative quantity WINS over a contradictory `side`: the sign is physical,
    while `side` is a label that has actually been wrong in this store.
    """
    if (rec.get("instrument") or rec.get("type")) != "option":
        return None
    try:
        q = float(rec.get("quantity") or 0)
    except (TypeError, ValueError):
        q = 0.0
    if q < 0:
        return "short"
    side = (rec.get("option") or {}).get("side")
    if side in ("long", "short"):
        return side
    return "long" if q > 0 else None


def signed_contracts(rec):
    """Contracts as a SIGNED number: negative short, positive long.

    Equity passes through unchanged (shares, already signed). This is what any
    directional calculation must use — never the raw `quantity`.
    """
    try:
        q = float(rec.get("quantity") or 0)
    except (TypeError, ValueError):
        return 0
    if (rec.get("instrument") or rec.get("type")) != "option":
        return q
    return -abs(q) if option_side(rec) == "short" else abs(q)


def contract_count(rec):
    """Magnitude only — for obligations, coverage and capacity."""
    return abs(signed_contracts(rec))


def _normalise_option_sign(rec):
    """Write-side normalisation: ONE convention going forward.

    Positive magnitude + an explicit `side`. Meaning is preserved exactly —
    `signed_contracts` returns the same value before and after.
    """
    if (rec.get("instrument") or rec.get("type")) != "option":
        return rec
    try:
        q = float(rec.get("quantity") or 0)
    except (TypeError, ValueError):
        return rec
    existing = (rec.get("option") or {}).get("side")
    # Only INFER a side when the sign makes it unambiguous (negative = short).
    # A positive quantity with no `side` stays invalid: under the old convention
    # it could be either, and guessing "long" there would quietly turn a record
    # the validator is supposed to reject into a plausible-looking one.
    if existing not in ("long", "short") and q >= 0:
        return rec
    side = option_side(rec)
    if side is None:
        return rec
    opt = dict(rec.get("option") or {})
    opt["side"] = side
    rec["option"] = opt
    try:
        rec["quantity"] = abs(float(rec["quantity"])) if rec.get("quantity") is not None else rec.get("quantity")
    except (TypeError, ValueError):
        return rec
    if float(rec["quantity"]).is_integer():
        rec["quantity"] = int(rec["quantity"])
    return rec


def validate_position(rec):
    rec = _normalise_option_sign(rec)   # before the check: a negative quantity SUPPLIES `side`
    _check_required(rec, _REQUIRED_POSITION, "position")
    return rec


def _check_trade_greeks(rec):
    """Entry greeks on a trade's option block: optional, typed, and SOURCED.

    A missing field stays missing — nothing here fills a default. A stated
    `delta` or `iv` with no `greeks_source` is refused ("provenance is
    required"), and `greeks_source` must be exactly one of GREEKS_SOURCES: an
    unknown word is a typo until she says otherwise, not a fifth category.
    Legacy trades without the block pass through untouched.
    """
    if rec.get("instrument") != "option":
        return
    opt = rec.get("option")
    if not isinstance(opt, dict):
        return                          # _check_required reports the missing block
    src = opt.get("greeks_source")
    if src is not None and src not in GREEKS_SOURCES:
        raise ValueError(
            f"trade option.greeks_source {src!r} is not one of {GREEKS_SOURCES}")
    stated = [k for k in ("delta", "iv") if opt.get(k) is not None]
    bad = [k for k in stated if not _is_number(opt[k])]
    if bad:
        raise ValueError(
            f"trade option.{bad[0]} must be a number, got {opt[bad[0]]!r}")
    if stated and src is None:
        raise ValueError(
            f"trade option.{stated[0]} stated without option.greeks_source — "
            f"provenance is required (one of {GREEKS_SOURCES}); omit the value "
            "entirely if its source is unknown, never guess one")


def validate_trade(rec):
    rec = _normalise_option_sign(rec)   # before the check: a negative quantity SUPPLIES `side`
    _check_required(rec, _REQUIRED_TRADE, "trade")
    _check_trade_greeks(rec)
    return rec


def _position_key(rec):
    parts = [rec["broker"], rec["symbol"], rec["instrument"]]
    if rec["instrument"] == "option":
        parts.append(_option_sig(rec))
    return _slug("__".join(parts))


def _trade_key(rec):
    sig = "|".join(str(rec.get(f)) for f in _REQUIRED_TRADE)
    if rec.get("instrument") == "option" and isinstance(rec.get("option"), dict):
        sig += "|" + _option_sig(rec)
    digest = hashlib.sha1(sig.encode()).hexdigest()[:12]
    return _slug(f"{rec['symbol']}__{rec['timestamp']}__{digest}")


def _write(rec, subdir, key):
    subdir.mkdir(parents=True, exist_ok=True)
    path = subdir / f"{key}.json"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(rec, indent=2, sort_keys=True))
    try:
        os.replace(tmp, path)          # atomic; a crash can't truncate the record
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    return path


# Fields that accumulate decision state rather than describing the current
# snapshot. A broker refresh legitimately omits every one of them, and `note` is
# not even in the documented schema (INGESTION.md:27-52) — so the *compliant*
# re-drop was the destructive one. 59% of store/positions' bytes lived here.
_STICKY_TOP = ("note", "close_note", "closed_on", "status", "realized_pnl",
               "close_price", "note_refresh", "cost_basis", "source", "raw_ref")
_STICKY_OPTION = ("delta", "iv", "theta", "gamma", "vega", "open_interest",
                  "bid", "ask", "mark", "_greeks_stale")


def _merge_position(old, new):
    """Carry accumulated state forward onto a fresh snapshot.

    `new` wins on anything it actually states; `old` supplies what `new` omits.
    Explicit `None` in `new` is treated as "no value supplied", not "erase" —
    the ingest path cannot distinguish them and erasing is unrecoverable
    (store/ is gitignored, so there is no history and no backup).
    """
    merged = dict(old)
    for k, v in new.items():
        if k == "option":
            continue
        if v is not None:
            merged[k] = v

    for k in _STICKY_TOP:
        if new.get(k) is None and old.get(k) is not None:
            merged[k] = old[k]

    if isinstance(old.get("option"), dict) or isinstance(new.get("option"), dict):
        o_old = old.get("option") or {}
        o_new = new.get("option") or {}
        o = dict(o_old)
        for k, v in o_new.items():
            if v is not None:
                o[k] = v
        for k in _STICKY_OPTION:
            if o_new.get(k) is None and o_old.get(k) is not None:
                o[k] = o_old[k]
        merged["option"] = o

    return merged


def _load_all(subdir):
    if not subdir.exists():
        return []
    return [json.loads(p.read_text()) for p in sorted(subdir.glob("*.json"))]


def _normalise_close_state(rec, key):
    """A stored close is one state, not loose fields (QF-028).

    Stamps `status`="closed" only in the unambiguous state: no stated status,
    a `closed_on` date, and no remaining quantity — a false
    unstored-close flag came from exactly that shape reading as open. An
    explicitly stated status always wins (reopen is a legal state change), and
    a leg with quantity remaining is a PARTIAL close, not a closed one. The
    inverse (`status`="closed" with no `closed_on`) is refused, not repaired:
    every real close has a broker fill date, and inventing one would launder it.
    """
    if (rec.get("status") is None and rec.get("closed_on")
            and not rec.get("quantity")):
        rec["status"] = "closed"
    elif rec.get("status") == "closed" and not rec.get("closed_on"):
        raise ValueError(
            f"position {key}: status='closed' with no closed_on date — supply "
            "the close date from the broker fill; a dateless close is "
            "unauditable")
    return rec


def save_position(rec, store_dir):
    """Store or update a position, MERGING onto any existing record.

    Re-dropping a holding is the documented update path (INGESTION.md:90-91).
    It used to be an unconditional whole-file overwrite, so a thinner snapshot
    silently deleted greeks, cost basis and the accumulated `note`, and could
    move `as_of` backwards or resurrect a closed position as open
    (audit 2026-07-29, F-A10).
    B-036: re-opening a contract the store holds as CLOSED does not merge —
    the closed lifecycle is archived (see `_archive_closed_lifecycle`) and the
    new leg is written fresh, so its realized P&L is counted exactly once.
    """
    validate_position(rec)
    subdir = Path(store_dir) / "positions"
    key = _position_key(rec)
    path = subdir / f"{key}.json"

    if path.exists():
        old = json.loads(path.read_text())
        _check_as_of_not_regressing(old, rec, key)
        if _is_closed_lifecycle(old) and is_open(rec):
            _archive_closed_lifecycle(old, path, key)
            return _write(_normalise_close_state(rec, key), subdir, key)
        # QF-065: a FULL close (closed_on set, quantity to zero)
        # carries no lot to restate — the credit/debit stays as the lifecycle's
        # basis and realized_pnl carries the result — so the two carry guards
        # below do not apply to it. Without this, QF-064 refused every
        # buy-to-close the morning after it landed.
        full_close = bool(rec.get("closed_on")) and not rec.get("quantity")
        # QF-019: a quantity change with no restated cost_basis must not carry
        # the old basis silently — that stale carry made the loss-trigger sweep
        # compute credit-per-contract on the wrong lot count (a
        # phantom fire; the inverse error would MASK a real fire). The
        # caller has the new fill and must restate the TOTAL basis; guessing or
        # deriving one here would launder it (B-019 precedent).
        if (not full_close
                and rec.get("quantity") is not None
                and old.get("quantity") is not None
                and rec.get("quantity") != old.get("quantity")
                and rec.get("cost_basis") is None
                and old.get("cost_basis") is not None):
            raise ValueError(
                f"{key}: quantity changed {old.get('quantity')} -> "
                f"{rec.get('quantity')} without a restated total cost_basis — "
                "restate it (old basis covers the old lot count only)")
        # QF-064: the same carry with the OLD TOTAL passed back explicitly. An
        # assignment once cut the lot and re-sent the pre-assignment
        # basis unchanged; it read as "restated" and sat wrong for weeks. A
        # lot count cannot move while the total cost stays to the cent unless
        # shares arrived at zero cost, so an unchanged total is the carry.
        if (not full_close
                and rec.get("quantity") is not None
                and old.get("quantity") is not None
                and rec.get("quantity") != old.get("quantity")
                and rec.get("cost_basis") is not None
                and old.get("cost_basis") is not None
                and float(rec["cost_basis"]) == float(old["cost_basis"])):
            raise ValueError(
                f"{key}: quantity changed {old.get('quantity')} -> "
                f"{rec.get('quantity')} but cost_basis {rec['cost_basis']} is "
                "the OLD total carried unchanged — restate it from the broker's "
                "figure at the time of the fill or assignment")
        rec = _merge_position(old, rec)

    rec = _normalise_close_state(rec, key)
    return _write(rec, subdir, key)


def _is_closed_lifecycle(rec):
    return (rec.get("status") == "closed"
            or (rec.get("quantity") in (0, 0.0) and bool(rec.get("closed_on"))))


def _archive_closed_lifecycle(old, path, key):
    """Move a closed record aside so a re-open starts a NEW lifecycle (B-036).

    Merging a fresh fill onto a closed record carried the dead lifecycle's
    closed_on / close_note / realized_pnl / close_price onto the live leg, and
    its realized P&L was double-counted, zero-counted, or overwritten on the
    next close (a re-opened short call left a realized gain uncounted for
    weeks). The archive name is
    `<key>__archived-closed-<closed_on>.json`, which `_load_all` still picks up
    as a closed record. Two refusals, never a guess: a close with no date is
    unauditable, and an existing archive is never suffix-guessed around —
    store/ has no history, so a wrong move is unrecoverable.
    """
    closed_on = old.get("closed_on")
    if not closed_on:
        raise ValueError(
            f"position {key}: closed lifecycle has no closed_on — supply the "
            "close date before re-opening; a dateless close is unauditable")
    archive = path.with_name(f"{key}__archived-closed-{_slug(closed_on)}.json")
    if archive.exists():
        raise ValueError(
            f"position {key}: archive {archive} already exists — refusing to "
            "overwrite or rename around it; resolve the collision by hand")
    os.replace(path, archive)          # atomic; the closed record is never copied
    return archive


def _check_as_of_not_regressing(old, new, key):
    """Refuse a snapshot older than what is stored.

    A backwards `as_of` means an old screenshot is being re-dropped over fresh
    data. There is no history to recover from, so this fails rather than warns.
    """
    o, n = old.get("as_of"), new.get("as_of")
    if not o or not n:
        return
    try:
        from datetime import date
        if date.fromisoformat(str(n)) < date.fromisoformat(str(o)):
            raise ValueError(
                f"position {key}: refusing to store as_of={n}, older than the "
                f"stored as_of={o}. This looks like an older snapshot being "
                f"re-dropped over fresher data; store/ has no history to undo it. "
                f"Confirm the date, or delete the record first if you really mean it."
            )
    except ValueError as e:
        if "refusing to store" in str(e):
            raise
        return                          # unparseable dates: leave it to completeness


def load_positions(store_dir):
    return _load_all(Path(store_dir) / "positions")


def save_trade(rec, store_dir):
    validate_trade(rec)
    return _write(rec, Path(store_dir) / "trades", _trade_key(rec))


def load_trades(store_dir):
    return _load_all(Path(store_dir) / "trades")


# ------------------------------------------- account-value snapshots (2026-08-02)
# The net-worth monitor's data stream. store/ is gitignored, so dollar values
# never leave the machine. The monitor is a MEASURING stick (see
# memory/monthly-networth-target.md HARD RULE): nothing here feeds a gate.


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate_snapshot(rec):
    rec = dict(rec)
    rec.setdefault("record_type", "snapshot")
    if rec["record_type"] != "snapshot":
        raise ValueError(f"snapshot has record_type={rec['record_type']!r}, expected 'snapshot'")
    missing = [f for f in _REQUIRED_SNAPSHOT if f not in rec or rec[f] is None]
    if missing:
        raise ValueError(f"snapshot missing required field(s): {', '.join(missing)}")
    if rec["broker"] not in _SNAPSHOT_BROKERS:
        raise ValueError(
            f"snapshot broker {rec['broker']!r} is not one of {_SNAPSHOT_BROKERS} "
            f"(the account series on file); confirm before adding a new series")
    if not _is_number(rec["total_value"]) or rec["total_value"] <= 0:
        raise ValueError(f"snapshot total_value must be a number > 0, got {rec['total_value']!r}")
    from datetime import date
    try:
        date.fromisoformat(str(rec["as_of"]))
    except ValueError:
        raise ValueError(f"snapshot as_of {rec['as_of']!r} is not an ISO date (YYYY-MM-DD)")
    # net_contributions: SHE-STATED deposits(+)/withdrawals(-) since the prior
    # snapshot. Absent = UNKNOWN — never default it to 0, which would silently
    # claim "no deposits" and corrupt every ex-contributions delta.
    if "net_contributions" in rec and rec["net_contributions"] is not None \
            and not _is_number(rec["net_contributions"]):
        raise ValueError(
            f"snapshot net_contributions must be a number when stated, got "
            f"{rec['net_contributions']!r}; omit the field entirely when unknown")
    # components: the broker's OWN per-bucket breakdown (cash, equities, ...)
    # as read from the same screen as total_value. Optional, but when present
    # each value must be a number — it feeds crosscheck_snapshot (F-B4).
    comp = rec.get("components")
    if comp is not None:
        if not isinstance(comp, dict) or not comp:
            raise ValueError("snapshot components must be a non-empty mapping "
                             "of bucket name -> value when stated")
        bad = [k for k, v in comp.items() if not _is_number(v)]
        if bad:
            raise ValueError(
                f"snapshot components carry non-numeric value(s): {', '.join(bad)}")
    return rec


def crosscheck_snapshot(rec, tolerance_pct=0.1):
    """Compare a snapshot's stated total against the broker's own breakdown.

    Audit 2026-08-07, F-B4: the one genuine cross-total ever performed (a
    re-mark) was done by hand and stored in a free-text
    note no code reads. This is that check as code. It compares total_value to
    sum(components) — BOTH transcribed from the broker's own screen — and
    reports the gap.

    Deliberately narrow: it does NOT sum stored position marks against the
    total, because `mark` currently has three incompatible documented meanings
    (same audit, same finding) and a checker built on an ambiguous field
    manufactures false confidence. When components are absent it says the
    check is unavailable rather than passing silently.
    """
    comp = rec.get("components")
    if not isinstance(comp, dict) or not comp:
        return {"available": False,
                "reason": ("no components stated — cross-total not computable; "
                           "capture the broker's own breakdown alongside the "
                           "total to enable this check")}
    total = rec["total_value"]
    s = sum(comp.values())
    gap = round(total - s, 2)
    ok = abs(gap) <= (tolerance_pct / 100.0) * abs(total)
    return {"available": True, "stated_total": total,
            "components_sum": round(s, 2), "gap": gap,
            "within_tolerance": ok, "tolerance_pct": tolerance_pct}


def save_snapshot(rec, store_dir):
    """Append a dated per-broker account-value snapshot to the series.

    Keyed by (broker, as_of): distinct dates accumulate history; the same
    broker+date corrects in place. Same regression guard as positions — a
    snapshot older than the broker's latest looks like a stale figure being
    dropped as current, and store/ has no history to undo it.
    """
    rec = validate_snapshot(rec)
    from datetime import date
    new_day = date.fromisoformat(str(rec["as_of"]))
    for old in load_snapshots(store_dir):
        if old.get("broker") != rec["broker"]:
            continue
        try:
            old_day = date.fromisoformat(str(old.get("as_of")))
        except (TypeError, ValueError):
            continue
        if new_day < old_day:
            raise ValueError(
                f"snapshot {rec['broker']}: refusing to store as_of={rec['as_of']}, "
                f"older than the stored as_of={old.get('as_of')}. This looks like a "
                f"stale figure being dropped as current; confirm the date, or delete "
                f"the newer record first if you really mean a historical backfill."
            )
    key = _slug(f"{rec['broker']}__{rec['as_of']}")
    return _write(rec, Path(store_dir) / "snapshots", key)


def load_snapshots(store_dir):
    return _load_all(Path(store_dir) / "snapshots")
