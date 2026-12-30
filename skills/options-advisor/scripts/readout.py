"""The routine readout, rendered by code (audit 2026-11-24, phase 2).

WHY THIS MODULE EXISTS. The scan (`screener.run_scan`) returns a JSON result
with a dozen blocks, and until now the model rebuilt the readout from it by
hand, every time: the morning run took 17-19 minutes, mandated lines were
skipped 20-45% of the time, the one actionable proposal sat ~85% of the way
down a 9,000-character readout, and internal ids leaked into what she reads.
Her most repeated complaint is that the advisor leads with reasons not to
trade. Here the code renders the routine output; the model adds judgement.

Three entry points, all pure readers (nothing here writes a file, fetches a
quote of its own, gates, sizes or ranks):

    render_scan(result, memory_dir=None, store_dir=None, today=None, detail=False) -> str
    render_after_ingest(store_dir, memory_dir, changed, today=None, quote_fn=None) -> str
    advise_preflight(store_dir, memory_dir, scan=None, today=None) -> dict

`render_after_ingest` takes `changed` in whatever shape the ingest step
returned it (records, `apply_ingest`'s return value, or its stored paths) and
runs the loss-line sweep regardless of what it holds.

Since the advise-rebuild (2026-11-24) the readout's own eligibility is also
exported as DATA, so the search in `advise` gates on the very decisions
"Available today" renders instead of a second copy of them (also pure readers):

    decision_items(scan, memory_dir, store_dir, today=None) -> str
        just the "Needs a decision today" section; `advise_preflight` leads with it
    eligibility(scan, memory_dir=None, store_dir=None, today=None) -> dict
        what `_income` / `_puts` decided, per objective and name
    income_for(elig, symbol, structure="covered", broker=None) -> dict
        a call: the account, the structure and the contract count on offer
    put_for(elig, symbol, strike=None) -> dict
        a put: the put view's status, and a strike against her per-name cash limit
    account_capacity(positions, approvals=None) -> dict
        free capacity per name and account (the scan's own tally)
    eligibility_blocks(contexts, store_dir, memory_dir, today=None) -> dict
        the scan's eligibility blocks built now, for when no scan is on file

TWO LENGTHS. On a real book the full readout ran to tens of thousands of
characters: written levels that fired weeks ago, standing momentum
lines each ending in the same sentence, blocked holdings one per line.
So the DEFAULT is the short readout — under 4,000 characters on a book of that
shape: "Needs a decision today" holds only what is new (fired loss lines, a
level's FIRST fire within two sessions, plans due or overdue, momentum
warnings one or two sessions old); everything long-standing is one counted
line per kind under "Still open from earlier"; blocked names are one line per
reason and one question per account; the readout-only lines are behind a
"More on file" pointer. A name is never dropped without being counted.
`detail=True` returns everything, in the order below.

A plan is always named by what it says to do, never by its slug. Her own
quoted words keep her vocabulary (only internal ids are stripped from them);
the coined-label scrub applies to engine-authored text.

`render_scan` has a FIXED order, and the order is the point:

    1. Needs a decision today   fired loss lines, fired written levels,
                                overdue / due-today plans, harvest and
                                momentum prompts, and each open short option
                                that sits under a confirmed earnings date
                                which did not come from the company (in the
                                short readout: here when the date is inside
                                the earnings window, otherwise one line per
                                leg under "Still open from earlier")
    2. Available today          at most three candidates per objective:
                                income on what she holds, cash-secured puts
                                that fit, long-dated call entries
    3. Blocked, and why         one line per reason, counts collapsed
    4. Idle cash                per account, only when a snapshot states it
       (Also on file)           the readout-only lines the skill mandates
    5. Health                   ONE line

A degraded scan or a down check puts a warning at the very TOP, and the word
"clean" never appears when either is true.

STYLE, each rule enforced by a test: no internal ids, no coined labels, no
order language (it reports and proposes — "you could write…", "worth a look"),
every price or IV names its source once per section, and a missing or broken
block is a named "unavailable: <reason>" line — never an exception.

Every constant quoted in a line is IMPORTED from the rule that owns it
(`regime.recommend`, `filter`'s clamps, the scan's own fields); this module
authors no threshold of its own. The only numbers typed here are the Cboe
buy-write index figures of the rebound-cost line, which SKILL.md Workflow 2
mandates verbatim.
"""
import json
import math
import re
from datetime import date, datetime, time as dtime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

import bookrisk
import portfolio
import regime
import screener
import usagelog
from datastore import load_positions, load_snapshots, load_trades, option_side, signed_contracts
from filter import (_DOWNTREND_PARTIAL_COVERAGE_MAX, _DOWNTREND_PARTIAL_DELTA_MAX,
                    _EVENT_WINDOW_DAYS)

# ------------------------------------------------------------------ language

_ID = re.compile(r"\b(?:QF|FW|B|G|CL|DR|RW|ST|E)-\d+(?:\.\d+)*[a-z]?\b"
                 r"|(?:RESEARCH\s+)?§+\s?\d[\w.]*")
_COINED = [
    (re.compile(r"\bre-?gat(?:e|es|ed|ing)\b", re.I), "check again"),
    (re.compile(r"\bshield cap\b", re.I), "small defensive call"),
    (re.compile(r"\bact line\b", re.I), "level where you decide"),
    (re.compile(r"\btripwires?\b", re.I), "exit level"),
    (re.compile(r"\bregistry line\b", re.I), "plan line"),
    # a fact slug such as 'csp-lens-params' is an identifier, named verbatim
    (re.compile(r"(?<![-\w])lens(?:es)?(?![-\w])", re.I), "view"),
    (re.compile(r"\bone-way door\b", re.I), "no later expiry to move to"),
    (re.compile(r"\bposture\b", re.I), "stance"),
    (re.compile(r"\bFREED\b"), "freed"),
]
_SOURCED = re.compile(r"delayed|your records|your stored|your snapshot|estimate", re.I)
_HAS_PRICE = re.compile(r"\$\d|\bIV\b")
_SOURCE_NOTE = ("_Prices and IV are delayed market data; marks, credits and cash "
                "come from your records._")

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# Plain names for the scan's blocks (the health line and the top warning).
_CHECK_NAMES = {
    "csp_lens": "cash-secured puts",
    "technical": "trend signals",
    "crash_speed": "falling-fast check",
    "overwrite_lens": "income on holdings",
    "recovery_watch": "recovery watch",
    "news_lens": "news on holdings",
    "loss_triggers": "loss lines",
    "price_levels": "written price levels",
    "dated_plans": "dated plans",
    "spread_lens": "defined-risk spreads",
    "held_long_momentum": "momentum on holdings",
    "technical_readout": "per-name trend numbers",
    "share_path": "share-buying checklist",
}
_SHARE_LEGS = {
    "fundamentals": "fundamentals", "decline_speed": "decline speed", "support": "support",
    "sizing": "sizing", "concentration": "concentration", "venue_cash": "account and cash",
    "invalidation": "written exit level", "next_tranche": "next purchase level",
}
_MISSING = "missing or unreadable in the scan result"


def _tidy(s, limit=None):
    s = re.sub(r"\(\s*[,;/\s]*\)", "", s)           # parentheses the ids left empty
    s = re.sub(r"\(\s*[,;/]\s*", "(", s)
    s = re.sub(r"\s*[,;/]\s*\)", ")", s)
    s = re.sub(r"\s+([,.;:)])", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s).strip(" ,;/—-")
    if limit and len(s) > limit:
        s = s[:limit - 1].rstrip() + "…"
    return s


def _strip_ids(text, limit=None):
    """Any text with the internal ids taken out — and nothing else changed."""
    s = " ".join(str(text if text is not None else "").split())
    return _tidy(_ID.sub("", s), limit)


def _plain(text, limit=None):
    """ENGINE-authored text in plain language: internal ids and coined labels out."""
    s = _ID.sub("", " ".join(str(text if text is not None else "").split()))
    for pat, repl in _COINED:
        s = pat.sub(repl, s)
    return _tidy(s, limit)


def _quote(text, limit=160):
    """HER own words (a plan action, a note, a headline), quoted back as she wrote
    them: internal ids are stripped, her vocabulary is never rewritten."""
    return '"' + _strip_ids(text, limit).replace('"', "'") + '"'


class _T(str):
    """A rendered line that also carries what it is about, so the short readout
    can regroup the same facts without re-deriving them."""

    def __new__(cls, text, **meta):
        obj = super().__new__(cls, text)
        obj.meta = meta
        return obj


class _B(tuple):
    """One blocked name: (symbol, short reason key, full reason) plus `meta`."""


def _blk(sym, key, full, **meta):
    b = _B((sym, key, full))
    b.meta = meta
    return b


def _meta(x):
    return getattr(x, "meta", None) or {}


def _joined(items, cap=600, sep=" · "):
    """Items joined up to about `cap` characters; the rest COUNTED, never dropped."""
    items = [i for i in items if i]
    out, used = [], 0
    for i, item in enumerate(items):
        if out and used + len(sep) + len(item) > cap:
            return sep.join(out) + f" (+{len(items) - i} more)"
        out.append(item)
        used += len(item) + (len(sep) if len(out) > 1 else 0)
    return sep.join(out)


def _first_fit(options, cap=220):
    """The first candidate wording that fits in `cap` characters, else the last one cut."""
    for o in options:
        if len(o) <= cap:
            return o
    return options[-1][:cap - 1].rstrip() + "…"


def _sessions_between(first, last):
    """Weekday sessions after `first` up to and including `last` (no holiday calendar)."""
    a, b = _to_date(first), _to_date(last)
    if a is None or b is None:
        return None
    n, d = 0, a
    while d < b and n < 400:
        d += timedelta(days=1)
        n += d.weekday() < 5
    return n


def _short_reason(reason, limit=170):
    """An engine reason cut to its first clause — the part that names the cause."""
    s = _plain(reason) or _MISSING
    s = re.sub(r"( not found) in \S+", r"\1", s)        # the directory path adds nothing
    if "leap_r" in s:
        return "no interest rate was supplied to this scan"
    head, sep, rest = s.partition(" — ")
    if sep and len(head) >= 20:
        if "malformed" in head and rest:
            head = f"{head} ({rest.split('. ')[0]})"
        s = head
    if len(s) > limit:
        s = s[:limit - 1].rstrip() + "…"
    return s.rstrip(".")


# ------------------------------------------------------------------- helpers

def _d(x):
    return x if isinstance(x, dict) else {}


def _l(x):
    return [e for e in x if isinstance(e, dict)] if isinstance(x, list) else []


def _num(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    return float(x) if math.isfinite(x) else None


def _int(x, default=0):
    n = _num(x)
    return int(n) if n is not None else default


def _sym(e):
    s = _d(e).get("symbol")
    return str(s).upper() if isinstance(s, str) and s.strip() else None


def _n(count, word, plural=None):
    return f"{count} {word if count == 1 else (plural or word + 's')}"


def _g(x):
    n = _num(x)
    return f"{n:g}" if n is not None else _plain(x, 40)


def _pct(x, digits=0):
    n = _num(x)
    return f"{n * 100:.{digits}f}%" if n is not None else "n/a"


def _money(x):
    n = _num(x)
    return f"${n:,.0f}" if n is not None else "n/a"


def _to_date(x):
    try:
        return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])
    except (TypeError, ValueError):
        return None


def _today(today, fallback=None):
    return _to_date(today) or _to_date(fallback) or date.today()


def _exp(exp, today):
    d = _to_date(exp)
    if d is None:
        return _plain(exp, 20) or "no expiry on file"
    s = f"{_MONTHS[d.month - 1]} {d.day}"
    return s if d.year == today.year else f"{s}, {d.year}"


def _leg(e, today, kind=None):
    """'XYZ 250 call (Dec 19)' from a flat leg dict or a store position record."""
    e = _d(e)
    o = _d(e.get("option"))
    kind = kind or (e.get("type") if e.get("type") in ("call", "put") else o.get("type"))
    strike = e.get("strike", o.get("strike"))
    exp = e.get("expiration", o.get("expiration"))
    kind = kind if kind in ("call", "put") else "option"
    return f"{_sym(e) or 'unnamed'} {_g(strike)} {kind} ({_exp(exp, today)})"


def _names(names, cap=6):
    names = [n for n in names if n]
    if len(names) <= cap:
        return ", ".join(names)
    return ", ".join(names[:cap]) + f" (+{len(names) - cap} more)"


def _block(result, name):
    """(block, None) when a block is up; (None, reason) when it is down."""
    b = _d(result).get(name)
    if not isinstance(b, dict):
        return None, _MISSING
    if b.get("available") is False:
        return None, _short_reason(b.get("reason") or "reported unavailable with no reason")
    return b, None


def _event_need(e):
    """What the earnings calendar still leaves open for an entry, or None."""
    e = _d(e)
    if e.get("event_within_15d") is False:
        return None
    if e.get("event_within_15d") is True:
        return f"earnings on {e.get('event_date')}, inside {_EVENT_WINDOW_DAYS} days"
    if e.get("event_status") == "estimated" and e.get("event_date"):
        return f"the earnings date confirmed ({e.get('event_date')} is an estimate)"
    return "the earnings date (none on file)"


def _needs(*items):
    items = [i for i in items if i]
    return " Still needed: " + ", ".join(items) + "." if items else ""


# Where a CONFIRMED earnings date came from (the free-text third segment of an
# `earnings-calendar` line). A broker's relay of a date is not the company's
# own notice: the window is still computed from it, and the line says so.
_BROKER_SOURCE = re.compile(r"relay|broker|robinhood|fidelity|tradestation", re.I)
_ISSUER_SOURCE = re.compile(r"issuer|company|press release|8-k|\bir\b", re.I)
# how a date that is NOT the company's own is described, by `earnings_source_kind`
_SOURCE_HOW = {"broker": "came from a broker, not the company",
               "none": "has no source on file",
               "other": "is not sourced to the company"}


def earnings_source_kind(source):
    """'issuer' | 'broker' | 'none' | 'other' for an earnings date's stated source.

    A broker word wins over an issuer word ("issuer notice, relayed by …" is
    still a relay); only a source that names the issuer and no broker is clean.
    """
    s = str(source or "").strip()
    if not s:
        return "none"
    if _BROKER_SOURCE.search(s):
        return "broker"
    return "issuer" if _ISSUER_SOURCE.search(s) else "other"


def earnings_source_caution(event_date, source):
    """The short caution for a confirmed date that did not come from the issuer, or None."""
    kind = earnings_source_kind(source)
    if kind == "issuer":
        return None
    return (f"the {event_date} earnings date {_SOURCE_HOW[kind]} — worth checking the company's "
            "own notice before a write")


def _event_source_need(cx, e):
    """The same caution as one "Still needed" item on an "Available today" line.

    Only for a date the scan read as CONFIRMED and clear of the window, and
    only when the calendar on file still carries that same date — the source
    lives in the calendar, not on the scan entry. No calendar: nothing claimed.
    """
    e = _d(e)
    if e.get("event_within_15d") is not False or e.get("event_status") != "confirmed":
        return None
    days = _num(e.get("days_to_event"))
    info = cx.earnings_lines().get(_sym(e))
    if not info or info.get("date") != e.get("event_date") or (days is not None and days < 0):
        return None
    kind = earnings_source_kind(info.get("source"))
    if kind == "issuer":
        return None
    how = {"broker": "it came from a broker", "none": "no source on file",
           "other": "not sourced to the company"}[kind]
    return f"the company's own notice for the {info['date']} earnings date ({how})"


class _Ctx:
    def __init__(self, result, memory_dir, store_dir, today):
        self.r = _normalize(result)
        self.memory_dir = memory_dir
        self.store_dir = store_dir
        self.today = _today(today, self.r.get("as_of"))
        self.positions, self.positions_err = None, None
        if store_dir is not None:
            try:
                self.positions = [p for p in load_positions(str(store_dir)) if isinstance(p, dict)]
            except Exception as exc:  # noqa: BLE001 — a broken store is a line, never a crash
                self.positions_err = f"{type(exc).__name__}: {exc}"
        self.blocked = []      # _blk(symbol, short key, full reason, **meta)
        self.asks = []         # _T lines; meta["kind"] groups them in the short readout
        self.hand = []
        self.dec = {"lines": [], "down": []}
        self.avail = {}        # objective -> {"items": [...], "fallback": [...], "names": [...]}
        self.screen = []       # (symbol, reason) pairs from the scan's own exclusions
        self.questions = []
        self.extra = {}
        self.failed = {}
        self._earnings = None

    def earnings_lines(self):
        """{SYMBOL: {"date", "status", "source"}} from the earnings-calendar fact,
        read once; {} when there is no memory dir or the fact cannot be read."""
        if self._earnings is None:
            self._earnings = {}
            if self.memory_dir is not None:
                try:
                    from usermemory import get_fact
                    fact = get_fact(str(self.memory_dir), screener._EARNINGS_FACT)
                    if fact:
                        self._earnings = screener.parse_earnings_calendar(fact["body"])
                except Exception:  # noqa: BLE001 — an unreadable calendar claims nothing
                    self._earnings = {}
        return self._earnings


def _normalize(result):
    """Accept the live `run_scan` result AND the persisted `last_scan.json` stamp."""
    r = dict(result) if isinstance(result, dict) else {}
    ranked = r.get("ranked")
    if (isinstance(ranked, list) and ranked and all(isinstance(x, str) for x in ranked)
            and isinstance(r.get("ranked_entries"), list)):
        r["ranked"] = r["ranked_entries"]
    by = {_sym(e): e for e in _l(r.get("ranked")) if _sym(e)}
    leap = r.get("leap_lens")
    if isinstance(leap, list):
        r["leap_lens"] = [by.get(x.upper(), {"symbol": x}) if isinstance(x, str) else x for x in leap]
    crash = r.get("crash_speed")
    if isinstance(crash, list) and all(isinstance(x, str) for x in crash):
        r["crash_speed"] = {"crashing": [{"symbol": s, "return_20d": _d(by.get(s.upper())).get("return_20d")}
                                         for s in crash], "breadth": {}}
    return r


def _fetch_failures(r):
    ff = r.get("fetch_failures")
    if isinstance(ff, list):
        return [s for s in (_sym(e) for e in _l(ff)) if s]
    return [s for s in (_sym(e) for e in _l(r.get("excluded"))
                        if str(e.get("reason") or "").lower().startswith("fetch failed")) if s]


def _lens_status(r):
    st = r.get("lens_status")
    if isinstance(st, dict) and isinstance(st.get("unavailable"), list):
        return st
    return screener._lens_status(r)


# ---------------------------------------------------------- 1. decisions

def _loss_fired_line(e, mult, today):
    ratio, m = _num(e.get("ratio")), _num(mult)
    line = f"- **{_leg(e, today)}** is past your loss line"
    if ratio is not None:
        line += (f": your stored mark is {ratio:.2f}× the credit against your "
                 f"{m:g}× line" if m is not None else f": your stored mark is {ratio:.2f}× the credit")
    line += ". It needs a written decision — closing it, rolling it, or accepting the outcome."
    if e.get("mark_conflict"):
        line += " Two marks on this record disagree; worth re-marking both."
    return line


def _decisions(cx):
    r, t = cx.r, cx.today
    scan_day = _to_date(r.get("as_of")) or t
    lines, down = [], []
    cx.dec = {"lines": lines, "down": down}

    lt, why = _block(r, "loss_triggers")
    if lt is None:
        down.append(f"- Loss-line check unavailable: {why}")
    else:
        mult = _num(lt.get("multiple"))
        for e in _l(lt.get("fired")):
            lines.append(_T(_loss_fired_line(e, mult, t), kind="fired", e=e))
        for e in _l(lt.get("quote_fired")):
            qr, ratio = _num(e.get("quote_ratio")), _num(e.get("ratio"))
            line = (f"- **{_leg(e, t)}** may be past your loss line: delayed quote — "
                    "confirm the live mark.")
            if qr is not None:
                line += f" The delayed price is {qr:.2f}× the credit"
                line += f" against your {mult:g}× line" if mult is not None else ""
                line += f"; your stored mark reads {ratio:.2f}×." if ratio is not None else "."
            lines.append(_T(line, kind="quote", e=e))
        for e in _l(lt.get("unevaluable")):
            what = "cost basis" if "cost_basis" in str(e.get("reason")) else "mark"
            cx.asks.append(_T(f"- {_leg(e, t)} cannot be compared with your loss line: "
                              f"no {what} on the record.", kind="no_compare",
                              item=f"{_leg(e, t)} (no {what} on the record)"))

    pl, why = _block(r, "price_levels")
    if pl is None:
        down.append(f"- Written price levels unavailable: {why}")
    else:
        for e in _l(pl.get("fired")):
            n = _int(e.get("fired_count"), 1)
            line = (f"- **{_sym(e) or 'unnamed'}** closed {_plain(e.get('dir') or 'through', 10)} "
                    f"your written level {_g(e.get('level'))} on {_n(n, 'session')} since "
                    f"{e.get('set')} (first {e.get('first_fired')}); last close "
                    f"{_g(e.get('last_close'))} on {e.get('last_close_date')}, delayed data. "
                    "Time to re-read the plan behind that level.")
            if e.get("note"):
                line += f" Your note: {_quote(e.get('note'), 100)}."
            age = _sessions_between(e.get("first_fired"), scan_day)
            lines.append(_T(line, kind="level", e=e, new=age is not None and age <= 1))
        for e in _l(pl.get("manual")):
            note = f" — {_quote(e.get('note'), 100)}" if e.get("note") else ""
            cx.hand.append(f"- Check by hand (not machine-read): {_sym(e) or 'unnamed'} level "
                           f"{_g(e.get('level'))} ({_plain(e.get('dir'), 10)}){note}.")
        for e in _l(pl.get("unevaluable")):
            cx.asks.append(_T(
                f"- Your written level for {_sym(e) or 'unnamed'} ({_g(e.get('level'))}, "
                f"{_plain(e.get('dir'), 10)}) could not be checked — it was not in "
                "today's scan. Add it to the watch list?", kind="level_unchecked",
                item=f"{_sym(e) or 'unnamed'} {_g(e.get('level'))} ({_plain(e.get('dir'), 10)})"))
        for e in _l(pl.get("leap_invalidation_gaps")):
            if _sym(e):
                cx.asks.append(_T(f"- {_leg(e, t)} has no written exit level on file — want to "
                                  "set one?", kind="no_exit_level", item=_leg(e, t)))

    dp, why = _block(r, "dated_plans")
    if dp is None:
        down.append(f"- Dated plans unavailable: {why}")
    else:
        # A plan is named by what it says to do — never by its slug.
        for e in _l(dp.get("overdue")):
            n = _int(e.get("days_overdue"))
            lines.append(_T(f"- **Overdue {_n(n, 'day')}** (due {e.get('due')}): "
                            f"{_quote(e.get('action'))}.", kind="overdue", e=e))
        for e in _l(dp.get("due_today")):
            lines.append(_T(f"- **Due today:** {_quote(e.get('action'))}.", kind="due", e=e))
        for e in _l(dp.get("manual")):
            cx.hand.append(f"- Check by hand (not machine-read): {_quote(e.get('action'))}.")

    hm, why = _block(r, "held_long_momentum")
    if hm is None:
        down.append(f"- Momentum check on holdings unavailable: {why}")
    else:
        for e in _l(hm.get("entries")):
            if not (e.get("uncovered_with_prompt") and _sym(e)):
                continue
            sig = []
            if e.get("below_20d_sma"):
                sig.append("closed below its 20-day average")
            if e.get("distribution_day"):
                sig.append("had a heavy-volume down day")
            days = _int(e.get("days_live"))
            run = (f" — {_n(days, 'session')} running, since {e.get('prompt_since')}"
                   if days and e.get("prompt_since") else "")
            lines.append(_T(
                f"- **{_sym(e)}** {' and '.join(sig) or 'shows a momentum warning'} "
                f"with no call written against it{run}. Worth a conversation about "
                "a covered call or a hedge — a rule of thumb, not a tested signal.",
                kind="momentum", e=e, new=1 <= days <= 2))

    lines.extend(_harvest_lines(cx))
    lines.extend(_open_leg_source_lines(cx))

    if lt is not None:
        for e in _l(lt.get("fired")) + _l(lt.get("watch")):
            if e.get("under_rent_floor") is not True:
                continue
            ann, floor = _num(e.get("remaining_rent_ann_pct")), _num(e.get("rent_floor_pct"))
            floor = floor if floor is not None else _num(lt.get("rent_floor_pct"))
            bits = []
            if _num(e.get("capture_pct")) is not None:
                bits.append(f"{e['capture_pct']:.0f}% of the credit captured")
            if _num(e.get("days_left")) is not None:
                bits.append(f"{_n(_int(e['days_left']), 'day')} left")
            bits.append("delayed quote")
            text = (f"- **{_leg(e, t)}**: worth a look at exiting early — the rent left "
                    f"is about {ann:.1f}% a year, under your {floor:g}% floor "
                    f"({'; '.join(bits)})." if ann is not None and floor is not None else
                    f"- **{_leg(e, t)}**: worth a look at exiting early — the rent left is "
                    f"under your floor ({'; '.join(bits)}).")
            lines.append(_T(text, kind="floor", e=e, ann=ann, floor=floor))

    out = lines + down
    if not lines and not down:
        out.append("Nothing needs a decision today.")
    elif not lines:
        out.append("Nothing else needs a decision today, as far as the checks that ran can tell.")
    if cx.hand:
        out.append(f"- {_n(len(cx.hand), 'item')} can only be checked by hand — listed under "
                   "\"Also on file\".")
    return out


def _open_leg_source_lines(cx):
    """One line per OPEN short option on a name whose next confirmed earnings
    date did not come from the company — WHICHEVER side of that date the
    option expires on.

    The "check the company's own notice" caution used to ride only on names
    with free capacity (`_event_source_need`). A name that is fully written
    has nothing on offer, so the short option actually carrying the date got
    no caution at all (review 2026-11-24). And a leg that expires BEFORE the
    date on file used to be skipped — which is the original incident: a call
    expiring before a relayed date, when the real print turned out to be
    earlier. Both cases are said, each in its own words. Store- and
    calendar-fed: silent without either. Only an UPCOMING, CONFIRMED date
    counts — an estimate and a date already past have their own lines
    elsewhere — and an issuer-sourced date produces nothing. `new` (the date
    is inside the earnings window) decides the section in the short readout.
    """
    if not cx.positions:
        return []
    calendar = cx.earnings_lines()
    lines, seen = [], set()
    for p in cx.positions:
        o = _d(p.get("option"))
        if (p.get("instrument") != "option" or option_side(p) != "short"
                or signed_contracts(p) == 0 or p.get("status") == "closed"):
            continue
        sym = _sym(p)
        info = _d(calendar.get(sym))
        when, expiry = _to_date(info.get("date")), _to_date(o.get("expiration"))
        if (info.get("status") != "confirmed" or when is None or expiry is None
                or when < cx.today or expiry < cx.today):
            continue
        how = _SOURCE_HOW.get(earnings_source_kind(info.get("source")))
        key = _leg_key(p)
        if how is None or key in seen:
            continue
        seen.add(key)
        kind = o.get("type") if o.get("type") in ("call", "put") else "option"
        days = (when - cx.today).days
        if expiry < when:
            # expires before the date on file: only safe if that date is right
            text = (f"- **{_leg(p, cx.today)}**: it expires before the earnings date for {sym} on "
                    f"{info['date']}, but that date {how} — if the company reports earlier, the "
                    f"print lands while this {_g(o.get('strike'))} {kind} is open; worth checking "
                    "the company's notice.")
        else:
            text = (f"- **{_leg(p, cx.today)}**: the earnings date for {sym} on {info['date']} "
                    f"{how} — worth checking the company's notice while this "
                    f"{_g(o.get('strike'))} {kind} is open.")
        lines.append(_T(text, kind="earnings_source", e=p, new=days <= _EVENT_WINDOW_DAYS,
                        days=days, before=expiry < when))
    lines.sort(key=lambda l: (_meta(l)["days"], str(l)))
    return lines


def _harvest_lines(cx):
    """Long calls run past her harvest line (store-fed; silent without a store)."""
    if cx.positions is None:
        return []
    try:
        h = bookrisk.leap_harvest_check(cx.positions)
    except Exception as exc:  # noqa: BLE001
        return [f"- Long-call harvest check unavailable: {type(exc).__name__}: {_plain(exc, 100)}"]
    lines = []
    for e in _l(h.get("flagged")):
        lines.append(_T(
            f"- **{_leg(e, cx.today, 'call')}** has run to delta {e['delta']:.2f}, at or past "
            f"your {h['threshold']:g} line — worth a harvest, roll-up or trim "
            "conversation (a prompt, not an instruction).",
            kind="harvest", e=e, thr=h["threshold"]))
    for e in _l(h.get("unavailable")):
        cx.asks.append(_T(
            f"- {_leg(e, cx.today, 'call')} has no delta on file — it needs a fresh mark "
            "before the harvest check can read it.", kind="no_delta",
            item=_leg(e, cx.today, "call")))
    return lines


# ---------------------------------------------------------- 2. available

def _band_text(price_regime, iv_regime):
    """(delta band, days band, coverage) straight from regime.recommend, or None."""
    try:
        rec = regime.recommend(price_regime, iv_regime)
    except Exception:  # noqa: BLE001 — an unlabelled regime has no band to quote
        return None
    if not rec.get("delta_range"):
        return None
    (lo, hi), (dlo, dhi) = rec["delta_range"], rec["dte_range"]
    return f"{lo:.2f}–{hi:.2f} delta", f"{dlo}–{dhi} days out", rec.get("coverage_range")


def _freed(cx):
    """{symbol: note} — the last short call closed on a name with nothing written since."""
    out = {}
    if not cx.positions:
        return out
    open_short = {(p.get("symbol"), p.get("broker")) for p in cx.positions
                  if p.get("instrument") == "option" and _d(p.get("option")).get("type") == "call"
                  and option_side(p) == "short" and signed_contracts(p) != 0}
    latest = {}
    for p in cx.positions:
        o = _d(p.get("option"))
        if (p.get("instrument") != "option" or o.get("type") != "call" or o.get("side") != "short"
                or signed_contracts(p) != 0 or not p.get("closed_on")
                or (p.get("symbol"), p.get("broker")) in open_short):
            continue
        sym = _sym(p)
        if sym and (sym not in latest or str(p["closed_on"]) > str(latest[sym]["closed_on"])):
            latest[sym] = p
    for sym, p in latest.items():
        credit, pnl = _num(p.get("cost_basis")), _num(p.get("realized_pnl"))
        if credit and pnl is not None and pnl < abs(credit):
            out[sym] = (f"capacity freed by your buy-back on {p['closed_on']} "
                        f"({pnl / abs(credit) * 100:.0f}% of the credit kept)")
        else:
            out[sym] = f"capacity freed when the last call closed on {p['closed_on']}"
    return out


def _iv_bit(e):
    iv, rv = _num(e.get("atm_iv")), _num(e.get("realized_vol_12m"))
    if iv is None:
        return "IV not on file"
    s = f"IV {_pct(iv)}"
    if rv is not None:
        s += f" vs {_pct(rv)} realized over 12 months"
    if e.get("iv_regime") == "low":
        s += " — thin, so a smaller size fits"
    return s + ", delayed"


def _open_calls(r):
    """{symbol: (rank, leg)} for open short calls the loss sweep read, and her multiple.

    A proposal to ADD to a name states the open call's mark against her line
    first; a fired line means no add-on at all (SKILL.md Workflow 6). Rank 0 =
    fired on her stored mark, 1 = fired on the delayed quote only, 2 = inside
    the line (the highest ratio is kept)."""
    lt, _why = _block(r, "loss_triggers")
    state = {}
    if lt is None:
        return state, None
    for rank, key in ((0, "fired"), (1, "quote_fired"), (2, "watch")):
        for e in _l(lt.get(key)):
            sym = _sym(e)
            if not sym or e.get("type") != "call":
                continue
            old = state.get(sym)
            if old is None or rank < old[0] or (rank == old[0] == 2 and (_num(e.get("ratio")) or 0)
                                                > (_num(old[1].get("ratio")) or 0)):
                state[sym] = (rank, e)
    return state, _num(lt.get("multiple"))


def _iv_short(e):
    iv, rv = _num(e.get("atm_iv")), _num(e.get("realized_vol_12m"))
    if iv is None:
        return ""
    return f" (IV {_pct(iv)}" + (f" vs {_pct(rv)} realized" if rv is not None else "") + ")"


_INCOME_POSTURES = ("standard", "defensive_partial", "shield_only")


def _income_decision(e, open_calls):
    """What the income view decides for ONE holding on the scan's income block.

    THE ONE HOME of "is there something free to write against here, and how
    many contracts": `_income` renders this decision, and `advise` reads the
    same one through `eligibility` / `income_for` — it holds no copy of it
    (advise-rebuild, 2026-11-24). In order: the scan's stance on the name (no
    call in a downtrend or a fast fall without rich premium; no reading at
    all), earnings inside the window, an open call past her loss line,
    capacity at an account approved for options (`executable_contracts` when
    the approvals fact parsed, else the household `writable_contracts`), and
    last the size the regime's own coverage range leaves — which can come to
    under one contract.

    Returns {"symbol", "ok", "contracts", "kind", "why", "key", "full", "tag",
    "again", "listed", "posture", "free", "writable", "executable", "total",
    "covered", "band", "limit", "non_executable"}. `why` is None when `ok`,
    else posture / event / loss_line / approval / capacity / size. `again`
    marks the reasons that take the "check again in N sessions" tail; `listed`
    is False for the one case the readout stays silent on (nothing free and
    no account question to ask).
    """
    sym = _sym(e)
    posture = e.get("posture")
    writable = _int(e.get("writable_contracts"))
    exe = _int(e.get("executable_contracts")) if "executable_contracts" in e else None
    free = exe if exe is not None else writable
    covered = _int(e.get("covered_contracts"))
    total = _int(e.get("shares")) // 100 + _int(e.get("long_calls"))
    total = total or writable + covered
    d = {"symbol": sym, "ok": False, "contracts": 0,
         "kind": ("covered call" if _int(e.get("shares")) >= 100
                  else "call against your long-dated call"),
         "why": None, "key": None, "full": None, "tag": None, "again": False, "listed": True,
         "posture": posture, "free": free, "writable": writable, "executable": exe,
         "total": total, "covered": covered, "band": None, "limit": None,
         "non_executable": _l(e.get("non_executable"))}

    def no(why, key, full, tag, **more):
        return dict(d, why=why, key=key, full=full, tag=tag, **more)

    if posture == "blocked":
        if e.get("crash_speed") and e.get("price_regime") != "downtrend":
            return no("posture", "falling fast", "held, falling fast without rich premium — "
                      "no call for income", "falling fast, premium not rich", again=True)
        return no("posture", "in a downtrend", "held, in a downtrend — no call for income until "
                  "the position itself is dealt with", "downtrend", again=True)
    if posture == "no_gate_reading":
        return no("posture", "no trend reading", "held, under 200 days of price history — the "
                  "trend needs reading by hand before any call",
                  "under 200 days of price history — trend to be read by hand")
    if posture not in _INCOME_POSTURES:
        return no("posture", "no trend reading", "held, with no reading the scan can use",
                  "no reading the scan can use")
    if e.get("event_within_15d") is True:
        return no("event", f"earnings inside {_EVENT_WINDOW_DAYS} days", _event_need(e),
                  _event_need(e))
    if sym in open_calls and open_calls[sym][0] == 0:
        return no("loss_line", "an open call past your loss line", "an open call on it is past "
                  "your loss line — that decision comes first, and nothing is added to it "
                  "meanwhile", "an open call past your loss line")
    if free <= 0:
        if exe is not None and writable > 0:
            return no("approval", "no approved account", "held, but no account on file that "
                      "can write it (see the question below)", "no approved account on file")
        return no("capacity", "nothing free to write", "held, with nothing free to write "
                  "against on this scan", "nothing free to write", listed=False)
    if posture == "standard":
        band = _band_text(e.get("price_regime"), e.get("iv_regime"))
        n = free
        if band and band[2] and band[2][1] < 1.0:
            n = min(free, max(0, int(total * band[2][1] + 1e-9) - covered))
        if n <= 0:
            return no("size", "thin premium", "held, premium thin against its own history — "
                      "the size that fits is under one contract",
                      "premium thin — the size that fits is under one contract", band=band)
        return dict(d, ok=True, contracts=n, band=band)
    if posture == "defensive_partial":
        cov, dmax = _DOWNTREND_PARTIAL_COVERAGE_MAX, _DOWNTREND_PARTIAL_DELTA_MAX
        n = min(free, max(0, int(total * cov + 1e-9) - covered))
        limit = f"at most {cov:.0%} of the position, {dmax:.2f} delta or lower"
        if n <= 0:
            return no("size", "falling" if e.get("crash_speed") else "in a downtrend",
                      f"held and falling: a small defensive call only would fit "
                      f"({limit}), which is under one contract at this size",
                      f"a small defensive call only would fit — {limit} — under one contract "
                      "at this size", again=True, limit=limit)
        return dict(d, ok=True, contracts=n, limit=limit)
    band = _band_text("strong_uptrend", e.get("iv_regime") if e.get("iv_regime") in ("low", "normal", "high") else "normal")
    n = free
    if band:
        cov = band[2] or (0.0, 1.0)
        n = min(free, max(0, int(total * cov[1] + 1e-9) - covered))
    if n <= 0:
        return no("size", "strong uptrend", "held, strong uptrend — leaving it uncovered is the "
                  "default, and the small size that would fit is under one contract",
                  "strong uptrend — the small size that would fit is under one contract",
                  band=band)
    return dict(d, ok=True, contracts=n, band=band)


def _income(cx):
    """Income on what she already holds. Returns (lines, shown-any).

    Every availability decision is `_income_decision`'s; this function words
    it. The decisions are kept under `cx.avail["income"]["states"]` so
    `eligibility` can hand the same ones to `advise`."""
    ow, why = _block(cx.r, "overwrite_lens")
    stash = cx.avail["income"] = {"items": [], "fallback": [], "names": [], "states": {},
                                  "up": ow is not None, "down_reason": why}
    if ow is None:
        stash["fallback"] = [f"- Income on holdings unavailable: {why}"]
        return stash["fallback"], False
    freed = _freed(cx)
    open_calls, mult = _open_calls(cx.r)
    avail = []
    for e in _l(ow.get("candidates")):
        sym = _sym(e)
        if not sym:
            continue
        d = _income_decision(e, open_calls)
        stash["states"][sym] = d
        posture, writable, exe, free = d["posture"], d["writable"], d["executable"], d["free"]
        for ne in d["non_executable"]:
            n, broker, reason = _int(ne.get("contracts")), ne.get("broker"), str(ne.get("reason") or "")
            sits = "sits" if n == 1 else "sit"
            if broker and "recorded 'no'" in reason:
                cx.asks.append(_T(
                    f"- {sym}: {_n(n, 'contract')} of capacity {sits} at {broker}, which is "
                    "on file as not approved for options — still the case?",
                    kind="acct_no", broker=broker, item=sym))
            elif broker:
                cx.asks.append(_T(
                    f"- {sym}: {_n(n, 'contract')} of capacity {sits} at {broker} with no "
                    "options approval on file for that account — is it approved?",
                    kind="acct_ask", broker=broker, item=sym))
            else:
                cx.asks.append(_T(
                    f"- {sym}: {_n(n, 'contract')} of capacity {'is' if n == 1 else 'are'} "
                    "split across accounts and not writable at any one of them as held.",
                    kind="acct_split", item=sym))
        again, recheck = "", None
        rp = _d(e.get("regate_path"))
        if _num(rp.get("sessions_to_durable_clear")):
            recheck = _int(rp["sessions_to_durable_clear"])
            again = f"; check again in {_n(recheck, 'session')} if the price holds flat"
        elif _num(rp.get("sessions_to_regime_change")):
            recheck = _int(rp["sessions_to_regime_change"])
            again = f"; the trend label would change in {_n(recheck, 'session')} on a flat price"

        if not d["ok"]:
            if d["listed"]:
                cx.blocked.append(_blk(sym, d["key"], d["full"] + (again if d["again"] else ""),
                                       cat="held", tag=d["tag"], recheck=recheck))
            continue
        n, kind = d["contracts"], d["kind"]
        needs = _needs("a live quote", "its IV percentile", _event_need(e),
                       _event_source_need(cx, e))
        note = f"; {freed[sym]}" if sym in freed else ""
        short_notes = [f"; {freed[sym].split(' (')[0]}"] if sym in freed else []
        if exe is not None and exe < writable:
            note += f"; {exe} of {writable} at accounts approved for options"
            short_notes.append(f"; {exe} of {writable} at approved accounts")
        if sym in open_calls:
            rank, leg = open_calls[sym]
            ratio = _num(leg.get("ratio"))
            if rank == 1:
                note += ("; an open call on it may be past your loss line on a delayed quote — "
                         "worth confirming the live mark first")
                short_notes.insert(0, "; an open call on it may be past your loss line on a "
                                      "delayed quote")
            elif ratio is not None:
                tail = f" (your line: {mult:g}×)" if mult is not None else ""
                note += f"; an open call on it sits at {ratio:.2f}× its credit" + tail
                short_notes.insert(0, f"; open call at {ratio:.2f}× its credit" + tail)

        def brief(head, iv=""):
            """The same proposal in at most 220 characters: notes by priority, IV last."""
            options = []
            for with_iv in ((iv, "") if iv else ("",)):
                for k in range(len(short_notes), -1, -1):
                    options.append(f"{head}{with_iv}{''.join(short_notes[:k])}.{needs}")
            options.sort(key=lambda o: -len(o))
            return _first_fit(options)
        if posture == "standard":
            band = d["band"]
            shape = f" — {band[0]}, {band[1]}" if band else " (delta and days unavailable: no usable trend and IV reading)"
            head = f"- **{sym}**: you could write up to {_n(n, kind)}{shape}"
            avail.append((0, sym, _T(f"{head} ({_iv_bit(e)}){note}.{needs}",
                                     brief=brief(head, _iv_short(e)))))
            continue
        if posture == "defensive_partial":
            limit = d["limit"]
            r20 = _num(e.get("return_20d"))
            fall = f"{'down' if r20 < 0 else 'up'} {abs(r20) * 100:.0f}% in 20 sessions; " if r20 is not None else ""
            head = f"- **{sym}**: a small defensive call only — {limit}"
            avail.append((1, sym, _T(
                f"{head} ({_n(n, 'contract')} at this size; {fall}{_iv_bit(e)}){note}.{needs}",
                brief=brief(f"{head} ({_n(n, 'contract')} at this size)"))))
            continue
        band = d["band"]
        shape = "a small defensive call only"
        if band:
            cov = band[2] or (0.0, 1.0)
            shape += f" ({band[0]}, on {cov[0]:.0%}–{cov[1]:.0%} of the position)"
        head = (f"- **{sym}**: strong uptrend — leaving it uncovered is the default; "
                f"if anything, {shape}")
        avail.append((2, sym, _T(f"{head} ({_iv_bit(e)}){note}.{needs}", brief=brief(head))))

    avail.sort(key=lambda a: a[0])
    stash["items"] = [a[2] for a in avail]
    stash["names"] = [a[1] for a in avail]
    lines = [a[2] for a in avail[:3]]
    if len(avail) > 3:
        lines.append(f"- {len(avail) - 3} more with free capacity: {_names([a[1] for a in avail[3:]])}.")
    if avail:
        lines.append("- _IV here is sampled 25–50 days out and can span an earnings date; worth "
                     "pricing the expiry you would actually trade before acting._")
        return lines, True
    mine = [b for b in cx.blocked]
    fully = _int(_d(ow.get("breadth")).get("fully_covered"))
    if mine:
        key, n = _top_reason(mine)
        stash["fallback"] = [f"- Nothing to write against today — most common reason: {key} "
                             f"({_n(n, 'name')})."]
    elif fully:
        stash["fallback"] = [f"- Nothing to write against today — every round lot on file "
                             f"already has a call written ({_n(fully, 'name')})."]
    else:
        stash["fallback"] = ["- Nothing to write against today — no uncovered round lots or "
                             "long calls on file."]
    return stash["fallback"], False


def _top_reason(blocked):
    tally = {}
    for _sym_, key, _full in blocked:
        tally[key] = tally.get(key, 0) + 1
    key = max(tally, key=lambda k: tally[k])
    return key, tally[key]


def _put_decision(e, ranked_by_symbol):
    """What the put view decides for ONE name on the scan's cash-secured-put block.

    THE ONE HOME of "does a cash-secured put on this name fit today": `_puts`
    renders this decision and `advise` reads the same one through
    `eligibility` / `put_for` (advise-rebuild, 2026-11-24). In order: her
    per-name cash limit at the current price (with the strike that would
    fit), her IV ceiling, earnings inside the window, a fast fall.

    Returns {"symbol", "ok", "why", "key", "full", "tag", "fit_strike",
    "collateral_usd"}; `why` is None when `ok`, else cap / iv_ceiling / event
    / crash.
    """
    sym, iv = _sym(e), _num(e.get("atm_iv"))
    d = {"symbol": sym, "ok": False, "why": None, "key": None, "full": None, "tag": None,
         "fit_strike": _num(e.get("cap_fit_strike")), "collateral_usd": _num(e.get("collateral_usd"))}
    if e.get("cap_blocked"):
        fit = (f"; a put at or below the {_g(e.get('cap_fit_strike'))} strike would fit"
               if _num(e.get("cap_fit_strike")) is not None else "")
        return dict(d, why="cap", key="over your per-name cash limit",
                    full=f"cash-secured put is over your per-name cash limit at this price "
                         f"({_money(e.get('collateral_usd'))} a contract, delayed){fit}",
                    tag=(f"{_g(e.get('cap_fit_strike'))} strike fits" if fit
                         else "no strike that fits on file"))
    if e.get("spreads_only"):
        return dict(d, why="iv_ceiling", key="IV above your ceiling",
                    full=f"IV {_pct(iv)} is above your ceiling for cash-secured puts — "
                         "defined-risk spreads only (delayed)", tag=f"IV {_pct(iv)}")
    if e.get("event_within_15d") is True:
        return dict(d, why="event", key=f"earnings inside {_EVENT_WINDOW_DAYS} days",
                    full=_event_need(e), tag=_event_need(e))
    if _d(ranked_by_symbol.get(sym)).get("crash_speed") is True:
        return dict(d, why="crash", key="falling fast", full="falling fast — no new money goes in")
    return dict(d, ok=True)


def _puts(cx):
    """Cash-secured puts that fit. Every decision is `_put_decision`'s, kept
    under `cx.avail["puts"]["states"]` for `eligibility`."""
    csp, why = _block(cx.r, "csp_lens")
    stash = cx.avail["puts"] = {"items": [], "fallback": [], "names": [], "states": {},
                                "up": csp is not None, "down_reason": why}
    if csp is None:
        stash["fallback"] = [f"- Cash-secured puts unavailable: {why}"]
        return stash["fallback"], False
    by = {_sym(e): e for e in _l(cx.r.get("ranked")) if _sym(e)}
    avail, mine = [], []
    for e in _l(csp.get("entries")):
        sym = _sym(e)
        if not sym:
            continue
        iv = _num(e.get("atm_iv"))
        d = _put_decision(e, by)
        stash["states"][sym] = d
        if not d["ok"]:
            mine.append(_blk(sym, d["key"], d["full"], cat="csp", tag=d["tag"]))
        else:
            move = _num(e.get("expected_move_30d_usd"))
            needs = _needs("a live quote", _event_need(e), _event_source_need(cx, e))
            avail.append((sym, _T(
                f"- **{sym}**: a cash-secured put would set aside about "
                f"{_money(e.get('collateral_usd'))} a contract at the current price; "
                f"IV {_pct(iv)}, and a typical 30-day move at that IV is about "
                f"±{_money(move)} (delayed).{needs}",
                brief=_first_fit([
                    f"- **{sym}**: a cash-secured put sets aside about "
                    f"{_money(e.get('collateral_usd'))} a contract; IV {_pct(iv)}, typical "
                    f"30-day move about ±{_money(move)}.{needs}",
                    # what is still needed outranks the move figure when both do not fit
                    f"- **{sym}**: a cash-secured put sets aside about "
                    f"{_money(e.get('collateral_usd'))} a contract; IV {_pct(iv)}.{needs}"]))))
    cx.blocked.extend(mine)
    stash["items"] = [a[1] for a in avail]
    stash["names"] = [a[0] for a in avail]
    lines = [a[1] for a in avail[:3]]
    if len(avail) > 3:
        lines.append(f"- {len(avail) - 3} more that fit: {_names([a[0] for a in avail[3:]])}.")
    if avail:
        return lines, True
    if mine:
        key, n = _top_reason(mine)
        stash["fallback"] = [f"- No cash-secured put fits today — most common reason: {key} "
                             f"({_n(n, 'name')})."]
    else:
        stash["fallback"] = ["- No cash-secured put fits today — none of the names you would "
                             "be glad to own passed today's screen."]
    return stash["fallback"], False


def _long_calls(cx):
    leap = cx.r.get("leap_lens")
    stash = cx.avail["leaps"] = {"items": [], "fallback": [], "names": []}
    if not isinstance(leap, list):
        stash["fallback"] = [f"- Long-dated call entries unavailable: {_MISSING}"]
        return stash["fallback"]
    avail, mine = [], []
    for e in _l(leap):
        sym = _sym(e)
        if not sym:
            continue
        b = _d(e.get("b005_extrinsic"))
        best = _d(b.get("best"))
        cap = _num(b.get("vol_extrinsic_max_pct"))
        vol = _num(best.get("vol_extrinsic_pct"))
        if b.get("available") and best and vol is not None and cap is not None:
            if best.get("passes"):
                line = (f"- **{sym}**: the {_g(best.get('strike'))} call expiring "
                        f"{best.get('expiry')} (delta {_num(best.get('delta')) or 0:.2f}) — time "
                        f"premium beyond interest is about {vol:.1f}% of its price, inside your "
                        f"{cap:g}% limit (a model estimate, not a quote).")
                if best.get("extended_band"):
                    line += " Found just above the usual delta range, so it behaves more like stock."
                if b.get("clipped"):
                    line += " The chain listing was cut off, so this is a partial survey."
                line += (" Still needed: your entry checklist (fundamentals, a support level, "
                         "a written exit level) and a live quote.")
                avail.append((sym, _T(line, brief=_first_fit([
                    f"- **{sym}**: the {_g(best.get('strike'))} call expiring {best.get('expiry')} "
                    f"(delta {_num(best.get('delta')) or 0:.2f}) — time premium about {vol:.1f}% "
                    f"of its price, inside your {cap:g}% limit (estimate, not a quote). Still "
                    "needed: entry checklist, live quote."]))))
            else:
                mine.append(_blk(sym, "time premium too high",
                                 f"long-dated call: time premium about {vol:.1f}% of the price "
                                 f"against your {cap:g}% limit (a model estimate)",
                                 cat="leap", tag=f"{vol:.1f}% vs {cap:g}%"))
        elif b.get("available"):
            mine.append(_blk(sym, "no strike in range", "long-dated call: no listed strike in "
                             "the target delta range", cat="leap"))
        else:
            iv, rv = _num(e.get("atm_iv")), _num(e.get("realized_vol_12m"))
            cheap = (f"IV sits below its own realized volatility ({_pct(iv)} vs {_pct(rv)}, delayed)"
                     if iv is not None and rv is not None else "IV sits below its own realized volatility")
            why = _short_reason(b.get("reason")) if b else "no estimate on this scan record"
            vs = f" ({_pct(iv)} vs {_pct(rv)})" if iv is not None and rv is not None else ""
            avail.append((sym, _T(
                f"- **{sym}**: {cheap}, so it is cheaper to own than to write "
                f"against. Time-premium estimate unavailable: {why}.",
                brief=_first_fit([
                    f"- **{sym}**: priced below its own realized volatility{vs} — cheaper to "
                    f"own than to write against. Time-premium estimate unavailable: {why}."]))))
    cx.blocked.extend(mine)
    stash["items"] = [a[1] for a in avail]
    stash["names"] = [a[0] for a in avail]
    lines = [a[1] for a in avail[:3]]
    if len(avail) > 3:
        lines.append(f"- {len(avail) - 3} more: {_names([a[0] for a in avail[3:]])}.")
    if avail:
        return lines
    if mine:
        key, n = _top_reason(mine)
        stash["fallback"] = [f"- No long-dated call entry today — most common reason: {key} "
                             f"({_n(n, 'name')})."]
    else:
        stash["fallback"] = ["- No long-dated call entry today — no watched name is priced "
                             "below its own realized volatility."]
    return stash["fallback"]


def _spreads(cx):
    sp, why = _block(cx.r, "spread_lens")
    if sp is None:
        return []          # named in the top warning and the health line; never a guessed view
    lines, not_built = [], []
    for e in _l(sp.get("entries")):
        sym = _sym(e)
        if not sym:
            continue
        c = _d(e.get("condor"))
        if e.get("available") is False or not c.get("available"):
            not_built.append(f"{sym} ({_short_reason(e.get('reason') or c.get('reason'), 80)})")
            continue
        if len(lines) >= 3:
            continue
        legs = [_d(c.get(k)) for k in ("put_short", "put_long", "call_short", "call_long")]
        ps, pl_, cs, cl = (_g(x.get("strike")) for x in legs)
        credit, loss = _num(c.get("credit_est")), _num(c.get("max_loss_usd"))
        line = f"- **{sym}** {e.get('expiry')} iron condor: puts {ps}/{pl_}, calls {cs}/{cl}; "
        if credit is None or loss is None:
            line += "credit estimate unavailable: no interest rate was supplied to this scan"
        else:
            line += (f"credit about {_money(credit * 100)} and worst case {_money(loss)} per condor "
                     "(model estimates, not quotes)")
            if c.get("cap_blocked"):
                line += ", over your loss limit"
        if e.get("basis") == "single_name_extrapolation":
            line += "; single-stock use of index research"
        line += "."
        f = _d(_d(e.get("cap_fitted")).get("condor"))
        if f.get("available") and _num(f.get("max_loss_usd")) is not None:
            line += (f" Sized to your limit: put wing {_g(_d(f.get('put_long')).get('strike'))}, "
                     f"call wing {_g(_d(f.get('call_long')).get('strike'))}, worst case "
                     f"{_money(f.get('max_loss_usd'))} (your sizing rule, not the researched structure).")
        lines.append(line)
    if not_built:
        lines.append(f"- Not built: {_names(not_built, 4)}.")
    return lines


def _crashing(r):
    return [e for e in _l(_d(r.get("crash_speed")).get("crashing")) if _sym(e)]


def _available(cx):
    out = ["**Income on what you already hold**"]
    income, wrote = _income(cx)
    out += income
    cx.extra["pacing"] = p = _pacing(cx.store_dir, cx.memory_dir, cx.today, cx.positions)
    limit = _pacing_limit(p) if wrote else None
    cx.extra["pacing_limit"] = limit
    if limit:
        out.append(limit)
    out.append("**Cash-secured puts that fit**")
    puts, put_ok = _puts(cx)
    out += puts
    out.append("**Long-dated call entries**")
    out += _long_calls(cx)
    spreads = _spreads(cx)
    if spreads:
        out.append("**Defined-risk spreads (a view, not a proposal)**")
        out += spreads
    if _crashing(cx.r) and (wrote or put_ok):
        out.append("- _Falling market: VIX: unread — worth reading from a named source before "
                   "sizing; a high reading argues for smaller size, never larger, and no numeric "
                   "band is on file. While prices fall, short-dated premium runs thin, so your "
                   "rent floor is the check that binds, not the IV level. Protection bought into "
                   "a volatility spike pays the premium that sellers collect (a low-confidence "
                   "finding)._")
        if wrote:
            out.append("- _After a selloff: always-on S&P 500 call-writing trailed the index by "
                       "21.2 points in 2020 and 14.5 in 2023 written at the money, and by 12.2 and "
                       "6.5 written at 30 delta (Cboe indexes, calendar years, before costs). That "
                       "is index history, not a number for any single stock; no study the "
                       "research reached tested when to resume writing after a selloff, partial "
                       "coverage, or single names — the checks above decide, not this line._")
    ranked = [e for e in _l(cx.r.get("ranked")) if _sym(e)]
    if ranked:
        names = list(dict.fromkeys(
            _sym(e) + (" (falling fast)" if e.get("crash_speed") is True else "") for e in ranked))
        out.append(f"- _Richest premium among watched names today: {_names(names, 5)} — an "
                   "ordering, not a forecast of edge; fine ordering in a small list is untested._")
    return out


# ------------------------------------------------------------ 3. blocked

def _excluded_reason(reason):
    low = str(reason or "").lower()
    if low.startswith("fetch failed"):
        return "data fetch failed today"
    if "missing or invalid iv/rv" in low:
        return "no usable volatility data (needs data)"
    if "missing 12-month realized vol" in low:
        return "under a year of price history for the volatility comparison (needs data)"
    if low.startswith("chain not liquid"):
        return "no liquid options chain"
    if low.startswith("downtrend"):
        return "in a downtrend"
    return _short_reason(reason, 90)


def _ruled_out(memory_dir):
    """Symbols she has already ruled on (line-leading `SYM:` in the rulings fact)."""
    if memory_dir is None:
        return set()
    try:
        from usermemory import get_fact
        fact = get_fact(str(memory_dir), "scan-reconciliation-rulings")
        if not fact:
            return set()
        return set(re.findall(r"(?m)^\s*[-*]?\s*([A-Z][A-Z0-9.\-]{0,6})\s*:", fact["body"]))
    except Exception:  # noqa: BLE001
        return set()


def _blocked(cx):
    r = cx.r
    pairs = []
    held = {s for s, _k, _f in cx.blocked}
    for e in _l(r.get("excluded")):
        sym = _sym(e)
        if sym and sym not in held:
            pairs.append((sym, _excluded_reason(e.get("reason"))))
    in_ranked = {_sym(e) for e in _l(r.get("ranked"))}
    for e in _crashing(r):
        if _sym(e) in in_ranked and _sym(e) not in held and _num(e.get("return_20d")) is not None:
            pairs.append((_sym(e), "falling fast — no new money goes in"))
    cx.screen = list(pairs)
    pairs += [(s, full) for s, _k, full in cx.blocked]

    groups, order = {}, []
    for sym, reason in pairs:
        reason = reason or "blocked, reason not on file"
        if reason not in groups:
            groups[reason] = []
            order.append(reason)
        if sym not in groups[reason]:
            groups[reason].append(sym)
    order.sort(key=lambda k: -len(groups[k]))
    lines = []
    for reason in order:
        syms = groups[reason]
        if len(syms) == 1:
            lines.append(f"- {syms[0]}: {reason}.")
        else:
            lines.append(f"- {len(syms)} names: {reason} — {_names(syms)}.")

    asks = []
    ow = _d(r.get("overwrite_lens"))
    failed, ruled = set(_fetch_failures(r)), _ruled_out(cx.memory_dir)
    for e in _l(ow.get("held_no_context")):
        sym = _sym(e)
        if not sym or sym in ruled:
            continue
        if sym in failed:
            asks.append(_T(f"- Held but not scanned: {sym} (its data fetch failed today) — worth "
                           "another run; if it keeps failing, add a ruling or drop it?",
                           kind="fetch_failed", item=sym))
        else:
            asks.append(_T(f"- Held but not scanned: {sym} (not on your watch list) — add it to "
                           "the watch list, or rule it out?", kind="unscanned", item=sym))
    ap = r.get("account_approvals")
    if isinstance(ap, dict) and ap.get("available") is False and _l(ow.get("candidates")):
        asks.append(_T(f"- Account approvals unavailable: {_short_reason(ap.get('reason'))} — "
                       "capacity above is household-wide, not per account.", kind="note"))
    ec = r.get("earnings_calendar")
    if isinstance(ec, dict) and ec.get("available") is False:
        asks.append(_T(f"- Earnings dates unavailable: {_short_reason(ec.get('reason'))} — every "
                       "earnings check above reads as unconfirmed.", kind="note"))
    asks += cx.asks
    cx.questions = list({str(a): a for a in asks}.values())
    if not lines:
        lines.append("- Nothing is blocked today.")
    if asks:
        lines.append("**Questions that would unblock something**")
        lines += cx.questions
    return lines


# ---------------------------------------------------------- 4. idle cash

def _idle_cash(cx):
    """Per account, from the latest snapshot's own `cash` components — or nothing."""
    if cx.store_dir is None:
        return []
    try:
        snaps = [s for s in load_snapshots(str(cx.store_dir)) if isinstance(s, dict)]
    except Exception:  # noqa: BLE001 — omit rather than guess
        return []
    latest = {}
    for s in snaps:
        b = s.get("broker")
        if b and (b not in latest or str(s.get("as_of")) > str(latest[b].get("as_of"))):
            latest[b] = s
    lines = []
    for broker in sorted(latest):
        comp = _d(latest[broker].get("components"))
        cash = [v for k, v in comp.items() if "cash" in str(k).lower() and _num(v) is not None]
        if not cash:
            continue
        line = (f"- {broker}: {_money(sum(cash))} in cash on your snapshot dated "
                f"{latest[broker].get('as_of')}")
        backing = 0.0
        for p in cx.positions or []:
            o = _d(p.get("option"))
            if (p.get("broker") == broker and p.get("instrument") == "option"
                    and o.get("type") == "put" and option_side(p) == "short"
                    and _num(o.get("strike")) is not None):
                backing += abs(signed_contracts(p)) * 100.0 * o["strike"]
        if backing:
            line += f"; up to {_money(backing)} of it backs open cash-secured puts there"
        lines.append(line + ".")
    return lines


# ------------------------------------------------------- also on file

def _momentum_roster(block):
    """One line naming every holding the momentum check covered (never a bare 'zero flags')."""
    checked = [str(s) for s in block.get("checked") or [] if isinstance(s, str)]
    warn = []
    for e in _l(block.get("entries")):
        if e.get("prompt") and _sym(e):
            warn.append(f"{_sym(e)} ({'nothing written' if e.get('uncovered') else 'already has a call written'})")
    unread = [s for s in (_sym(e) for e in _l(block.get("unavailable"))) if s]
    line = f"- Momentum check covered {_n(len(checked), 'holding')}"
    line += f": {_names(checked, 12)}. " if checked else ". "
    line += f"Flagged: {_names(warn) if warn else 'none'}"
    if unread:
        line += f"; could not be read: {_names(unread)} (no usable market data in this scan)"
    return line + "."


_PACING_CAPS = (("week_cap", "weekly_new_ticket_cap"), ("day_cap", "daily_new_ticket_cap"),
                ("open_cap", "open_ticket_cap"), ("cluster_cap", "cluster_open_ticket_cap"))


_MONTH_NUMBER = {m: i + 1 for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}


def _legacy_tickets(body):
    """Tickets she excluded from the open cap: the `legacy_tickets_excluded:`
    line of `overwrite-entry-floor`, entries like "XYZ Jan-15-2027 400C (<account>)"
    separated by `|`. Returns a set of (symbol, expiration ISO, strike). Positions
    opened before the advisor never count toward her open-ticket cap (her rule);
    the first render against the real book counted them and reported a false
    "over your limit"."""
    m = re.search(r"(?im)^\s*legacy_tickets_excluded\s*:\s*(.*)$", body or "")
    out = set()
    if not m:
        return out
    for sym, mon, day, year, strike in re.findall(
            r"\b([A-Z]{1,6})\s+([A-Za-z]{3})-(\d{1,2})-(\d{4})\s+(\d+(?:\.\d+)?)\s*C\b", m.group(1)):
        month = _MONTH_NUMBER.get(mon.lower())
        if month:
            out.add((sym, f"{year}-{month:02d}-{int(day):02d}", float(strike)))
    return out


def _pacing(store_dir, memory_dir, today, positions=None):
    """New and open call-writing tickets against her caps, or None without a store.

    A ticket is one name + expiry, whatever the contract count. Counts come
    from the store (new = `sell_to_open` call fills this Monday-to-today week
    and today; open = open short-call positions). The caps are HER lines in
    the `overwrite-entry-floor` fact — `weekly_new_ticket_cap:`,
    `daily_new_ticket_cap:`, `open_ticket_cap:`, `cluster_open_ticket_cap:` —
    each "<key>: <int> (free text)". A cap that is not on file stays None:
    the count is stated alone, never against a guessed limit.
    """
    if store_dir is None:
        return None
    try:
        trades = load_trades(str(store_dir))
    except Exception:  # noqa: BLE001
        return None
    monday = today - timedelta(days=today.weekday())
    week, day = set(), set()
    week_at, day_at = set(), set()         # the same tickets with the account they were opened at
    undated = 0                            # call-opening trades whose date could not be read
    for tr in trades:
        if not isinstance(tr, dict):
            continue
        o = _d(tr.get("option"))
        if (tr.get("action") != "sell_to_open" or tr.get("instrument") != "option"
                or o.get("type") != "call"):
            continue
        when = _to_date(tr.get("timestamp"))
        if when is None:
            undated += 1                 # could be this week's: said, never silently dropped
            continue
        if not (monday <= when <= today):
            continue
        ticket = (tr.get("symbol"), o.get("expiration"))
        week.add(ticket)
        week_at.add(ticket + (str(tr.get("broker")).lower(),))
        if when == today:
            day.add(ticket)
            day_at.add(ticket + (str(tr.get("broker")).lower(),))
    # The tickets themselves ride along (lists, so the result stays JSON-safe):
    # `advise` needs them to tell an add-on to an open ticket from a new one —
    # and, since review pass 5, AT WHICH ACCOUNT each was opened (`*_tickets_at`:
    # [symbol, expiry, account]): the same name and expiry at a second account
    # is a new ticket there. The counts themselves stay one per name + expiry.
    p = {"week": len(week), "day": len(day), "open": None, "cluster_max": None, "undated": undated,
         "week_cap": None, "day_cap": None, "open_cap": None, "cluster_cap": None,
         "week_tickets": sorted([str(s), str(e)] for s, e in week),
         "day_tickets": sorted([str(s), str(e)] for s, e in day),
         "week_tickets_at": sorted([str(s), str(e), b] for s, e, b in week_at),
         "day_tickets_at": sorted([str(s), str(e), b] for s, e, b in day_at),
         "open_tickets": None, "cluster_counts": None, "cluster_members": None}
    if positions is None:
        try:
            positions = [x for x in load_positions(str(store_dir)) if isinstance(x, dict)]
        except Exception:  # noqa: BLE001
            positions = None
    floor_body = ""
    if memory_dir is not None:
        try:
            from usermemory import get_fact as _gf
            floor_body = (_gf(str(memory_dir), "overwrite-entry-floor") or {}).get("body", "")
        except Exception:  # noqa: BLE001 — an unreadable fact excludes nothing and states no cap
            floor_body = ""
    legacy = _legacy_tickets(floor_body)
    open_tickets = None
    if positions is not None:
        def _strike(x):
            try:
                return float(_d(x.get("option")).get("strike"))
            except (TypeError, ValueError):
                return None
        open_tickets = {(_sym(x), _d(x.get("option")).get("expiration")) for x in positions
                        if x.get("instrument") == "option"
                        and _d(x.get("option")).get("type") == "call"
                        and option_side(x) == "short" and signed_contracts(x) != 0 and _sym(x)
                        and (_sym(x), _d(x.get("option")).get("expiration"), _strike(x)) not in legacy}
        p["open"] = len(open_tickets)
        p["open_tickets"] = sorted([str(s), str(e)] for s, e in open_tickets)
    if memory_dir is not None:
        try:
            from usermemory import get_fact
            body = floor_body
            for key, line_key in _PACING_CAPS:
                m = re.search(rf"(?im)^\s*{line_key}\s*:\s*(\d+)\b", body)
                p[key] = int(m.group(1)) if m else None
            if p["cluster_cap"] is not None and open_tickets is not None:
                params = bookrisk.parse_book_risk_params(
                    get_fact(str(memory_dir), "book-risk-params")["body"])
                counts = {name: sum(1 for sym, _exp_ in open_tickets if sym in members)
                          for name, members in (params.get("clusters") or {}).items()}
                p["cluster_counts"] = counts
                p["cluster_members"] = {name: sorted(members) for name, members
                                        in (params.get("clusters") or {}).items()}
                if counts:
                    name = max(sorted(counts), key=lambda k: counts[k])
                    p["cluster_max"] = (counts[name], name)
        except Exception:  # noqa: BLE001 — an unreadable fact leaves the caps unstated
            pass
    return p


def _pacing_worth_saying(p):
    return bool(p) and bool(p["week"] or p["open"] or any(
        p[k] is not None for k, _line in _PACING_CAPS))


def _pacing_line(p):
    def of(n, cap):
        return f"{n} of {cap}" if cap is not None else f"{n}"
    line = (f"- New call-writing tickets this week: {of(p['week'], p['week_cap'])}; "
            f"today: {of(p['day'], p['day_cap'])}")
    if p["open"] is not None:
        line += f"; open now: {of(p['open'], p['open_cap'])}"
    if p["cluster_max"] and p["cluster_cap"] is not None:
        line += (f"; most open in one cluster: {p['cluster_max'][0]} of {p['cluster_cap']} "
                 f"({p['cluster_max'][1]})")
    return line + "."


def _pacing_limit(p):
    """The line that says a new ticket would breach one of her caps, or None."""
    if not p:
        return None
    for count, cap, what in ((p["week"], p["week_cap"], "used this week"),
                             (p["day"], p["day_cap"], "used today"),
                             (p["open"], p["open_cap"], "open")):
        if cap is not None and count is not None and count >= cap:
            return (f"- Pacing: {count} of {cap} call-writing tickets are already {what} — "
                    "a new one would go over your limit, so the default is to wait.")
    return None


def _also(cx):
    r, t = cx.r, cx.today
    out = []

    dp = _d(r.get("dated_plans"))
    upcoming = _l(dp.get("upcoming"))
    for e in upcoming:
        out.append(f"- Coming up: due {e.get('due')} (in {_n(_int(e.get('days_until')), 'day')}) "
                   f"— {_quote(e.get('action'))}.")
    beyond = _int(_d(dp.get("counts")).get("beyond_window"))
    if beyond:
        out.append(f"- {_n(beyond, 'more dated plan')} further out.")
    out += cx.hand
    cx.extra["more"] = {"upcoming": len(upcoming), "later": beyond, "hand": len(cx.hand),
                        "window": _int(dp.get("upcoming_days"), 3)}

    lt, _why = _block(r, "loss_triggers")
    if lt is not None:
        watch = [e for e in _l(lt.get("watch")) if _num(e.get("ratio")) is not None]
        if watch:
            mult = _num(lt.get("multiple"))
            watch.sort(key=lambda e: -e["ratio"])
            bits = []
            for e in watch[:3]:
                s = f"{_leg(e, t)} at {e['ratio']:.2f}×"
                extra = []
                if _num(e.get("time_value_per_contract")) is not None:
                    extra.append(f"time value ${e['time_value_per_contract']:.2f}")
                if _num(e.get("capture_pct")) is not None:
                    extra.append(f"{e['capture_pct']:.0f}% of the credit captured")
                if _num(e.get("days_left")) is not None:
                    extra.append(f"{_n(_int(e['days_left']), 'day')} left")
                if _num(e.get("remaining_rent_ann_pct")) is not None:
                    extra.append(f"rent left about {e['remaining_rent_ann_pct']:.1f}% a year")
                bits.append(s + (f" — {', '.join(extra)}" if extra else ""))
            line = f"- Short options inside their loss lines: {len(watch)}"
            line += f" (line {mult:g}× the credit)" if mult is not None else ""
            out.append(f"{line}. Closest: {'; '.join(bits)} (delayed quotes; marks from your records).")

    hm, _why = _block(r, "held_long_momentum")
    if hm is not None:
        out.append(_momentum_roster(hm))

    cs = r.get("crash_speed")
    if isinstance(cs, dict):
        b = _d(cs.get("breadth"))
        crashing = sorted((e for e in _crashing(r) if _num(e.get("return_20d")) is not None),
                          key=lambda e: e["return_20d"])
        names = [f"{_sym(e)} ({e['return_20d'] * 100:.0f}%)" for e in crashing]
        names += [_sym(e) for e in _crashing(r) if _num(e.get("return_20d")) is None]
        thr = _num(b.get("threshold"))
        head = "- Falling fast" + (f" (down more than {abs(thr):.0%} in 20 sessions)" if thr is not None else "")
        if _num(b.get("evaluated")) is not None:
            head += f": {_int(b.get('crashing'))} of {_n(_int(b.get('evaluated')), 'name')}"
        elif names:
            head += f": {_n(len(names), 'name')}"
        if names:
            out.append(f"{head} — {_names(names, 8)}. No new money goes into these; a name you "
                       "already hold can still take a small defensive call when premium is rich.")
        elif _num(b.get("evaluated")) is not None:
            out.append(head + ".")

    tech, _why = _block(r, "technical")
    if tech is not None and isinstance(tech.get("breadth"), dict):
        b = tech["breadth"]
        rsi = [s for s in (_sym(e) for e in _l(tech.get("rsi_lens"))) if s]
        up = [s for s in (_sym(e) for e in _l(tech.get("recovery_lens"))) if s]
        dn = [s for s in (_sym(e) for e in _l(tech.get("drawdown_lens"))) if s]
        rsi_bit = (f"RSI under {_g(b.get('rsi_floor'))} on {_int(b.get('rsi_under_floor'))} of "
                   f"{_n(_int(b.get('rsi_evaluated')), 'name')}" if _int(b.get("rsi_evaluated"))
                   else "RSI could not be computed on any name (too little price history)")
        out.append(f"- Trend signals: {rsi_bit}"
                   f"{f' ({_names(rsi)})' if rsi else ''}; 50-day average above the 200-day on "
                   f"{_int(b.get('sma50_above_sma200'))} of {_int(b.get('scanned'))}; recent upward "
                   f"crossovers: {_names(up) or 'none'}; recent downward crossovers: "
                   f"{_names(dn) or 'none'}. Descriptive only.")

    rw, _why = _block(r, "recovery_watch")
    if rw is not None:
        for e in _l(rw.get("active")):
            if e.get("re_gate") and _sym(e):
                stale = " Its fundamentals review is past its refresh date." if e.get("verdict_stale") else ""
                out.append(f"- Recovery watch: {_sym(e)} is no longer falling fast — worth checking "
                           "again on its merits; not an entry signal (the flag can clear just by "
                           f"time passing).{stale}")
        for e in _l(rw.get("no_context")):
            if _sym(e) and e.get("state") != "dormant":
                out.append(f"- Recovery watch: {_sym(e)} is on your active list but was not in "
                           "today's scan.")
        for e in _l(rw.get("activated")):
            if _sym(e):
                out.append(f"- Recovery watch: {_sym(e)} had been set aside and is now falling "
                           "fast — back on the active list.")

    sh, _why = _block(r, "share_path")
    if sh is not None:
        for e in _l(sh.get("entries")):
            if not _sym(e):
                continue
            legs = _d(e.get("legs"))
            fail = [_SHARE_LEGS.get(k, k.replace("_", " ")) for k, v in legs.items()
                    if _d(v).get("status") == "FAIL"]
            open_ = [_SHARE_LEGS.get(k, k.replace("_", " ")) for k, v in legs.items()
                     if _d(v).get("status") == "UNADDRESSED"]
            line = (f"- Share-buying checklist — {_sym(e)} ({_plain(e.get('venue'), 20)}): "
                    f"{'wait' if e.get('summary') == 'WAIT' else 'no failed checks'}")
            if fail:
                line += f"; failing: {', '.join(fail)}"
            if open_:
                line += f"; not yet addressed: {', '.join(open_)}"
            ev = _plain(_d(legs.get("event")).get("note"), 90)
            out.append(line + (f". Earnings: {ev}." if ev else "."))

    nl, _why = _block(r, "news_lens")
    if nl is not None:
        for e in _l(nl.get("entries")):
            tick = _names([str(x) for x in e.get("tickers") or [] if isinstance(x, str)]) or "a holding"
            line = (f"- News on {tick} ({str(e.get('published') or 'undated')[:10]}, "
                    f"{_plain(e.get('publisher') or 'publisher not named', 40)}): "
                    f"{_quote(e.get('description') or 'no headline', 140)}")
            if e.get("matched_class"):
                line += f" [{_plain(e.get('matched_class'), 40)}]"
            out.append(line + (" — single source, unconfirmed." if e.get("unconfirmed") else "."))
        b = _d(nl.get("breadth"))
        if _int(b.get("dropped_oldest")):
            out.append(f"- {_n(_int(b['dropped_oldest']), 'older news item')} not shown (the list is "
                       f"capped at {_int(b.get('cap'))}).")
        bad = [s for s in (_sym(e) for e in _l(nl.get("fetch_failures"))) if s]
        if bad:
            out.append(f"- News could not be read for: {_names(bad)}.")

    pl, _why = _block(r, "price_levels")
    if pl is not None:
        watch = [e for e in _l(pl.get("watch")) if _num(e.get("distance_pct")) is not None and _sym(e)]
        if watch:
            near = min(watch, key=lambda e: abs(e["distance_pct"]))
            out.append(f"- Written levels being watched: {len(watch)}; nearest is {_sym(near)}, "
                       f"{near['distance_pct']:+.1f}% from {_g(near.get('level'))} (delayed close).")

    p = cx.extra.get("pacing") or _pacing(cx.store_dir, cx.memory_dir, t, cx.positions)
    if _pacing_worth_saying(p):
        out.append(_pacing_line(p))
    if cx.positions_err:
        out.append(f"- Position store unavailable: {_plain(cx.positions_err, 120)}")
    return out


# -------------------------------------------------------------- 5. health

def _health(cx, detail=True):
    """(top warnings, the one health line)."""
    r, t = cx.r, cx.today
    warnings = []
    req, got = _num(r.get("requested")), _num(r.get("fetched"))
    failed = _fetch_failures(r)
    if r.get("degraded") is True:
        count = f"only {int(got)} of {int(req)} names fetched" if req is not None and got is not None \
            else _short_reason(r.get("degraded_reason") or "too few names fetched")
        warnings.append(f"> **Warning:** this scan is incomplete — {count}. It was not saved as "
                        "today's scan, and it needs to be run again before relying on anything below.")
    try:
        st = _lens_status(r)
        down = [n for n in st.get("unavailable") or [] if isinstance(n, str)]
        total = len([k for k in st if k != "unavailable"])
        detail = []
        for n in down:
            reason = _short_reason(_d(st.get(n)).get("reason") or _MISSING, 110 if detail else 70)
            detail.append(f"{_CHECK_NAMES.get(n, n.replace('_', ' '))} ({reason})")
        checks = f"checks up {total - len(down)}/{total}"
        if down:
            checks += " (down: " + ", ".join(_CHECK_NAMES.get(n, n.replace("_", " ")) for n in down) + ")"
            warnings.append(f"> **Warning:** {len(down)} of {_n(total, 'check')} did not run — "
                            + "; ".join(detail) + ".")
    except Exception as exc:  # noqa: BLE001
        checks = f"checks unavailable: {type(exc).__name__}"
        warnings.append("> **Warning:** which checks ran is unavailable: the scan result carries "
                        "no readable status summary.")
    if req is None or got is None:
        fetched = "fetched count unavailable: not on the scan result"
    else:
        fetched = f"fetched {int(got)}/{int(req)}"
        if failed:
            fetched += f" (failed: {_names(failed)})"
    as_of = _to_date(r.get("as_of"))
    if as_of is None:
        dated = "scan date unavailable: not on the scan result"
    else:
        age = (t - as_of).days
        dated = f"scan dated {as_of.isoformat()}" + (f" ({_n(age, 'day')} old)" if age > 0 else "")
    line = f"{fetched} · {checks} · {dated} · prices and IV are delayed"
    if detail:
        line += (" (share prices by about 15 minutes; option prices are previous closes or model "
                 "estimates, never live quotes)")
    return warnings, line


# ------------------------------------------------------------------ render

def _safe(label, fn, *args):
    try:
        return fn(*args)
    except Exception as exc:  # noqa: BLE001 — a renderer bug is a line, never a crash
        return [f"- {label} unavailable: could not be rendered ({type(exc).__name__}: "
                f"{_plain(exc, 100)})"]


def _sourced(lines):
    body = "\n".join(lines)
    if _HAS_PRICE.search(body) and not _SOURCED.search(body):
        return lines + [_SOURCE_NOTE]
    return lines


def _failed(lines):
    """The 'could not be rendered' line a section builder left behind, if any."""
    return [l for l in lines if "unavailable: could not be rendered" in l]


# ----- the short readout: the same facts, regrouped so the new things lead -----

_SCREEN_HEADS = {
    "no liquid options chain": "No liquid options chain",
    "no usable volatility data (needs data)": "No usable volatility data — needs data",
    "under a year of price history for the volatility comparison (needs data)":
        "Under a year of price history — needs data",
    "data fetch failed today": "Data fetch failed today",
    "in a downtrend": "In a downtrend",
    "falling fast — no new money goes in": "Falling fast — no new money goes in",
}
_CSP_HEADS = {
    "over your per-name cash limit": "Cash-secured put over your per-name cash limit",
    "IV above your ceiling": "Cash-secured put, IV above your ceiling — defined-risk spreads only",
    "falling fast": "Cash-secured put, falling fast — no new money goes in",
}
_LEAP_HEADS = {
    "time premium too high": "Long-dated call, time premium over your limit",
    "no strike in range": "Long-dated call, no listed strike in the target delta range",
}
_ASK_HEADS = (
    ("unscanned", "Held but not scanned", " — add to the watch list, or rule out?"),
    ("fetch_failed", "Held but not scanned, data fetch failed today", " — worth another run."),
    ("level_unchecked", "Written levels that could not be checked, not in today's scan",
     " — add to the watch list?"),
    ("no_exit_level", "Long-dated options with no written exit level", " — want to set one?"),
    ("no_compare", "Cannot be compared with your loss line", "."),
    ("no_delta", "Long calls with no delta on file, fresh mark needed", "."),
)


def _brief_decisions(cx, built, cap, standalone=False):
    """The short readout's first section. `standalone` (`decision_items`): there
    is no warning above to point at, so a check that did not run is named here."""
    lines = cx.dec["lines"]
    t = cx.today
    out = [l for l in lines if _meta(l).get("kind") in ("fired", "quote")]
    for l in lines:
        m = _meta(l)
        if m.get("kind") == "level" and m.get("new"):
            e = m["e"]
            out.append(f"- **{_sym(e) or 'unnamed'}** closed {_plain(e.get('dir') or 'through', 10)} "
                       f"your written level {_g(e.get('level'))} — first on {e.get('first_fired')}, "
                       f"last close {_g(e.get('last_close'))} (delayed).")
    plans = [l for l in lines if _meta(l).get("kind") in ("overdue", "due")]
    for l in plans[:5]:
        e = _meta(l)["e"]
        action = _quote(e.get("action"), 120)
        if _meta(l)["kind"] == "due":
            out.append(f"- **Due today:** {action}.")
        else:
            out.append(f"- **Overdue {_int(e.get('days_overdue'))}d** ({_exp(e.get('due'), t)}): "
                       f"{action}.")
    if len(plans) > 5:
        rest = plans[5:]
        what = "overdue" if all(_meta(l)["kind"] == "overdue" for l in rest) else "overdue or due today"
        out.append(f"- and {len(rest)} more {what}.")
    new = [_meta(l)["e"] for l in lines if _meta(l).get("kind") == "momentum" and _meta(l).get("new")]
    if new:
        names = _joined([_sym(e) for e in new], min(cap, 300), ", ")
        how = ("closed below the 20-day average" if all(e.get("below_20d_sma") for e in new)
               else "show a new momentum warning")
        out.append(f"- New: {names} {how} with no call written.")
    # an open short option under a non-company earnings date that is inside the window
    out += [str(l) for l in lines if _meta(l).get("kind") == "earnings_source" and _meta(l).get("new")]
    down = cx.dec["down"]
    if down and standalone:
        out += [str(l) for l in down]
        out.append(f"- {_n(len(down), 'check')} that {'feeds' if len(down) == 1 else 'feed'} this "
                   "list did not run, so it may be incomplete.")
    elif down:
        out.append(f"- {_n(len(down), 'check')} that {'feeds' if len(down) == 1 else 'feed'} this "
                   "list did not run (named in the warning above), so it may be incomplete.")
    # a check inside this section that could not run says so here too
    out += [str(l) for l in lines if not _meta(l) and "unavailable:" in l]
    out += _failed(built)
    if not out:
        out.append("Nothing needs a decision today.")
    return out


def _brief_available(cx, built):
    out = []
    for key, title, more in (("income", "Income on what you already hold", "more with free capacity"),
                             ("puts", "Cash-secured puts that fit", "more that fit"),
                             ("leaps", "Long-dated call entries", "more")):
        out.append(f"**{title}**")
        st = cx.avail.get(key) or {}
        items = st.get("items") or []
        shown = [_meta(i).get("brief") or str(i) for i in items[:3]]
        # what every line still needs is said once, not once per line
        needs = {l.partition(" Still needed: ")[2] for l in shown}
        if len(shown) > 1 and len(needs) == 1 and "" not in needs:
            shown = [l.partition(" Still needed: ")[0] for l in shown]
            shown.append(f"- Each of these still needs: {needs.pop()}")
        out += shown
        if len(items) > 3:
            out.append(_first_fit([f"- {len(items) - 3} {more}: {_names(st['names'][3:], k)}."
                                   for k in (6, 3, 1)]))
        if not items:
            out += st.get("fallback") or [f"- {title} unavailable: not read from this scan."]
        if key == "income":
            if cx.extra.get("pacing_limit"):
                out.append(cx.extra["pacing_limit"])
            if _pacing_worth_saying(cx.extra.get("pacing")):
                out.append(_pacing_line(cx.extra["pacing"]))
    out += _failed(built)
    out.append("- _Prices and IV are delayed; worth pricing the expiry you would actually trade "
               "before acting._")
    return out


def _brief_earlier(cx, cap):
    """Everything long-standing: one line per kind, the sentence said once."""
    lines, t = cx.dec["lines"], cx.today
    out = []
    old = sorted((_meta(l)["e"] for l in lines if _meta(l).get("kind") == "level"
                  and not _meta(l).get("new")), key=lambda e: str(e.get("first_fired")))
    if old:
        items = [f"{_sym(e) or 'unnamed'} ({_plain(e.get('dir') or 'through', 10)}, since "
                 f"{_exp(e.get('first_fired'), t)})" for e in old]
        out.append(f"- Past a written level since earlier ({len(old)}): {_joined(items, cap)} "
                   "— fired earlier; a recovered price does not unfire a level.")
    mom = sorted((_meta(l)["e"] for l in lines if _meta(l).get("kind") == "momentum"
                  and not _meta(l).get("new")), key=lambda e: -_int(e.get("days_live")))
    if mom:
        items = []
        for i, e in enumerate(mom):
            days = _int(e.get("days_live"))
            tag = (f" ({days} sessions)" if i == 0 else f" ({days})") if days else ""
            if not e.get("below_20d_sma"):
                tag = " (heavy-volume down day)"
            items.append(f"{_sym(e)}{tag}")
        out.append(f"- Below the 20-day average with no call written ({len(mom)}): "
                   f"{_joined(items, cap)} — a rule of thumb, not a tested signal.")
    harvest = [l for l in lines if _meta(l).get("kind") == "harvest"]
    if harvest:
        items = [f"{_leg(_meta(l)['e'], t, 'call')} (delta {_meta(l)['e']['delta']:.2f})" for l in harvest]
        out.append(f"- Long calls at or past your {_meta(harvest[0])['thr']:g} harvest line "
                   f"({len(harvest)}): {_joined(items, cap)} — worth a harvest, roll-up or trim "
                   "conversation.")
    floor = [l for l in lines if _meta(l).get("kind") == "floor"]
    if floor:
        items = []
        for l in floor:
            m = _meta(l)
            ann = f" ({m['ann']:.1f}% a year)" if m.get("ann") is not None else ""
            items.append(f"{_leg(m['e'], t)}{ann}")
        f = next((_meta(l)["floor"] for l in floor if _meta(l).get("floor") is not None), None)
        head = f"your {f:g}% floor" if f is not None else "your floor"
        out.append(f"- Short options with rent left under {head} ({len(floor)}): "
                   f"{_joined(items, cap)} — worth a look at exiting early (delayed quotes).")
    # an open short option under a non-company earnings date further out than the
    # window: one line per leg (the caution is about that leg, so it is not folded)
    out += [str(l).replace("**", "") for l in lines
            if _meta(l).get("kind") == "earnings_source" and not _meta(l).get("new")]
    return out


def _brief_blocked(cx, built, cap):
    out = []
    held = [b for b in cx.blocked if _meta(b).get("cat") == "held"]
    if held:
        groups = {}
        for b in held:
            groups.setdefault(_meta(b).get("tag") or b[1], []).append(b[0])
        parts = [f"{', '.join(dict.fromkeys(syms))} ({tag})"
                 for tag, syms in sorted(groups.items(), key=lambda kv: -len(kv[1]))]
        line = f"- Held, no income call for now: {_joined(parts, max(cap, 400), '; ')}"
        soon = [(_meta(b)["recheck"], b[0]) for b in held if _meta(b).get("recheck")]
        if soon:
            n, sym = min(soon)
            line += f" — earliest re-check: {sym} in {_n(n, 'session')} if the price holds flat"
        out.append(line + ".")
    for cat, heads, generic in (("csp", _CSP_HEADS, "Cash-secured put, "),
                                ("leap", _LEAP_HEADS, "Long-dated call, ")):
        groups = {}
        for b in cx.blocked:
            if _meta(b).get("cat") == cat:
                tag = _meta(b).get("tag")
                groups.setdefault(b[1], []).append(f"{b[0]} ({tag})" if tag else b[0])
        for key, items in groups.items():
            out.append(f"- {heads.get(key, generic + key)}: {_joined(items, cap, ', ')}.")
    groups = {}
    for sym, reason in cx.screen:
        groups.setdefault(reason or "blocked, reason not on file", [])
        if sym not in groups[reason or "blocked, reason not on file"]:
            groups[reason or "blocked, reason not on file"].append(sym)
    for reason, syms in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        head = _SCREEN_HEADS.get(reason) or (reason[:1].upper() + reason[1:])
        out.append(f"- {head} ({len(syms)}): {_joined(syms, min(cap, 80), ', ')}.")

    accounts = {}
    for a in cx.questions:
        m = _meta(a)
        if m.get("kind") in ("acct_no", "acct_ask"):
            accounts.setdefault((m["kind"], m.get("broker")), []).append(m.get("item"))
    for (kind, broker), syms in accounts.items():
        names = _joined(list(dict.fromkeys(syms)), min(cap, 200), ", ")
        out.append(f"- {broker} is on file as not approved for options (affects {names}) — "
                   "still the case?" if kind == "acct_no" else
                   f"- {broker} has no options approval on file (affects {names}) — is it approved?")
    for kind, head, tail in _ASK_HEADS:
        items = [_meta(a).get("item") for a in cx.questions if _meta(a).get("kind") == kind]
        if items:
            out.append(f"- {head} ({len(items)}): {_joined(items, min(cap, 240), ', ')}{tail}")
    out += [str(a) for a in cx.questions if _meta(a).get("kind") == "note"]
    out += _failed(built)
    if not out:
        out.append("- Nothing is blocked today.")
    return out


def _brief_tail(cx, cap):
    """News on holdings, one entry per line and every entry named
    — the one list the character budget does not bind — then the
    pointer to the rest."""
    out = []
    nl, _why = _block(cx.r, "news_lens")
    if nl is not None:
        items = []
        for e in _l(nl.get("entries")):
            tick = ", ".join(str(x) for x in e.get("tickers") or [] if isinstance(x, str)) or "a holding"
            bits = [_exp(str(e.get("published") or "")[:10], cx.today) if e.get("published") else "undated",
                    _plain(e.get("publisher") or "publisher not named", 30)]
            if e.get("unconfirmed"):
                bits.append("unconfirmed")
            items.append(f"{tick} — {_quote(e.get('description') or 'no headline', 70)} "
                         f"({', '.join(bits)})")
        b = _d(nl.get("breadth"))
        extra = []
        if _int(b.get("dropped_oldest")):
            extra.append(f"{_int(b['dropped_oldest'])} older not shown")
        bad = [s for s in (_sym(e) for e in _l(nl.get("fetch_failures"))) if s]
        if bad:
            extra.append(f"could not be read for {_joined(bad, 60, ', ')}")
        if items or extra:
            # every entry is named by its headline: this
            # list is the one the budget does not squeeze
            news = [f"- News on holdings ({len(items)})" + (": " + "; ".join(extra) if extra else "") + ":"]
            news += [f"  - {item}" for item in items]
            cx.extra["news_chars"] = sum(len(x) + 1 for x in news)
            out += news
    more = cx.extra.get("more") or {}
    bits = []
    if more.get("upcoming"):
        bits.append(f"{_n(more['upcoming'], 'plan')} due within {_n(more.get('window') or 3, 'day')}")
    if more.get("later"):
        bits.append(f"{more['later']} later")
    if more.get("hand"):
        bits.append(f"{_n(more['hand'], 'hand-check item')}")
    if cx.positions_err:
        out.append(f"- Position store unavailable: {_plain(cx.positions_err, 120)}")
    if bits:
        out.append(f"More on file: {', '.join(bits)} — ask for the full readout.")
    return out


def _brief(cx, warnings, health, built, cap):
    sections_ = [("Needs a decision today", _safe("Decision items", _brief_decisions, cx,
                                                  built["decisions"], cap)),
                 ("Available today", _safe("Available actions", _brief_available, cx,
                                           built["available"])),
                 ("Still open from earlier", _safe("Earlier items", _brief_earlier, cx, cap)),
                 ("Blocked, and why", _safe("Blocked names", _brief_blocked, cx,
                                            built["blocked"], cap)),
                 ("Idle cash", built["cash"])]
    parts = list(warnings) + ([""] if warnings else [])
    for title, lines in sections_:
        if lines:
            parts += [f"## {title}"] + _sourced([str(l) for l in lines]) + [""]
    tail = _safe("Background items", _brief_tail, cx, cap)
    if tail:
        parts = parts[:-1] + [str(l) for l in tail] + [""]
    parts += ["## Health", health]
    return "\n".join(parts) + "\n"


_BRIEF_BUDGET = 3980                       # the short readout stays under 4,000 characters
_BRIEF_CAPS = (600, 520, 450, 390, 330, 280, 240, 200, 170, 140, 120, 100, 80, 60)


@usagelog.engine_entry("discover", "readout")
def render_scan(result, memory_dir=None, store_dir=None, today=None, detail=False, now=None):
    """The day's readout as markdown, in the fixed order (module docstring).

    The default is the SHORT readout: what is new leads, everything
    long-standing is one counted line per kind, and the whole stays under
    4,000 characters by tightening the per-line name lists (never by dropping
    an uncounted name). `detail=True` returns everything.
    """
    cx = _Ctx(result, memory_dir, store_dir, today)
    if not isinstance(result, dict):
        cx.r = {}
    try:
        warnings, health = _health(cx, detail)
    except Exception as exc:  # noqa: BLE001
        warnings = ["> **Warning:** scan health unavailable: could not be read."]
        health = f"Health unavailable: {type(exc).__name__}"
    if not isinstance(result, dict):
        warnings.insert(0, "> **Warning:** scan result unavailable: nothing readable was passed in.")

    # The builders run ONCE, in this order: each leaves the full lines and the
    # structured facts the short readout regroups.
    built = {"decisions": _safe("Decision items", _decisions, cx),
             "available": _safe("Available actions", _available, cx),
             "blocked": _safe("Blocked names", _blocked, cx),
             "cash": _safe("Idle cash", _idle_cash, cx),
             "also": _safe("Background items", _also, cx)}

    if detail:
        parts = list(warnings)
        if warnings:
            parts.append("")
        for title, key in (("Needs a decision today", "decisions"), ("Available today", "available"),
                           ("Blocked, and why", "blocked"), ("Idle cash", "cash"),
                           ("Also on file", "also")):
            if built[key]:
                parts += [f"## {title}"] + _sourced(built[key]) + [""]
        parts += ["## Health", health]
        text = "\n".join(parts) + "\n"
    else:
        # B-061: the session line is part of the short readout's budget.
        room = _BRIEF_BUDGET - len(session_line(
            result.get("session") if isinstance(result, dict) else None, now=now)) - 2
        for cap in _BRIEF_CAPS:
            cx.extra["news_chars"] = 0
            text = _brief(cx, warnings, health, built, cap)
            if len(text) - cx.extra.get("news_chars", 0) <= room:
                break
    if warnings:
        # A degraded scan or a down check never reads "clean" — not even in a quoted plan.
        text = re.sub(r"\bclean", "clear", text, flags=re.I)
    # The session leads the sections (B-061): a gated trade is worth nothing once
    # the market has shut. Scan warnings keep the very top (F-B6 order).
    sess = session_line(result.get("session") if isinstance(result, dict) else None, now=now)
    at = text.find("## ")
    return (text[:at] + sess + "\n\n" + text[at:]) if at >= 0 else sess + "\n\n" + text


# ------------------------------------------------------------ session hours (B-061)

_ET, _PT = ZoneInfo("America/New_York"), ZoneInfo("America/Los_Angeles")


def session_line(session, now=None):
    """One line on today's market session, in her local (Pacific) time (B-061).

    `session` is `marketdata.market_status()` (stamped on the scan as
    `result["session"]`). Pure: the calendar plus `now` decide the line. With
    no calendar it says the session was not read — never that it is open.
    """
    s = session if isinstance(session, dict) else {}
    cal_rows = s.get("calendar")
    if not isinstance(cal_rows, list):
        return "**Market session:** not read — check hours."
    now = now or datetime.now(timezone.utc)
    cal = {str(e.get("date")): e for e in cal_rows if isinstance(e, dict)}

    def closed(d):
        return d.weekday() >= 5 or (cal.get(d.isoformat()) or {}).get("status") == "closed"

    def next_session(d):
        d += timedelta(days=1)
        while closed(d):
            d += timedelta(days=1)
        return d

    def at(iso):
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00"))

    def fmt(dt):
        pt = dt.astimezone(_PT)
        return f"{pt.strftime('%I:%M %p').lstrip('0')} {pt.tzname()}"

    def day(d):
        return f"{d.strftime('%a %b')} {d.day}"

    today = now.astimezone(_ET).date()
    entry = cal.get(today.isoformat()) or {}
    nxt = day(next_session(today))
    if today.weekday() >= 5:
        return f"**Market closed** (weekend) — next session {nxt}."
    if entry.get("status") == "closed":
        return f"**Market closed today** ({entry.get('name') or 'holiday'}) — next session {nxt}."
    early = entry.get("status") == "early-close" and entry.get("close")
    close = at(entry["close"]) if early else datetime.combine(today, dtime(16, 0), _ET)
    opens = datetime.combine(today, dtime(9, 30), _ET)
    tag = " (early close)" if early else ""
    if now >= close:
        line = (f"**Market closed** for the day at {fmt(close)}{tag} — orders wait for the "
                f"next session, {nxt}.")
    elif early:
        left = int((close - max(now, opens)).total_seconds() // 60)
        line = (f"**Half-day today ({entry.get('name') or 'early close'}):** the market closes at "
                f"{fmt(close)} — {left} min left.")
        if now < opens:
            line += f" It opens at {fmt(opens)}."
    elif now < opens:
        line = f"Market session: opens {fmt(opens)}, closes {fmt(close)} (regular hours)."
    else:
        line = f"Market open: regular hours, closes {fmt(close)}."
    ahead = [e for k, e in sorted(cal.items())
             if today < date.fromisoformat(k) <= today + timedelta(days=14)]
    if ahead:
        e = ahead[0]
        d = date.fromisoformat(str(e["date"]))
        if e.get("status") == "early-close" and e.get("close"):
            line += f" Next early close: {day(d)}, {fmt(at(e['close']))}."
        elif e.get("status") == "closed":
            line += f" Next holiday: {day(d)} ({e.get('name') or 'closed'})."
    return line


# ------------------------------------------------------------ after ingest

_ACTIONS = {"sell_to_open": "opened short", "buy_to_open": "opened long",
            "buy_to_close": "closed (bought back)", "sell_to_close": "closed (sold)",
            "buy": "bought", "sell": "sold"}
_CLOSING = ("buy_to_close", "sell_to_close", "sell")


_STORE_FOLDERS = {"positions": "position", "trades": "trade", "snapshots": "snapshot"}


def _read_stored(path):
    """The record a stored path points at, typed by its store folder, or None."""
    try:
        p = Path(str(path))
        if p.suffix != ".json" or not p.is_file():
            return None
        rec = json.loads(p.read_text())
    except Exception:  # noqa: BLE001 — an unreadable path is counted, never fatal
        return None
    if not isinstance(rec, dict):
        return None
    kind = _STORE_FOLDERS.get(p.parent.name)
    return dict(rec, record_type=kind) if kind else rec


def _records(changed):
    """(records, unreadable paths) from any shape `changed` arrives in:

      * a list of records (`{"record_type", …}` or `plan_ingest`'s
        `{"record_type", "payload"}`),
      * `ingest.apply_ingest`'s return value (`{"stored": [paths], …}`),
      * a list of stored paths — each is read back from the store.
    """
    if isinstance(changed, dict):
        changed = (changed["stored"] if isinstance(changed.get("stored"), (list, tuple))
                   else [changed])
    out, unreadable = [], 0
    for c in changed if isinstance(changed, (list, tuple)) else []:
        if isinstance(c, (str, Path)):
            c = _read_stored(c)
            if c is None:
                unreadable += 1
                continue
        if not isinstance(c, dict):
            continue
        if isinstance(c.get("payload"), dict):
            c = dict(c["payload"], record_type=c.get("record_type"))
        if c.get("symbol") or c.get("record_type") == "snapshot":
            out.append(c)
    return out, unreadable


def _kind(rec):
    rt = rec.get("record_type")
    if rt in ("position", "trade", "snapshot"):
        return rt
    return "trade" if rec.get("action") else ("snapshot" if "total_value" in rec else "position")


def _is_close(rec):
    if _kind(rec) == "trade":
        text = f"{rec.get('action')} {rec.get('note')}".lower()
        return rec.get("action") in _CLOSING or "assign" in text or "expir" in text
    return (rec.get("quantity") in (0, 0.0) or str(rec.get("status", "")).lower() == "closed"
            or bool(rec.get("closed_on")))


def _describe(rec, today):
    kind = _kind(rec)
    if kind == "snapshot":
        return f"{rec.get('broker')} account value as of {rec.get('as_of')}"
    name = _leg(rec, today) if rec.get("instrument") == "option" else f"{_sym(rec)} shares"
    qty = abs(_num(rec.get("quantity")) or 0)
    if kind == "trade":
        act = _ACTIONS.get(rec.get("action"), _plain(str(rec.get("action")).replace("_", " "), 30))
        price = f" at ${rec['price']:.2f}" if _num(rec.get("price")) is not None else ""
        return (f"fill on {name} — {act} {qty:g}{price} on {str(rec.get('timestamp'))[:10]}, "
                f"{rec.get('broker')}")
    if _is_close(rec):
        when = f" ({rec.get('closed_on')})" if rec.get("closed_on") else ""
        return f"{name}, now closed{when}, at {rec.get('broker')}"
    if rec.get("instrument") == "option":
        return f"{name}, {option_side(rec) or 'side not stated'} {qty:g} at {rec.get('broker')}"
    return f"{_sym(rec)}, {qty:g} shares at {rec.get('broker')}"


def _same_leg(a, b):
    oa, ob = _d(a.get("option")), _d(b.get("option"))
    return (_sym(a) == _sym(b) and a.get("type", oa.get("type")) == b.get("type", ob.get("type"))
            and _num(a.get("strike", oa.get("strike"))) == _num(b.get("strike", ob.get("strike")))
            and str(a.get("expiration", oa.get("expiration"))) == str(b.get("expiration", ob.get("expiration"))))


def _plan_lines(memory_dir, recs):
    from usermemory import get_fact
    fact = get_fact(str(memory_dir), "dated-plans")
    if fact is None:
        return ["- Dated plans unavailable: memory fact 'dated-plans' not found, so no plan line "
                "could be checked against this drop."]
    try:
        plans = screener.parse_dated_plans(fact["body"])
    except ValueError as exc:
        return [f"- Dated plans unavailable: memory fact 'dated-plans' is malformed ({_plain(exc, 120)})."]
    lines, seen = [], set()
    for rec in recs:
        sym = _sym(rec)
        if not sym or _kind(rec) == "snapshot":
            continue
        strike = _num(_d(rec.get("option")).get("strike")) if rec.get("instrument") == "option" else None
        for p in plans:
            text = f"{p['slug']} {p['action']}"
            if not re.search(rf"(?i)(?<![A-Za-z0-9]){re.escape(sym)}(?![A-Za-z0-9])", text):
                continue
            exact = rec.get("instrument") != "option" or (
                strike is not None
                and re.search(rf"(?<![\d.]){re.escape(f'{strike:g}')}(?![\d.]*\d)", text) is not None)
            if p["slug"] in seen:
                continue
            seen.add(p["slug"])
            due = f" (due {p['due']})" if p.get("due") else ""
            what = _quote(p["action"], 120)          # the plan's own words, never its slug
            if exact and _is_close(rec):
                lines.append(f"- Your plan {what}{due}: this plan line looks finished because "
                             "of your fill — keep it or retire it?")
            elif exact:
                lines.append(f"- Your plan {what}{due} names this same position — still current?")
            else:
                lines.append(f"- Your plan {what}{due} also names {sym} — still current after "
                             "this drop?")
    return lines


def _stored_scan(store_dir):
    """The scan stamp on file, whatever its date, or None (a reader; never runs a scan)."""
    try:
        scan = json.loads((Path(str(store_dir)) / "scan" / "last_scan.json").read_text())
    except Exception:  # noqa: BLE001
        return None
    return scan if isinstance(scan, dict) else None


def _leg_key(e, broker=False):
    e = _d(e)
    o = _d(e.get("option"))
    key = (_sym(e), e.get("type") if e.get("type") in ("call", "put") else o.get("type"),
           _num(e.get("strike", o.get("strike"))), str(e.get("expiration", o.get("expiration"))))
    return key + (e.get("broker"),) if broker else key


@usagelog.engine_entry("ingest", "readout")
def render_after_ingest(store_dir, memory_dir, changed, today=None, quote_fn=None):
    """What a stored fill or re-mark changed: on file, loss lines, levels, plan lines, pacing.

    `changed` is whatever the ingest step handed back — a list of records,
    `ingest.apply_ingest`'s return value, or its list of stored paths. The
    loss-line sweep runs WHATEVER `changed` holds (an empty or unreadable
    `changed` used to end the readout before the sweep, with a leg past her
    line on file). `quote_fn(symbol, expiration, type, strike)` adds the
    delayed-quote fires, as in the scan.

    Kept short: a fire is listed when it involves a changed symbol or is new
    since the scan on file; everything else that was already fired is one
    counted line. A leg whose stored mark is older than the freshness window
    is never called "checked" — the line says what date its mark is as of.
    """
    t = _today(today)
    recs, unreadable = _records(changed)
    lines = []
    if not recs:
        lines.append("Nothing new was stored in this step"
                     + (f" ({_n(unreadable, 'path')} passed in could not be read back)"
                        if unreadable else "") + ".")
    elif len(recs) <= 2:
        lines.append("On file now: " + "; ".join(_safe("record", lambda r: [_describe(r, t)], r)[0].lstrip("- ")
                                               for r in recs) + ".")
    else:
        kinds = [_kind(r) for r in recs]
        counts = [(kinds.count("position"), "position"), (kinds.count("trade"), "fill"),
                  (kinds.count("snapshot"), "account snapshot")]
        names = list(dict.fromkeys(s for s in (_sym(r) for r in recs) if s))
        lines.append(f"On file now: {len(recs)} records — "
                     + ", ".join(_n(n, w) for n, w in counts if n)
                     + (f" ({_names(names)})." if names else "."))
    touched = {s for s in (_sym(r) for r in recs) if s}
    scan = _stored_scan(store_dir)
    scan_day = _d(scan).get("as_of")
    standing = 0

    def involves(e):
        return _sym(e) in touched or any(_same_leg(e, r) for r in recs)

    # When each open leg's stored mark was last refreshed (the record's `as_of`).
    marked = {}
    try:
        for p in load_positions(str(store_dir)):
            # open legs only: an archived closed lifecycle shares the leg's key
            if (isinstance(p, dict) and p.get("instrument") == "option"
                    and signed_contracts(p) != 0 and p.get("status") != "closed"):
                marked[_leg_key(p, broker=True)] = p.get("as_of")
    except Exception:  # noqa: BLE001 — the sweep below reports an unreadable store itself
        marked = {}

    def old_mark(e):
        """The leg's mark date when it is older than the freshness window, else None."""
        when = marked.get(_leg_key(e, broker=True))
        d = _to_date(when)
        if d is None:
            return "an unknown date"
        return str(when) if (t - d).days > portfolio._MAX_OPTION_AGE_DAYS else None

    try:
        lt = screener._loss_triggers_from_store(str(store_dir), str(memory_dir), quote_fn=quote_fn,
                                                today=t.isoformat())
    except Exception as exc:  # noqa: BLE001
        lt = {"available": False, "reason": f"{type(exc).__name__}: {exc}"}
    if not lt.get("available"):
        lines.append(f"- Loss-line check unavailable: {_short_reason(lt.get('reason'))}")
    else:
        mult = _num(lt.get("multiple"))
        before = _d(_d(scan).get("loss_triggers"))
        seen = {_leg_key(e) for e in _l(before.get("fired"))}
        seen_quote = seen | {_leg_key(e) for e in _l(before.get("quote_fired"))}
        fired = _l(lt.get("fired"))
        quote_fired = _l(lt.get("quote_fired")) if quote_fn is not None else []

        def aside(mine):
            if mine:
                return ""
            return (f" (Not part of this drop; new since the scan dated {scan_day}.)" if scan
                    else " (Not part of this drop; no scan is on file to compare it with.)")

        for e in fired:
            mine = involves(e)
            if not mine and scan is not None and _leg_key(e) in seen:
                standing += 1
                continue
            line = _loss_fired_line(e, mult, t)
            if old_mark(e):
                line += f" That mark is as of {old_mark(e)}."
            lines.append(line + aside(mine))
        for e in quote_fired:
            mine = involves(e)
            if not mine and scan is not None and _leg_key(e) in seen_quote:
                standing += 1
                continue
            qr, ratio = _num(e.get("quote_ratio")), _num(e.get("ratio"))
            line = (f"- **{_leg(e, t)}** may be past your loss line: delayed quote — "
                    "confirm the live mark.")
            if qr is not None:
                line += f" The delayed price is {qr:.2f}× the credit"
                line += f" against your {mult:g}× line" if mult is not None else ""
                line += f"; your stored mark reads {ratio:.2f}×" if ratio is not None else ""
                line += f", as of {old_mark(e)}." if ratio is not None and old_mark(e) else "."
            lines.append(line + aside(mine))
        if not fired and not quote_fired:
            watch = _l(lt.get("watch"))
            old = [e for e in watch if old_mark(e)]
            line = (f"- No loss line is fired on your stored marks "
                    f"({_n(len(watch) - len(old), 'short option')} checked).")
            if old:
                # A leg whose mark nobody refreshed was READ, not checked.
                line += (f" {_n(len(old), 'more')} could only be read on an older mark: "
                         + _joined([f"{_leg(e, t)} — its mark is as of {old_mark(e)}" for e in old],
                                   400, "; ") + ".")
                if quote_fn is None:
                    line += " A delayed quote is the only way those fire."
            lines.append(line)
        for e in _l(lt.get("unevaluable")):
            if any(_same_leg(e, r) for r in recs):
                what = "cost basis" if "cost_basis" in str(e.get("reason")) else "mark"
                lines.append(f"- {_leg(e, t)} cannot be compared with your loss line: no {what} "
                             "on the record.")

    # Written levels that fired, for the names this drop touched — read from the
    # scan on file (the sweep needs closes; nothing is fetched here).
    pl = _d(scan).get("price_levels")
    if isinstance(pl, dict) and pl.get("available") is not False:
        for e in _l(pl.get("fired")):
            if _sym(e) not in touched:
                standing += 1
                continue
            lines.append(
                f"- **{_sym(e)}** closed {_plain(e.get('dir') or 'through', 10)} your written level "
                f"{_g(e.get('level'))} (first {e.get('first_fired')}; last close "
                f"{_g(e.get('last_close'))} on {e.get('last_close_date')}, delayed) — read from "
                f"the scan dated {scan_day}. Time to re-read the plan behind that level.")
    if standing:
        lines.append(f"- and {_n(standing, 'standing item')} unchanged (fired before this step; "
                     "the day's readout names them).")

    if recs:
        lines += _safe("Dated plans", _plan_lines, memory_dir, recs)
    p = _safe("Pacing", lambda: [_pacing(store_dir, memory_dir, t)])[0]
    if isinstance(p, dict) and _pacing_worth_saying(p):
        lines.append(_pacing_line(p))
    return "\n".join(_sourced(lines)) + "\n"


# ----------------------------------------------------------- advise pre-flight

def advise_preflight(store_dir, memory_dir, scan=None, today=None, now=None):
    """Run the routine checks an advise turn opens with (SKILL.md Workflow 2, step 1).

    Returns {"text", "ran", "failed"}: `ran` names what actually ran, `failed`
    names what did not and why; a failure is a line in `text`, never an
    exception. Dollars appear here — this is local output, never synced.
    """
    t = _today(today)
    ran, failed, lines = [], [], []

    def fail(label, name, reason):
        failed.append({"name": name, "reason": str(reason)})
        lines.append(f"- {label} ({name}) unavailable: {_plain(reason, 160)}")

    # The decision items lead (advise-rebuild, 2026-11-24): on a morning that
    # goes straight to advice nothing else shows her a fired loss line, a level
    # that just fired, a plan that is due or an earnings-source caution.
    head, name = None, "readout.decision_items"
    try:
        src = scan if scan is not None else _stored_scan(store_dir)
        if src is None:
            raise RuntimeError("no scan on file — run today's scan first")
        head = decision_items(src, memory_dir, store_dir, today=t)
        ran.append(name)
        as_of = _to_date(_d(src).get("as_of"))
        if as_of is not None and as_of != t:
            head += (f"_From the scan dated {as_of.isoformat()}, not today's — worth running "
                     "today's scan for the current list._\n")
    except Exception as exc:  # noqa: BLE001
        fail("Decision items", name, exc)

    positions, perr = None, None
    try:
        positions = load_positions(str(store_dir))
    except Exception as exc:  # noqa: BLE001
        perr = f"positions could not be read — {type(exc).__name__}: {exc}"

    name = "portfolio.check_freshness"
    try:
        if perr:
            raise RuntimeError(perr)
        warn = portfolio.check_freshness(positions, today=t)
        ran.append(name)
        if warn:
            bits = []
            for w in warn[:6]:
                age = f"{w['age_days']} days old" if w.get("age_days") is not None else "missing its date"
                bits.append(f"{w.get('symbol')} {w.get('instrument')} record is {age}")
            more = f" (+{len(warn) - 6} more)" if len(warn) > 6 else ""
            lines.append(f"- {_n(len(warn), 'open position has', 'open positions have')} old data: "
                         f"{'; '.join(bits)}{more} — worth a fresh mark before advice on them.")
        else:
            n = sum(1 for p in positions if p.get("quantity") not in (0, None))
            lines.append(f"- All {_n(n, 'open position')} on file are fresh.")
    except Exception as exc:  # noqa: BLE001
        fail("Freshness check", name, f"{type(exc).__name__}: {exc}")

    name = "portfolio.summarize_realized"
    try:
        s = portfolio.summarize_realized(str(store_dir))
        ran.append(name)
        by = _d(s.get("by_symbol"))
        opens = sum(_int(_d(e).get("opens")) for e in by.values())
        closes = sum(_int(_d(e).get("closes")) for e in by.values())
        inc = _d(s.get("realized_income"))
        tot = _d(inc.get("totals"))
        interest = _d(inc.get("interest"))
        intr = (_money(interest.get("amount")) if interest.get("available")
                else f"unavailable: {_short_reason(interest.get('reason'), 80)}")
        lines.append(
            f"- Fills on file: {_int(s.get('total'))} ({opens} opening, {closes} closing; "
            f"{_n(_int(s.get('assignments')), 'assignment')} noted). Realized on closed positions, "
            f"from your records, kept as three separate figures — option premium "
            f"{_money(tot.get('option_premium_realized'))}; assignment and share gains "
            f"{_money(tot.get('assignment_equity_realized'))}; interest {intr}. "
            f"{_n(_int(inc.get('closed_missing_realized_pnl')), 'closed position has', 'closed positions have')} "
            "no realized figure recorded.")
    except Exception as exc:  # noqa: BLE001
        fail("Realized-fills summary", name, f"{type(exc).__name__}: {exc}")

    name = "scan.held_long_momentum"
    try:
        src = scan
        if src is None:
            import dashboard
            src = dashboard._read_scan(str(store_dir))
            if src is None:
                raise RuntimeError("no scan on file — run today's scan first")
        block, why = _block(src, "held_long_momentum")
        if block is None:
            raise RuntimeError(why)
        ran.append(name)
        lines.append(_momentum_roster(block))
        for e in _l(block.get("entries")):
            if e.get("uncovered_with_prompt") and _sym(e):
                lines.append(f"- {_sym(e)}: momentum warning with no call written against it — "
                             "worth raising a covered call or a hedge (a rule of thumb, not a "
                             "tested signal).")
    except Exception as exc:  # noqa: BLE001
        fail("Momentum check on holdings", name, exc)

    name = "bookrisk.leap_harvest_check"
    try:
        if perr:
            raise RuntimeError(perr)
        h = bookrisk.leap_harvest_check(positions)
        ran.append(name)
        for e in _l(h.get("flagged")):
            lines.append(f"- {_leg(e, t, 'call')} has run to delta {e['delta']:.2f}, at or past your "
                         f"{h['threshold']:g} line — worth a harvest, roll-up or trim conversation: "
                         "check the time premium on any roll target, re-check the size limits on "
                         "long calls, flag the tax side, and work the roll numbers at live marks.")
        for e in _l(h.get("unavailable")):
            lines.append(f"- {_leg(e, t, 'call')} has no delta on file — it needs a fresh mark before the "
                         "harvest check can read it.")
        if not h.get("flagged"):
            lines.append(f"- No long call is at or past your {h['threshold']:g} harvest line "
                         f"({_n(len(_l(h.get('watch'))), 'long call')} checked).")
    except Exception as exc:  # noqa: BLE001
        fail("Long-call harvest check", name, f"{type(exc).__name__}: {exc}")

    src_scan = scan if scan is not None else _stored_scan(store_dir)
    sess = session_line(_d(src_scan).get("session"), now=now)
    return {"text": (head + "\n" if head else "") + sess + "\n" + "\n".join(lines) + "\n", "ran": ran,
            "failed": failed}


# ------------------------------------------------------------ decision items

def decision_items(scan, memory_dir, store_dir, today=None):
    """Just the "Needs a decision today" section of the default readout, with its heading.

    For an advise turn that never renders the whole readout: fired loss lines,
    written levels that just fired, plans due or overdue, new momentum
    warnings and the earnings-source cautions inside the earnings window —
    built by the same functions `render_scan` runs (`_decisions`, then the
    short readout's own first section), so the two cannot drift. A check that
    feeds the list and did not run is named in the section itself. Never
    raises; reads only.
    """
    try:
        cx = _Ctx(scan, memory_dir, store_dir, today)
        if not isinstance(scan, dict):
            cx.r = {}
        built = _safe("Decision items", _decisions, cx)
        lines = _safe("Decision items", _brief_decisions, cx, built, _BRIEF_CAPS[0], True)
    except Exception as exc:  # noqa: BLE001 — a line, never a crash
        lines = [f"- Decision items unavailable: could not be rendered ({type(exc).__name__})"]
    return "\n".join(["## Needs a decision today"] + _sourced([str(l) for l in lines])) + "\n"


# ------------------------------------------------- eligibility, for `advise`
#
# Three reviews in a row found `advise.find_trades` / `advise.gate` holding
# their own copy of rules this module already applies, each copy missing one
# more rule, so a trade could read `pass` there that "Available today" — on
# the same scan and store — shows as unavailable. So
# the search is rebuilt on top of the readout's own eligibility.
# Everything `advise` needs to know about "is there something to write
# against / does a put fit" comes from here, and each rule has ONE home:
#
#   the name-level decision for a call .... `_income_decision` (rendered by `_income`)
#   the name-level decision for a put ..... `_put_decision` (rendered by `_puts`)
#   free capacity per account ............. `account_capacity` (the scan's own
#                                           `screener._held_capacity` / `_venue_split`)
#   options approval per account .......... `screener._account_approvals_from_memory`
#   the account, structure and count ...... `income_for`
#   her per-name cash limit on a strike ... `put_for`
#   the blocks themselves with no scan .... `eligibility_blocks` (the scan's own
#                                           screen / put view / income view / event stamps)

def account_capacity(positions, approvals=None):
    """Free call-writing capacity per name and ACCOUNT, from the positions on file.

    {SYMBOL: {"shares", "long_calls", "covered_contracts", "writable",
    "residual", "accounts": {account: {"shares", "long_calls",
    "covered_contracts", "free", "approval", "executable"}}}}. The tally is the
    income view's own (`screener._held_capacity`, `screener._venue_split`): a
    short call nets against the account it sits in first. `approval` is that
    account's line in `approvals` (`screener.parse_account_approvals`' output)
    or None; `executable` is `free` where the ruling is "yes" — or, with no
    approvals on file at all (`approvals=None`), the household reading the
    income view itself falls back to. `residual` is capacity that exists only
    across accounts and can be written at none of them.
    """
    out = {}
    for sym, slot in screener._held_capacity(positions).items():
        contracts = int(slot["shares"] // 100) + slot["long_calls"]
        writable = contracts - slot["covered_contracts"]
        splits, residual = screener._venue_split(slot, max(writable, 0))
        accounts = {}
        for broker, b in slot["brokers"].items():
            free = splits.get(broker, 0)
            ruling = None if approvals is None else approvals.get(broker)
            ok = broker != screener._NO_BROKER and (approvals is None or ruling == "yes")
            shares = int(b["shares"]) if float(b["shares"]).is_integer() else b["shares"]
            accounts[broker] = {"shares": shares, "long_calls": b["long_calls"],
                                "covered_contracts": b["covered_contracts"], "free": free,
                                "approval": ruling, "executable": free if ok else 0}
        shares = int(slot["shares"]) if float(slot["shares"]).is_integer() else slot["shares"]
        out[str(sym).upper()] = {"shares": shares, "long_calls": slot["long_calls"],
                                 "covered_contracts": slot["covered_contracts"],
                                 "writable": writable, "residual": residual, "accounts": accounts}
    return out


def eligibility_blocks(contexts, store_dir, memory_dir, today=None):
    """The scan's eligibility blocks, built NOW — for when no scan is on file.

    `contexts` are market contexts (`marketdata.build_market_context`'s shape)
    for the names being asked about. Nothing here is a second rule: the hard
    screen, the cash-secured-put view, the account approvals, the income view,
    the dated earnings windows and the loss-line sweep are the functions
    `screener.run_scan` itself calls, over the same store and memory. Returns
    a result in the scan's shape (`built_now: True`); writes nothing.
    """
    t = _today(today).isoformat()
    contexts = [c for c in contexts or [] if isinstance(c, dict) and c.get("symbol")]
    result = screener.screen(contexts)
    result["csp_lens"] = screener._csp_lens_from_memory(result["ranked"], str(memory_dir))
    approvals, result["account_approvals"] = screener._account_approvals_from_memory(str(memory_dir))
    try:
        result["overwrite_lens"] = screener.overwrite_lens(
            load_positions(str(store_dir)), contexts, t, approvals=approvals)
    except Exception as exc:  # noqa: BLE001 — per-block isolation, as in the scan
        result["overwrite_lens"] = {"available": False, "reason":
                                    f"your positions could not be read ({type(exc).__name__})"}
    screener._event_windows_from_memory(result, str(memory_dir), t)
    try:
        result["loss_triggers"] = screener._loss_triggers_from_store(
            str(store_dir), str(memory_dir), quote_fn=None, today=t)
    except Exception as exc:  # noqa: BLE001
        result["loss_triggers"] = {"available": False, "reason":
                                   f"the loss-line sweep could not run ({type(exc).__name__})"}
    result["as_of"], result["built_now"] = t, True
    return result


def eligibility(scan, memory_dir=None, store_dir=None, today=None):
    """What "Available today" decides, per objective and name, as data.

    Runs the SAME two builders `render_scan` runs (`_income`, `_puts`) over
    the same scan, store and memory, and returns the decisions they made
    instead of the lines they worded — so a caller that gates on this cannot
    disagree with the readout. Returns

        {"income": {"up", "reason", "names": {SYM: _income_decision's dict},
                    "available": [SYM, …], "held_no_context": [SYM, …],
                    "fully_covered": int},
         "puts":   {"up", "reason", "names": {SYM: _put_decision's dict},
                    "available": [SYM, …], "cap_usd": float | None},
         "excluded": {SYM: plain reason the scan screened it out},
         "positions": [...] | None, "positions_error": str | None,
         "approvals": {account: ruling} | None, "today": "YYYY-MM-DD",
         "built_now": bool}

    `up` False means the scan's block is down (`reason` says why) and nothing
    is available for that objective. `available` is in the readout's own
    order. Read with `income_for` / `put_for`. Reads only; never raises.
    """
    cx = _Ctx(scan, memory_dir, store_dir, today)
    if not isinstance(scan, dict):
        cx.r = {}
    out = {}
    for key, builder in (("income", _income), ("puts", _puts)):
        try:
            builder(cx)
            st = cx.avail.get(key) or {}
            out[key] = {"up": bool(st.get("up")), "reason": st.get("down_reason"),
                        "names": dict(st.get("states") or {}),
                        "available": list(st.get("names") or [])}
        except Exception as exc:  # noqa: BLE001 — a builder bug makes nothing available
            out[key] = {"up": False, "reason": f"could not be read ({type(exc).__name__})",
                        "names": {}, "available": []}
    ow = _d(cx.r.get("overwrite_lens"))
    out["income"]["held_no_context"] = [s for s in (_sym(e) for e in _l(ow.get("held_no_context"))) if s]
    out["income"]["fully_covered"] = _int(_d(ow.get("breadth")).get("fully_covered"))
    cap = _num(_d(_d(cx.r.get("csp_lens")).get("params")).get("cap_usd"))
    approvals = None
    if memory_dir is not None:
        try:
            approvals, _note = screener._account_approvals_from_memory(str(memory_dir))
        except Exception:  # noqa: BLE001 — unreadable approvals are no approvals
            approvals = None
        if cap is None:
            try:
                from usermemory import get_fact
                cap = _num(screener.parse_csp_lens_params(
                    get_fact(str(memory_dir), screener._CSP_PARAMS_FACT)["body"])["cap_usd"])
            except Exception:  # noqa: BLE001 — no readable limit is no limit to quote
                cap = None
    out["puts"]["cap_usd"] = cap
    out["excluded"] = {_sym(e): _excluded_reason(e.get("reason"))
                       for e in _l(cx.r.get("excluded")) if _sym(e)}
    out.update(positions=cx.positions, positions_error=cx.positions_err, approvals=approvals,
               today=cx.today.isoformat(), built_now=bool(cx.r.get("built_now")))
    return out


def _acct_words(broker, ruling):
    return (f"{broker}, which is on file as not approved for options" if ruling == "no"
            else f"{broker}, which has no options approval on file")


def income_for(elig, symbol, structure="covered", broker=None):
    """Can a call be written on this name — at which account, and how many contracts?

    `structure` is "covered" (a call against shares) or "pmcc" (a call against
    a long call she holds). The name-level answer is the readout's own
    (`_income_decision`, via `eligibility`); the account and the count come
    from the positions on file (`account_capacity`): shares for a covered
    call, long calls for a PMCC, not already written against, at an account
    approved for options — the named `broker` when given, otherwise every
    approved account together. The count is never more than the readout
    offers and never more than is free where it would be written.

    Returns {"ok", "status", "contracts_available", "reason", "kind",
    "account", "accounts": {account: contracts}, "cautions": [...], "why"}.
    `status` is "available", or — never a pass — "no_capacity" (nothing free
    to write against: not held, already written, the wrong kind of holding
    for the structure, under one contract at the size that fits, or the
    readout's own block on the name), "not_approved_account" (the capacity
    sits where no options approval is on file) or "blocked_open_loss_line".
    `reason` is the readout's plain reason.
    """
    sym = str(symbol or "").upper()
    inc = _d(_d(elig).get("income"))
    pmcc = str(structure) == "pmcc"
    out = {"ok": False, "status": "no_capacity", "contracts_available": 0, "reason": None,
           "kind": "call against your long-dated call" if pmcc else "covered call",
           "account": str(broker).lower() if broker else None, "accounts": {}, "cautions": [],
           "why": None}

    def no(reason, status="no_capacity", why="capacity"):
        return dict(out, status=status, reason=reason, why=why)

    if not inc.get("up"):
        return no(f"income on holdings unavailable: {inc.get('reason') or _MISSING} — nothing "
                  "can be confirmed as free to write against", why="unavailable")
    positions = _d(elig).get("positions")
    approvals = _d(elig).get("approvals") if isinstance(_d(elig).get("approvals"), dict) else None
    try:
        cap = account_capacity(positions, approvals).get(sym) if positions is not None else None
    except Exception:  # noqa: BLE001 — an unreadable book confirms nothing
        positions, cap = None, None
    d = _d(inc.get("names")).get(sym)
    if d is None:
        if sym in (inc.get("held_no_context") or []):
            return no(f"{sym} is held but was not in today's scan (not on your watch list, or "
                      "its data fetch failed), so nothing about a call on it has been checked "
                      "— it needs scanning first")
        if positions is None:
            return no("your positions could not be read, so what is free to write against "
                      "cannot be confirmed")
        lots = int(_num(_d(cap).get("shares")) or 0) // 100 + _int(_d(cap).get("long_calls"))
        if not cap or lots <= 0:
            return no(f"you hold no round lot of {sym} shares and no long call on it, so there "
                      "is nothing to write a call against")
        if cap["writable"] <= 0:
            return no(f"every round lot or long call of {sym} on file already has a call written "
                      f"against it ({_n(cap['covered_contracts'], 'call')} written against "
                      f"{_n(lots, 'contract')} of capacity)")
        return no(f"{sym} is not in today's income view — your positions changed since the "
                  "scan, so it needs running again before a call on it is checked")
    if not d.get("ok"):
        status = {"loss_line": "blocked_open_loss_line",
                  "approval": "not_approved_account"}.get(d.get("why"), "no_capacity")
        reason = d.get("full") or "not available in today's income view"
        if d.get("why") == "approval":
            where = [f"{_n(_int(ne.get('contracts')), 'contract')} of capacity at "
                     + (_acct_words(ne["broker"], "no" if "recorded 'no'" in str(ne.get("reason"))
                                    else None) if ne.get("broker")
                        else "no single account (it is split across accounts)")
                     for ne in d.get("non_executable") or []]
            reason = ("held, but no account on file that can write it"
                      + (": " + "; ".join(where) if where else ""))
            if where and not any(ne.get("broker") for ne in d.get("non_executable") or []):
                status = "no_capacity"      # a lot split across accounts is not an approval question
            here = _d(_d(_d(cap).get("accounts")).get(out["account"])) if out["account"] else None
            if here is not None and _int(here.get("free")) <= 0:
                # the account she named holds none of it: that is "nothing here", not "not approved"
                return no(f"nothing is free to write against at {out['account']}"
                          + ("; " + "; ".join(where) if where else ""))
        return no(reason, status, d.get("why"))
    if positions is None or not cap:
        return no("your positions could not be read, so what is free to write against cannot "
                  "be confirmed" if positions is None else
                  f"today's scan lists {sym} with free capacity, but no {sym} holding is on file "
                  "now — the scan needs running again")

    def backing(a):
        """Contracts of THIS structure free at one account: shares for a covered
        call, long calls for a PMCC, never more than is free there."""
        have = _int(a.get("long_calls")) if pmcc else int(_num(a.get("shares")) or 0) // 100
        return min(_int(a.get("executable")), have)

    accounts = _d(cap.get("accounts"))
    per = {b: backing(a) for b, a in accounts.items()}
    out["accounts"] = {b: n for b, n in sorted(per.items()) if n > 0}
    need, other = (("a long call", "shares — that is a covered call") if pmcc else
                   ("a round lot of shares", "a long call — that is a call against your "
                                             "long-dated call"))
    if out["account"]:
        b = out["account"]
        a = accounts.get(b)
        elsewhere = sorted(x for x, n in per.items() if n > 0 and x != b)
        tail = f"; what is free sits at {', '.join(elsewhere)}" if elsewhere else ""
        if not a or _int(a.get("free")) <= 0:
            unapproved = sorted(x for x, y in accounts.items()
                                if _int(y.get("free")) > 0 and _int(y.get("executable")) <= 0)
            if unapproved and not elsewhere:
                tail = "; the free capacity sits at " + " and ".join(
                    _acct_words(x, accounts[x].get("approval")) for x in unapproved)
            return no(f"nothing is free to write against at {b}{tail}")
        if _int(a.get("executable")) <= 0:
            return no(f"the free capacity sits at {_acct_words(b, a.get('approval'))}{tail}",
                      "not_approved_account", "approval")
        if per[b] <= 0:
            return no(f"what is free at {b} is not {need}: it is {other}{tail}")
        n = min(_int(d.get("contracts")), per[b])
    else:
        total = sum(per.values())
        if total <= 0:
            if not any(_int(a.get("executable")) > 0 for a in accounts.values()):
                unapproved = sorted(x for x, y in accounts.items() if _int(y.get("free")) > 0)
                if unapproved:
                    return no("the free capacity sits at " + " and ".join(
                        _acct_words(x, accounts[x].get("approval")) for x in unapproved),
                        "not_approved_account", "approval")
                return no(f"nothing is free to write against on your {sym} positions as they "
                          "stand now")
            return no(f"what is free is not {need}: it is {other}")
        n = min(_int(d.get("contracts")), total)
    if n <= 0:
        return no(f"nothing is free to write against on your {sym} positions as they stand now")
    if approvals is None:
        out["cautions"].append("no account approvals are on file, so this capacity is read "
                               "across all accounts, not per account")
    if n < _int(d.get("contracts")):
        out["cautions"].append(
            f"today's income view offers up to {_int(d.get('contracts'))}; "
            f"{n} {'is' if n == 1 else 'are'} free "
            + (f"at {out['account']}" if out["account"] else "as this structure")
            + " on your positions as they stand now")
    return dict(out, ok=True, status="available", contracts_available=n)


def open_short_puts(positions, symbol):
    """The short puts open on one name, at every account and every expiry:
    [{"symbol", "strike", "expiration", "broker", "contracts", "obligation"}]
    (obligation = strike x 100 x contracts). What `put_for` counts against her
    per-name cash limit beside a new put."""
    sym, out = str(symbol or "").upper(), []
    for p in positions or []:
        o = _d(_d(p).get("option"))
        if (not isinstance(p, dict) or str(p.get("symbol", "")).upper() != sym
                or p.get("instrument") != "option" or o.get("type") != "put"
                or option_side(p) != "short" or p.get("status") == "closed"):
            continue
        n, k = abs(signed_contracts(p) or 0), _num(o.get("strike"))
        if not n or k is None:
            continue
        out.append({"symbol": sym, "strike": k, "expiration": o.get("expiration"),
                    "broker": p.get("broker"), "contracts": int(n) if float(n).is_integer() else n,
                    "obligation": k * 100.0 * n})
    return sorted(out, key=lambda x: (str(x["expiration"]), x["strike"], str(x["broker"])))


def _open_puts_words(open_puts):
    """"the 30 put expiring 2026-12-24 at <account> ($3,000)" — each open put, named."""
    return ", ".join(
        f"the {_g(x['strike'])} put expiring {x['expiration']} at {x['broker']} "
        + (f"({x['contracts']} contracts, {_money(x['obligation'])})" if x["contracts"] != 1
           else f"({_money(x['obligation'])})") for x in open_puts)


def put_for(elig, symbol, strike=None, contracts=1):
    """Does a cash-secured put on this name fit — and does this STRIKE fit her cash limit?

    The name-level answer is the readout's own (`_put_decision`, via
    `eligibility`): a name the put view marks over her IV ceiling, inside the
    earnings window or falling fast, or that is not in the view at all (not
    on her own-worthy list, or screened out today), is not available. Her
    per-name cash limit binds on the STRIKE: an obligation of strike x 100
    over `cap_usd` is over the limit, and the strike that would fit is named
    — so a name the view shows as over the limit at the current price can
    still be written at or below the strike the readout says fits, and
    nowhere above it.

    `contracts` is how many are asked for (one unless said): the obligation
    tested is strike x 100 x contracts, and the reason names the strike that
    would fit that count. `fit_strike` stays the strike that fits ONE.

    HER LIMIT IS PER NAME, NOT PER PUT (review pass 5, 2026-11-25). Every
    short put ALREADY OPEN on the name — at any account, on any expiry
    (`open_short_puts` over the positions on file) — is counted beside the
    new contracts: a new put used to be tested alone, so one open plus one
    new read as inside a limit the two together broke. `fit_strike` is the
    strike that fits one more contract BESIDE them (None when nothing does),
    and both the reason and a caution name the open puts counted. With the
    positions unreadable the open puts are not known, and a caution says so.

    Returns {"ok", "status", "reason", "cap_usd", "fit_strike", "obligation",
    "open_puts", "open_obligation", "cautions": [...], "why"}. `status` is
    "available", or — never a pass — "over_name_cap", "over_iv_ceiling" or
    "not_in_put_view".
    """
    n = contracts if isinstance(contracts, int) and not isinstance(contracts, bool) \
        and contracts >= 1 else 1
    sym = str(symbol or "").upper()
    puts = _d(_d(elig).get("puts"))
    cap = _num(puts.get("cap_usd"))
    positions = _d(elig).get("positions")
    try:
        held = open_short_puts(positions, sym) if positions is not None else None
    except Exception:  # noqa: BLE001 — an unreadable book counts nothing, and says so
        held = None
    open_usd = sum(x["obligation"] for x in held or [])
    room = cap - open_usd if cap is not None else None
    out = {"ok": False, "status": "not_in_put_view", "reason": None, "cap_usd": cap,
           "fit_strike": ((math.floor(room / 100.0) if room >= 100.0 else None)
                          if cap is not None else None),
           "obligation": None, "open_puts": held, "open_obligation": open_usd if held is not None
           else None, "cautions": [], "why": None}
    if not puts.get("up"):
        return dict(out, why="unavailable",
                    reason=f"cash-secured puts unavailable: {puts.get('reason') or _MISSING} — "
                           "no put can be confirmed as fitting")
    d = _d(puts.get("names")).get(sym)
    if d is None:
        screened = _d(_d(elig).get("excluded")).get(sym)
        return dict(out, why="absent", reason=(
            f"{sym} is not among the names today's scan lists for a cash-secured put"
            + (f" — it was screened out today ({screened})" if screened else
               " — it is not on your own-worthy list, or it was not in today's scan")))
    if cap is None and d.get("fit_strike") is not None:
        out["fit_strike"] = d["fit_strike"]
    if not d.get("ok") and d.get("why") != "cap":
        status = "over_iv_ceiling" if d.get("why") == "iv_ceiling" else "not_in_put_view"
        return dict(out, status=status, why=d.get("why"), reason=d.get("full"))
    if held:
        out["cautions"].append(
            f"counted against your per-name cash limit beside the new put: {_n(len(held), 'put')} "
            f"already open on {sym} — {_open_puts_words(held)}")
    elif held is None:
        out["cautions"].append(
            f"your positions could not be read, so any put already open on {sym} is not counted "
            "against your per-name cash limit")
    k = _num(strike)
    if k is not None:
        out["obligation"] = k * 100.0 * n
        fit = out["fit_strike"]
        over = (k * 100.0 * n + open_usd > cap) if cap is not None else (
            fit is not None and k > fit if d.get("why") == "cap" else False)
        if over and held and cap is not None:
            # her limit is per NAME: the puts already open on it are counted too
            new = (f"a {_g(k)} put obligates {_money(k * 100.0)} a contract" if n == 1 else
                   f"{n} contracts of the {_g(k)} put obligate {_money(k * 100.0 * n)}")
            fit_n = math.floor(room / (100.0 * n))
            fits = (f"no strike fits {'beside them' if n == 1 else f'at {n} contracts beside them'}"
                    if fit_n < 1 else
                    f"{'a put' if n == 1 else f'at {n} contracts a put'} at or below the "
                    f"{_g(fit_n)} strike would fit beside {'it' if len(held) == 1 else 'them'}")
            return dict(out, status="over_name_cap", why="cap", reason=(
                f"{new}; with {_open_puts_words(held)} already open on {sym}, the name would "
                f"carry {_money(k * 100.0 * n + open_usd)}, over your per-name cash limit of "
                f"{_money(cap)} — {fits}"))
        if over and n > 1:
            # the count she asked for is what her limit is tested against
            limit = f" of {_money(cap)}" if cap is not None else ""
            fit_n = math.floor(cap / (100.0 * n)) if cap is not None else None
            fits = ("" if fit_n is None else
                    f" — no strike fits at {n} contracts" if fit_n < 1 else
                    f" — at {n} contracts a put at or below the {_g(fit_n)} strike would fit")
            return dict(out, status="over_name_cap", why="cap", reason=(
                f"{n} contracts of the {_g(k)} put obligate {_money(k * 100.0 * n)}, over your "
                f"per-name cash limit{limit}{fits}"
                + (f"; one contract fits at or below the {_g(fit)} strike" if fit is not None
                   else "")))
        if over:
            limit = f" of {_money(cap)}" if cap is not None else ""
            return dict(out, status="over_name_cap", why="cap", reason=(
                f"a {_g(k)} put obligates {_money(k * 100.0)} a contract, over your per-name "
                f"cash limit{limit}"
                + (f" — a put at or below the {_g(fit)} strike would fit" if fit is not None
                   else "")))
    if d.get("why") == "cap":
        out["cautions"].append(
            f"today's readout lists {sym} as over your per-name cash limit at the current share "
            "price" + (f"; only a put at or below the {_g(out['fit_strike'])} strike fits"
                       if out["fit_strike"] is not None else ""))
        if k is None:
            return dict(out, status="over_name_cap", why="cap", reason=d.get("full"))
    return dict(out, ok=True, status="available")
