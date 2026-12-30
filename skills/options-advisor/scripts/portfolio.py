"""Portfolio aggregation + position-sizing cap checks.

Computes portfolio size and per-name concentration from the stored positions,
valuing exposure as **underlying notional** (the research's sizing/concentration
controls are exposure-based, not premium-based). Short calls are tracked as their
own notional aggregate (coverage/obligation), not as long exposure.

Sizing caps: the research deliberately leaves the single-name % "personal" (it
says only that it should be *small*, PMCCs smaller than equity covered calls, and
semis/hardware smaller still). So DEFAULT_MAX_SINGLE_NAME_PCT is a conservative
PLACEHOLDER for warn-only behaviour, NOT a research-prescribed number — the user's
`max-single-name-size` memory fact overrides it. Checks WARN, never block.

Scope: equity, calls, and SHORT puts (the covered-call / LEAP / PMCC / CSP
universe). A short (cash-secured) put obligates purchase at the strike, so its
assignment notional counts as per-name exposure (U19). Long puts (hedges) and
short stock stay out of scope and are skipped.
"""
import statistics
from datetime import date

from datastore import is_open as _is_open, load_positions, load_snapshots, load_trades
from datastore import option_side  # B-019 canonical long/short — never the raw `side` label

DEFAULT_MAX_SINGLE_NAME_PCT = 0.05  # FW-4.6: placeholder only — research leaves this personal

# CL-9 / G-009: per-name realized-vol sizing replaces the old semis<software sector
# binary (which inverts when realized vol does not follow sector). A name whose
# HV30 runs hotter than this multiple of the portfolio-median HV warrants a smaller lot.
_HV_RATIO_FLAG = 1.5  # FW-3.2 (CL-9/G-009)

# U25 (was G-014): stored option greeks/marks go stale between sessions and the
# Polygon plan has no live option quotes to re-mark from — so flag and ASK for a
# fresh mark instead of advising on old numbers. Author-synthesized default.
_MAX_OPTION_AGE_DAYS = 3

# Net-worth monitor (build 2026-08-02): the blended household delta is only
# honest when both endpoints have all three brokers snapshotted close together.
# This window is an ENGINEERING constant (data-alignment tolerance, house
# convention) — not a strategy number and not research-backed; it is a
# parameter of networth_report so it can be overridden explicitly.
_BLEND_TOLERANCE_DAYS = 5


def summarize_portfolio(positions, prices):
    """Aggregate positions into exposure by symbol + short-call notional.

    positions: normalized position dicts (from datastore).
    prices:    {symbol: spot}. Positions with no price are skipped.
    """
    by_symbol = {}
    short_call_notional = 0.0
    short_put_notional = 0.0
    long_call_symbols = set()
    short_put_symbols = set()

    for p in positions:
        sym = p["symbol"]
        price = prices.get(sym)
        if price is None:
            continue
        if p["instrument"] == "equity":
            if p["quantity"] <= 0:
                continue  # short stock is out of scope
            by_symbol[sym] = by_symbol.get(sym, 0.0) + p["quantity"] * price
        elif p["instrument"] == "option":
            opt = p["option"]
            side = option_side(p)   # the sign wins; a legacy record has no label at all
            contracts = abs(p["quantity"]) * 100
            if opt["type"] == "call" and side == "short":
                short_call_notional += contracts * opt["strike"]
            elif opt["type"] == "call" and side == "long":
                by_symbol[sym] = by_symbol.get(sym, 0.0) + contracts * price
                long_call_symbols.add(sym)
            elif opt["type"] == "put" and side == "short":
                # U19: assignment notional = secured capital = obligation to buy
                # at the strike; counts toward per-name concentration.
                notional = contracts * opt["strike"]
                by_symbol[sym] = by_symbol.get(sym, 0.0) + notional
                short_put_notional += notional
                short_put_symbols.add(sym)
            # long puts / short stock: out of scope

    total = sum(by_symbol.values())
    weights = {s: (v / total if total else 0.0) for s, v in by_symbol.items()}
    return {
        "total_exposure": total,
        "by_symbol": by_symbol,
        "weights": weights,
        "short_call_notional": short_call_notional,
        "short_put_notional": short_put_notional,
        "long_call_symbols": sorted(long_call_symbols),
        "short_put_symbols": sorted(short_put_symbols),
    }


def check_caps(summary, max_single_name_pct=None):
    """Return warnings (never raises, never blocks) for names over the size cap."""
    used_default = max_single_name_pct is None
    cap = DEFAULT_MAX_SINGLE_NAME_PCT if used_default else max_single_name_pct
    warnings = []
    for sym, w in summary["weights"].items():
        if w > cap:
            note = (
                "default placeholder — research leaves single-name sizing personal; "
                "set your own max-single-name-size in memory"
                if used_default else "your stored cap"
            )
            warnings.append({
                "symbol": sym,
                "weight": w,
                "cap": cap,
                "default_cap": used_default,
                "message": f"{sym} is {w:.0%} of portfolio exposure, over the {cap:.0%} cap ({note}).",
            })
    return warnings


def check_vol_sizing(summary, hv_by_symbol, ratio=_HV_RATIO_FLAG):
    """Warn-only: names whose HV30 > ratio * portfolio-median HV warrant a smaller lot.

    CL-9 / G-009: per-name realized-vol scaling, NOT a sector binary. `hv_by_symbol`
    maps symbol -> annualized HV30 (e.g. `marketdata.realized_vol`). Names with no HV
    are skipped; needs >=2 priced HVs to define a median. Never raises, never blocks.
    """
    hvs = [hv_by_symbol[s] for s in summary["by_symbol"] if hv_by_symbol.get(s)]
    if len(hvs) < 2:
        return []
    median = statistics.median(hvs)
    if not median:
        return []
    warnings = []
    for sym in summary["by_symbol"]:
        hv = hv_by_symbol.get(sym)
        if hv and hv > ratio * median:
            warnings.append({
                "symbol": sym,
                "hv30": hv,
                "median_hv30": median,
                "ratio": hv / median,
                "message": (
                    f"{sym} HV30 {hv:.0%} is {hv / median:.1f}x the portfolio-median "
                    f"{median:.0%} (> {ratio:.1f}x) - size this name smaller "
                    "(partial-only / smaller lot), regardless of sector."
                ),
            })
    return warnings


_MAX_EQUITY_AGE_DAYS = 10


def check_freshness(positions, max_age_days=_MAX_OPTION_AGE_DAYS, today=None,
                    equity_max_age_days=_MAX_EQUITY_AGE_DAYS):
    """Warn-only: OPEN positions whose stored data (`as_of`) is stale at advise time.

    U25 (was G-014). Options rot fastest — greeks/marks (a delta stored one
    week and used the next at a far lower spot); no live option quotes on this Polygon
    plan, so the fix is to ask the user for a fresh mark, never to guess.

    Equity is now included at a laxer threshold (audit 2026-08-07, F-B4): the
    old blanket skip ("spot is re-fetched live") left most open positions —
    every equity-only account — invisible to every freshness surface. Spot IS
    live, but the record itself (quantity, basis) rots: an unrecorded buy or
    sell corrupts every weight and cap downstream. Never raises, never blocks.

    ponytail: age-based only — a spot-drift check needs a stored reference spot
    the schema doesn't carry yet; add if age alone keeps missing stale data.
    """
    ref = date.fromisoformat(today) if isinstance(today, str) else (today or date.today())
    warnings = []
    for p in positions:
        instrument = p.get("instrument")
        if instrument not in ("option", "equity"):
            continue
        # A closed leg's data cannot rot — there is nothing left to advise on.
        # Without this guard every warning this function produced was a false
        # positive (audit 2026-07-29, F-A10b: 9 of 9 on closed positions).
        if not _is_open(p):
            continue
        limit = max_age_days if instrument == "option" else equity_max_age_days
        as_of = p.get("as_of")
        try:
            age = (ref - date.fromisoformat(as_of)).days
        except (TypeError, ValueError):
            age = None
        if age is None or age > limit:
            age_txt = f"{age} days old" if age is not None else "missing its as_of date"
            what = ("greeks/marks may be stale; ask for a fresh mark"
                    if instrument == "option"
                    else "quantity/basis may be stale; confirm holdings unchanged")
            warnings.append({
                "symbol": p.get("symbol"),
                "instrument": instrument,
                "as_of": as_of,
                "age_days": age,
                "message": (
                    f"{p.get('symbol')} {instrument} record is {age_txt} "
                    f"(> {limit}d) — {what} before advising on this position."
                ),
            })
    return warnings


def build_portfolio_summary(store_dir, price_fn=None):
    """Load stored positions, price each unique symbol, and summarize.

    price_fn(symbol) -> spot. Defaults to live Polygon via marketdata; inject a
    stub in tests. Symbols whose price lookup fails are skipped.
    """
    positions = load_positions(store_dir)
    if price_fn is None:
        from marketdata import build_market_context
        price_fn = lambda sym: build_market_context(sym).get("spot")
    prices = {}
    for sym in {p["symbol"] for p in positions}:
        try:
            prices[sym] = price_fn(sym)
        except Exception:
            prices[sym] = None
    return summarize_portfolio(positions, prices)


# ------------------------------------------------- realized fills (audit F-A9)

def summarize_realized(store_dir, symbol=None):
    """Summarize her actual fills — the only ground truth this system owns.

    `datastore.load_trades` had ZERO production callers (audit 2026-07-29, F-A9),
    so stored trades accumulated while the promise that thresholds are
    "validated against the user's own fills" (RESEARCH.md:120, G-011-SPEC.md:91)
    had no implementation and no advice output was ever checked against an
    outcome. This is the reader.

    Deliberately descriptive, not a verdict: it counts and groups, and never
    scores a past trade as good or bad. Realized P&L is NOT computed here —
    pairing opens to closes needs matching this schema does not carry, and a
    guessed pairing is exactly the invented-number failure of F-A2.

    Net-worth monitor: ALSO sums the STRUCTURED `realized_pnl`
    field over CLOSED position records, grouped by `closed_on` month, in three
    separate buckets that are never merged into one income number:
    option premium / assignment-equity / interest. No pairing is
    guessed — only figures she confirmed into the field are summed; closed legs
    without one are counted as visible debt, never silently skipped.
    """
    trades = load_trades(store_dir)
    if symbol:
        trades = [t for t in trades if t.get("symbol") == symbol]

    by_symbol = {}
    for t in trades:
        s = t.get("symbol", "?")
        e = by_symbol.setdefault(s, {"opens": 0, "closes": 0, "assignments": 0,
                                     "options": 0, "equity": 0, "last": None})
        act = str(t.get("action", "")).lower()
        if act in ("buy", "sell_to_open", "sto", "bto"):
            e["opens"] += 1
        if act in ("sell", "buy_to_close", "btc", "stc"):
            e["closes"] += 1
        if "assign" in str(t.get("note", "")).lower():
            e["assignments"] += 1
        e["options" if t.get("instrument") == "option" else "equity"] += 1
        ts = t.get("timestamp")
        if ts and (e["last"] is None or ts > e["last"]):
            e["last"] = ts

    return {
        "total": len(trades),
        "by_symbol": by_symbol,
        "symbols": sorted(by_symbol),
        "assignments": sum(e["assignments"] for e in by_symbol.values()),
        "realized_income": _realized_income_buckets(store_dir, symbol),
        # What it deliberately does not claim:
        "realized_pnl": None,
        "note": ("descriptive only — open/close pairing is not in the schema, so "
                 "realized P&L is reported as unavailable rather than guessed"),
    }


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _realized_income_buckets(store_dir, symbol=None):
    """Three buckets, ALWAYS separate.

    Sums only the structured `realized_pnl` field on CLOSED position records
    (status closed, or quantity 0) — figures she confirmed, never a guessed
    open/close pairing. Options -> option_premium_realized; everything else
    (equity from assignment or sale) -> assignment_equity_realized.
    """
    by_month = {}
    totals = {"option_premium_realized": 0.0, "assignment_equity_realized": 0.0}
    missing = 0
    for p in load_positions(store_dir):
        if symbol and p.get("symbol") != symbol:
            continue
        closed = (str(p.get("status", "")).lower() == "closed"
                  or p.get("quantity") in (0, 0.0))
        if not closed:
            continue
        pnl = p.get("realized_pnl")
        if not _is_number(pnl):
            missing += 1                    # visible debt, never silently skipped
            continue
        month = str(p.get("closed_on", ""))[:7]
        if len(month) != 7 or month[4] != "-":
            month = "undated"
        bucket = ("option_premium_realized" if p.get("instrument") == "option"
                  else "assignment_equity_realized")
        m = by_month.setdefault(month, {"option_premium_realized": 0.0,
                                        "assignment_equity_realized": 0.0})
        m[bucket] += pnl
        totals[bucket] += pnl
    return {
        "by_month": by_month,
        "totals": totals,
        "interest": {
            "available": False,
            "reason": ("no data source for interest/cash-yield history exists in "
                       "this repo — ask for the broker's figure, never estimate it"),
        },
        "closed_missing_realized_pnl": missing,
        "note": ("three buckets, always separate — option premium, "
                 "assignment/equity gains, and interest are never merged into "
                 "one income number (house rule)"),
    }


# ------------------------------------------- net-worth monitor (2026-08-02)

def networth_report(store_dir, target_monthly=None,
                    tolerance_days=_BLEND_TOLERANCE_DAYS):
    """Pure reader over store/snapshots — the net-worth half of the monitor.

    HARD RULE (memory/monthly-networth-target.md): the monthly target is a
    MEASURING stick, never a sizing input. This function fetches nothing,
    gates nothing, and recommends nothing; its output must never feed a gate,
    a size, or a recommendation. Cadence: MONTHLY + on-demand.

    Dating is honest: each broker line carries its
    own as_of; the household composite is dated by its OLDEST component; the
    blended household delta is reported only when BOTH endpoints have all
    three brokers inside `tolerance_days` (an engineering alignment constant,
    house convention — not a strategy number).
    """
    snaps = load_snapshots(store_dir)
    if not snaps:
        return {"available": False,
                "reason": ("no account-value snapshots stored — drop each "
                           "broker's current value (Workflow 1) to start the series")}

    series = {}
    for s in snaps:
        series.setdefault(s["broker"], []).append(s)
    for broker in series:
        series[broker].sort(key=lambda s: str(s["as_of"]))

    per_broker = {}
    for broker, snaps_b in series.items():
        latest, prev = snaps_b[-1], (snaps_b[-2] if len(snaps_b) > 1 else None)
        delta = None
        if prev:
            delta = {"amount": latest["total_value"] - prev["total_value"],
                     "from_as_of": str(prev["as_of"]),
                     "to_as_of": str(latest["as_of"])}
        contrib = latest.get("net_contributions")
        if delta is None:
            exc = {"available": False,
                   "reason": "only one snapshot — no period to measure yet"}
        elif _is_number(contrib):
            exc = {"available": True, "amount": delta["amount"] - contrib,
                   "net_contributions": contrib, "source": "stated"}
        else:
            exc = {"available": False,
                   "reason": ("net_contributions not stated for this period — "
                              "unknown, not zero; ask, never default")}
        per_broker[broker] = {"as_of": str(latest["as_of"]),
                              "total_value": latest["total_value"],
                              "delta": delta,
                              "change_ex_contributions": exc}

    oldest = min(v["as_of"] for v in per_broker.values())
    household = {
        "total_value": sum(v["total_value"] for v in per_broker.values()),
        "as_of": oldest,
        "label": (f"household as of {oldest} (dated by oldest component — "
                  f"house convention)"),
    }

    household_delta = _blended_delta(series, tolerance_days)

    report = {
        "available": True,
        "per_broker": per_broker,
        "household": household,
        "household_delta": household_delta,
        "target_gap_line": None,
        "note": ("monitor output — a measuring stick, never a sizing input; "
                 "these numbers never enter gates, sizing, or recommendations "
                 "(HARD RULE, memory/monthly-networth-target.md)"),
    }
    if target_monthly is not None:
        if household_delta["available"]:
            report["target_gap_line"] = (
                f"Household change {household_delta['amount']:+,.0f} over "
                f"{household_delta['from_as_of']} -> {household_delta['to_as_of']} "
                f"against the ~{target_monthly:,.0f}/month target — descriptive "
                f"only; the target is a measuring stick, never a sizing input.")
        else:
            report["target_gap_line"] = (
                f"Target ~{target_monthly:,.0f}/month is on file, but the blended "
                f"household delta is unavailable ({household_delta['reason']}) — "
                f"no comparison made.")
    return report


def _blended_delta(series, tolerance_days):
    """Blended household month-over-month delta, or unavailable-with-reason.

    House convention: both endpoints need every broker THAT HAS A SERIES, each
    endpoint's snapshot dates within `tolerance_days` of each other — otherwise
    a blend would compare mismatched moments and launder the mismatch as one
    number. Required brokers = the core series
    PLUS any broker that has started a series since the allowlist
    widened to six identifiers (audit 2026-08-07, F-B4). A broker with no
    series yet does not hold the household delta hostage; a broker with
    exactly ONE snapshot does — its delta is unknowable, and a blend that
    silently dropped it would misstate the household as one number.
    """
    core = ("fidelity", "robinhood", "tradestation")
    present = sorted(set(core) | {b for b in series if series.get(b)})
    missing = [b for b in present if len(series.get(b, [])) < 2]
    if missing:
        return {"available": False,
                "reason": ("needs two snapshots from every broker in the "
                           "household; missing or single-snapshot: "
                           + ", ".join(missing))}

    endpoints = []
    for idx, name in ((-1, "latest"), (-2, "previous")):
        snaps = {b: series[b][idx] for b in present}
        days = {b: date.fromisoformat(str(s["as_of"])) for b, s in snaps.items()}
        spread = (max(days.values()) - min(days.values())).days
        if spread > tolerance_days:
            return {"available": False,
                    "reason": (f"{name} endpoint spans {spread} days across "
                               f"brokers, outside the {tolerance_days}-day "
                               f"alignment tolerance (house convention) — "
                               f"per-broker deltas above are still honest")}
        endpoints.append({"total": sum(s["total_value"] for s in snaps.values()),
                          "oldest": str(min(days.values()))})

    latest, previous = endpoints
    return {"available": True,
            "amount": latest["total"] - previous["total"],
            "from_as_of": previous["oldest"],
            "to_as_of": latest["oldest"],
            "label": ("blended household delta, endpoints dated by their "
                      "oldest component (house convention, not evidence)")}


def iv_history_spot(store_dir):
    """Spot-at-date reader off the scan's own `store/scan/iv_history.jsonl`:
    returns f(symbol, iso_date) -> the stored spot on that date or the last
    one before it, None when the file has nothing for that name (never a guess).
    The spot is a float carrying `.as_of`, the day it was actually stored, so a
    consumer can tell an expiry-day close from a stale stand-in."""
    import json as _json
    from pathlib import Path as _Path
    path = _Path(store_dir) / "scan" / "iv_history.jsonl"
    hist = {}
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                r = _json.loads(line)
            except ValueError:
                continue
            if r.get("spot") is not None:
                hist.setdefault(r["symbol"], []).append((str(r["as_of"]), float(r["spot"])))
    def spot_at(symbol, iso_date):
        prior = [(d, s) for d, s in sorted(hist.get(symbol, [])) if d <= str(iso_date)]
        return _DatedSpot(prior[-1][1], prior[-1][0]) if prior else None
    return spot_at


class _DatedSpot(float):
    """A spot that knows which day it is from (`.as_of`, ISO date).

    `iv_history_spot` falls back to the last stored spot BEFORE the date asked
    for, so its answer may be days or weeks old. It is still a float — every
    existing caller keeps working — but the counterfactual reads `.as_of` and
    refuses a spot too far ahead of the expiry it is standing in for.
    """

    def __new__(cls, value, as_of):
        obj = super().__new__(cls, value)
        obj.as_of = str(as_of)
        return obj


# Phase 1 (audit 2026-11-24): a stand-in spot older than
# this many trading days before the expiry is not "the close at expiry".
_MAX_SPOT_LAG_TRADING_DAYS = 5


def _trading_days_between(start_iso, end_iso):
    """Weekdays after `start` up to and including `end`. No holiday calendar is
    carried, so a holiday counts as a session — that errs toward refusing."""
    start, end = date.fromisoformat(start_iso), date.fromisoformat(end_iso)
    return sum(1 for n in range(1, (end - start).days + 1)
               if date.fromordinal(start.toordinal() + n).weekday() < 5)


def _whole_contracts(cost, close_px):
    """Contracts implied by `cost` dollars paid at `close_px` per share — the
    whole number, or None when the two figures do not agree on one.

    The only slack allowed is what rounding to the cent can explain: half a
    cent on the per-share price and a cent on the dollar cost (itself the
    difference of two cent-rounded figures). No authored tolerance. Returns
    `(contracts_or_None, raw_ratio)`.
    """
    raw = cost / (close_px * 100.0)
    lo = (cost - 0.01) / ((close_px + 0.005) * 100.0)
    hi = (cost + 0.01) / (max(close_px - 0.005, 1e-9) * 100.0)
    n = round(raw)
    return (n if n >= 1 and lo <= n <= hi else None), raw


def held_to_expiry_counterfactual(store_dir, spot_at, today=None, month=None):
    """QF-060: for every CLOSED short option leg that was
    bought back early (realized < credit) and whose expiry has passed, what
    holding to expiry would have paid — READOUT ONLY for the monthly overwrite-
    cohort review; it never moves a constant or scores the profit-take rule.
    `spot_at(symbol, expiration)` supplies the underlying's close at expiry;
    None means unavailable and the leg is listed, never estimated. Contracts
    are inferred from the close price (cost paid / close price / 100); a leg
    with no close price is unavailable too.

    Two refusals (2026-11-24), each listed under `unavailable` with its reason:
    a leg whose inferred contract count is not a whole number (beyond cent
    rounding — `_whole_contracts`), and a spot that is dated (`.as_of`, as
    `iv_history_spot` returns) more than `_MAX_SPOT_LAG_TRADING_DAYS` trading
    days before the expiry. A plain-number spot carries no date and is taken as
    the expiry close on the caller's word."""
    today = str(today or date.today())
    legs, unavailable = [], []
    for p in load_positions(store_dir):
        opt = p.get("option") or {}
        if (p.get("instrument") != "option" or option_side(p) != "short"
                or _is_open(p) or p.get("realized_pnl") is None):
            continue
        closed_on, expiration = str(p.get("closed_on") or ""), str(opt.get("expiration") or "")
        if month and not closed_on.startswith(month):
            continue
        credit, realized = abs(float(p.get("cost_basis") or 0.0)), float(p["realized_pnl"])
        if credit <= 0 or realized >= credit - 1e-9:
            continue  # kept in full (expired / assigned): nothing to score
        row = {"symbol": p["symbol"], "broker": p.get("broker"), "type": opt.get("type"),
               "strike": opt.get("strike"), "expiration": expiration, "closed_on": closed_on,
               "credit": credit, "realized": realized}
        if expiration > today:
            unavailable.append({**row, "reason": "expiry not passed yet"}); continue
        close_px = p.get("close_price")
        if not close_px:
            unavailable.append({**row, "reason": "no close price on the record — contracts cannot be inferred"}); continue
        spot = spot_at(p["symbol"], expiration)
        if spot is None:
            unavailable.append({**row, "reason": "no spot on file at expiry"}); continue
        spot_as_of = getattr(spot, "as_of", None)
        if spot_as_of is not None:
            lag = _trading_days_between(spot_as_of, expiration)
            if lag > _MAX_SPOT_LAG_TRADING_DAYS:
                unavailable.append({**row, "reason": (
                    f"latest spot on file is from {spot_as_of}, {lag} trading days before "
                    f"expiry (over {_MAX_SPOT_LAG_TRADING_DAYS}) — not the close at expiry")})
                continue
        contracts, raw = _whole_contracts(credit - realized, float(close_px))
        if contracts is None:
            unavailable.append({**row, "reason": (
                f"inferred contract count {raw:.4g} is not a whole number (cost paid "
                f"{credit - realized:.2f} / close price {float(close_px):.2f} / 100) — "
                "the record's figures disagree; not scored")})
            continue
        spot = float(spot)
        intrinsic = max(0.0, (spot - opt["strike"]) if opt.get("type") == "call" else (opt["strike"] - spot))
        held = round(credit - intrinsic * 100.0 * contracts, 2)
        legs.append({**row, "contracts": contracts, "spot_at_expiry": spot,
                     "spot_as_of": spot_as_of, "held_pnl": held,
                     "difference": round(held - realized, 2), "would_have_lost": held < 0})
    totals = {"realized": round(sum(l["realized"] for l in legs), 2),
              "held_to_expiry": round(sum(l["held_pnl"] for l in legs), 2)}
    totals["difference"] = round(totals["held_to_expiry"] - totals["realized"], 2)
    return {"legs": legs, "unavailable": unavailable, "totals": totals,
            "note": ("held-to-expiry counterfactual — a hindsight READOUT for the monthly "
                     "cohort review (QF-060); the profit-take rule is a labelled house "
                     "convention (RESEARCH §4s ST-10) and nothing here moves it")}
