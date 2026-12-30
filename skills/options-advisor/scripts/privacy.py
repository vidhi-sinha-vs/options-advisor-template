"""Privacy gate — deterministic enforcement of the never-sync-financials rule.

Why this exists (audit 2026-07-29, finding F-A1): the rule was stated in three
places — `reference/USAGE-TRACKING.md:28-29`, `reference/METRICS.md:54`
("Absolute"), and the 2026-07-24 audit's standing rule — and enforced in none.
Five fresh violations landed in the tracked, auto-pushed `memory/INDEX.md`
within three days of the rule being written, plus nine in `usage/events.jsonl`
and four in commit messages. Prose does not hold (P8); this is the gate (P9).

What is BLOCKED: account values, net worth, buying power, position sizes,
share/contract counts and dollar P&L — the figures that describe *her book*.
What is ALLOWED: rule caps (the `_ALLOWED_CAPS` allowlist), percentages,
per-contract market math, and public-company financials.

Counts were named by the rule and unchecked until 2026-11-24 (audit F-C6): 37
descriptions in the tracked index carried a contract count as an `x<n>` after
a strike. See `_count_violations` for what is and is not a position count.

The distinction is contextual, so this is a heuristic — but a deterministic,
tunable, fail-closed one that surfaces its reasoning. False positives are
reported to the user, never silently dropped.

Pure functions, no I/O. Used by `usermemory.write_fact` and `usagelog.log_event`
at the write path, and by `scripts/privacy-scan.sh` for staged files and commit
messages.
"""
import re

# Words that mean "this number describes her book, not a rule".
_CONTEXT = (
    r"account|net\s*worth|\bNW\b|buying\s*power|\bBP\b|sleeve|collateral|"
    r"rebased|re-?marked|realized|unrealized|\bP&L\b|\bPnL\b|capture|"
    r"freed|cluster|portfolio|house-?wide|census|equity\s*value|cash\b"
)

# Public-company reporting vocabulary — her book is never described this way,
# and these figures are the point of the fundamentals research facts.
_PUBLIC_CO = (
    r"revenue|rev\b|GAAP|non-?GAAP|margin|net\s*debt|leverage|RPO|EPS|"
    r"mkt\s*cap|market\s*cap|guide|guidance|FCF|OpEx|CapEx|backlog|"
    r"FY\d|Q[1-4]|YoY|QoQ|P/?E\b|PEG|buyback|dividend|ARR|TAM|"
    # QF-014: the gate blocked a research file three times
    # over a company's LONG-TERM DEBT. "net debt" was here; "long-term debt" was
    # not, and the abbreviations FCF/EPS were here without their spelled-out
    # forms. Every term below is a sibling of one already present or the long
    # form of an abbreviation already present — a parity fix, NOT a loosening
    # of what the gate is for. `_CONTEXT` is unchanged, so anything sitting
    # next to account/collateral/sleeve/P&L still trips regardless.
    r"long[-\s]*term\s*debt|total\s*debt|balance\s*sheet|10-[KQ]|"
    r"free\s*cash\s*flow|net\s*income|operating\s*income|"
    # QF-021: the gate blocked a research addendum
    # ten times over a company's GAAP-to-non-GAAP reconciliation line items
    # (transaction costs, SBC, amortization of acquired intangibles,
    # restructuring, inducement — all public-company reporting vocabulary).
    # Same family as QF-014: every term below is a reconciliation-table sibling
    # of vocabulary already present (net income, operating income, GAAP), or
    # the bare/spelled sibling of one (debt; stock-based compensation for SBC).
    # `_CONTEXT` is unchanged — account/collateral/sleeve/BP still trip
    # regardless, and none of these words describe her book.
    r"\bSBC\b|stock[-\s]*based\s*comp\w*|extinguish\w*|restructur\w*|"
    r"amortiz\w*|write-?off|inducement|transaction\s*costs|issuance\s*costs|"
    r"forfeited\s*interest|exchange\s*discount|\bconvert\w*|\bdebt\b|"
    # F-C6 (2026-11-24): "buyback" was here without its verb. Share COUNTS are
    # now judged too, and a company "repurchased 12 million shares" is the
    # commonest public share count there is. Same parity rule as QF-014: the
    # spelled sibling of a term already present, and `_CONTEXT` is unchanged.
    r"repurchas\w*"
)

# matches: $1,234 | $1.5k | $9,999 | $2B | $12,345.00 | ranges like $0.8-1.6B
# and BARE comma-grouped figures: 217,391.55 | 188,240 (synthetic examples)
# QF-015: "(20% of <comma-grouped decimal>)" reached a fact description
# because this pattern required a literal $ — a bare comma-grouped account
# value was never judged at all. Bare tokens are matched here but judged
# more narrowly in find_violations: without a $ sign, a figure reads as money
# only when it carries a decimal part (unit counts are integers) or sits next
# to book-context vocabulary. Tracked research files legitimately carry bare
# integer counts at every magnitude — 1,000,000 satellites, 120,000 wafers,
# 13,318 units — and the QF-014 precedent is that recurring false-positive
# blocks are a defect, not caution.
_MONEY = (r"(?:\$\s?\d[\d,]*(?:\.\d+)?"
          r"(?:\s?-\s?\d[\d,]*(?:\.\d+)?)?"      # ranges: $0.8-1.6B
          r"|(?<![\d.,$])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?!\d))"
          r"(?:[kKmMbB](?![a-zA-Z]))?")

# Rule caps this system legitimately carries in synced text.
_ALLOWED_CAPS = {"300", "600", "1500", "1,500", "10000", "10k", "15000", "15k",
                 "500", "1000", "1k", "5000", "5k"}

# Anything at or above this has no legitimate rule-cap reading in this system
# (the largest written cap is on the allowlist).
_BARE_LIMIT = 10_000

_PROXIMITY = 60  # chars either side of a money token to look for context


def _money_value(tok):
    """Parse a money token to a float, using its largest reading.

    A range like "$0.8-1.6B" carries one magnitude suffix that applies to the
    whole range, so take the LAST number and the trailing suffix — otherwise
    "$0.8" reads as eighty cents and a public-company figure looks private.
    """
    tok = tok.strip()
    suffix = ""
    tail = re.search(r"([kKmMbB])$", tok)
    if tail:
        suffix = tail.group(1).lower()
    nums = re.findall(r"[\d,]*\.?\d+", tok)
    if not nums:
        return None
    try:
        v = float(nums[-1].replace(",", ""))
    except ValueError:
        return None
    return v * {"k": 1e3, "m": 1e6, "b": 1e9}.get(suffix, 1)


def _normalized(tok):
    # Commas are stripped so the cap allowlist is grouping-insensitive:
    # "$10,000", "$10k", and bare "10,000" all read as the same cap.
    return re.sub(r"[\s$,]", "", tok).lower()


# --- position counts (audit 2026-11-24, F-C6) --------------------------------
#
# The standing rule forbids "position sizes, share/contract counts" in synced
# text. Two shapes carry them:
#
#   an `x<n>` multiplier  — "<strike>C x<n>", "x<n> (rollover)"
#   a counted unit        — "<n> shares", "<n> contracts", "<n> lots"
#
# The first is NOT banned outright, and that is measured, not assumed: in the
# tracked usage log the same token after a TOOL name means "called n times"
# (170 of 272 occurrences at the audit), and plotting code names coordinates
# x0/x1. Refusing every `x<n>` would break `usagelog.log_event` for its most
# common idiom and block commits of the engine. So an `x<n>` is a position
# count only when it is ATTACHED to a position: the token before it is a
# strike, an instrument or a fill price, or the token after it is an
# instrument or the account the contracts sit in.

_COUNT_KIND = "position_count"
_COUNT_RULE = ("position sizes and share/contract counts stay out of synced "
               "text (reference/MEMORY.md, Privacy) — the count belongs in the "
               "gitignored body")

_INSTRUMENT = r"calls?|puts?|contracts?|tickets?|LEAPS?|spreads?|shares?|lots?|CCs?|CSPs?|PMCCs?"

# x3 | x 3 | ×3 — one to three digits, not a decimal (x1.5 is a ratio) or a
# longer token (x2026, x3D). Never preceded by a word character or a dot, so
# "2x", "1.5x", "0x3F" and "9800X3D" are not candidates at all.
_X_COUNT = re.compile(r"(?<![\w.])[xX×]\s?(\d{1,3})(?!\w|[.,]\d)")

_X_ATTACHED_BEFORE = re.compile(
    r"(?:\d\s?[CP]"                        # a strike: 330C, 47.5P
    r"|\b(?:" + _INSTRUMENT + r")"         # the instrument itself: calls x4
    r"|(?:@\s?\$?|\$)\d+(?:\.\d+)?"        # a fill price: @ 4.20, $4.20
    r"|\b\d+\.\d{2}"                       # a price written with cents: 4.20
    r")\)?\s*$", re.I)

_X_ATTACHED_AFTER = re.compile(
    r"^\s*\(?\s*(?:" + _INSTRUMENT +
    r"|roll\w*|IRA|Roth|HSA|taxable|brokerage|account|acct|"
    r"TradeStation|Robinhood|Fidelity)\b", re.I)

# "<n> shares|contracts|lots", with an optional magnitude word so a company's
# "12 million shares" is read at its real size. Plural units only, plus the
# singular for exactly one ("1 contract") below: the singular after any other
# number is nearly always a modifier, not a count — "her 2.0 share line",
# "a 250-contract page limit", "7 of 9 contract metrics" (all real, all in
# tracked files).
_UNIT_COUNT = re.compile(
    r"(?<![\w.:/§$])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(\s*(?:million|billion|mm|bn|[MBK])\b)?"
    r"\s*-?\s*(shares|contracts|lots)\b", re.I)
_ONE_UNIT = re.compile(r"(?<![\w.:/§$,-])(1)()\s+(share|contract|lot)\b(?!\s*[-/=])", re.I)

# A cap is a rule, and rule caps have always been legal here ("max 7
# contracts (her cap)" is a standing allowed fixture). Only vocabulary that
# touches the count counts: "<= 13% of house-wide <n> sh" is still a holding.
_CAP_BEFORE = re.compile(
    r"(?:\bmax(?:imum)?|\bcap(?:ped)?|\blimit(?:ed)?|\bceiling|\bat\s+most|"
    r"\bup\s+to|\bno\s+more\s+than|<=?|≤)(?:\s+(?:of|at|is|to))?[\s:=~]*$", re.I)
_CAP_AFTER = re.compile(r"^\s*(?:max(?:imum)?|cap|ceiling|limit)\b", re.I)

_MAGNITUDE = {"million": 1e6, "mm": 1e6, "m": 1e6, "billion": 1e9, "bn": 1e9,
              "b": 1e9, "k": 1e3}

# The contract multiple. "1 contract = 100 shares" and "premium x100" are
# per-contract market math, which this gate has always allowed.
_MULTIPLE = 100


def _count_value(num, magnitude=""):
    try:
        return (float(num.replace(",", ""))
                * _MAGNITUDE.get((magnitude or "").strip().lower(), 1))
    except ValueError:
        return None


def _is_public_scale(val, text, start, end):
    """A share count that is a company's, not hers — the money rule's logic.

    Billions never describe her book. At millions the money rule asks for
    reporting vocabulary nearby before it believes a figure is public, and a
    count is held to the same standard.
    """
    if val is None:
        return False
    if val >= 1e9:
        return True
    window = text[max(0, start - _PROXIMITY): end + _PROXIMITY]
    return val >= 1e6 and bool(re.search(_PUBLIC_CO, window, re.I))


def _count_violations(text, taken=()):
    """Position counts in `text`. `taken` = spans another rule already reported."""
    out = []

    def overlaps(m):
        return any(m.start() < e and s < m.end() for s, e in taken)

    for m in _X_COUNT.finditer(text):
        if int(m.group(1)) == _MULTIPLE:
            continue
        if not (_X_ATTACHED_BEFORE.search(text[:m.start()])
                or _X_ATTACHED_AFTER.search(text[m.end():])):
            continue
        tok = m.group(0)
        out.append({"kind": _COUNT_KIND, "match": tok,
                    "why": f"{tok!r} is a count attached to a contract — {_COUNT_RULE}"})

    for pattern in (_UNIT_COUNT, _ONE_UNIT):
        for m in pattern.finditer(text):
            if overlaps(m):
                continue
            num, magnitude, unit = m.group(1), m.group(2), m.group(3).lower()
            val = _count_value(num, magnitude)
            if not val:
                continue                       # "OI-0 contracts": none is not a size
            if unit == "shares" and not magnitude and val == _MULTIPLE:
                continue                       # the bare contract multiple
            if unit != "shares" and re.fullmatch(r"(?:19|20)\d\d", num):
                continue                       # "the Jan-2028 contracts"
            if (_CAP_BEFORE.search(text[:m.start()])
                    or _CAP_AFTER.search(text[m.end():])):
                continue                       # a rule cap, not a holding
            if _is_public_scale(val, text, m.start(), m.end()):
                continue
            tok = m.group(0)
            out.append({"kind": _COUNT_KIND, "match": tok,
                        "why": f"{tok!r} is a share/contract count — {_COUNT_RULE}"})
    return out


def find_violations(text):
    """Return a list of {kind, match, why} for private financials in `text`.

    Empty list means clean. Never raises on odd input.
    """
    if not text:
        return []
    text = str(text)
    out = []

    # 1. Money tokens judged by size and surrounding context.
    for m in re.finditer(_MONEY, text):
        tok = m.group(0)
        val = _money_value(tok)
        if _normalized(tok) in _ALLOWED_CAPS:
            continue

        window = text[max(0, m.start() - _PROXIMITY): m.end() + _PROXIMITY]
        has_ctx = re.search(_CONTEXT, window, re.I)

        # Public-company financials: skip when reporting vocabulary is nearby,
        # or when the figure is in billions (her book never is).
        if val is not None and val >= 1e9:
            continue
        if (val is not None and val >= 1e6
                and re.search(_PUBLIC_CO, window, re.I)):
            continue

        # A token with no $ sign is dollar-like only when it carries a decimal
        # part (account values come off the broker with cents; unit counts —
        # satellites, wafers, shipments — are integers). A bare integer still
        # trips below via has_ctx when book vocabulary sits next to it.
        dollar_like = "$" in tok or "." in tok

        if dollar_like and val is not None and val >= _BARE_LIMIT:
            out.append({"kind": "account_value", "match": tok,
                        "why": f"{tok} is above the ${_BARE_LIMIT:,.0f} bare limit — "
                               "no rule cap in this system reaches it"})
        elif has_ctx:
            out.append({"kind": "account_value", "match": tok,
                        "why": f"{tok} sits next to {has_ctx.group(0)!r} — reads as "
                               "her book, not a rule cap"})

    # 2. Share counts of three or more digits = a position size.
    taken = []
    for m in re.finditer(r"\b(\d{1,3}(?:,\d{3})+|\d{3,})(?:\.\d+)?\s*-?\s*(sh\b|shares?\b)",
                         text, re.I):
        spelled = m.group(2).lower().startswith("share")
        val = _count_value(m.group(1))
        # F-C6: two allowances the count rule below also makes, applied here so
        # the two rules cannot disagree about the same words — the bare
        # contract multiple ("would you accept buying 100 shares at the
        # strike?" is strategy text, not a holding), and a company's share
        # count next to reporting vocabulary. The abbreviated `sh` form gets
        # neither: it is how a lot is written, never how a filing is quoted.
        if spelled and (val == _MULTIPLE
                        or _is_public_scale(val, text, m.start(), m.end())):
            continue
        taken.append(m.span())
        out.append({"kind": "position_size", "match": m.group(0),
                    "why": f"{m.group(0)!r} is a share count — position sizes stay "
                           "in gitignored bodies"})

    # 3. Smaller counts, and counts attached to a contract (audit F-C6).
    out.extend(_count_violations(text, taken))

    return out


def is_clean(text):
    """True when `text` carries no private financials."""
    return not find_violations(text)


def assert_clean(text, field, where=""):
    """Raise ValueError naming the field when `text` carries private financials.

    Used at the write path so a violation never reaches a synced file.
    """
    v = find_violations(text)
    if v:
        bullets = "\n".join(f"  - {x['why']}" for x in v)
        loc = f" ({where})" if where else ""
        raise ValueError(
            f"privacy gate: {field}{loc} carries private financials.\n{bullets}\n"
            "Move the figure to the fact BODY (gitignored) and keep the "
            "description/log qualitative. See reference/USAGE-TRACKING.md:28-29."
        )
    return text


def scan_lines(text):
    """Scan multi-line text, returning [(lineno, violation), ...] 1-indexed."""
    found = []
    for i, line in enumerate(str(text).splitlines(), 1):
        for v in find_violations(line):
            found.append((i, v))
    return found
