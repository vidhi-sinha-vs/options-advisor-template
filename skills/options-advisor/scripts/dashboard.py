"""Local P&L / income / net-worth dashboard — the monitor's rendering surface.

A dashboard for P&L and income, with machinery that keeps it up to date.
Two layers, both importable:

    build_model(store_dir, memory_dir, today=None) -> dict   # numbers, no HTML
    render_html(model) -> str                                 # HTML, no I/O
    write_dashboard(store_dir, memory_dir, out_path=None, today=None) -> path
    needs_regen(store_dir, out_path, memory_dir=None, today=None) -> bool

PURE READER. It reads store/ and memory/, fetches nothing, and writes exactly
two files, atomically, side by side: <store_dir>/dashboard/index.html and
its model sidecar model.json (the build_model dict). store/ is gitignored, so
every dollar figure they carry stays on the machine (CLAUDE.md rule 2); the
CLI refuses an --out outside the store unless told otherwise explicitly.

STALENESS is input- AND day-aware: the page stamps the `today` it was built
for (<meta name="dashboard-today">) because DTE, "expiration passed" and
check_freshness all move with the calendar; needs_regen reads that stamp and
the mtimes of exactly the inputs build_model reads (store/positions,
store/snapshots, store/scan/last_scan.json, memory/book-risk-params.md).

MONITOR RULES (reference/PORTFOLIO.md, HARD RULE): a measuring stick, never a
sizing input. Nothing here feeds a gate, a size, or a recommendation, and the
page carries no pacing, no run-rate, no "you should". The three realized
buckets are always shown separately and never summed; interest is reported
unavailable-with-reason (that is what `portfolio.summarize_realized` returns);
the household composite is dated by its OLDEST component; `net_contributions`
absent means unknown, never zero; closed legs lacking `realized_pnl` are
counted as visible debt, never skipped.

NO NEW STRATEGY CONSTANT. Freshness thresholds come from
`portfolio.check_freshness`; the loss-line multiple comes from the
`book-risk-params` memory fact through `bookrisk.parse_book_risk_params`
(the same path `screener._loss_triggers_from_store` takes); the snapshot
alignment tolerance is `portfolio`'s own. Sleeve / collateral caps live in
prose facts that are not machine-readable, so the page shows the computed
percentages and says so instead of hardcoding a number.

Every section degrades to {"available": False, "reason": ...} rather than
raising, and the CLI always exits 0 so the Stop hook it runs from can never
wedge a turn.
"""
import argparse
import html as _html
import json
import math
import os
import re
import sys
import traceback
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import portfolio  # noqa: E402  (module attr reuse: _BLEND_TOLERANCE_DAYS)
from datastore import (is_open, load_positions, load_snapshots,  # noqa: E402
                       option_side, signed_contracts)
from portfolio import check_freshness, networth_report, summarize_realized  # noqa: E402

_EXPIRY_WINDOW_DAYS = 60        # DISPLAY window for the expiry calendar — not a strategy number
# Exactly what build_model reads — store/trades is NOT read here, so it is not watched.
_STORE_INPUTS = ("positions", "snapshots", os.path.join("scan", "last_scan.json"))
_FACT_INPUTS = ("book-risk-params",)     # memory facts read (via _loss_multiple)
_TODAY_META = "dashboard-today"          # <meta name=...> carrying the page's build date
_MODEL_SIDECAR = "model.json"
_BUCKET_LABELS = {"option_premium_realized": "option premium (realized)",
                  "assignment_equity_realized": "assignment / equity (realized)"}
_MONITOR_RULE = "measuring stick, never a sizing input"
_PRIVACY_NOTE = "this file lives in store/ and is never synced"


# ------------------------------------------------------------------ helpers

def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _today(today):
    if isinstance(today, date):
        return today
    return date.fromisoformat(today) if today else date.today()


def _iso(d):
    try:
        return date.fromisoformat(str(d))
    except (TypeError, ValueError):
        return None


def _is_closed(p):
    """Same predicate `portfolio._realized_income_buckets` uses."""
    return (str(p.get("status", "")).lower() == "closed"
            or p.get("quantity") in (0, 0.0))


def _unavailable(reason):
    return {"available": False, "reason": reason}


def _section(fn, label):
    """A broken source becomes an unavailable block, never a crash."""
    try:
        return fn()
    except Exception as e:  # noqa: BLE001 — the page must always render
        return _unavailable(f"{label} could not be read — {type(e).__name__}: {e}")


def _contracts(p):
    return abs(signed_contracts(p))


def _mark_total(p):
    """Current value in dollars. Top-level `mark` is the ingest-validated
    field and wins; `option.mark` (per contract) is the fallback (QF-018)."""
    top = _f(p.get("mark"))
    if top is not None:
        return abs(top)
    if p.get("instrument") == "option":
        per = _f((p.get("option") or {}).get("mark"))
        if per is not None:
            return abs(per) * 100.0 * _contracts(p)
    return None


def _leg_desc(p):
    o = p.get("option") or {}
    if p.get("instrument") != "option":
        return "equity"
    strike = _f(o.get("strike"))
    s = f"{strike:g}" if strike is not None else "?"
    return f"{option_side(p) or '?'} {s}{'C' if o.get('type') == 'call' else 'P'} {o.get('expiration', '?')}"


# --------------------------------------------------------------- data layer

def _loss_multiple(memory_dir):
    """Her multiple from `book-risk-params` — the `_loss_triggers_from_store`
    path (get_fact -> parse_book_risk_params). Never a guessed level."""
    from usermemory import get_fact
    from bookrisk import parse_book_risk_params
    fact = get_fact(memory_dir, "book-risk-params")
    if fact is None:
        return _unavailable("memory fact 'book-risk-params' not found — no loss line "
                            "is drawn on a guessed multiple")
    try:
        params = parse_book_risk_params(fact["body"])
    except ValueError as exc:
        return _unavailable(f"memory fact 'book-risk-params' body is malformed — {exc}")
    mult = params.get("loss_trigger_multiple")
    if not mult:
        return _unavailable("loss_trigger_multiple not set in 'book-risk-params'")
    return {"available": True, "multiple": float(mult),
            "source": "memory fact book-risk-params (stated)"}


def _realized(store_dir, positions):
    closed = [p for p in positions if _is_closed(p)]
    if not closed:
        return _unavailable("no closed position records stored — realized figures "
                            "come only from the structured realized_pnl field on a close")
    income = summarize_realized(store_dir)["realized_income"]
    with_pnl = [p for p in closed if _num(p.get("realized_pnl"))]

    # Per symbol x broker TOTALS only. No win/loss counts and no capture
    # histogram (review findings 2026-09-04): a rolled short leg is stored as a
    # closed leg whose realized_pnl is the buyback (negative) while the roll
    # credit sits on a NEW record, so any leg-level statistic reads every roll
    # as a loss. The sum is honest; the counts would not be.
    per = {}
    for p in with_pnl:
        key = (p.get("symbol", "?"), p.get("broker", "?"))
        e = per.setdefault(key, {"symbol": key[0], "broker": key[1], "realized": 0.0,
                                 "legs": 0, "option_legs": 0, "equity_legs": 0})
        e["realized"] += float(p["realized_pnl"])
        e["legs"] += 1
        e["option_legs" if p.get("instrument") == "option" else "equity_legs"] += 1
    per_symbol = sorted(per.values(), key=lambda e: (e["symbol"], e["broker"]))
    return {
        "available": True,
        "by_month": income["by_month"],
        "totals": income["totals"],
        "interest": income["interest"],
        "closed_missing_realized_pnl": income["closed_missing_realized_pnl"],
        "closed_with_realized_pnl": len(with_pnl),
        "per_symbol": per_symbol,
        "per_symbol_note": ("sums only — leg-level realized_pnl does not pair a roll's "
                            "buyback with its new credit, so no per-leg win/loss count "
                            "or capture statistic is shown"),
        "note": income["note"],
    }


_ROW_ORDER = {("equity", None): 0, ("option", "long-call"): 1, ("option", "short-call"): 2,
              ("option", "long-put"): 3, ("option", "short-put"): 4}
_NO_QUALIFYING_LONG = "no qualifying long call (expiry order)"


def _open_row(p, today, loss_line):
    o = p.get("option") or {}
    side = option_side(p)
    qty = signed_contracts(p)
    basis = _f(p.get("cost_basis"))
    mark = _mark_total(p)
    row = {"symbol": p.get("symbol"), "broker": p.get("broker"),
           "instrument": p.get("instrument"), "side": side,
           "signed_quantity": int(qty) if float(qty).is_integer() else qty,
           "as_of": p.get("as_of"), "option": None, "dte": None,
           "credit": None, "basis": None, "mark": mark, "unrealized": None,
           "mark_multiple": None, "capture_so_far": None, "loss_line_hit": None,
           "covered_by": None, "covers": None, "pairing_note": None, "desc": _leg_desc(p),
           "missing": []}
    if p.get("instrument") == "option":
        row["option"] = {"type": o.get("type"), "strike": _f(o.get("strike")),
                         "expiration": o.get("expiration"), "side": side}
        exp = _iso(o.get("expiration"))
        row["dte"] = (exp - today).days if exp else None
    if mark is None:
        row["missing"].append("mark")
    if basis is None:
        row["missing"].append("cost_basis")
    if p.get("instrument") == "option" and side == "short":
        credit = abs(basis) if basis else None
        row["credit"] = credit
        if credit and mark is not None:
            row["unrealized"] = credit - mark
            row["mark_multiple"] = mark / credit
            row["capture_so_far"] = 1.0 - mark / credit
            if loss_line.get("available"):
                row["loss_line_hit"] = row["mark_multiple"] >= loss_line["multiple"]
    elif qty >= 0:
        row["basis"] = basis
        if basis is not None and mark is not None:
            row["unrealized"] = mark - basis
    else:
        row["basis"] = basis
        row["missing"].append("short-equity P&L not computed")
    return row


def _open_book(positions, today, loss_line):
    open_legs = [p for p in positions if is_open(p)]
    if not open_legs:
        return _unavailable("no open positions stored")
    by_broker, pairs = {}, 0
    for p in open_legs:
        by_broker.setdefault(p.get("broker", "?"), []).append(p)
    out = {}
    for broker, legs in sorted(by_broker.items()):
        rows = [_open_row(p, today, loss_line) for p in legs]
        rows.sort(key=lambda r: (r["symbol"] or "", _ROW_ORDER.get(_row_kind_row(r), 9),
                                 (r["option"] or {}).get("strike") or 0,
                                 (r["option"] or {}).get("expiration") or ""))
        pairs += _pair_pmcc(rows)
        marks = [r["mark"] for r in rows if r["mark"] is not None]
        unreal = [r["unrealized"] for r in rows if r["unrealized"] is not None]
        out[broker] = {"rows": rows,
                       "totals": {"legs": len(rows), "mark": sum(marks),
                                  "legs_with_mark": len(marks),
                                  "unrealized": sum(unreal),
                                  "legs_with_unrealized": len(unreal),
                                  "loss_line_hits": sum(1 for r in rows if r["loss_line_hit"])}}
    return {"available": True, "by_broker": out, "pmcc_pairs": pairs,
            "loss_line": loss_line, "brokers": sorted(out)}


def _row_kind_row(r):
    if r["instrument"] != "option":
        return ("equity", None)
    return ("option", f"{r['side'] or 'long'}-{(r['option'] or {}).get('type', 'call')}")


def _pair_pmcc(rows):
    """PMCC pairing within one broker's rows (mutates them). A short call is
    covered by a long call on the same symbol ONLY when the long expires on or
    after the short — a long that expires first leaves the short naked on the
    day it goes. Contract counts are shown on both sides; a short call with
    long calls on the symbol but none qualifying is labeled, never "covered".
    A short call with NO long call at all is left unlabeled (a covered call
    against shares is a different structure, not a PMCC finding).
    Returns the number of short legs that found a qualifying long."""
    by_sym = {}
    for r in rows:
        if r["instrument"] == "option" and (r["option"] or {}).get("type") == "call":
            by_sym.setdefault(r["symbol"], {"long": [], "short": []})[r["side"]].append(r)
    pairs = 0
    for d in by_sym.values():
        if not (d["long"] and d["short"]):
            continue
        covered = {id(l): [] for l in d["long"]}
        for s in d["short"]:
            s_exp = _iso((s["option"] or {}).get("expiration"))
            quals = [l for l in d["long"]
                     if s_exp is not None
                     and (_iso((l["option"] or {}).get("expiration")) or date.min) >= s_exp]
            if not quals:
                s["pairing_note"] = _NO_QUALIFYING_LONG
                continue
            n_short = abs(s["signed_quantity"])
            n_long = sum(abs(l["signed_quantity"]) for l in quals)
            s["covered_by"] = (f"{n_short:g} short covered by {n_long:g} long "
                               f"({', '.join(l['desc'] for l in quals)})")
            for l in quals:
                covered[id(l)].append(s)
            pairs += 1
        for l in d["long"]:
            shorts = covered[id(l)]
            if shorts:
                n_short = sum(abs(s["signed_quantity"]) for s in shorts)
                l["covers"] = (f"{abs(l['signed_quantity']):g} long covers {n_short:g} short "
                               f"({', '.join(s['desc'] for s in shorts)})")
    return pairs


def _expiry_calendar(positions, today):
    opts = [p for p in positions if is_open(p) and p.get("instrument") == "option"]
    if not opts:
        return _unavailable("no open option legs stored")
    groups, beyond, expired, undated = {}, 0, [], 0
    for p in opts:
        exp = _iso((p.get("option") or {}).get("expiration"))
        if exp is None:
            undated += 1
            continue
        dte = (exp - today).days
        leg = {"broker": p.get("broker"), "symbol": p.get("symbol"),
               "side": option_side(p), "type": (p.get("option") or {}).get("type"),
               "strike": _f((p.get("option") or {}).get("strike")),
               "signed_quantity": signed_contracts(p), "dte": dte, "desc": _leg_desc(p)}
        if dte < 0:
            expired.append({**leg, "expiration": exp.isoformat()})
        elif dte > _EXPIRY_WINDOW_DAYS:
            beyond += 1
        else:
            groups.setdefault(exp.isoformat(), []).append(leg)
    out = []
    for d in sorted(groups):
        legs = sorted(groups[d], key=lambda l: (l["broker"] or "", l["symbol"] or ""))
        out.append({"expiration": d, "dte": (date.fromisoformat(d) - today).days, "legs": legs})
    return {"available": True, "groups": out, "window_days": _EXPIRY_WINDOW_DAYS,
            "window_label": f"next {_EXPIRY_WINDOW_DAYS} calendar days (display window, "
                            "not a strategy number)",
            "beyond_window": beyond, "expired_still_open": len(expired),
            "expired_legs": expired, "undated": undated}


def _networth(store_dir):
    report = networth_report(store_dir)
    if not report.get("available"):
        return report
    series = {}
    for s in load_snapshots(store_dir):
        if _iso(s.get("as_of")) is None or not _num(s.get("total_value")):
            continue
        series.setdefault(s["broker"], []).append({"as_of": str(s["as_of"]),
                                                   "total_value": float(s["total_value"])})
    for b in series:
        series[b].sort(key=lambda x: x["as_of"])
    tol = portfolio._BLEND_TOLERANCE_DAYS
    household_series, reason = _household_series(series, tol)
    return {"available": True, "per_broker": report["per_broker"],
            "household": report["household"], "household_delta": report["household_delta"],
            "series": series, "household_series": household_series,
            "household_series_reason": reason, "tolerance_days": tol,
            "brokers": sorted(series)}


def _household_series(series, tol):
    """Household points only where EVERY broker with a series has a snapshot
    within `tol` days of the anchor date AND the picked snapshots all lie
    within `tol` days of each other (the pairwise-spread rule of
    portfolio._blended_delta — nearest-to-anchor alone lets two brokers sit
    2x tol apart); each point is dated by its oldest component (house
    convention, same as networth_report)."""
    brokers = sorted(series)
    if len(brokers) < 2:
        return [], "household line needs at least two broker series"
    anchors = sorted({pt["as_of"] for b in brokers for pt in series[b]})
    seen, points = set(), []
    for a in anchors:
        ad = date.fromisoformat(a)
        picked = {}
        for b in brokers:
            cands = [pt for pt in series[b]
                     if abs((date.fromisoformat(pt["as_of"]) - ad).days) <= tol]
            if not cands:
                break
            picked[b] = min(cands, key=lambda pt: (abs((date.fromisoformat(pt["as_of"]) - ad).days),
                                                   pt["as_of"]))
        if len(picked) != len(brokers):
            continue
        days = [date.fromisoformat(pt["as_of"]) for pt in picked.values()]
        if (max(days) - min(days)).days > tol:
            continue
        key = tuple(sorted((b, pt["as_of"]) for b, pt in picked.items()))
        if key in seen:
            continue
        seen.add(key)
        points.append({"as_of": min(pt["as_of"] for pt in picked.values()),
                       "total_value": sum(pt["total_value"] for pt in picked.values()),
                       "components": {b: pt["as_of"] for b, pt in picked.items()}})
    points.sort(key=lambda p: p["as_of"])
    if not points:
        return [], (f"no date on which every broker with a series ({', '.join(brokers)}) "
                    f"has a snapshot within the {tol}-day alignment tolerance of each other — "
                    "per-broker lines are still honest")
    return points, None


def _data_age(today, broker_as_of, positions, scan_as_of):
    """The OLDEST input the page was built from — distinct from generated-at,
    which is only the render time. Components: oldest per-broker snapshot
    as_of, oldest OPEN-leg as_of, scan as_of. Unavailable-with-reason when no
    input carries a date."""
    open_dates = [d for d in (_iso(p.get("as_of")) for p in positions if is_open(p)) if d]
    snap_dates = [d for d in (_iso(v) for v in broker_as_of.values()) if d]
    comps = {"oldest_broker_snapshot_as_of": min(snap_dates).isoformat() if snap_dates else None,
             "oldest_open_leg_as_of": min(open_dates).isoformat() if open_dates else None,
             "scan_as_of": _iso(scan_as_of).isoformat() if _iso(scan_as_of) else None}
    dated = {k: v for k, v in comps.items() if v}
    if not dated:
        return {"available": False, "reason": "no dated input (no snapshots, open legs, or scan)",
                "components": comps}
    source, oldest = min(dated.items(), key=lambda kv: (kv[1], kv[0]))
    return {"available": True, "oldest_as_of": oldest, "source": source,
            "age_days": (today - date.fromisoformat(oldest)).days, "components": comps}


def _read_scan(store_dir):
    path = Path(store_dir) / "scan" / "last_scan.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def _attention(scan):
    if scan is None:
        return _unavailable("no store/scan/last_scan.json — run a scan to populate this readout")
    as_of = scan.get("as_of")

    def block(name, keep):
        b = scan.get(name)
        if not isinstance(b, dict):
            return _unavailable(f"'{name}' block absent from the scan stamp")
        if "available" in b and not b["available"]:
            return _unavailable(b.get("reason") or f"'{name}' reported unavailable")
        out = {"available": True}
        for k in keep:
            v = b.get(k)
            out[k] = v if isinstance(v, list) else []
            out[f"{k}_count"] = len(out[k])
        if "multiple" in b:
            out["multiple"] = b["multiple"]
        return out

    return {"available": True, "as_of": as_of,
            "loss_triggers": block("loss_triggers", ("fired", "watch", "unevaluable")),
            "price_levels": block("price_levels", ("fired", "watch", "manual", "unevaluable")),
            "dated_plans": block("dated_plans", ("overdue", "due_today", "upcoming", "manual"))}


def _sleeve(positions, networth):
    if not networth.get("available"):
        return _unavailable("no account-value snapshots — the sleeve readout is a share of "
                            "the latest robinhood snapshot")
    rh = (networth.get("series") or {}).get("robinhood")
    if not rh:
        return _unavailable("no robinhood snapshot stored — the sleeve and collateral shares "
                            "are computed against the latest robinhood account value")
    latest = rh[-1]
    base = latest["total_value"]
    leap_marks, leap_legs, leap_unmarked, coll, csp_legs = 0.0, 0, 0, 0.0, 0
    for p in positions:
        if not is_open(p) or p.get("broker") != "robinhood" or p.get("instrument") != "option":
            continue
        o = p.get("option") or {}
        side = option_side(p)
        if o.get("type") == "call" and side == "long":
            leap_legs += 1
            m = _mark_total(p)
            if m is None:
                leap_unmarked += 1
            else:
                leap_marks += m
        elif o.get("type") == "put" and side == "short":
            strike = _f(o.get("strike"))
            if strike is not None:
                csp_legs += 1
                coll += strike * 100.0 * _contracts(p)
    return {"available": True, "snapshot_as_of": latest["as_of"],
            "snapshot_value": base,
            "leap_marks": leap_marks, "leap_legs": leap_legs, "leap_unmarked": leap_unmarked,
            "leap_marks_pct": leap_marks / base * 100.0 if base else None,
            "csp_collateral": coll, "csp_legs": csp_legs,
            "csp_collateral_pct": coll / base * 100.0 if base else None,
            "cap_note": ("cap not machine-readable — see core-leap-sleeve / "
                         "csp-cap-structure facts")}


def build_model(store_dir, memory_dir, today=None):
    """All numbers, no HTML. Every section degrades to unavailable-with-reason."""
    store_dir, memory_dir = str(store_dir), str(memory_dir)
    t = _today(today)
    positions, positions_err = [], None
    try:
        positions = load_positions(store_dir)
    except Exception as e:  # noqa: BLE001
        positions_err = f"positions could not be read — {type(e).__name__}: {e}"
    if positions_err:
        loss_line = _unavailable(positions_err)
    else:
        loss_line = _section(lambda: _loss_multiple(memory_dir), "book-risk-params")

    def freshness():
        return check_freshness(positions, today=t)

    scan = _section(lambda: _read_scan(store_dir), "last_scan.json")
    scan_ok = not (isinstance(scan, dict) and scan.get("available") is False and "reason" in scan
                   and "could not be read" in scan["reason"])
    networth = _section(lambda: _networth(store_dir), "snapshots")

    broker_as_of = {b: v["as_of"] for b, v in (networth.get("per_broker") or {}).items()}
    scan_stamp = ({"available": True, "as_of": scan.get("as_of"),
                   "ranking_basis": scan.get("ranking_basis")}
                  if scan_ok and scan is not None else
                  _unavailable(scan["reason"] if isinstance(scan, dict) and not scan_ok
                               else "no store/scan/last_scan.json"))
    header = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "today": t.isoformat(),
        "broker_as_of": broker_as_of,
        "household_as_of": (networth.get("household") or {}).get("as_of"),
        "data_age": _section(lambda: _data_age(t, broker_as_of, positions, scan_stamp.get("as_of")),
                             "data age"),
        "brokers_without_snapshots": sorted({p.get("broker", "?") for p in positions if is_open(p)}
                                            - set(broker_as_of)),
        "freshness": _section(freshness, "freshness") if not positions_err else [],
        "positions_error": positions_err,
        "scan": scan_stamp,
    }
    if not isinstance(header["freshness"], list):
        header["freshness_error"] = header["freshness"].get("reason")
        header["freshness"] = []

    err = _unavailable(positions_err) if positions_err else None
    return {
        "header": header,
        "realized": err or _section(lambda: _realized(store_dir, positions), "realized income"),
        "open_book": err or _section(lambda: _open_book(positions, t, loss_line), "open book"),
        "expiry_calendar": err or _section(lambda: _expiry_calendar(positions, t), "expiry calendar"),
        "networth": networth,
        "attention": _section(lambda: _attention(scan if scan_ok else None), "attention"),
        "sleeve": err or _section(lambda: _sleeve(positions, networth), "sleeve"),
        "footer": {"monitor_rule": _MONITOR_RULE, "privacy": _PRIVACY_NOTE},
    }


# ------------------------------------------------------------ render layer
#
# Presentation follows the "August Ledger" idiom: a warm
# one-column editorial page — masthead, a compact "where the data stands"
# block, three DESCRIPTIVE tiles, per-symbol realized as horizontal tracks,
# serif display type over a sans body — with every fact the sections carried
# before. Nothing loads from outside the file: the font stacks name "Source
# Sans 3" / "Fraunces" first but fall back to system faces, and there is no
# <link>, no @import, no url(). Chart axes use round "nice" ticks (never a
# negative floor under all-positive data); legends are HTML lists under each
# chart, so nothing clips at a fixed SVG offset.

def _e(v):
    return _html.escape("" if v is None else str(v))


def _money(v):
    """Table figure: two decimals, no sign glyph (unchanged)."""
    if v is None:
        return "—"
    return f"{v:,.2f}"


def _dollars(v):
    """Tile / track figure: whole dollars with a $ (the Ledger idiom)."""
    if v is None:
        return "—"
    v = round(float(v))
    return f"-${abs(v):,.0f}" if v < 0 else f"${v:,.0f}"


def _pct(v, digits=1):
    return "—" if v is None else f"{v:.{digits}f}%"


def _mult(v):
    return "—" if v is None else f"{v:.2f}×"


def _unavail(block, label=""):
    return (f'<p class="unavailable">{_e(label)}unavailable — '
            f'{_e(block.get("reason", "no reason given"))}</p>')


def _table(inner):
    return f'<div class="table-wrap"><table>{inner}</table></div>'


# Series colours: distinct hues that read on the warm ground in both themes.
_PALETTE = ("#177245", "#3B6FD4", "#B07C2A", "#7C5CBF", "#A11212", "#6E8B9E")
_HOUSEHOLD_STROKE = "currentColor"
_TRACKS_SHOWN = 12                  # DISPLAY cap on the per-symbol tracks — the full table follows
_SHORT_LEG_WINDOW_DAYS = 14         # DISPLAY window for the open-short-legs tile — not a strategy number


def _nice_ticks(lo, hi, target=4):
    """Round gridline values bracketing [lo, hi]: a step from {1, 2, 2.5, 5}×10^k
    chosen so about `target` intervals cover the range, ticks at whole
    multiples of it — labels read as round numbers, never a raw min/mid/max."""
    lo, hi = float(lo), float(hi)
    if hi < lo:
        lo, hi = hi, lo
    if hi == lo:
        hi = lo + (abs(lo) * 0.1 or 1.0)
    raw = (hi - lo) / target
    mag = 10.0 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw - 1e-12)
    start = math.floor(lo / step + 1e-9) * step
    end = math.ceil(hi / step - 1e-9) * step
    n = int(round((end - start) / step))
    return [round(start + i * step, 10) + 0.0 for i in range(n + 1)]


def _tick_label(v, step):
    v = 0.0 if v == 0 else v            # no "-0"
    return f"{v:,.0f}" if step >= 1 else f"{v:,.2f}"


def _legend(items):
    """HTML legend under a chart: (label, colour, dashed, data_broker) per
    series. Flex-wrapped, so a long label wraps instead of clipping."""
    lis = []
    for label, color, dashed, broker in items:
        attr = f' data-broker="{_e(broker)}"' if broker else ""
        cls = "swatch dashed" if dashed else "swatch"
        lis.append(f'<li{attr}><span class="{cls}" style="--swatch:{color}"></span>{_e(label)}</li>')
    return '<ul class="legend">' + "".join(lis) + "</ul>"


def _svg_open(width, height, label):
    return (f'<svg class="chart" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
            f'preserveAspectRatio="xMinYMin meet" role="img" aria-label="{label}">')


def _svg_grouped_bars(months, series):
    """Grouped bars: one bar per bucket per month, side by side. Never a
    combined bar — the buckets are never summed. Axis on nice ticks; legend
    is an HTML list after the SVG."""
    if not months:
        return '<p class="muted">no dated months to chart</p>'
    keys = list(series)
    vals = [v for k in keys for v in series[k].values()]
    ticks = _nice_ticks(min(0.0, min(vals)), max(0.0, max(vals)))
    lo, hi, step = ticks[0], ticks[-1], ticks[1] - ticks[0]
    w_group, bar_w, left, top, plot_h = 36 * len(keys) + 24, 30, 76, 16, 200
    width, height = left + w_group * len(months) + 20, top + plot_h + 34

    def y(v):
        return top + plot_h - (v - lo) / (hi - lo) * plot_h

    parts = [_svg_open(width, height, "realized income by month, grouped bars")]
    for v in ticks:
        parts.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{width - 10}" y2="{y(v):.1f}" class="grid"/>'
                     f'<text x="{left - 6}" y="{y(v) + 4:.1f}" class="axis" text-anchor="end">{_tick_label(v, step)}</text>')
    for i, m in enumerate(months):
        x0 = left + i * w_group + 12
        parts.append(f'<g data-month="{_e(m)}">')
        for j, k in enumerate(keys):
            v = series[k].get(m, 0.0)
            yy, y0 = y(v), y(0.0)
            parts.append(f'<rect x="{x0 + j * 36}" y="{min(yy, y0):.1f}" width="{bar_w}" '
                         f'height="{abs(yy - y0):.1f}" fill="{_PALETTE[j % len(_PALETTE)]}">'
                         f'<title>{_e(m)} · {_e(_BUCKET_LABELS.get(k, k))}: {_money(v)}</title></rect>')
        parts.append(f'<text x="{x0 + (36 * len(keys)) / 2 - 3:.1f}" y="{top + plot_h + 18}" '
                     f'class="axis" text-anchor="middle">{_e(m)}</text></g>')
    parts.append("</svg>")
    parts.append(_legend([(_BUCKET_LABELS.get(k, k), _PALETTE[j % len(_PALETTE)], False, None)
                          for j, k in enumerate(keys)]))
    return "".join(parts)


def _svg_lines(series, household):
    """One polyline per broker (x = as_of); household line only where given.
    The floor is clamped at 0 when every value is >= 0 (an account-value
    chart once drew a negative floor); ticks are round; legend is HTML after the SVG."""
    all_pts = [(b, pt) for b, pts in series.items() for pt in pts]
    if not all_pts:
        return '<p class="muted">no snapshots to chart</p>'
    dates = [date.fromisoformat(pt["as_of"]) for _, pt in all_pts] + \
            [date.fromisoformat(pt["as_of"]) for pt in household]
    vals = [pt["total_value"] for _, pt in all_pts] + [pt["total_value"] for pt in household]
    d0, d1 = min(dates), max(dates)
    span = max((d1 - d0).days, 1)
    v_lo, v_hi = min(vals), max(vals)
    pad = (v_hi - v_lo) * 0.1 or max(abs(v_hi) * 0.05, 1.0)
    floor, ceiling = v_lo - pad, v_hi + pad
    if v_lo >= 0:
        floor = max(floor, 0.0)           # never a negative axis under all-positive data
    ticks = _nice_ticks(floor, ceiling)
    lo, hi, step = ticks[0], ticks[-1], ticks[1] - ticks[0]
    left, top, plot_w, plot_h = 90, 16, 640, 220
    width, height = left + plot_w + 20, top + plot_h + 34

    def x(d):
        return left + (date.fromisoformat(d) - d0).days / span * plot_w

    def y(v):
        return top + plot_h - (v - lo) / (hi - lo) * plot_h

    parts = [_svg_open(width, height, "account value by broker over time")]
    for v in ticks:
        parts.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{left + plot_w}" y2="{y(v):.1f}" class="grid"/>'
                     f'<text x="{left - 6}" y="{y(v) + 4:.1f}" class="axis" text-anchor="end">{_tick_label(v, step)}</text>')
    parts.append(f'<text x="{left}" y="{top + plot_h + 18}" class="axis">{d0.isoformat()}</text>'
                 f'<text x="{left + plot_w}" y="{top + plot_h + 18}" class="axis" text-anchor="end">{d1.isoformat()}</text>')
    legend = []
    for j, b in enumerate(sorted(series)):
        pts = series[b]
        color = _PALETTE[j % len(_PALETTE)]
        coords = " ".join(f"{x(pt['as_of']):.1f},{y(pt['total_value']):.1f}" for pt in pts)
        parts.append(f'<g data-broker="{_e(b)}"><polyline points="{coords}" fill="none" stroke="{color}" stroke-width="2"/>')
        for pt in pts:
            parts.append(f'<circle cx="{x(pt["as_of"]):.1f}" cy="{y(pt["total_value"]):.1f}" r="3" fill="{color}">'
                         f'<title>{_e(b)} {_e(pt["as_of"])}: {_money(pt["total_value"])}</title></circle>')
        parts.append("</g>")
        legend.append((b, color, False, b))
    if household:
        coords = " ".join(f"{x(pt['as_of']):.1f},{y(pt['total_value']):.1f}" for pt in household)
        parts.append(f'<g class="household"><polyline points="{coords}" fill="none" stroke="{_HOUSEHOLD_STROKE}" '
                     f'stroke-width="2" stroke-dasharray="6 4"/>')
        for pt in household:
            parts.append(f'<circle cx="{x(pt["as_of"]):.1f}" cy="{y(pt["total_value"]):.1f}" r="4" fill="{_HOUSEHOLD_STROKE}">'
                         f'<title>household {_e(pt["as_of"])} (dated by oldest component): {_money(pt["total_value"])}</title></circle>')
        parts.append("</g>")
        legend.append(("household (aligned dates only)", _HOUSEHOLD_STROKE, True, None))
    parts.append("</svg>")
    parts.append(_legend(legend))
    return "".join(parts)


def _r_header(h):
    """Masthead + the compact 'Where the data stands' block. Every header
    fact the page carried before is still here: generated-at (render age),
    data age (oldest input), per-broker snapshot as_of with the household
    dated by its OLDEST component, brokers without a snapshot series, the
    freshness COUNT with a details toggle, and the scan stamp."""
    da = h.get("data_age") or {}
    if da.get("available"):
        age_short = f'data age: {da["age_days"]} day(s) (oldest input {_e(da["oldest_as_of"])})'
        age_long = (f'<p class="meta"><b>data age:</b> oldest input {_e(da["oldest_as_of"])} '
                    f'({_e(da["source"])}, {da["age_days"]} day(s) before today) — '
                    'oldest of: per-broker snapshot as_of, open-leg as_of, scan as_of</p>')
    else:
        age_short = "data age unavailable"
        age_long = f'<p class="unavailable">data age unavailable — {_e(da.get("reason"))}</p>'
    parts = ['<header class="masthead">',
             '<p class="eyebrow">Options book · the user\'s desk</p>',
             '<h1>The Options Ledger</h1>',
             f'<p class="dateline">as of {_e(h["today"])} · generated {_e(h["generated_at"])} (render age) · '
             f'{age_short} · pure reader of store/ and memory/ — nothing here is fetched live</p>',
             '</header>',
             '<section class="standing" id="standing"><p class="eyebrow">Where the data stands</p>',
             '<div class="standing-grid"><div>']
    if h["broker_as_of"]:
        cells = "".join(f'<tr><td>{_e(b)}</td><td>{_e(d)}</td></tr>' for b, d in sorted(h["broker_as_of"].items()))
        parts.append(_table('<thead><tr><th>broker snapshot</th><th>as_of</th></tr></thead>'
                            f'<tbody>{cells}<tr class="total"><td>household (dated by its OLDEST component)</td>'
                            f'<td>{_e(h["household_as_of"])}</td></tr></tbody>'))
    else:
        parts.append('<p class="unavailable">snapshot dates unavailable — no account-value snapshots stored</p>')
    parts.append('</div><div>')
    parts.append(age_long)
    missing = h.get("brokers_without_snapshots") or []
    parts.append('<p class="meta">brokers with open positions but no snapshot series: '
                 f'{_e(", ".join(missing)) if missing else "none"}</p>')
    if h.get("positions_error"):
        parts.append(f'<p class="unavailable">positions unavailable — {_e(h["positions_error"])}</p>')
    parts.append('<p class="meta"><b>freshness</b> (open legs, portfolio.check_freshness): ')
    if h.get("freshness_error"):
        parts.append(f'<span class="unavailable">unavailable — {_e(h["freshness_error"])}</span></p>')
    elif h["freshness"]:
        n = len(h["freshness"])
        items = "".join(f'<li>{_e(w["message"])}</li>' for w in h["freshness"])
        parts.append(f'<span class="warn-count">{n} freshness warning{"s" if n != 1 else ""} on open legs</span></p>'
                     f'<details><summary>show</summary><ul class="warn">{items}</ul></details>')
    else:
        parts.append('no freshness warnings on open legs</p>')
    s = h["scan"]
    if s.get("available"):
        parts.append(f'<p class="meta">last scan as_of {_e(s["as_of"])} · ranking_basis {_e(s["ranking_basis"])}</p>')
    else:
        parts.append(f'<p class="unavailable">scan stamp unavailable — {_e(s.get("reason"))}</p>')
    parts.append('</div></div></section>')
    return "".join(parts)


def _tile(label, value, sub):
    return (f'<div class="tile"><p class="eyebrow tile-label">{label}</p>'
            f'<div class="tile-value">{value}</div><p class="tile-sub">{sub}</p></div>')


def _r_tiles(model):
    """Three DESCRIPTIVE tiles — a reading each, never a recommendation, and
    never a sum across the realized buckets (the premium tile is the option
    bucket alone). Computed from the model; build_model is untouched."""
    today = model["header"]["today"]
    r = model["realized"]
    if r.get("available"):
        month = today[:7]
        this = (r["by_month"].get(month) or {}).get("option_premium_realized", 0.0)
        t1 = _tile("Option premium realized — this month", _dollars(this),
                   f'{_e(month)} · since the first record: {_dollars(r["totals"]["option_premium_realized"])} '
                   '· this bucket alone')
    else:
        t1 = _tile("Option premium realized — this month", "—", f'unavailable — {_e(r.get("reason"))}')
    nw = model["networth"]
    if nw.get("available") and nw.get("household"):
        hh = nw["household"]
        t2 = _tile("Household net worth", _dollars(hh["total_value"]),
                   f'{_e(hh["as_of"])} · dated by its oldest reading')
    else:
        t2 = _tile("Household net worth", "—", f'unavailable — {_e(nw.get("reason"))}')
    ob = model["open_book"]
    if ob.get("available"):
        shorts = [row for b in ob["by_broker"].values() for row in b["rows"]
                  if row["instrument"] == "option" and row["side"] == "short"]
        hits = sum(1 for row in shorts if row["loss_line_hit"] is True)
        soon = sum(1 for row in shorts
                   if row["dte"] is not None and 0 <= row["dte"] <= _SHORT_LEG_WINDOW_DAYS)
        hit_txt = (f'{hits} at or past the loss line' if ob["loss_line"].get("available")
                   else 'loss line unavailable (book-risk-params)')
        t3 = _tile("Open short legs", str(len(shorts)),
                   f'{hit_txt} · {soon} expiring within {_SHORT_LEG_WINDOW_DAYS} days '
                   '(display window, not a strategy number)')
    else:
        t3 = _tile("Open short legs", "—", f'unavailable — {_e(ob.get("reason"))}')
    return f'<section class="tiles">{t1}{t2}{t3}</section>'


def _r_tracks(per_symbol):
    """Per-symbol × broker realized as horizontal tracks: width ∝ |realized|
    (largest = 100%), green for a gain, amber for a loss, whole dollars at
    right; the top _TRACKS_SHOWN by magnitude, the rest counted."""
    ranked = sorted(per_symbol, key=lambda e: (-abs(e["realized"]), e["symbol"], e["broker"]))
    top, rest = ranked[:_TRACKS_SHOWN], ranked[_TRACKS_SHOWN:]
    mx = max(abs(e["realized"]) for e in top) or 1.0
    rows = []
    for e in top:
        w = abs(e["realized"]) / mx * 100.0
        cls = "pos" if e["realized"] >= 0 else "neg"
        rows.append(f'<div class="track"><div class="track-label"><span class="track-sym">{_e(e["symbol"])}</span> '
                    f'<span class="track-broker">{_e(e["broker"])}</span></div>'
                    f'<div class="track-bar"><span class="track-fill {cls}" style="width:{w:.1f}%"></span></div>'
                    f'<div class="track-val">{_dollars(e["realized"])}</div></div>')
    out = '<div class="tracks">' + "".join(rows) + "</div>"
    if rest:
        out += f'<p class="muted">and {len(rest)} more — every row is in the full table below</p>'
    return out


def _r_realized(r):
    out = ['<section id="realized"><h2>Realized income</h2>']
    if not r.get("available"):
        out.append(_unavail(r))
        return "".join(out) + "</section>"
    keys = ["option_premium_realized", "assignment_equity_realized"]
    months = sorted(m for m in r["by_month"] if m != "undated")
    undated = r["by_month"].get("undated")
    out.append('<p class="muted">three buckets, always separate — grouped bars, one per bucket; '
               'the buckets are never combined into a single income number</p>')
    if months:
        out.append('<div class="filters">month range <select id="m-from">' +
                   "".join(f'<option value="{_e(m)}">{_e(m)}</option>' for m in months) +
                   '</select> to <select id="m-to">' +
                   "".join(f'<option value="{_e(m)}"{" selected" if m == months[-1] else ""}>{_e(m)}</option>' for m in months) +
                   '</select></div>')
    out.append(_svg_grouped_bars(months, {k: {m: r["by_month"][m][k] for m in months} for k in keys}))
    rows = "".join(f'<tr data-month="{_e(m)}"><td>{_e(m)}</td>' +
                   "".join(f'<td class="num">{_money(r["by_month"][m][k])}</td>' for k in keys) +
                   '<td class="num muted">unavailable</td></tr>' for m in months)
    if undated:
        rows += ('<tr><td>undated (no closed_on)</td>' +
                 "".join(f'<td class="num">{_money(undated[k])}</td>' for k in keys) +
                 '<td class="num muted">unavailable</td></tr>')
    out.append(_table('<thead><tr><th>month</th>' +
                      "".join(f'<th>{_e(_BUCKET_LABELS[k])}</th>' for k in keys) +
                      '<th>interest</th></tr></thead><tbody>' + rows +
                      '<tr class="total"><td>per-bucket total</td>' +
                      "".join(f'<td class="num">{_money(r["totals"][k])}</td>' for k in keys) +
                      '<td class="num muted">unavailable</td></tr></tbody>'))
    out.append(f'<p class="unavailable">interest unavailable — {_e(r["interest"]["reason"])}</p>')
    out.append(f'<p>closed legs with realized_pnl: <b>{r["closed_with_realized_pnl"]}</b> · '
               f'closed legs <b>without realized_pnl</b> (visible debt, never skipped): '
               f'<b>{r["closed_missing_realized_pnl"]}</b></p>')
    out.append('<h3>By symbol (closed legs with realized_pnl — sums only)</h3>')
    if r["per_symbol"]:
        out.append(_r_tracks(r["per_symbol"]))
        rows = "".join(f'<tr><td>{_e(e["symbol"])}</td><td>{_e(e["broker"])}</td>'
                       f'<td class="num">{_money(e["realized"])}</td><td class="num">{e["legs"]}</td>'
                       f'<td class="num">{e["option_legs"]}</td>'
                       f'<td class="num">{e["equity_legs"]}</td></tr>' for e in r["per_symbol"])
        out.append(f'<details><summary>full per-symbol table ({len(r["per_symbol"])} rows)</summary>' +
                   _table('<thead><tr><th>symbol</th><th>broker</th><th>realized</th>'
                          '<th>legs</th><th>option legs</th>'
                          f'<th>equity legs</th></tr></thead><tbody>{rows}</tbody>') + '</details>')
    else:
        out.append('<p class="muted">no closed legs carry a realized_pnl yet</p>')
    out.append(f'<p class="muted">{_e(r["per_symbol_note"])}</p>')
    return "".join(out) + "</section>"


def _r_open_book(ob):
    out = ['<section id="open-book"><h2>Open book</h2>']
    if not ob.get("available"):
        out.append(_unavail(ob))
        return "".join(out) + "</section>"
    ll = ob["loss_line"]
    if ll.get("available"):
        out.append(f'<p class="meta">loss line: mark ≥ {_mult(ll["multiple"])} entry credit '
                   f'({_e(ll["source"])}; QF-016 sweep convention) · PMCC pairs found: {ob["pmcc_pairs"]}</p>')
    else:
        out.append(f'<p class="unavailable">loss line: parameter unavailable (book-risk-params) — '
                   f'{_e(ll.get("reason"))}; QF-016 · PMCC pairs found: {ob["pmcc_pairs"]}</p>')
    out.append('<div class="filters">brokers ' +
               "".join(f'<label><input type="checkbox" class="broker-toggle" value="{_e(b)}" checked> {_e(b)}</label> '
                       for b in ob["brokers"]) + '</div>')
    for b in ob["brokers"]:
        blk = ob["by_broker"][b]
        rows = []
        for r in blk["rows"]:
            o = r["option"] or {}
            leg = (f'{_e(r["side"])} {_e(o["type"])} {o["strike"]:g} exp {_e(o["expiration"])}'
                   if r["instrument"] == "option" and o.get("strike") is not None
                   else _e(r["instrument"]))
            flag = ""
            if r["loss_line_hit"] is True:
                flag = f'<span class="flag">LOSS LINE ≥ {_mult(ll.get("multiple"))} (QF-016)</span>'
            elif r["side"] == "short" and r["loss_line_hit"] is None and r["mark_multiple"] is not None:
                flag = '<span class="muted">loss line: parameter unavailable (book-risk-params)</span>'
            pair = ""
            if r["covered_by"]:
                pair = f'<div class="muted">covered by {_e(r["covered_by"])}</div>'
            elif r["covers"]:
                pair = f'<div class="muted">covers {_e(r["covers"])}</div>'
            elif r.get("pairing_note"):
                pair = f'<div class="muted">{_e(r["pairing_note"])}</div>'
            missing = f'<div class="muted">missing: {_e(", ".join(r["missing"]))}</div>' if r["missing"] else ""
            cls = ' class="hit"' if r["loss_line_hit"] else ""
            rows.append(
                f'<tr{cls}><td>{_e(r["symbol"])}</td><td class="leg">{leg}{pair}{missing}</td>'
                f'<td class="num">{r["signed_quantity"]}</td><td>{_e(r["as_of"])}</td>'
                f'<td class="num">{_money(r["credit"] if r["side"] == "short" and r["instrument"] == "option" else r["basis"])}</td>'
                f'<td class="num">{_money(r["mark"])}</td><td class="num">{_money(r["unrealized"])}</td>'
                f'<td class="num">{_mult(r["mark_multiple"])}</td>'
                f'<td class="num">{_pct(r["capture_so_far"] * 100 if r["capture_so_far"] is not None else None)}</td>'
                f'<td class="num">{"—" if r["dte"] is None else r["dte"]}</td><td>{flag}</td></tr>')
        t = blk["totals"]
        out.append(f'<div data-broker="{_e(b)}"><h3>{_e(b)}</h3>' +
                   _table('<thead><tr>'
                          '<th>symbol</th><th>leg</th><th>qty (signed)</th><th>as_of</th><th>credit / basis</th>'
                          '<th>mark</th><th>unrealized</th><th>mark ÷ credit</th><th>capture so far</th><th>DTE</th>'
                          f'<th>loss line</th></tr></thead><tbody>{"".join(rows)}'
                          f'<tr class="total"><td colspan="5">totals · {t["legs"]} legs · '
                          f'{t["legs_with_mark"]} with a mark · {t["legs_with_unrealized"]} with unrealized</td>'
                          f'<td class="num">{_money(t["mark"])}</td><td class="num">{_money(t["unrealized"])}</td>'
                          f'<td colspan="4">loss-line hits: {t["loss_line_hits"]}</td></tr></tbody>') + '</div>')
    return "".join(out) + "</section>"


def _r_calendar(c):
    out = ['<section id="expiry"><h2>Expiry calendar</h2>']
    if not c.get("available"):
        out.append(_unavail(c))
        return "".join(out) + "</section>"
    out.append(f'<p class="meta">{_e(c["window_label"])} · beyond window: {c["beyond_window"]} · '
               f'expiration passed but record still open: {c["expired_still_open"]} · undated: {c["undated"]}</p>')
    if not c["groups"]:
        out.append('<p class="muted">no open options expire inside the display window</p>')
    for g in c["groups"]:
        legs = "".join(f'<tr><td>{_e(l["broker"])}</td><td>{_e(l["symbol"])}</td><td>{_e(l["desc"])}</td>'
                       f'<td class="num">{l["signed_quantity"]:g}</td></tr>' for l in g["legs"])
        out.append(f'<h3>{_e(g["expiration"])} <span class="muted">({g["dte"]} DTE)</span></h3>' +
                   _table('<thead><tr><th>broker</th><th>symbol</th><th>leg</th>'
                          f'<th>qty (signed)</th></tr></thead><tbody>{legs}</tbody>'))
    if c["expired_legs"]:
        legs = "".join(f'<li>{_e(l["broker"])} {_e(l["symbol"])} {_e(l["desc"])} — expiration passed; '
                       'close or update the record</li>' for l in c["expired_legs"])
        out.append(f'<ul class="warn">{legs}</ul>')
    return "".join(out) + "</section>"


def _r_networth(nw):
    out = ['<section id="networth"><h2>Net worth</h2>']
    if not nw.get("available"):
        out.append(_unavail(nw))
        return "".join(out) + "</section>"
    out.append('<div class="filters">brokers ' +
               "".join(f'<label><input type="checkbox" class="broker-toggle" value="{_e(b)}" checked> {_e(b)}</label> '
                       for b in nw["brokers"]) + '</div>')
    out.append(_svg_lines(nw["series"], nw["household_series"]))
    if nw["household_series_reason"]:
        out.append(f'<p class="unavailable">household line omitted — {_e(nw["household_series_reason"])}</p>')
    else:
        out.append(f'<p class="muted">household line drawn only on dates where every broker series has a '
                   f'snapshot within {nw["tolerance_days"]} days; each point is dated by its oldest component</p>')
    rows = []
    for b, v in sorted(nw["per_broker"].items()):
        d = v["delta"]
        exc = v["change_ex_contributions"]
        delta = (f'{_money(d["amount"])} <span class="muted">({_e(d["from_as_of"])} → {_e(d["to_as_of"])})</span>'
                 if d else '<span class="muted">one snapshot — no period yet</span>')
        excs = (f'{_money(exc["amount"])} <span class="muted">(net_contributions {_money(exc["net_contributions"])}, stated)</span>'
                if exc.get("available") else f'<span class="muted">unavailable — {_e(exc.get("reason"))}</span>')
        rows.append(f'<tr data-broker="{_e(b)}"><td>{_e(b)}</td><td>{_e(v["as_of"])}</td>'
                    f'<td class="num">{_money(v["total_value"])}</td><td class="num">{delta}</td><td class="num">{excs}</td></tr>')
    h = nw["household"]
    hd = nw["household_delta"]
    hds = (f'{_money(hd["amount"])} <span class="muted">({_e(hd["from_as_of"])} → {_e(hd["to_as_of"])}, {_e(hd["label"])})</span>'
           if hd.get("available") else f'<span class="muted">unavailable — {_e(hd.get("reason"))}</span>')
    rows.append(f'<tr class="total"><td>household</td><td>{_e(h["as_of"])} <span class="muted">(oldest component)</span></td>'
                f'<td class="num">{_money(h["total_value"])}</td><td class="num">{hds}</td>'
                '<td class="num muted">unavailable — shown per broker only where stated</td></tr>')
    out.append(_table('<thead><tr><th>broker</th><th>as_of</th><th>latest value</th>'
                      f'<th>change vs prior snapshot</th><th>change ex-contributions</th></tr></thead><tbody>{"".join(rows)}</tbody>'))
    return "".join(out) + "</section>"


def _r_attention(a):
    out = ['<section id="attention"><h2>Attention</h2>']
    if not a.get("available"):
        out.append(_unavail(a))
        return "".join(out) + "</section>"
    out.append(f'<p class="meta">readout of store/scan/last_scan.json, scan as_of {_e(a["as_of"])} — '
               'report lines only, never an action</p>')

    def lst(items, fmt, empty):
        if not items:
            return f'<p class="muted">{_e(empty)}</p>'
        return '<ul>' + "".join(f'<li>{fmt(i)}</li>' for i in items) + '</ul>'

    lt = a["loss_triggers"]
    out.append('<h3>Loss triggers fired (QF-016)</h3>')
    if lt.get("available"):
        out.append(lst(lt["fired"], lambda i: f'{_e(i.get("symbol"))} {_e(i.get("broker"))} {_e(i.get("type"))} '
                                              f'{_e(i.get("strike"))} exp {_e(i.get("expiration"))} — '
                                              f'mark {_mult(_f(i.get("ratio")))} credit vs {_mult(_f(lt.get("multiple")))} line',
                       "none fired") +
                   f'<p class="muted">watch: {lt["watch_count"]} · unevaluable: {lt["unevaluable_count"]}</p>')
    else:
        out.append(_unavail(lt))
    pl = a["price_levels"]
    out.append('<h3>Written price levels fired</h3>')
    if pl.get("available"):
        out.append(lst(pl["fired"], lambda i: f'{_e(i.get("symbol"))} level {_e(i.get("level"))} ({_e(i.get("dir"))}, set '
                                              f'{_e(i.get("set"))}) — first fired {_e(i.get("first_fired"))}, '
                                              f'{_e(i.get("fired_count"))} close(s); last close {_e(i.get("last_close"))} '
                                              f'({_e(i.get("last_close_date"))})',
                       "none fired") +
                   f'<p class="muted">watch: {pl["watch_count"]} · manual (unswept): {pl["manual_count"]} · '
                   f'unevaluable: {pl["unevaluable_count"]}</p>')
    else:
        out.append(_unavail(pl))
    dp = a["dated_plans"]
    out.append('<h3>Dated plans</h3>')
    if dp.get("available"):
        out.append('<h4>overdue</h4>' +
                   lst(dp["overdue"], lambda i: f'{_e(i.get("slug"))} — due {_e(i.get("due"))}, '
                                                f'{_e(i.get("days_overdue"))} day(s) overdue: {_e(i.get("action"))}',
                       "none overdue") +
                   '<h4>due today</h4>' +
                   lst(dp["due_today"], lambda i: f'{_e(i.get("slug"))} — {_e(i.get("action"))}', "none due today") +
                   f'<p class="muted">upcoming: {dp["upcoming_count"]} · manual (unswept): {dp["manual_count"]}</p>')
    else:
        out.append(_unavail(dp))
    return "".join(out) + "</section>"


def _r_sleeve(s):
    out = ['<section id="sleeve"><h2>Sleeve &amp; collateral</h2>']
    if not s.get("available"):
        out.append(_unavail(s))
        return "".join(out) + "</section>"
    out.append(f'<p class="meta">shares of the latest robinhood snapshot ({_e(s["snapshot_as_of"])}: '
               f'{_money(s["snapshot_value"])})</p>')
    unmarked = f' ({s["leap_unmarked"]} unmarked)' if s["leap_unmarked"] else ""
    out.append(_table('<thead><tr><th>readout</th><th>value</th><th>share of snapshot</th>'
                      '<th>cap</th></tr></thead><tbody>'
                      f'<tr><td>robinhood long-call (LEAP) marks · {s["leap_legs"]} legs'
                      f'{unmarked}</td>'
                      f'<td class="num">{_money(s["leap_marks"])}</td><td class="num">{_pct(s["leap_marks_pct"])}</td>'
                      f'<td class="muted">{_e(s["cap_note"])}</td></tr>'
                      f'<tr><td>robinhood short-put collateral (strike × 100 × contracts) · {s["csp_legs"]} legs</td>'
                      f'<td class="num">{_money(s["csp_collateral"])}</td><td class="num">{_pct(s["csp_collateral_pct"])}</td>'
                      f'<td class="muted">{_e(s["cap_note"])}</td></tr></tbody>'))
    return "".join(out) + "</section>"


# Ledger palette. Light on :root; dark twice — under prefers-color-scheme
# (guarded so an explicit light choice wins) and under [data-theme="dark"] so
# an explicit dark choice wins. Every token has its light definition first.
_CSS = """
:root { color-scheme: light dark;
        --ground:#FAF7F0; --card:#F2EDE2; --ink:#2B2620; --ink-2:#5C5546; --muted:#8A8172; --rule:#E0D9CA;
        --green:#177245; --green-soft:#17724514; --amber:#B07C2A; --amber-soft:#B07C2A14;
        --hit:#A11212; --hit-soft:#A1121214; }
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
        --ground:#211E19; --card:#2A2620; --ink:#EDE7DB; --ink-2:#C4BBA9; --muted:#8F8674; --rule:#3A352C;
        --green:#2F9678; --green-soft:#2F967826; --amber:#B5822F; --amber-soft:#B5822F26;
        --hit:#FF7B7B; --hit-soft:#FF7B7B26; } }
:root[data-theme="dark"] {
        --ground:#211E19; --card:#2A2620; --ink:#EDE7DB; --ink-2:#C4BBA9; --muted:#8F8674; --rule:#3A352C;
        --green:#2F9678; --green-soft:#2F967826; --amber:#B5822F; --amber-soft:#B5822F26;
        --hit:#FF7B7B; --hit-soft:#FF7B7B26; }
* { box-sizing: border-box; }
body { margin:0; padding:2rem 1.25rem 3rem; background:var(--ground); color:var(--ink);
       font-family:"Source Sans 3", "Segoe UI", system-ui, sans-serif; font-size:16.5px; line-height:1.5;
       font-variant-numeric: tabular-nums; }
main { max-width:1040px; margin:0 auto; }
h1, h2, .tile-value { font-family:"Fraunces", "Iowan Old Style", "Palatino Linotype", Georgia, serif;
                      font-weight:600; letter-spacing:-.01em; }
h1 { font-size:40px; line-height:1.1; margin:.2rem 0 .6rem; }
h2 { font-size:22px; margin:40px 0 .6rem; padding-top:.9rem; border-top:1px solid var(--rule); }
h3 { font-size:1.05rem; margin:1.2rem 0 .35rem; } h4 { font-size:.9rem; margin:.6rem 0 .2rem; color:var(--muted); }
.eyebrow { font-size:12px; text-transform:uppercase; letter-spacing:.12em; color:var(--muted); margin:0 0 .3rem; font-weight:600; }
.masthead { margin-bottom:1.4rem; }
.dateline { color:var(--ink-2); margin:0; font-size:.95rem; }
.standing { background:var(--card); border:1px solid var(--rule); border-radius:10px; padding:1rem 1.2rem; font-size:.95rem; }
.standing-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(300px, 1fr)); gap:.6rem 2rem; }
.standing table { min-width:0; } .standing td:last-child { white-space:nowrap; }
#open-book table { min-width:960px; }     /* eleven columns: scroll inside .table-wrap, never wrap cells */
#open-book td { white-space:nowrap; } #open-book td.leg div, #open-book tr.total td { white-space:normal; }
.meta, .muted { color:var(--muted); } .meta { margin:.25rem 0; }
.unavailable { color:var(--amber); background:var(--amber-soft); padding:.4rem .6rem; border-radius:6px; }
p.unavailable { margin:.5rem 0; }
ul.warn li { color:var(--amber); } .warn-count { color:var(--amber); font-weight:600; }
details summary { cursor:pointer; color:var(--muted); }
details { margin:.5rem 0; }
.is-hidden { display:none !important; }   /* toggled on tables AND svg <g> — el.hidden is a no-op on SVG */
.tiles { display:grid; grid-template-columns:repeat(auto-fit, minmax(230px, 1fr)); gap:1rem; margin:1.6rem 0 .4rem; }
.tile { background:var(--card); border:1px solid var(--rule); border-radius:10px; padding:1rem 1.15rem .9rem; }
.tile-value { font-size:36px; line-height:1.1; margin:.15rem 0 .3rem; }
.tile-sub { color:var(--muted); font-size:.85rem; margin:0; }
.table-wrap { overflow-x:auto; max-width:100%; margin:.5rem 0; }
table { border-collapse:collapse; width:100%; min-width:520px; }
th, td { text-align:left; padding:.42rem .55rem; border-bottom:1px solid var(--rule); vertical-align:top; }
th { color:var(--muted); font-weight:600; font-size:12px; text-transform:uppercase; letter-spacing:.08em; white-space:nowrap; }
td.num { text-align:right; font-variant-numeric: tabular-nums; white-space:nowrap; }
tr.total td { font-weight:700; border-top:2px solid var(--rule); border-bottom:none; }
tr.total td.num { color:var(--amber); }
tr.hit td { background:var(--hit-soft); } .flag { color:var(--hit); font-weight:700; }
.filters { margin:.4rem 0 .6rem; color:var(--ink-2); } .filters label { margin-right:.8rem; }
svg.chart { max-width:100%; height:auto; display:block; margin:.6rem 0 .2rem; }
svg .grid { stroke:var(--rule); stroke-width:1; } svg .axis { fill:var(--muted); font-size:11px; }
ul.legend { list-style:none; display:flex; flex-wrap:wrap; gap:.35rem 1.25rem; padding:0; margin:.3rem 0 .9rem;
            font-size:.88rem; color:var(--ink-2); }
ul.legend li { display:flex; align-items:center; gap:.45rem; }
.swatch { display:inline-block; width:14px; height:14px; border-radius:3px; background:var(--swatch); flex:none; }
.swatch.dashed { height:0; background:none; border-radius:0; border-top:2px dashed var(--swatch); }
.tracks { display:grid; gap:.5rem; margin:.7rem 0; }
.track { display:grid; grid-template-columns:minmax(130px, 190px) 1fr minmax(96px, auto); align-items:center; gap:.9rem; }
.track-sym { font-weight:600; } .track-broker { color:var(--muted); font-size:.8rem; }
.track-bar { height:12px; background:var(--rule); border-radius:3px; overflow:hidden; }
.track-fill { display:block; height:100%; border-radius:3px; }
.track-fill.pos { background:var(--green); } .track-fill.neg { background:var(--amber); }
.track-val { text-align:right; font-variant-numeric: tabular-nums; white-space:nowrap; }
footer { margin-top:2.5rem; padding-top:1rem; border-top:1px solid var(--rule); color:var(--ink-2); font-size:.9rem; }
@media (max-width: 700px) { body { padding:1rem .75rem 2rem; } h1 { font-size:32px; }
  .track { grid-template-columns:110px 1fr 84px; gap:.5rem; } }
"""

_JS = """
(function () {
  var toggles = document.querySelectorAll('.broker-toggle');
  function apply() {
    var state = {};
    toggles.forEach(function (t) { if (!(t.value in state)) state[t.value] = true; state[t.value] = state[t.value] && t.checked; });
    toggles.forEach(function (t) { t.checked = state[t.value]; });
    document.querySelectorAll('[data-broker]').forEach(function (el) {
      el.classList.toggle('is-hidden', !state[el.getAttribute('data-broker')]); });
  }
  toggles.forEach(function (t) { t.addEventListener('change', apply); });
  var from = document.getElementById('m-from'), to = document.getElementById('m-to');
  function months() {
    if (!from || !to) return;
    var a = from.value, b = to.value; if (a > b) { var s = a; a = b; b = s; }
    document.querySelectorAll('[data-month]').forEach(function (el) {
      var m = el.getAttribute('data-month'); el.classList.toggle('is-hidden', m < a || m > b); });
  }
  if (from && to) { from.addEventListener('change', months); to.addEventListener('change', months); }
})();
"""


def render_html(model):
    """Self-contained page: inline CSS, inline SVG, a few lines of inline JS.
    No external scripts, stylesheets, fonts or fetches — it opens from file://
    offline. Section order: masthead, where the data stands, tiles, realized
    income, open book, expiry calendar, net worth, attention, sleeve, footer."""
    f = model["footer"]
    body = "".join([
        _r_header(model["header"]),
        _r_tiles(model),
        _r_realized(model["realized"]),
        _r_open_book(model["open_book"]),
        _r_calendar(model["expiry_calendar"]),
        _r_networth(model["networth"]),
        _r_attention(model["attention"]),
        _r_sleeve(model["sleeve"]),
        f'<footer><p><b>Monitor rule:</b> a {_e(f["monitor_rule"])} — nothing on this page feeds a gate, '
        'a size, or a decision.</p>'
        f'<p><b>Privacy:</b> {_e(f["privacy"])}.</p></footer>',
    ])
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="{_TODAY_META}" content="{_e(model["header"]["today"])}">'
            f'<title>The Options Ledger</title><style>{_CSS}</style></head>'
            f'<body><main>{body}</main><script>{_JS}</script></body></html>')


# ------------------------------------------------------------ write + stale

def _default_out(store_dir):
    return Path(store_dir) / "dashboard" / "index.html"


def _atomic_write(path, text):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def write_dashboard(store_dir, memory_dir, out_path=None, today=None):
    """Build + render + write the page and its model.json sidecar, side by
    side, each atomically (tmp + os.replace). Returns the page path."""
    out = Path(out_path) if out_path else _default_out(store_dir)
    model = build_model(store_dir, memory_dir, today=today)
    out.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write(out, render_html(model))
    _atomic_write(out.with_name(_MODEL_SIDECAR),
                  json.dumps(model, indent=1, sort_keys=True, default=str))
    return out


_META_RE = re.compile(rf'<meta name="{_TODAY_META}" content="(\d{{4}}-\d{{2}}-\d{{2}})">')


def _page_today(out):
    """The build date stamped in the page head, or None (unstamped = stale)."""
    try:
        with open(out, encoding="utf-8", errors="replace") as fh:
            m = _META_RE.search(fh.read(4096))
    except OSError:
        return None
    return m.group(1) if m else None


def needs_regen(store_dir, out_path, memory_dir=None, today=None):
    """True when the page is missing, was built for a different `today`, or
    any input build_model reads is newer than it: store/positions,
    store/snapshots, store/scan/last_scan.json and, when `memory_dir` is
    given, the book-risk-params fact."""
    out = Path(out_path)
    if not out.exists():
        return True
    if _page_today(out) != _today(today).isoformat():
        return True
    stamp = out.stat().st_mtime
    root = Path(store_dir)
    inputs = [root / rel for rel in _STORE_INPUTS]
    if memory_dir is not None:
        inputs += [Path(memory_dir) / f"{name}.md" for name in _FACT_INPUTS]
    for p in inputs:
        if not p.exists():
            continue
        candidates = [p] if p.is_file() else list(p.rglob("*"))
        for c in candidates:
            try:
                if c.is_file() and c.stat().st_mtime > stamp:
                    return True
            except OSError:
                return True
    return False


def _outside_store(out, store_dir):
    try:
        Path(out).resolve().relative_to(Path(store_dir).resolve())
        return False
    except ValueError:
        return True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", default="store")
    ap.add_argument("--memory", default="memory")
    ap.add_argument("--out", default=None, help="defaults to <store>/dashboard/index.html")
    ap.add_argument("--if-stale", action="store_true",
                    help="regenerate only when an input is newer than the page or the day rolled over")
    ap.add_argument("--allow-outside-store", action="store_true",
                    help="permit an --out path outside --store (the page carries every dollar figure)")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--today", default=None, help="ISO date override (tests)")
    args = ap.parse_args(argv)
    try:
        out = Path(args.out) if args.out else _default_out(args.store)
        if args.out and not args.allow_outside_store and _outside_store(out, args.store):
            line = (f"📊 dashboard NOT written — --out {out} is outside the store directory "
                    f"({Path(args.store).resolve()}); pass --allow-outside-store to override")
        elif args.if_stale and not needs_regen(args.store, out, memory_dir=args.memory,
                                               today=args.today):
            line = f"📊 dashboard fresh — {out.resolve().as_uri()}"
        else:
            path = write_dashboard(args.store, args.memory, out_path=out, today=args.today)
            line = f"📊 dashboard regenerated — {Path(path).resolve().as_uri()}"
    except Exception as e:  # noqa: BLE001 — one line, exit 0, never wedge the hook
        line = f"📊 dashboard regen FAILED — {type(e).__name__}: {e}"
        if os.environ.get("DASHBOARD_DEBUG"):
            traceback.print_exc()
    if not args.quiet:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
