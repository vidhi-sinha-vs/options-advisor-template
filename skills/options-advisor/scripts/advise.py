"""The gates get a caller: build the candidate, run the gates, search forward
inside the regime's own band (audit 2026-11-24, F-C9; phase 2).

WHY THIS MODULE EXISTS. `filter.evaluate_candidate`, `regime.recommend` and
most of `bookrisk` had no caller in `scripts/` — every advise turn
hand-assembled the gate inputs. That is how `return_20d` once went missing
(two names read `trade` after falling more than 40%) and later `structure`
(cash-secured puts gated on the covered-call branch). The
functions listed below close it; none of them places, routes or simulates
anything, and the only writers are `record`, `record_ruling` and `resolve` —
each only through `ledger`, under `<store_dir>/ledger/`.

THE DESIGN RULE (the rebuild of 2026-11-24). Three reviews
in a row found `find_trades` and `gate` holding their own copy of eligibility
rules the daily scan and `readout.render_scan` already get right, each copy
missing one more rule — so a trade could read `pass` / `presentable` that the
readout, on the same data, shows as unavailable. There is now ONE source of
truth: a name, an account and a contract count are eligible here ONLY IF the
same scan and store make them available in the readout, computed by the same
functions. This module asks; it does not decide:

    is there something free to write a call   readout._income_decision, read
      against, and how many contracts         through readout.eligibility
    at which account, for which structure     readout.income_for (the scan's own
      (shares for a covered call, a long        per-account tally,
      call for a PMCC), approved for options    readout.account_capacity)
    is a put on the name available today      readout._put_decision, via
                                              readout.eligibility
    does this strike fit her per-name cash    readout.put_for
      limit, and which strike would
    the same blocks when no scan is on file   readout.eligibility_blocks (the
                                              scan's own functions, run now)
    the delta and days bands — for a search   _delta_fail / _days_fail (here;
      row AND a strike she names              one test, two callers)

`gate` carries the answer as `eligibility` / `contracts_available`;
`find_trades` turns "not available" into a symbol-level row (`no_capacity`,
`not_approved_account`, `over_iv_ceiling`, `not_in_put_view`) before any chain
is read, and a put strike over her cash limit into an `over_name_cap` row.

THE FUNCTIONS:

    load_scan(store_dir, today=None)
        the day's persisted scan, or None when there is none or it is stale.

    build_candidate(symbol, structure, *, scan_entry=None, memory_dir, store_dir, ...)
        fills every gate input the repo already knows and says where each came
        from. It NEVER invents a value: what it cannot source lands in
        `missing` (the data layer can supply it) or `asked` (only she can), and
        every standing answer it reused is listed in `assumed` with the fact
        it came from, so the model can say "assuming X as before". With no
        scan entry it fetches the name's market context itself; a trend or a
        return figure is never a question for her.

    gate(bundle, *, store_dir, memory_dir, account_value=None, ...)
        completeness -> filter.evaluate_candidate -> (if not a reject)
        regime.recommend -> her call-writing rules -> size caps -> the
        book-level checks. An incomplete candidate is NOT gated. The size and
        book inputs it is not handed it loads itself (today's scan, the latest
        account snapshots); a check that still lacks an input reads "not run:
        <input missing>" — never "passed" — and one plain line names them all.

    find_trades(symbols, structure, *, scan, ..., chain_for, max_per_symbol=4)
        the BOUNDED forward search. Per symbol: build + gate; if the gate does
        not reject, take the delta band and the days band `regime.recommend`
        returned — exactly, never widened — and from the chain evaluate the
        contracts inside both bands on the two nearest expiries, at most
        `max_per_symbol`, chosen by closeness to the band midpoint and never
        by premium, plus (for calls) her second row: the "shield end", the
        lowest delta still inside the band on the nearest expiry. EVERY
        symbol and every contract considered comes back with a status and a
        reason; rejects sit beside passes. That list is the anti-shopping
        guarantee: there is no loop that runs until something passes.

        A row is "pass" only if it also clears three rules of hers the gate
        module does not hold (review 2026-11-24):
          blocked_open_loss_line  an open short call on the name is at or past
                                  her loss line on her stored marks — one
                                  symbol-level row, no chain is read, and
                                  `decisions_first` says close / roll / accept
                                  comes first;
          below_breakeven         the strike is under the package breakeven of
                                  an underwater long call (PMCC);
          over_pacing_cap         a NEW ticket (name + expiry, at the account
                                  it would be written at) would go over a
                                  weekly, daily, open or per-cluster cap; an
                                  add-on to a ticket already open there is
                                  not new.
        Each reads "not run: <what is missing>" when its input is unavailable.

        And a PUT row is "pass" only once it is funded (second review,
        2026-11-24 — the search passed puts obligating several times the cash):
          over_buying_power        strike x 100 for one contract, with EVERY
                                   short put already open at that account
                                   (all expiries: they are all collateral at
                                   once), is more than the cash of the account
                                   being used — each account alone, never pooled;
          not_tested_buying_power  no cash figure is on file to test it with.
        The same holds for her rent floor when it IS on file and a chain row
        carries no price to test it with: `not_tested_rent_floor`, not a pass.
        And for two rules about a name that already has a short call open
        (review pass 4, 2026-11-25):
          not_tested_loss_line     her loss line is on file and could not be
                                   applied to the call that is open (no cost
                                   basis or mark on its record, or the fact
                                   holding the line cannot be read);
          coverage_bound           an add-on — a call on a name with a short
                                   call open at ANY account — while the
                                   name's IV percentile is under its floor, or
                                   has not been read — her rule holds coverage
                                   at the first tranche; her word in this
                                   conversation (`coverage_bound_override`)
                                   lifts it for this ask, and the row says so.
        And three more (review pass 5, 2026-11-25):
          not_tested_iv_percentile a call on a name whose IV percentile has
                                   not been read — her rule: the read is
                                   mandatory and comes first;
          over_cluster_cap         a put that, with the short puts already
                                   open, takes a cluster it belongs to over
                                   her short-put cluster cap;
          not_tested_cluster_cap   that cap is on file for the name's cluster
                                   and could not be applied.
        The result also carries `pacing_room`: how many NEW tickets still fit
        across the whole answer (each row passes alone), and every in-band row
        carries `cautions`, `new_ticket` and `not_applied`. `replaces=` searches
        a roll's new short leg (the docstring of `find_trades`).

    record(store_dir, result, *, shown=None, skill_sha=None, model=None, made_at=None)
        the ledger glue — it writes only under `<store_dir>/ledger/`, through
        `ledger.record_proposal`. It freezes what the search said before any
        outcome exists: one `proposal` per symbol with pass rows (only the
        rows marked `shown`, when that is given), one `gate_reject` per
        rejected symbol whose mechanical control could be priced; anything
        else is counted under `unrecordable` with the reason. A gate result
        that is not `presentable` is never frozen as a proposal.

    For a ruling on a position she already holds ("should I close this?"):

    long_call_premium_split(position, spot, r, today=None)
        her stored mark on a long call, cut into intrinsic value, interest
        carry and volatility premium — never a model price.
    loss_side_review_for(position, store_dir, memory_dir)
        `bookrisk.loss_side_review` for one short option she holds, with the
        credit, mark and count read from its record and her loss multiple
        from `book-risk-params`; `reason` says what was missing.
    record_ruling(store_dir, symbol, label, *, ref_price, review_date=None, ...)
        freezes a hold / exit / roll / close ruling on the ledger.
    resolve(store_dir, symbol, status, *, label=None, fill=None, at=None)
        records what she did with the latest unresolved proposal on a name.

WHAT IS NOT A PASS (second review, 2026-11-24, and the rebuild). The ways a
result could read as passing while one of her rules was never applied:
    * nothing in the readout makes it available: a call with no free,
      executable capacity at the account used; a put on a name that is not on
      today's put list, or over her IV ceiling, or at a strike over her
      per-name cash limit — and "not read" (no scan to read it from) is not a
      pass either;
    * a strike she names that sits outside the delta band (the regime band
      tightened by the gate's own ceiling) or the days band, or whose delta
      cannot be established (none on the contract, no IV to compute it from);
    * a structure outside `SUPPORTED_STRUCTURES` (a long call, a buy-write, a
      roll, a put credit spread …) is `unsupported` everywhere — bundle, gate
      verdict, one search row per symbol — and nothing is run for it;
    * a cash-secured put is tested against buying power: per row in the
      search, and in `gate` it is `presentable: False` until a strike has
      been tested against a cash figure;
    * a strike she names meets the same rent floor a search row meets
      (`gate(contract=...)`), and its expiry runs the roll-path check;
    * a confirmed earnings date that came from a broker is said on the search
      rows themselves (`cautions`), not only under the gate result.
And (review pass 4, 2026-11-25 — a review of the prompt that drives this):
    * a strike she names is tested for the COUNT she names
      (`contract["contracts"]`; one when left out, and the result says "checked
      for one contract"): more calls than are free is a rule break, and a put's
      cash, per-name limit and assignment-cash tests are strike x 100 x count;
    * a put is funded only at an account whose own assignment ruling for the
      name is "yes" — with no account named, cash at an account that has no
      ruling line funds nothing and its ruling is asked for (`incomplete`),
      never borrowed from another account's line;
    * an add-on on a name whose open call could not be compared with her loss
      line is `not_tested_loss_line`, and one her IV-percentile rule binds at
      the first tranche is `coverage_bound`;
    * the earnings dates of the name's cluster peers inside the expiry are on
      a strike she names as well as on every search row (`peer_prints`, with
      one plain sentence that is never silently empty);
    * a credit at or above the share price (the strike, for a put) is refused
      as not a per-share figure rather than tested against her rent floor.
And (review pass 5, 2026-11-25 — a fifth fresh-context review):
    * her per-name cash limit counts every put ALREADY OPEN on the name (any
      account, any expiry) beside the new one, and a new put is funded only
      from the cash left after every put open at that account;
    * a put that takes its cluster over her short-put cap is a rule break
      (`over_cluster_cap`), tested with the new put counted;
    * "an open ticket" has ONE definition (`_open_ticket`), read the careful
      way by each rule: an add-on, for the coverage binding, is a call on a
      name with a call open at ANY account; a call at an account with no call
      open on that name and expiry is a NEW ticket there, for the ticket caps;
    * a call whose IV percentile was never read is `not_tested_iv_percentile`
      and not presentable; a reading under its floor on a first call is said
      on the row — no smaller size is computed anywhere, so none is invented;
    * a cash figure handed in for a put with no account named is a question
      (`incomplete`, `cash_account`), not a test;
    * a roll's new short leg is gated as a REPLACEMENT (`contract["replaces"]`,
      `find_trades(replaces=...)`), not as an add-on.

WHAT NO CHECK HERE APPLIES (`not_applied`, the structural half of pass 5).
Closing each gap as it is found did not stop the class, so every `gate` and
`find_trades` result now says, itself, which of her standing rules these
checks do NOT test: `not_applied`, a list of {"rule", "source", "plain", "how"} built
from ONE table (`_NOT_APPLIED`, keyed by the kind of structure), with a
closing line of `plain`. A rule leaves that table only when code here tests
it. `record` freezes the rule names under `context["not_applied"]`.

`gate`'s `presentable` is the one field to read before showing a result as
passing — it means the result passed every check that ran and none that had
something to apply failed to run, NOT that every rule of hers was applied
(`not_applied`); `verdict` alone is about the name.

STANDING ANSWERS (assume and SAY so, never ask again):
    assignment   the machine-read `assignment-rulings` fact, lines
                 `<broker> <TICKER>: yes|no` (`parse_assignment_rulings`)
    own it       True when the name is held in the store, or is on the
                 `own_worthy` list of `csp-lens-params`
    risk level   `weekly-risk-level`: `CURRENT: Level <n>` in the description,
                 or a body line `current_level: <n>` — never defaulted; the
                 entry says whether it was declared THIS week
                 (`declared_this_week`, from the fact's `updated` date)
    IV floor     the gate's semiconductor IV-percentile floor for a name in
                 the `ai-semis` cluster of `book-risk-params`, its general
                 floor otherwise (`is_semi`); said once a percentile is read,
                 and labelled when the cluster map could not be read
Each lands in `assumed` with where it came from; an answer whose fact she has
not confirmed (`source` other than `stated`) says "not yet confirmed by her".
Every `missing` entry carries `ask_her`: True for what only she can supply (a
date to confirm), False for what the market data lacks.

Every threshold here is IMPORTED from the rule that owns it (`regime`,
`filter`, the `overwrite-entry-floor` fact via `screener`). This module
authors no strategy number.
"""
import math
import re
from datetime import date, datetime, timedelta, timezone

import bookrisk
import completeness
import filter as _filter            # the engine's gate module (shadows the builtin on purpose)
import optmath
import portfolio
import readout
import regime
import screener
import usagelog
from datastore import is_open, load_positions, load_snapshots, option_side, signed_contracts
from readout import (_PACING_CAPS, _d, _l, _n, _normalize, _num, _pacing, _plain, _short_reason,
                     _to_date, earnings_source_caution, earnings_source_kind)
from usermemory import get_fact

_STATUSES = ("pass", "rejected", "incomplete", "outside_band", "no_chain",
             "blocked_open_loss_line", "below_breakeven", "over_pacing_cap",
             "over_buying_power", "not_tested_buying_power", "not_tested_rent_floor",
             # review pass 4 (2026-11-25): an add-on whose loss-line guard could not
             # run, and an add-on her IV-percentile rule binds at the first tranche
             "not_tested_loss_line", "coverage_bound",
             # review pass 5 (2026-11-25): a call whose IV percentile was never read,
             # and a put that takes its cluster over her short-put cap (or whose
             # cluster cap, on file, could not be applied to it)
             "not_tested_iv_percentile", "over_cluster_cap", "not_tested_cluster_cap",
             # review pass 6 (2026-11-25): a breakeven or a ticket cap that had something
             # of hers to apply and could not run; a declared Level 1 (no new trades)
             "not_tested_breakeven", "not_tested_pacing", "level_1_no_new_trades",
             # review pass 7: no risk level could be read, so Level 1 was never applied
             "not_tested_risk_level",
             "unsupported",
             # what the readout's own eligibility says (advise-rebuild, 2026-11-24)
             "no_capacity", "not_approved_account", "over_name_cap", "over_iv_ceiling",
             "not_in_put_view")

# The structures this path covers — ONE explicit set, matched after
# `_norm_structure` (lower-case, "-" and " " folded to "_"). The covered-call
# and cash-secured-put names are the gate module's own alias sets; the two PMCC
# names are the ones the breakeven rule here has always read. Anything else is
# refused as `unsupported`: it used to fall through to the covered-call table
# and come back "trade" (review 2026-11-24), and a "put" substring read a put
# credit spread as a cash-secured put.
_PMCC_STRUCTURES = ("pmcc", "poor_mans_covered_call")
_CALL_STRUCTURES = tuple(sorted(_filter._COVERED_CALL_ALIASES)) + _PMCC_STRUCTURES
_PUT_STRUCTURES = tuple(sorted(_filter._CSP_ALIASES))
SUPPORTED_STRUCTURES = frozenset(_CALL_STRUCTURES) | frozenset(_PUT_STRUCTURES)
_AUTO_FIELDS = ("price_regime", "iv_regime", "return_20d", "chain_liquid")
_USER_FIELDS = ("own_business_6_18mo", "assignment_acceptable")
# `is_semi` is NOT here: it is derived from her cluster map (`_semi_floor`) and
# picks which IV-percentile floor applies, so an override of it would be a way to
# choose the kinder floor (review pass 5) — `build_candidate` refuses one.
_OPTIONAL_OVERRIDES = ("iv_percentile", "iv_rank", "event_vol_sale")
# what a cash figure handed in (`available_cash=`) is: cash before the collateral
# of the puts already open (the default — nothing on file can tell the two apart),
# or the broker's buying power, already net of it (the caller's statement)
CASH_BASES = ("cash", "buying_power")
# Every override is ONE NAME'S answer except her risk level: passed flat to a
# search of several names it used to be applied to all of them (one name's IV
# percentile read as every name's — review 2026-11-24).
_SEARCH_WIDE_OVERRIDES = ("risk_level",)
_SEMI_CLUSTER = "ai-semis"          # the cluster of `book-risk-params` that takes the semis floor
# Her one-word override of the first-tranche coverage binding (`_coverage_binding`):
# one name's answer, for this ask only — never a gate input, never a standing answer.
_COVERAGE_OVERRIDE = "coverage_bound_override"
_BOOK_RISK_FACT = "book-risk-params"

_ASSIGNMENT_FACT = "assignment-rulings"   # machine-read: `<broker> <TICKER>: yes|no` lines
_RISK_FACT = "weekly-risk-level"
_ASSIGNMENT_LINE = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9_-]*)\s+([A-Za-z][A-Za-z0-9.\-]{0,11})\s*:\s*(yes|no)$", re.I)
_UNCONFIRMED = "not yet confirmed by her"


def parse_assignment_rulings(body):
    """Parse the `assignment-rulings` fact body: `<broker> <TICKER>: yes|no` lines.

    Returns {broker: {TICKER: bool}}. `#` comments (whole-line or trailing) and
    blanks are skipped. The never-guess contract of every fact parser here: a
    malformed line raises ValueError NAMING the line — prose is never read as
    a ruling — and a second line for the same account and name is a CONFLICT
    to resolve, never a case of the later line silently winning.
    (Exported so `usermemory` can register it as this fact's write-time parser.)
    """
    out = {}
    for i, raw in enumerate(str(body).splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        m = _ASSIGNMENT_LINE.match(line)
        if not m:
            raise ValueError(f"line {i} is not a '<broker> <TICKER>: yes|no' line: {raw.strip()!r}")
        broker, sym, yes = m.group(1).lower(), m.group(2).upper(), m.group(3).lower() == "yes"
        if sym in out.setdefault(broker, {}):
            raise ValueError(f"{broker} {sym} appears twice (line {i}) — two rulings for one "
                             "account and name is a conflict to resolve, never a silent overwrite")
        out[broker][sym] = yes
    return out


def _confirmed(entry, fact):
    """Mark an assumed entry whose fact she has not confirmed as hers."""
    if (fact or {}).get("source") != "stated":
        entry["note"] = _UNCONFIRMED
    return entry


_AUTO_WHY = {
    "price_regime": "the trend reading — not on the scan entry; fetch a market context",
    "iv_regime": "the premium reading against the stock's own history — not on the scan entry; "
                 "fetch a market context",
    "return_20d": "the 20-session return behind the decline-speed check — not on the scan "
                  "entry; fetch a market context",
    "chain_liquid": "whether the options chain is liquid — the scan did not confirm it; fetch "
                    "a market context",
}


def _norm_structure(structure):
    return str(structure or "").lower().replace("-", "_").replace(" ", "_")


def _contract_type(structure):
    """'call' | 'put' for a supported structure (`SUPPORTED_STRUCTURES`), else ValueError."""
    s = _norm_structure(structure)
    if s in _PUT_STRUCTURES:               # an explicit alias set, never a "put" substring
        return "put"
    if s in _CALL_STRUCTURES:
        return "call"
    raise ValueError(_unsupported_reason(structure))


def _unsupported_reason(structure):
    """The plain refusal for a structure outside `SUPPORTED_STRUCTURES`."""
    named = f"'{_plain(structure, 60)}'" if str(structure or "").strip() else "no structure named"
    return (f"Not checked: {named} is not a structure these checks cover. They cover a covered "
            "call, a call written against a long-dated call you hold, and a cash-secured put — "
            "nothing was run for this one, so it is neither passed nor turned down. The "
            "structure names accepted are: " + ", ".join(sorted(SUPPORTED_STRUCTURES)) + ".")


def _iso(today):
    return (_to_date(today) or date.today()).isoformat()


# ------------------------------------------------------------- scan lookup

def load_scan(store_dir, today=None):
    """The day's persisted scan (`<store_dir>/scan/last_scan.json`), or None.

    None when no scan is on file, when it is stale by the screener's own rule
    (`screener.scan_is_stale` — not scanned today), or when the file cannot be
    read. A pure reader: it never runs a scan. With None, pass `scan=None` to
    `find_trades` (or `scan_entry=None` to `build_candidate`) and each
    candidate's market context is fetched instead.
    """
    import json
    import os
    try:
        if screener.scan_is_stale(str(store_dir), _iso(today)):
            return None
        with open(os.path.join(str(store_dir), "scan", "last_scan.json")) as f:
            scan = json.load(f)
    except Exception:  # noqa: BLE001 — an unreadable stamp is not a scan
        return None
    return scan if isinstance(scan, dict) else None


def scan_entry_for(scan, symbol):
    """Everything today's scan knows about one name, as one flat entry (or None).

    Reads the live result or the persisted stamp. `chain_liquid` is set True
    only where the scan PROVED it: the name is ranked (the liquidity screen is
    a hard filter), or it was excluded for trend — the screen that runs AFTER
    liquidity (order pinned by test). An illiquid or unfetched name leaves the
    field absent, so the candidate reads incomplete rather than guessed.
    """
    if not isinstance(scan, dict) or not symbol:
        return None
    sym = str(symbol).upper()
    r = _normalize(scan)
    out, sources = {"symbol": sym}, []

    def take(e, keys, source):
        got = False
        for k in keys:
            if out.get(k) is None and e.get(k) is not None:
                out[k] = e[k]
                got = True
        if got:
            sources.append(source)

    keys = ("price_regime", "iv_regime", "return_20d", "spot", "atm_iv", "realized_vol_12m")
    for e in _l(r.get("ranked")):
        if str(e.get("symbol", "")).upper() == sym:
            take(e, keys, "ranked")
            out["chain_liquid"] = True
            sources.append("liquidity: passed the scan's liquidity screen")
    for e in _l(_d(r.get("overwrite_lens")).get("candidates")):
        if str(e.get("symbol", "")).upper() == sym:
            take(e, keys, "income view of holdings")
    for e in _l(_d(r.get("technical_readout")).get("entries")):
        if str(e.get("symbol", "")).upper() == sym:
            take(e, ("price_regime", "return_20d", "spot"), "per-name trend numbers")
    for e in _l(r.get("excluded")):
        if str(e.get("symbol", "")).upper() != sym:
            continue
        reason = str(e.get("reason") or "")
        out["excluded_reason"] = _plain(reason, 140)
        if reason.lower().startswith("downtrend") and out.get("chain_liquid") is None:
            out["chain_liquid"] = True
            sources.append("liquidity: passed the scan's liquidity screen before the trend screen")
    if len(out) == 1:
        return None
    out["sources"] = sources
    return out


def _scan_spots(scan):
    r = _normalize(scan) if isinstance(scan, dict) else {}
    spots = {}
    for block in (_l(_d(r.get("technical_readout")).get("entries")), _l(r.get("ranked")),
                  _l(_d(r.get("csp_lens")).get("entries"))):
        for e in block:
            if e.get("symbol") and _num(e.get("spot")) is not None:
                spots.setdefault(str(e["symbol"]).upper(), e["spot"])
    return spots


# --------------------------------------------------------- build_candidate

def _assignment(memory_dir, sym, kind, held, broker):
    """(value, assumed entry | None, note) for `assignment_acceptable`.

    The account matters: a call is written where the shares (or the long call)
    sit, so the ruling read is that account's. With no account to go on (a put,
    or a name not held) every account's line for the name must agree. A missing
    fact, a missing line or accounts that disagree are ASKED — never resolved.
    """
    fact = get_fact(str(memory_dir), _ASSIGNMENT_FACT)
    if fact is None:
        return None, None, f"the {_ASSIGNMENT_FACT} fact is not on file"
    try:
        rulings = parse_assignment_rulings(fact["body"])
    except ValueError as exc:
        return None, None, f"the {_ASSIGNMENT_FACT} fact is malformed ({_plain(exc, 140)})"
    if broker:
        accounts = [str(broker).lower()]
    else:
        accounts = sorted(b for b, h in held.items() if b and (h["shares"] or h["long_calls"])) \
            if kind == "call" else []
        if not accounts:
            accounts = sorted(b for b in rulings if sym in rulings[b])
    if not accounts:
        return None, None, f"{_ASSIGNMENT_FACT} has no line for {sym} at any account"
    lines = {b: rulings.get(b, {}).get(sym) for b in accounts}
    missing = [f"{b} {sym}" for b, v in lines.items() if v is None]
    if missing:
        return None, None, (f"{_ASSIGNMENT_FACT} has no '{missing[0]}: yes|no' line"
                            + (f" (nor for {', '.join(missing[1:])})" if missing[1:] else ""))
    said = "; ".join(f"{b} {sym}: {'yes' if v else 'no'}" for b, v in lines.items())
    if len(set(lines.values())) > 1:
        return None, None, f"your accounts differ ({said}) — which account is this for?"
    value = next(iter(lines.values()))
    return value, _confirmed({"field": "assignment_acceptable", "value": value,
                              "fact": _ASSIGNMENT_FACT, "line": said, "accounts": accounts},
                             fact), None


def _ownership(memory_dir, sym, held):
    """(value, assumed entry | None, note) for `own_business_6_18mo`.

    True when she holds it now (shares or a long call in the store) or lists it
    as own-worthy in `csp-lens-params`; otherwise asked. Never False by default."""
    brokers = sorted(str(b) for b, h in held.items() if h["shares"] or h["long_calls"])
    if brokers:
        return True, {"field": "own_business_6_18mo", "value": True, "fact": None,
                      "line": None, "source": f"held in your store at {', '.join(brokers)}"}, None
    fact = get_fact(str(memory_dir), screener._CSP_PARAMS_FACT)
    if fact is None:
        return None, None, (f"not held in the store, and the {screener._CSP_PARAMS_FACT} fact "
                            "(your own-worthy list) is not on file")
    try:
        own_worthy = screener.parse_csp_lens_params(fact["body"])["own_worthy"]
    except ValueError as exc:
        return None, None, (f"not held in the store, and the {screener._CSP_PARAMS_FACT} fact is "
                            f"malformed ({_plain(exc, 120)})")
    if sym in own_worthy:
        return True, _confirmed({"field": "own_business_6_18mo", "value": True,
                                 "fact": screener._CSP_PARAMS_FACT, "line": f"own_worthy: … {sym} …",
                                 "source": "on your own-worthy list"}, fact), None
    return None, None, (f"not held in the store and not on the own-worthy list of "
                        f"{screener._CSP_PARAMS_FACT}")


def _risk_level(memory_dir, today=None):
    """(level, assumed entry | None, note) — the level on file, never one made up here.

    Either her standing level (the fact's description says `STANDING DEFAULT
    since <date>: Level n` and CURRENT names the same n — it stands until she
    changes it), or a weekly declaration, for which the entry says whether THIS
    week's is on file (`declared_this_week`: the fact's `updated` date falls on
    or after the Monday of `today`'s week) and otherwise words it as last
    declared on its date."""
    fact = get_fact(str(memory_dir), _RISK_FACT)
    if fact is None:
        return None, None, f"the {_RISK_FACT} fact is not on file"
    m = (re.search(r"CURRENT:\s*Level\s*(\d+)", str(fact.get("description") or ""), re.I)
         or re.search(r"(?im)^\s*current_level\s*:\s*(\d+)\b", str(fact.get("body") or "")))
    # Two operative values are no value (review pass 8): the description was read
    # first and a body line saying another level — or a second CURRENT clause — was
    # never looked at, so a fact dropped to Level 1 in one place still read Level 3.
    stated = sorted({int(x) for x in re.findall(
        r"CURRENT:\s*Level\s*(\d+)", str(fact.get("description") or ""), re.I)}
        | {int(x) for x in re.findall(r"(?im)^\s*current_level\s*:\s*(\d+)\b",
                                      str(fact.get("body") or ""))})
    if len(stated) > 1:
        return None, None, (f"{_RISK_FACT} states two different levels "
                            f"({' and '.join(f'Level {n}' for n in stated)}) — one of them is "
                            "stale; repair the fact so it carries one")
    if not m:
        return None, None, (f"{_RISK_FACT} carries neither 'CURRENT: Level <n>' in its "
                            "description nor a 'current_level: <n>' line")
    level = int(m.group(1))
    if not 1 <= level <= 5:
        return None, None, f"{_RISK_FACT} reads Level {level}, outside the 1–5 ladder"
    t, updated = _to_date(today) or date.today(), _to_date(fact.get("updated"))
    this_week = updated is not None and updated >= t - timedelta(days=t.weekday())
    # A standing level (the same level every week until she says
    # otherwise) never lapses with the calendar; a weekly declaration does. It
    # counts as standing only when the description's `STANDING DEFAULT … Level n`
    # names the SAME level as CURRENT — a temporary Level 4 written beside the
    # default clause must still read as this week's declaration and lapse.
    desc = str(fact.get("description") or "")
    sm = re.search(r"STANDING DEFAULT\b(?:\s+since\s+(\d{4}-\d{2}-\d{2}))?[^\n]*?\bLevel\s*(\d+)", desc)
    cm = re.search(r"CURRENT:\s*Level\s*(\d+)", desc, re.I)
    standing = bool(sm and cm and int(sm.group(2)) == int(cm.group(1)) == level)
    if standing:
        text = f"Level {level}, her standing level" + (f" since {sm.group(1)}" if sm.group(1) else "")
    elif this_week:
        text = f"Level {level}, declared this week"
    else:
        text = (f"Level {level}, last declared {fact.get('updated') or 'on a date not on file'} — "
                "not declared this week")
    return level, _confirmed({"field": "risk_level", "value": level, "fact": _RISK_FACT,
                              "text": text, "updated": fact.get("updated"),
                              "declared_this_week": this_week, "standing": standing}, fact), None


def _question(field, sym, kind, account=None):
    """The one question for a field only she can answer. `account` names the
    account an assignment ruling is asked for, when it is known — her rulings
    are per account, so the question is too."""
    if field == "risk_level":
        # asked ONLY when no level can be read from her fact — her standing level
        # is never asked for weekly
        return "What is your risk level? None could be read from your weekly-risk-level fact."
    if field == "own_business_6_18mo":
        return f"Would you be content to own {sym} for the next 6–18 months?"
    at = f" at {account}" if account else ""
    if kind == "put":
        return f"Is being assigned {sym} shares at the strike an acceptable outcome{at}?"
    return f"Is having your {sym} shares called away{at} an acceptable outcome?"


def _put_rulings(memory_dir, sym):
    """{account: True | False}: her assignment ruling for the name at each account
    that has a line, or None when the fact is missing or cannot be read."""
    fact = get_fact(str(memory_dir), _ASSIGNMENT_FACT)
    if fact is None:
        return None
    try:
        rulings = parse_assignment_rulings(fact["body"])
    except ValueError:
        return None
    sym = str(sym).upper()
    return {b: lines[sym] for b, lines in rulings.items() if sym in lines}


def _event(memory_dir, sym, today):
    """(value, event dict | None, missing entry | None) from the earnings-calendar fact."""
    def miss(detail, **extra):
        # a date to confirm is hers to supply — no market feed settles it
        return None, None, dict({"field": "event_within_15d", "source": "calendar",
                                 "detail": detail, "ask_her": True}, **extra)
    fact = get_fact(str(memory_dir), screener._EARNINGS_FACT)
    if fact is None:
        return miss(f"the {screener._EARNINGS_FACT} fact is not on file, so no earnings date "
                    f"can be read for {sym} — confirm the next date")
    try:
        calendar = screener.parse_earnings_calendar(fact["body"])
    except ValueError as exc:
        return miss(f"the {screener._EARNINGS_FACT} fact is malformed ({_plain(exc, 120)}) — "
                    f"confirm the next earnings date for {sym}")
    info = calendar.get(sym)
    if info is None:
        return miss(f"no earnings date on file for {sym} — confirm the next date (an unknown "
                    "date is never read as clear)")
    stub = {"symbol": sym, "flags": []}
    screener.attach_event_windows([stub], calendar, today)     # the scan's own arithmetic
    event = {"date": info["date"], "status": info["status"], "days": stub["days_to_event"],
             "window_days": _filter._EVENT_WINDOW_DAYS, "source": screener._EARNINGS_FACT}
    if info["status"] != "confirmed":
        value, _, m = miss(f"the earnings date on file for {sym}, {info['date']}, is an estimate "
                           "— confirm the date; an estimate never clears the window",
                           date_to_confirm=info["date"])
        return value, event, m
    return stub["event_within_15d"], event, None


def _held_at(store_dir, sym):
    held = {}
    try:
        positions = load_positions(str(store_dir))
    except Exception:  # noqa: BLE001 — context only; an unreadable store adds nothing
        return held
    for p in positions:
        if not isinstance(p, dict) or str(p.get("symbol", "")).upper() != sym:
            continue
        slot = held.setdefault(p.get("broker"), {"shares": 0, "long_calls": 0, "short_calls": 0})
        n = signed_contracts(p)
        if p.get("instrument") == "equity" and n > 0:
            slot["shares"] += int(n) if float(n).is_integer() else n
        elif p.get("instrument") == "option" and _d(p.get("option")).get("type") == "call" and n:
            slot["long_calls" if option_side(p) == "long" else "short_calls"] += int(abs(n))
    return {b: s for b, s in held.items() if any(s.values())}


_CONTEXT_KEYS = _AUTO_FIELDS + ("spot", "atm_iv", "realized_vol_12m")
_CONTEXT_LACKS = {
    "price_regime": "the fetched context has no trend reading for {sym} (under 200 sessions of "
                    "price history)",
    "iv_regime": "the fetched context has no premium reading for {sym} (no usable implied or "
                 "12-month realized volatility)",
    "return_20d": "the fetched context has no recent-return figure for {sym} (too little price "
                  "history)",
    "chain_liquid": "the fetched context has no options-chain reading for {sym}",
}


def _fetch_entry(sym, today, context_for):
    """(entry, None) from a market context fetched now, or ({}, why it could not be).

    The stand-in for a scan entry when there is none (no scan today, or the
    name is not on it). `context_for(symbol)` returns a context in
    `marketdata.build_market_context`'s shape; the default IS that function.
    """
    try:
        if context_for is None:
            import marketdata
            ctx = marketdata.build_market_context(sym, today=today)
        else:
            ctx = context_for(sym)
    except Exception as exc:  # noqa: BLE001 — a dead feed is a reason, never a crash
        return {}, f"the fetch failed ({type(exc).__name__}: {_plain(exc, 120)})"
    if not isinstance(ctx, dict):
        return {}, "the fetch returned nothing readable"
    entry = {k: ctx[k] for k in _CONTEXT_KEYS if ctx.get(k) is not None}
    entry["symbol"] = sym
    entry["sources"] = ["market context fetched for this candidate (delayed data), not a scan"]
    # what the scan's own eligibility functions read rides along (not the price
    # series): with no scan on file, what is free to write, or whether a put
    # fits, is built from it by those functions
    entry["market_context"] = dict({k: ctx.get(k) for k in _CONTEXT_KEYS + ("realized_vol", "as_of")},
                                   symbol=sym)
    return entry, None


def _semi_floor(memory_dir, sym):
    """(is_semi, assumed entry): which IV-percentile floor the gate applies to this name.

    The gate's semiconductor floor needs `is_semi` on the candidate and nothing
    set it, so every name was read against the general floor (review
    2026-11-24). It is set here for a name in the `ai-semis` cluster of her
    `book-risk-params` fact; the entry says which floor that makes it and why.
    A cluster map that cannot be read sets nothing: the general floor is used
    and the entry says so. Both floors are the gate module's own numbers.
    """
    general, semis = _filter._IVP_FLOOR_DEFAULT, _filter._IVP_FLOOR_SEMIS
    fact = get_fact(str(memory_dir), _BOOK_RISK_FACT)
    why = clusters = None
    if fact is None:
        why = f"the {_BOOK_RISK_FACT} fact (your cluster map) is not on file"
    else:
        try:
            clusters = bookrisk.parse_book_risk_params(fact["body"]).get("clusters") or {}
        except ValueError as exc:
            why = f"the cluster map in {_BOOK_RISK_FACT} could not be read ({_plain(exc, 100)})"
        else:
            if _SEMI_CLUSTER not in clusters:
                why = f"{_BOOK_RISK_FACT} has no {_SEMI_CLUSTER} cluster"
    if why:
        return False, {"field": "is_semi", "value": False, "floor": general, "fact": _BOOK_RISK_FACT,
                       "unread": True,
                       "text": (f"the general IV-percentile floor of {general} — {why}, so the "
                                f"semiconductor floor of {semis} was not applied")}
    semi = sym in clusters[_SEMI_CLUSTER]
    text = (f"the semiconductor IV-percentile floor of {semis} — {sym} is in your "
            f"{_SEMI_CLUSTER} cluster" if semi else
            f"the general IV-percentile floor of {general} — {sym} is not in your "
            f"{_SEMI_CLUSTER} cluster")
    return semi, _confirmed({"field": "is_semi", "value": semi, "floor": semis if semi else general,
                             "fact": _BOOK_RISK_FACT, "text": text}, fact)


def _check_iv_percentile(val):
    """Refuse an `iv_percentile` override that is not a number from 0 to 100.

    A string ("70") used to raise TypeError deep inside the search, and 0.7 —
    a percentile typed as a fraction — was read as a reading of 0.7, under
    every floor (review pass 5). Values strictly between 0 and 1 are refused
    as a fraction; 0, 1 and anything up to 100 are readings."""
    if (isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val)
            or not 0 <= val <= 100):
        raise ValueError("override 'iv_percentile' must be a number from 0 to 100 — the "
                         f"52-week IV percentile as read (got {val!r})")
    if 0 < val < 1:
        raise ValueError(f"override 'iv_percentile' {val!r} looks like a fraction — percentiles "
                         "are 0–100 here (pass 70 for the 70th percentile, not 0.7)")


def build_candidate(symbol, structure, *, scan_entry=None, memory_dir, store_dir, today=None,
                    overrides=None, broker=None, context_for=None):
    """Assemble one gate candidate from what the repo already knows.

    Returns {"candidate", "asked", "assumed", "missing", "overridden", "event",
    "event_source", "risk_level", "unsupported", "reason", "context",
    "coverage_bound_override"}. See the
    module docstring for the never-invent contract. A structure outside
    `SUPPORTED_STRUCTURES` comes back with `unsupported: True` and a plain
    `reason` naming what the checks cover — nothing is fetched or read for it,
    and `gate` returns the verdict "unsupported". Each `missing` entry carries
    `ask_her` (True: only she can supply it; False: the market data lacks it).
    `candidate["is_semi"]` is set True for a name in the `ai-semis` cluster of
    her `book-risk-params` fact (the gate's semiconductor IV-percentile floor
    applies to it). Once an IV percentile is on the candidate — so a floor is
    actually used — `assumed` carries an `is_semi` entry saying which floor
    it is (`floor`, `text`), and says so when the cluster map could not be
    read and the general floor is used instead.
    `scan_entry` is `scan_entry_for(scan, symbol)`. With None (no scan today —
    `load_scan` returned None — or the name is not on it) the market context
    is FETCHED here: `context_for(symbol)` when injected, else
    `marketdata.build_market_context`. Only if that fails do the trend,
    premium, return and liquidity inputs land in `missing`, worded "market
    data unavailable: <reason>" — they are never questions for her.
    `overrides` carries what she answered in THIS conversation (gate inputs
    plus the optional iv_percentile / iv_rank / event_vol_sale and
    risk_level); an override is recorded under `overridden`, never as a
    standing assumption. `iv_percentile` must be a number from 0 to 100 (a
    string, or a fraction such as 0.7, raises ValueError naming the field);
    `is_semi` is read from her cluster map and an override of it raises
    ValueError. `broker` names the account the trade is for, when
    known — the assignment ruling read is then that account's, and the
    question asked when it has no line names that account.
    One more override is hers alone: `coverage_bound_override: True` — her
    word, for this ask only, that an add-on goes ahead although her
    IV-percentile rule binds the open ticket at its first tranche
    (`_coverage_binding`). It is never a gate input: it stays off the
    candidate, is carried as `coverage_bound_override` on the bundle, and is
    listed in `assumed` (source: her word in this conversation) so the answer
    says it and the ledger freezes it. Anything but True / False raises.
    """
    sym = str(symbol).upper()
    today = _iso(today)
    if _norm_structure(structure) not in SUPPORTED_STRUCTURES:
        # Refused before anything is fetched or read: an unknown structure used
        # to be gated on the covered-call table and come back "trade".
        return {"candidate": {"symbol": sym, "structure": structure}, "asked": [], "assumed": [],
                "missing": [], "overridden": [], "event": None, "event_source": None,
                "risk_level": None, "unsupported": True, _COVERAGE_OVERRIDE: False,
                "reason": _unsupported_reason(structure),
                "context": {"spot": None, "atm_iv": None, "held_at": {}, "today": today,
                            "broker": broker, "inputs_from": None, "scan_sources": None}}
    kind = _contract_type(structure)
    fetched, fetch_err = False, None
    if isinstance(scan_entry, dict):
        entry = scan_entry
    else:
        entry, fetch_err = _fetch_entry(sym, today, context_for)
        fetched = True
    cand = {"symbol": sym, "structure": structure}
    asked, assumed, missing, overridden = [], [], [], []

    for field in _AUTO_FIELDS:
        cand[field] = entry.get(field)
        if cand[field] is None:
            if fetched:
                why = "market data unavailable: " + (
                    fetch_err or _CONTEXT_LACKS[field].format(sym=sym))
            else:
                why = _AUTO_WHY[field]
            # the data layer's to supply — never a question for her
            missing.append({"field": field, "source": "auto", "detail": why, "ask_her": False})

    held = _held_at(store_dir, sym)
    for field, (value, entry_, note) in (
            ("own_business_6_18mo", _ownership(memory_dir, sym, held)),
            ("assignment_acceptable", _assignment(memory_dir, sym, kind, held, broker))):
        cand[field] = value
        if entry_ is not None:
            assumed.append(entry_)
        else:
            asked.append({"field": field, "note": note, "question": _question(
                field, sym, kind, str(broker).lower()
                if broker and field == "assignment_acceptable" else None)})
    risk, entry_, note = _risk_level(memory_dir, today)
    if entry_ is not None:
        assumed.append(entry_)
    else:
        asked.append({"field": "risk_level", "question": _question("risk_level", sym, kind),
                      "note": note})
    # which IV-percentile floor the gate applies: the semis one for a name in
    # her ai-semis cluster, the general one otherwise — said either way
    semi, semi_entry = _semi_floor(memory_dir, sym)
    if semi:
        cand["is_semi"] = True

    value, event, miss = _event(memory_dir, sym, today)
    cand["event_within_15d"] = value
    if miss:
        missing.append(miss)
    # Where the date itself came from (the calendar line's own free-text source):
    # 'issuer' | 'broker' | 'none' | 'other'. Kept beside `event`, whose `source`
    # names the fact.
    event_source = None
    if event:
        try:
            said = screener.parse_earnings_calendar(
                get_fact(str(memory_dir), screener._EARNINGS_FACT)["body"])[sym].get("source")
            event_source = {"text": said, "kind": earnings_source_kind(said)}
        except Exception:  # noqa: BLE001 — `_event` already read this fact; never fatal here
            event_source = None

    allowed = (set(_AUTO_FIELDS) | set(_USER_FIELDS) | {"event_within_15d", "risk_level"}
               | set(_OPTIONAL_OVERRIDES) | {_COVERAGE_OVERRIDE})
    coverage_override = False
    for field, val in (overrides or {}).items():
        if field == "is_semi":
            raise ValueError(
                "override 'is_semi' is not accepted — whether a name takes the semiconductor "
                f"IV-percentile floor is read from the {_SEMI_CLUSTER} cluster of her "
                f"{_BOOK_RISK_FACT} fact, never set by hand (change the cluster map instead)")
        if field == "iv_percentile":
            _check_iv_percentile(val)
        if field not in allowed:
            raise ValueError(f"override {field!r} is not a gate input — allowed: "
                             f"{', '.join(sorted(allowed))}")
        if field == "risk_level":
            # one of her five levels, a whole number — anything else used to slip
            # through (0 read as "not Level 1"; a string raised a bare TypeError)
            if isinstance(val, bool) or not isinstance(val, int) or not 1 <= val <= 5:
                raise ValueError(f"override 'risk_level' must be a whole number from 1 to 5 — "
                                 f"her level as she said it (got {val!r})")
            risk = val                       # stated, never a gate input: kept off the candidate
        elif field == _COVERAGE_OVERRIDE:
            # her one-word override of the first-tranche coverage binding: hers
            # alone, for this ask — a gate input it is not, so it stays off the candidate
            if not isinstance(val, bool):
                raise ValueError(f"override {field!r} must be True or False — her word that "
                                 f"an add-on goes ahead although coverage is bound (got {val!r})")
            coverage_override = val
        else:
            cand[field] = val
        overridden.append({"field": field, "value": val, "source": "supplied in this conversation"})
        asked = [a for a in asked if a["field"] != field]
        missing = [m for m in missing if m["field"] != field]
        assumed = [a for a in assumed if a["field"] != field]

    if any(o["field"] == "event_within_15d" for o in overridden):
        event_source = None            # she answered the window herself in this conversation
    # The floor is an assumption only once it is USED: an IV percentile was read
    # for this name. (Which floor applies is never hers to override — see above.)
    if cand.get("iv_percentile") is not None:
        assumed.append(semi_entry)
    if coverage_override:
        # her word for THIS ask: carried in `assumed` so the answer says it and the
        # ledger freezes it, never written back as a standing answer
        assumed.append({"field": _COVERAGE_OVERRIDE, "value": True, "fact": None, "line": None,
                        "source": "her word in this conversation, for this ask only"})
    return {"candidate": cand, "asked": asked, "assumed": assumed, "missing": missing,
            "overridden": overridden, "event": event, "event_source": event_source,
            "risk_level": risk, "unsupported": False, "reason": None,
            _COVERAGE_OVERRIDE: coverage_override,
            "context": {"spot": entry.get("spot"), "atm_iv": entry.get("atm_iv"),
                        "held_at": held, "today": today, "broker": broker,
                        "inputs_from": "market context" if fetched else "scan",
                        "scan_sources": entry.get("sources"),
                        # the fetched context (None when the inputs came from a scan):
                        # `gate` builds what is free to write from it when no scan is on file
                        "market_context": entry.get("market_context")}}


# --------------------------------------------------------------------- gate

def _pc(x):
    return f"{x:.0%}"


_PARTIAL = (f"at most {_pc(_filter._DOWNTREND_PARTIAL_COVERAGE_MAX)} covered, "
            f"{_filter._DOWNTREND_PARTIAL_DELTA_MAX:.2f} delta or lower")
_REASONS = [
    (r"^No durable 6-18mo thesis",
     "You have not said you would be content to own this business for the next 6–18 months."),
    (r"^No 6-18mo ownership thesis",
     "No 6–18 month ownership view on file — advisory only for a cash-secured put, where the "
     "test is whether buying at the strike is acceptable."),
    (r"^Earnings/event date UNCONFIRMED",
     "The earnings date is not confirmed, and an unconfirmed date never clears the earnings rule."),
    (r"^Earnings/peer/product event within 15 days",
     f"Earnings or a major event falls inside the next {_filter._EVENT_WINDOW_DAYS} days."),
    (r"^Options chain not liquid",
     "The options chain is too thin to get in and out near the mid price."),
    (r"^Downtrend - reduce/hedge",
     "The stock is in a downtrend that is either too fast or not paying enough premium to "
     "justify a defensive call; the long position comes first."),
    (r"^Crash-speed decline: 20-day return (-?[\d.]+%).*Not a hard reject",
     "It has fallen {0} in 20 sessions, faster than the decline-speed line. On shares already "
     f"held that is not a veto: a small defensive call only ({_PARTIAL}). Not an endorsement of "
     "the name, and not a reason to add shares in order to write against them."),
    (r"^Crash-speed decline: 20-day return (-?[\d.]+%).*only with positive VRP",
     "It has fallen {0} in 20 sessions, faster than the decline-speed line, and premium is not "
     "rich enough against its own history to justify even a defensive call."),
    (r"^Crash-speed decline: 20-day return (-?[\d.]+%)",
     "It has fallen {0} in 20 sessions, faster than the decline-speed line. No new money goes "
     "into a fall that fast, whatever the trend label says."),
    (r"^Assignment is not an acceptable", "Assignment is not an acceptable outcome on this name."),
    (r"^Slow downtrend with positive VRP",
     f"Slow downtrend with rich premium: a small defensive call only ({_PARTIAL}); the long "
     "thesis comes first."),
    (r"^High IV vs own history",
     "Premium is rich against the stock's own history: lean to the lower-delta, wider-strike "
     "end. No need to cut size for that alone."),
    (r"^Low IV vs the stock's own 12-month",
     "Premium is thin against the stock's own 12-month volatility: a smaller size or lighter "
     "delta on a call; for new exposure, shares or a long-dated call fit better. A sizing "
     "input, not a rule against writing."),
    (r"^Strong uptrend",
     "Strong uptrend: leaving it uncovered is the default; if anything, a small defensive call "
     "only (0.15 delta or lower, partial coverage)."),
    (r"^IV Percentile (\d+) vs IV Rank (\d+) diverge",
     "IV percentile {0} and IV rank {1} disagree widely — likely a post-earnings spike "
     "distorting the rank; treat the IV reading as unreliable."),
    (r"^IV Percentile (\d+) below (\d+).*prefer to WAIT",
     "IV percentile {0} is under the {1} floor: premium is thin, and for a cash-secured put "
     "waiting costs little. Advisory, not a block."),
    (r"^IV Percentile (\d+) below (\d+)",
     "IV percentile {0} is under the {1} floor: premium is thin, so a smaller size fits. "
     "Advisory, not a block."),
    (r"^Sideways/normal regime, all gates pass", "Every pre-trade check passes with no adjustment."),
]


def _plain_reason(raw):
    for pattern, text in _REASONS:
        m = re.match(pattern, raw, re.S)
        if m:
            return text.format(*m.groups())
    return _plain(raw)


def _not_run(out, name, reason, label, applies=True, detail=""):
    """Mark a check not run. `applies=False`: the check has nothing to do with
    this structure (not a missing input). `detail` extends the plain line only."""
    out["checks"][name] = {"status": f"not run: {reason}", "applies": applies,
                           "plain": [f"{label} not run: {reason}{detail}."]}
    out["skipped"].append(name)


def _snapshot_inputs(store_dir):
    """{account: {"as_of", "total_value", "cash"}} from each account's LATEST snapshot.

    `cash` is the sum of the snapshot's own cash components (the same keys the
    readout's idle-cash line reads), or None when the snapshot states none.
    Read straight from the store; nothing here is a target or a measuring stick.
    """
    try:
        snaps = [s for s in load_snapshots(str(store_dir)) if isinstance(s, dict)]
    except Exception:  # noqa: BLE001 — unreadable snapshots supply nothing
        return {}
    latest = {}
    for s in snaps:
        b = s.get("broker")
        if b and (b not in latest or str(s.get("as_of")) > str(latest[b].get("as_of"))):
            latest[b] = s
    out = {}
    for b, s in latest.items():
        cash = [v for k, v in _d(s.get("components")).items()
                if "cash" in str(k).lower() and _num(v) is not None]
        out[b] = {"as_of": str(s.get("as_of")), "total_value": _num(s.get("total_value")),
                  "cash": sum(cash) if cash else None}
    return out


def _max_single_name_pct(memory_dir):
    """Her cap from `max-single-name-size`, only from an explicit `max_single_name_pct: N` line."""
    fact = get_fact(str(memory_dir), "max-single-name-size")
    m = re.search(r"(?im)^\s*max_single_name_pct\s*:\s*([\d.]+)\s*%?\s*$", (fact or {}).get("body", ""))
    return float(m.group(1)) / 100.0 if m else None


def _contract_count(c):
    """(count, defaulted) — how many contracts a strike she names is tested for.

    `contract["contracts"]` is a positive whole number. Left out, the count is
    ONE and the result says so in plain words: a named strike used to be tested
    for one contract whatever was asked for (review 2026-11-25 — five calls read
    presentable with two free; three puts read funded on one contract's cash).
    Anything else raises ValueError naming the field.
    """
    n = _d(c).get("contracts")
    if n is None:
        return 1, True
    if (isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n)
            or n != int(n) or n < 1):
        raise ValueError("contract['contracts'] must be a positive whole number — the count of "
                         f"contracts to test this strike for (got {n!r})")
    return int(n), False


def _check_contract(c, kind, spot):
    """Refuse a contract whose credit cannot be a per-share figure, or whose
    `credit_basis` is not one the ledger defines. Raises ValueError.

    Every credit here is read A SHARE (the rent floor divides it by the share
    price). A contract's dollar figure typed in its place cleared the floor a
    hundred times over and read presentable (review 2026-11-25): a premium at
    or above the share price — or, for a put, at or above its strike — is no
    option premium at all, so it is refused rather than tested.
    """
    import ledger
    basis = c.get("credit_basis")
    if basis is not None and basis not in ledger.CREDIT_BASES:
        raise ValueError(
            f"contract['credit_basis'] {basis!r} is not one the ledger accepts — it says where "
            "the price came from, never its unit (a credit is always a share): one of "
            + ", ".join(ledger.CREDIT_BASES))
    credit, where = _contract_credit(c)
    if credit is None:
        return
    ref, what = ((_num(c.get("strike")), "the strike") if kind == "put"
                 else (_num(spot), "the share price"))
    if ref is not None and ref > 0 and credit >= ref:
        raise ValueError(
            f"the credit on the contract ({where}: {credit:g}) is at or above {what} of {ref:g}, "
            "which no option premium can be — the credit is per share: give the premium for "
            "one share (a contract's dollar figure divided by 100)")


def _put_move_line(sym, spot, atm_iv, strike, contracts=1):
    """What her file asks to be stated when a put is written on a name with rich
    premium — the 30-day expected move and the collateral, and the price one
    sigma down — said for EVERY put with an IV on file, so no threshold of hers
    is restated here. The move is the scan's own arithmetic
    (`screener._EXPECTED_MOVE_DAYS`). With no IV or share price it says so."""
    k, n = _num(strike), contracts if isinstance(contracts, int) and contracts >= 1 else 1
    tied = (f"this put ties up ${k * 100.0 * n:,.0f} of collateral ({_n(n, 'contract')} at the "
            f"{k:g} strike)") if k is not None else None
    if _num(spot) is None or _num(atm_iv) is None or not spot > 0 or not atm_iv > 0:
        return (f"The 30-day expected move for {sym} could not be stated: no implied "
                "volatility or share price is on file for it"
                + (f"; {tied}." if tied else "."))
    move = float(spot) * float(atm_iv) * math.sqrt(screener._EXPECTED_MOVE_DAYS / 365)
    return (f"30-day expected move for {sym} at IV {atm_iv:.0%}: about ±{move:.2f} a share, so "
            f"one sigma down is about {spot - move:.2f}"
            + (f"; {tied}" if tied else "") + ". The share price and the IV are delayed.")


def _hypothetical_put(sym, contract):
    """The new short put as a position, for the count she named (one when none is)."""
    c = _d(contract)
    if _num(c.get("strike")) is None:
        return []
    return [{"symbol": sym, "instrument": "option", "quantity": _contract_count(c)[0],
             "broker": "(candidate)",
             "option": {"type": "put", "side": "short", "strike": float(c["strike"]),
                        "expiration": c.get("expiration")}}]


# ------------------------------------------------- her call-writing rules
#
# Three rules the gate module does not hold, each read from her own records
# and facts (review 2026-11-24: the search returned "pass" for contracts that
# broke all three). None authors a number: the loss line is her multiple in
# `book-risk-params`, the ticket caps are her lines in `overwrite-entry-floor`,
# the breakeven is arithmetic on her stored cost basis and realized results.

_RULE_LABELS = {"open_loss_line": "open-loss-line guard", "pacing": "ticket-cap check",
                "breakeven": "breakeven check", "rent_floor": "rent-floor check",
                "band": "band check", "name_cap": "per-name cash limit check",
                "coverage_binding": "coverage-binding check",
                "iv_percentile": "IV-percentile read"}
_ELIG_LABELS = {"capacity": "free-capacity check", "put_view": "put-list check"}
_FLOOR_FACT = "overwrite-entry-floor"


def _call_leg(p):
    o = _d(p.get("option"))
    return (f"{str(p.get('symbol', '')).upper()} {_num(o.get('strike')) or 0:g} call "
            f"({o.get('expiration')}, {p.get('broker')})")


def _open_short_calls(sym, positions):
    """The open short calls on the name, from the positions on file."""
    return [p for p in positions or [] if str(p.get("symbol", "")).upper() == sym
            and p.get("instrument") == "option" and _d(p.get("option")).get("type") == "call"
            and option_side(p) == "short" and is_open(p) and p.get("status") != "closed"
            and signed_contracts(p) != 0]


def _open_ticket(sym, positions, *, account=None, accounts=None, expiry=None, replaces=None):
    """ONE definition of an open call-writing ticket, for both rules that ask (review pass 5).

    A ticket is a short call open on a name; its record says which account it
    sits at and which expiry it is. Two rules read that, and each used to take
    the reading under which it did not apply: pacing called a call at a second
    account an add-on to the ticket open elsewhere (so no new ticket was
    counted), while the coverage rule called the very same call a new ticket
    because nothing was open at THAT account (so coverage was not bound). Each
    now takes the careful reading for its own purpose, from this one place:

    * COVERAGE (`add_on`): an add-on is a call on a name that already has a
      short call open at ANY account. Her IV-percentile rule is about the
      NAME's coverage being run up while its premium reads thin; the account
      the next contract would be written at does not change that.
    * PACING (`new_ticket`): a call is an add-on to an open ticket only where
      a short call on the same name AND expiry is open at the account it would
      be written at. At an account with none it is a NEW ticket at that
      account, and it counts against her caps. With no one account settled
      (`account` None) it is an add-on only if every account it could be
      written at (`accounts`) already has that ticket open.

    `replaces` — the open call a roll's new leg replaces (`_replaced_call`) —
    makes it neither: coverage does not rise and no ticket is added.

    Returns {"open_at": [accounts with a short call open on the name],
    "add_on", "new_ticket" (None when no expiry is given), "replacement"}.
    """
    calls = _open_short_calls(sym, positions)
    out = {"open_at": sorted({str(p.get("broker")).lower() for p in calls}), "add_on": bool(calls),
           "new_ticket": None, "replacement": bool(replaces)}
    if replaces:
        return dict(out, add_on=False, new_ticket=None if expiry is None else False)
    if expiry is not None:
        same = {str(p.get("broker")).lower() for p in calls
                if str(_d(p.get("option")).get("expiration")) == str(expiry)}
        where = [str(account).lower()] if account else sorted(str(a).lower() for a in accounts or [])
        out["new_ticket"] = not (where and all(a in same for a in where))
    return out


def _is_leg(p, leg):
    """Is this position record the open short option `leg` names (`_replaced_call`)?"""
    o = _d(_d(p).get("option"))
    return (bool(leg) and str(_d(p).get("symbol", "")).upper() == leg["symbol"]
            # (a record that does not say its type — a loss-line entry — matches on the rest)
            and o.get("type") in (None, leg.get("type", "call"))
            and _num(o.get("strike")) == leg["strike"]
            and str(o.get("expiration"))[:10] == leg["expiration"]
            and str(_d(p).get("broker")).lower() == leg["broker"])


def _put_leg(p):
    o = _d(p.get("option"))
    return (f"{str(p.get('symbol', '')).upper()} {_num(o.get('strike')) or 0:g} put "
            f"({o.get('expiration')}, {p.get('broker')})")


def _open_short_puts(sym, positions):
    """The open short puts on the name, from the positions on file."""
    return [p for p in positions or [] if str(p.get("symbol", "")).upper() == sym
            and p.get("instrument") == "option" and _d(p.get("option")).get("type") == "put"
            and option_side(p) == "short" and is_open(p) and p.get("status") != "closed"
            and signed_contracts(p) != 0]


def _replaced_call(sym, kind, spec, positions, perr, account=None):
    """The open short option a roll's new leg replaces, or None when none is named.

    `spec` is `contract["replaces"]`: {"strike": k, "expiration": "YYYY-MM-DD"}
    ("expiry" is accepted too). It must name a short call — for a put
    structure, a short put (review pass 6: a put roll used to be refused
    outright) — that IS open on the name, at `account` when one is named, else
    at the one account that has it. Anything else raises ValueError naming what
    is open: a roll gated against a leg that is not there would hand the new
    leg room nothing frees. Returns {"leg", "symbol", "type", "strike",
    "expiration", "broker", "contracts"} — `contracts` is the count open on
    that leg, the most the new leg can replace.
    """
    if spec is None:
        return None
    word = "put" if kind == "put" else "call"
    exp = _d(spec).get("expiration") or _d(spec).get("expiry")
    if not isinstance(spec, dict) or _num(spec.get("strike")) is None or not exp:
        raise ValueError('contract["replaces"] must be {"strike": k, "expiration": "YYYY-MM-DD"} — '
                         f"the open short {word} the new leg replaces (got {spec!r})")
    k, d = float(spec["strike"]), str(exp)[:10]
    named = f"contract['replaces'] names a {sym} {k:g} {word} ({d})"
    if perr:
        raise ValueError(f"{named}, and it cannot be matched: {perr}")
    legs = _open_short_puts(sym, positions) if kind == "put" else _open_short_calls(sym, positions)
    words = _put_leg if kind == "put" else _call_leg
    if not legs:
        raise ValueError(f"{named}, but no short {word} is open on {sym} in the positions on file")
    is_open_at = "; ".join(words(p) for p in legs)
    hits = [p for p in legs if _num(_d(p.get("option")).get("strike")) == k
            and str(_d(p.get("option")).get("expiration"))[:10] == d]
    if account:
        hits = [p for p in hits if str(p.get("broker")).lower() == str(account).lower()]
    if not hits:
        raise ValueError(f"{named}" + (f" at {account}" if account else "") + ", which is not an "
                         f"open short {word} there — open on {sym}: {is_open_at}")
    at = sorted({str(p.get("broker")).lower() for p in hits})
    if len(at) > 1:
        raise ValueError(f"{named}, and that {word} is open at {' and '.join(at)} — name the "
                         "account (broker=) the roll is for")
    return {"leg": words(hits[0]), "symbol": sym, "type": word, "strike": k, "expiration": d,
            "broker": at[0], "contracts": int(sum(abs(signed_contracts(p)) for p in hits))}


def _without_replaced(positions, replaced, count=None):
    """The positions as they stand once a roll has bought the replaced PUT back.

    A put roll frees what the old put ties up — her per-name limit, the cash at
    the account, the cluster's obligations — but only for the contracts being
    replaced: `count` of them (all of the leg when None), never more than are
    open. A leg rolled in part keeps its remainder, with the count reduced.
    Anything that is not a put replacement comes back unchanged."""
    if positions is None or not replaced or replaced.get("type") != "put":
        return positions
    left = replaced["contracts"] if count is None else min(int(count), replaced["contracts"])
    out = []
    for p in positions:
        if left > 0 and _is_leg(p, replaced):
            have = int(abs(signed_contracts(p)))
            take = min(have, left)
            left -= take
            if have - take > 0:
                q = _num(p.get("quantity")) or 0
                out.append(dict(p, quantity=(have - take) * (-1 if q < 0 else 1)))
            continue
        out.append(p)
    return out


def _open_loss_line(sym, kind, store_dir, memory_dir, today, positions=None, replaces=None):
    """Is an open short call on the name at or past her loss line (stored marks)?

    `untested` is the plain reason when her line is ON FILE and could not be
    applied to a call that is open on the name — the record carries no cost
    basis or no mark, or the fact holding the line cannot be read. That is
    not a pass for anything added to the name (`not_tested_loss_line`): the
    search used to return such an add-on as `pass` with the gap visible only
    under `checks` (review 2026-11-25). With no line of hers on file at all
    there is no rule to apply, and `untested` stays None.

    `replaces` (`_replaced_call`) is the open call a roll's new leg replaces.
    The block is not applied to THAT call — rolling it is the decision her
    rule asks for — so it is left out of `fired` and of `untested` and, when
    it is past her line, kept under `replaced_fired` so the result can say
    so. Any other call open on the name still blocks, as before.
    """
    if kind != "call":
        return {"status": "not run: the add-on guard is a call-writing rule", "applies": False,
                "fired": [], "untested": None, "replaced_fired": None}
    try:
        lt = screener._loss_triggers_from_store(str(store_dir), str(memory_dir), quote_fn=None,
                                                today=today)
    except Exception as exc:  # noqa: BLE001
        return {"status": "not run: the loss-line sweep could not read your positions "
                          f"({type(exc).__name__})", "applies": True, "fired": [], "untested": None,
                "replaced_fired": None}
    others = [p for p in _open_short_calls(sym, positions) if not _is_leg(p, replaces)]
    if not lt.get("available"):
        out = {"status": "not run: " + _short_reason(lt.get("reason")), "applies": True,
               "fired": [], "untested": None, "replaced_fired": None}
        fact = get_fact(str(memory_dir), _BOOK_RISK_FACT)
        if fact is not None and others:
            try:
                bookrisk.parse_book_risk_params(fact["body"])
            except ValueError:
                # the fact that holds her line is on file and unreadable: her line
                # may well be in it, so an add-on is not cleared by its absence
                p = others[0]
                out["untested"] = (
                    f"your loss line could not be read ({_BOOK_RISK_FACT} is on file but "
                    f"malformed), so your open {_call_leg(p)} has not been compared with it — "
                    f"nothing is added to {sym} until it has")
        return out

    def mine(e):
        return str(e.get("symbol", "")).upper() == sym and e.get("type") == "call"

    def replaced(e):
        return _is_leg({"symbol": e.get("symbol"), "broker": e.get("broker"),
                        "option": {"strike": e.get("strike"), "expiration": e.get("expiration")}},
                       replaces)

    every_fired = [e for e in _l(lt.get("fired")) if mine(e)]
    fired = [e for e in every_fired if not replaced(e)]
    blind = [e for e in _l(lt.get("unevaluable")) if mine(e) and not replaced(e)]
    out = {"status": "ran", "applies": True, "multiple": _num(lt.get("multiple")), "fired": fired,
           "inside": [e for e in _l(lt.get("watch")) if mine(e)], "plain": None, "untested": None,
           "replaced_fired": next((e for e in every_fired if replaced(e)), None)}
    if fired:
        e, m = fired[0], out["multiple"]
        out["plain"] = (
            f"an open {sym} {_num(e.get('strike')) or 0:g} call ({e.get('expiration')}, "
            f"{e.get('broker')}) is marked at {e['ratio']:.2f}× its credit on your records, at or "
            f"past your {m:g}× loss line — closing it, rolling it or accepting the outcome comes "
            f"first, and nothing is added to {sym} until that decision is made")
    elif blind:
        e = blind[0]
        what = "cost basis" if "cost_basis" in str(e.get("reason")) else "mark"
        out["status"] = (f"not run: the open {sym} {_num(e.get('strike')) or 0:g} call "
                         f"({e.get('expiration')}) has no {what} on the record, so it cannot be "
                         "compared with your loss line")
        out["untested"] = (
            f"your {out['multiple']:g}× loss line has not been applied to your open {sym} "
            f"{_num(e.get('strike')) or 0:g} call ({e.get('expiration')}, {e.get('broker')}): it "
            f"has no {what} on the record, so it cannot be compared with the line — nothing is "
            f"added to {sym} until it can")
    return out


# ------------------------------ her IV-percentile coverage rule on an add-on
#
# Her rule (the `ivp-coverage-binding` fact): when a name's
# IV percentile reads UNDER its floor, the coverage of a call-writing ticket
# already open on it is bound at the first tranche — no add-on contracts until
# a fresh reading is above the floor or the open ticket closes. An add-on
# proposal on a bound ticket defaults to no-write and says why; her one-word
# override stays hers. The floors are the gate module's own two numbers (the
# ones `_semi_floor` already says aloud); this section authors none. The gate
# module calls a thin reading "advisory, not a block", which is right for a
# NEW ticket — the first tranche — and was read as passing an add-on too
# (review 2026-11-25).

def _coverage_binding(sym, kind, cand, override, positions, perr, account, accounts,
                      replaces=None):
    """Does her IV-percentile rule bind an add-on on this name at the first tranche?

    An add-on is a call on a name that already has a short call open — at ANY
    account (`_open_ticket`, which holds the one definition; review pass 5: it
    used to be "at the account being used", so more calls on the same name at
    a second account escaped the binding). A new ticket — no short call open
    on the name anywhere — is the first tranche and is never bound, and
    neither is a roll's new leg that `replaces` an open call (coverage does
    not rise). For an add-on the candidate's IV percentile is read against its
    floor (`filter._IVP_FLOOR_SEMIS` when the candidate is a semiconductor
    name, `filter._IVP_FLOOR_DEFAULT` otherwise): under it, or not read at
    all, the add-on is `coverage_bound` unless she said to go ahead in this
    conversation (`override`). `account` / `accounts` only word the reason.

    Returns {"status", "applies", "add_on", "open_at", "iv_percentile", "floor",
    "bound", "overridden", "break", "caution", "plain"}: `break` is the
    {status: "coverage_bound", reason} entry, `caution` the sentence carried
    when her word overrides the binding.
    """
    out = {"status": "ran", "applies": True, "add_on": None, "open_at": [], "iv_percentile": None,
           "floor": None, "bound": False, "overridden": False, "break": None, "caution": None,
           "plain": None}
    if kind != "call":
        return dict(out, status="not run: the coverage binding is a call-writing rule",
                    applies=False)
    if perr:
        return dict(out, status=f"not run: {perr}")
    ticket = _open_ticket(sym, positions, account=account, accounts=accounts, replaces=replaces)
    open_at, add_on = ticket["open_at"], ticket["add_on"]
    out.update(add_on=add_on, open_at=open_at)
    if replaces:
        return dict(out, plain=(f"Coverage: tested as a replacement for your open "
                                f"{replaces['leg']}, so coverage on {sym} does not rise and the "
                                "first-tranche binding does not apply to it."))
    if not add_on:
        return out                              # a new ticket is the first tranche
    semi = bool(cand.get("is_semi"))
    floor = _filter._IVP_FLOOR_SEMIS if semi else _filter._IVP_FLOOR_DEFAULT
    which = "the semiconductor floor" if semi else "the general floor"
    ivp = _num(cand.get("iv_percentile"))
    out.update(floor=floor, iv_percentile=ivp)
    here = str(account).lower() if account else None
    where = (f" at {here}" if here and open_at == [here] else f" (at {', '.join(open_at)})")
    lifts = ("the cap lifts on a fresh reading above the floor or when the open ticket closes "
             "— the default is not to write, and your word alone overrides it")
    if ivp is None:
        found = (f"a call-writing ticket is already open on {sym}{where} and the IV percentile "
                 f"has not been read against the {floor:g} floor ({which})")
        reason = (f"a call-writing ticket is already open on {sym}{where}, and the IV percentile "
                  "has not been read — it sizes the trade, and for an add-on it also decides "
                  f"whether one is allowed: under the {floor:g} floor ({which}) coverage stays "
                  f"at the first tranche. Until it is read nothing is added; {lifts}")
    elif ivp < floor:
        found = (f"IV percentile {ivp:g} is under the {floor:g} floor ({which}) and a "
                 f"call-writing ticket is already open on {sym}{where}")
        reason = (f"IV percentile {ivp:g} is under the {floor:g} floor ({which}), and a "
                  f"call-writing ticket is already open on {sym}{where}: coverage stays at the "
                  f"first tranche, so nothing is added to it; {lifts}")
    else:
        return dict(out, plain=(f"Coverage: IV percentile {ivp:g} is at or above the {floor:g} "
                                f"floor ({which}), so the ticket already open on {sym}{where} "
                                "is not held at its first tranche."))
    out["bound"] = True
    if override:
        out["overridden"] = True
        out["caution"] = ("the coverage binding at the first tranche was overridden on your word "
                          f"for this ask: {found}")
        out["plain"] = "Coverage: " + out["caution"] + "."
    else:
        out["break"] = {"status": "coverage_bound", "reason": reason}
    return out


def _pacing_state(sym, kind, store_dir, memory_dir, t, positions):
    """New and open call-writing tickets against her caps — `readout._pacing`'s own counts."""
    if kind != "call":
        return {"status": "not run: the ticket caps are call-writing rules", "applies": False,
                "untested": None}
    if get_fact(str(memory_dir), _FLOOR_FACT) is None:
        return {"status": f"not run: the {_FLOOR_FACT} fact (your ticket caps) is not on file",
                "applies": True, "untested": None}
    try:
        body = str(get_fact(str(memory_dir), _FLOOR_FACT).get("body") or "")
    except Exception:  # noqa: BLE001
        body = ""
    stated = [line for _key, line in _PACING_CAPS
              if re.search(rf"(?im)^\s*{line}\s*:\s*\d+\b", body)]
    # a cap line that is THERE and is not a number bounds nothing if it is skipped
    # (rule inventory, 2026-11-27): unreadable is untested, never "no cap"
    garbled = [line for _key, line in _PACING_CAPS
               if line not in stated and re.search(rf"(?im)^\s*{line}\s*:", body)]
    if garbled:
        why = (f"your {_FLOOR_FACT} fact has a {', '.join(garbled)} line that is not a number, "
               "so that ticket cap could not be applied")
        return {"status": f"not run: {why}", "applies": True, "untested": why}
    p = _pacing(store_dir, memory_dir, t, positions)
    if p is not None and p.get("undated") and stated:
        # a call opened on a date that cannot be read is in neither the week's count nor
        # the day's (review pass 8): the caps on file were counted without it — untested
        why = (f"{_n(p['undated'], 'call-opening trade')} on file "
               f"{'carries' if p['undated'] == 1 else 'carry'} a date that could not be read, so "
               "the tickets opened this week and today could not be counted")
        return {"status": f"not run: {why}", "applies": True, "untested": (
            f"your ticket caps ({', '.join(stated)}) are on file and could not be applied: {why}")}
    if p is None:
        # her caps are on file and the trades they count could not be read: untested,
        # which is never a pass (review pass 6) — with no cap stated there is nothing to apply
        why = "your trade history could not be read"
        return {"status": f"not run: {why}", "applies": True, "untested": (
            f"your ticket caps ({', '.join(stated)}) are on file and could not be applied: {why}"
        ) if stated else None}
    off = [line for key, line in _PACING_CAPS if p[key] is None]
    if len(off) == len(_PACING_CAPS):
        return {"status": f"not run: {_FLOOR_FACT} states no ticket cap ("
                          + ", ".join(off) + ")", "applies": True, "untested": None}
    # a cap that IS on file whose count could not be made (review pass 6): the open
    # tickets when the positions are unreadable, the per-cluster count when her
    # cluster map is — each used to be skipped silently, and the row read `pass`
    gaps = []
    if p["open_cap"] is not None and p["open"] is None:
        gaps.append("your open-ticket cap is on file and the open tickets could not be counted "
                    "(the positions could not be read)")
    if p["cluster_cap"] is not None and p.get("cluster_counts") is None:
        gaps.append("your per-cluster ticket cap is on file and the tickets open in each cluster "
                    f"could not be counted (the cluster map in {_BOOK_RISK_FACT} could not be read)")
    if gaps:
        why = "; ".join(gaps)
        return {"status": f"not run: {why}", "applies": True, "untested": why}
    every_open = None
    if positions is not None:
        every_open = sorted({(str(x.get("symbol", "")).upper(), str(_d(x.get("option")).get("expiration")))
                             for x in positions if x.get("instrument") == "option"
                             and _d(x.get("option")).get("type") == "call"
                             and option_side(x) == "short" and signed_contracts(x) != 0})
    clusters = sorted(name for name, members in _d(p.get("cluster_members")).items() if sym in members)
    return {"status": "ran", "applies": True, "not_on_file": off,
            "counts": {"week": p["week"], "day": p["day"], "open": p["open"]},
            "caps": {"week": p["week_cap"], "day": p["day_cap"], "open": p["open_cap"],
                     "cluster": p["cluster_cap"]},
            "tickets": {"week": p["week_tickets"], "day": p["day_tickets"],
                        "open": p["open_tickets"]},
            # the same new tickets with the account each was opened at ([symbol, expiry,
            # account]): a ticket is already counted only AT THAT ACCOUNT (`_row_rules`)
            "tickets_at": {"week": p.get("week_tickets_at"), "day": p.get("day_tickets_at")},
            "every_open_ticket": [list(x) for x in every_open] if every_open is not None else None,
            "clusters": clusters, "cluster_counts": p.get("cluster_counts"), "untested": None}


def _breakeven_state(sym, kind, structure, positions, perr):
    """The package breakeven of each open long call on the name (her PMCC rule).

    effective basis = cost basis MINUS the net realized result of closed short
    calls on the same underlying and broker (a realized gain lowers it);
    breakeven = long-call strike + effective basis a share. A long call whose
    stored mark is under its effective basis sets a floor under any short
    strike. Missing cost basis, mark or realized figure: not run, never guessed
    — and, since review pass 6, `untested` then carries the plain reason: a call
    written against a long call whose breakeven could not be computed is not a
    pass (it read `pass` with the gap visible only under `checks`).
    """
    if kind != "call":
        return {"status": "not run: the breakeven rule is a call-writing rule", "applies": False,
                "untested": None}
    is_pmcc = _norm_structure(structure) in _PMCC_STRUCTURES
    def gap(why, applies=True):
        return {"status": f"not run: {why}", "applies": applies, "untested": (
            f"the breakeven of your long call on {sym} could not be computed ({why}), so a "
            "strike has not been tested against it") if applies else None}

    if perr:
        return gap(perr, is_pmcc)
    mine = [p for p in positions if str(p.get("symbol", "")).upper() == sym
            and p.get("instrument") == "option" and _d(p.get("option")).get("type") == "call"]
    longs = [p for p in mine if is_open(p) and p.get("status") != "closed"
             and option_side(p) == "long"]
    if not longs:
        return gap(f"no open long call is on file for {sym} — the breakeven rule applies to a "
                   "call written against one", is_pmcc)
    if not is_pmcc:
        lots = sorted({str(p.get("broker")) for p in positions
                       if str(p.get("symbol", "")).upper() == sym and p.get("instrument") == "equity"
                       and signed_contracts(p) >= 100})
        if lots:
            return gap(f"this is a call against the {sym} shares held at {', '.join(lots)}, "
                       "not against the long call also on file — name the structure PMCC if it "
                       "is written against the long call", False)
    by_broker = {}
    for p in longs:
        by_broker.setdefault(p.get("broker"), []).append(p)
    legs = []
    for broker, held in sorted(by_broker.items(), key=lambda kv: str(kv[0])):
        if len(held) > 1:
            return gap(f"{len(held)} long calls on {sym} sit at {broker}, and the results of "
                       "the closed calls there cannot be split between them by rule")
        p, o = held[0], _d(held[0].get("option"))
        qty, strike = abs(signed_contracts(p)), _num(o.get("strike"))
        basis = _num(p.get("cost_basis"))
        top, nested = _num(p.get("mark")), _num(o.get("mark"))
        mark = abs(top) / (100.0 * qty) if top is not None else nested
        if not basis or mark is None or strike is None:
            what = "cost basis" if not basis else "mark"
            return gap(f"your {_call_leg(p)} has no {what} on the record")
        closed = [c for c in mine if c.get("broker") == broker
                  and _d(c.get("option")).get("side") == "short"
                  and (not is_open(c) or c.get("status") == "closed")]
        blank = [c for c in closed if _num(c.get("realized_pnl")) is None]
        if blank:
            return gap(f"{len(blank)} closed {sym} call(s) at {broker} carry no realized "
                       "figure, so the effective basis cannot be computed")
        realized = sum(c["realized_pnl"] for c in closed)
        basis_ps, realized_ps = abs(basis) / (100.0 * qty), realized / (100.0 * qty)
        eff = basis_ps - realized_ps
        legs.append({"leg": _call_leg(p), "broker": broker, "strike": strike,
                     "expiration": o.get("expiration"), "contracts": qty,
                     "cost_basis_per_share": basis_ps, "realized_per_share": realized_ps,
                     "closed_calls_counted": len(closed), "effective_basis_per_share": eff,
                     "mark_per_share": mark, "mark_as_of": p.get("as_of"),
                     "underwater": mark < eff, "breakeven": strike + eff})
    under = [g for g in legs if g["underwater"]]
    floor_leg = max(under, key=lambda g: g["breakeven"]) if under else None
    return {"status": "ran", "applies": True, "legs": legs, "untested": None,
            "floor": floor_leg["breakeven"] if floor_leg else None, "floor_leg": floor_leg}


def _call_rules(sym, kind, structure, *, store_dir, memory_dir, today, positions, perr,
                replaces=None):
    t = _to_date(today) or date.today()
    return {"open_loss_line": _open_loss_line(sym, kind, store_dir, memory_dir, t.isoformat(),
                                              None if perr else positions, replaces),
            "pacing": _pacing_state(sym, kind, store_dir, memory_dir, t,
                                    None if perr else positions),
            "breakeven": _breakeven_state(sym, kind, structure, positions, perr)}


def _row_rules(rules, sym, strike, expiry, *, positions=None, account=None, accounts=None,
               replaces=None):
    """(breaks, checks) for one contract: breaks = [{status, reason}] in the
    order they are reported (the open loss line first); checks = per-rule
    "ran" / "not run: <what is missing>" strings for the row.

    Whether the contract would be a NEW ticket is `_open_ticket`'s answer for
    the account it would be written at (`account`, or every account in
    `accounts` when none is settled): a call at an account with no short call
    open on that name and expiry is a new ticket there and is counted against
    her caps, and a ticket opened this week or today is "already counted"
    only when it was opened at that same account. A roll's new leg
    (`replaces`) adds no ticket."""
    breaks, checks = [], {}
    ll, pc, be = rules["open_loss_line"], rules["pacing"], rules["breakeven"]
    checks["open_loss_line"] = ll["status"]
    if ll.get("fired"):
        breaks.append({"status": "blocked_open_loss_line", "reason": ll["plain"]})

    checks["breakeven"] = be["status"]
    g = be.get("floor_leg")
    if g and _num(strike) is not None and strike < g["breakeven"] - 1e-9:
        breaks.append({"status": "below_breakeven", "reason": (
            f"the {strike:g} strike is under the {g['breakeven']:.2f} breakeven of your "
            f"{g['leg']}: strike {g['strike']:g} plus an effective basis of "
            f"{g['effective_basis_per_share']:.2f} a share (cost {g['cost_basis_per_share']:.2f} "
            f"less {g['realized_per_share']:.2f} realized on {g['closed_calls_counted']} closed "
            f"call(s) there), and its stored mark of {g['mark_per_share']:.2f} (as of "
            f"{g['mark_as_of']}) is under that basis — assignment below the breakeven locks in "
            "a loss on the pair")})

    checks["pacing"] = pc["status"]
    if pc["status"] == "ran":
        tk = _open_ticket(sym, positions, account=account, accounts=accounts, expiry=expiry,
                          replaces=replaces)
        where = [str(account).lower()] if account else sorted(str(a).lower() for a in accounts or [])
        if replaces:
            checks["pacing"] = (f"ran: a replacement for your open {replaces['leg']}, not a new "
                                "ticket")
        elif tk["new_ticket"] is False:
            checks["pacing"] = ("ran: an add-on to the ticket already open for this name and "
                                "expiry, not a new ticket")
        else:
            hit = None
            for key, what in (("week", "used this week"), ("day", "used today"), ("open", "open")):
                n, cap = pc["counts"][key], pc["caps"][key]
                have = _d(pc.get("tickets_at")).get(key)
                # already in the count only where it was opened at the same account
                counted = bool(have is not None and where
                               and all([sym, str(expiry), a] in have for a in where))
                if cap is None or n is None or counted:
                    continue
                if n >= cap:
                    hit = f"{n} of {cap} call-writing tickets are already {what}"
                    break
            if hit is None and pc["caps"]["cluster"] is not None:
                for name in pc["clusters"]:
                    n = _d(pc.get("cluster_counts")).get(name)
                    if n is not None and n >= pc["caps"]["cluster"]:
                        hit = (f"{n} of {pc['caps']['cluster']} call-writing tickets are already "
                               f"open in your {name} cluster")
                        break
            if hit:
                breaks.append({"status": "over_pacing_cap", "reason": (
                    f"{hit} — a new {sym} ticket ({expiry}) would go over your limit, so the "
                    "default is to wait")})
    return breaks, checks


# ----------------------------------------- the rent floor on a strike she names
#
# `find_trades` turns down a call that pays under her rent floor. A strike she
# NAMES went through `gate(contract=...)`, which never looked (review
# 2026-11-24): same floor, same arithmetic, here.

def _contract_credit(c):
    """(credit a share, where it came from) from a chosen contract, or (None, None).

    Read under the names a caller is likely to hold it in: `credit_est` (the
    ledger's), `credit`, `price` (a chain row's), `mid`, or a `bid` and an
    `ask` (their midpoint). Never estimated from anything else."""
    for key in ("credit_est", "credit", "price", "mid"):
        if _num(c.get(key)) is not None:
            return float(c[key]), key
    bid, ask = _num(c.get("bid")), _num(c.get("ask"))
    if bid is not None and ask is not None:
        return (bid + ask) / 2.0, "the midpoint of its bid and ask"
    return None, None


def _rent_floor_unreadable(memory_dir, note):
    """Why her rent floor, ON FILE, could not be read — or None when no floor line
    is on file at all (then there is nothing to apply). A floor line that is
    there and is not a number used to read "not run" and leave the row passing."""
    try:
        body = str(_d(get_fact(str(memory_dir), _FLOOR_FACT)).get("body") or "")
    except Exception:  # noqa: BLE001
        return None
    if not re.search(r"(?m)^(rent_floor_pct|rent_floor_multiple|cash_yield_reference)\s*:", body):
        return None
    return (f"your rent floor is on file and could not be read ({_plain(note, 140)}), so this "
            "call has not been tested against it")


def _rent_state(sym, kind, c, chosen, spot, today, memory_dir):
    """Her rent floor against one chosen call — `find_trades`' own check.

    rent = credit / share price x 365 / days to expiry, as a percent a year
    (`_ledger_row`'s formula); the floor is `screener._rent_floor_from_memory`.
    Returns {"status", "applies", "rent_ann_pct", "floor", "break", "plain"};
    `break` is the {status, reason} entry for `call_rule_breaks` when the
    contract pays under the floor."""
    out = {"status": None, "applies": True, "rent_ann_pct": None, "floor": None, "break": None,
           "plain": None, "untested": None}
    if kind != "call":
        return dict(out, status="not run: the rent floor is a call-writing rule", applies=False)
    if not chosen:
        return dict(out, status="not run: no strike and expiry chosen yet")
    floor, note = screener._rent_floor_from_memory(str(memory_dir))
    if floor is None:
        return dict(out, status=f"not run: {_plain(note, 140)}",
                    untested=_rent_floor_unreadable(memory_dir, note))
    out["floor"] = floor
    credit, where = _contract_credit(c)
    if credit is None:
        return dict(out, status="not run: no credit on the contract")
    if _num(spot) is None or not spot > 0:
        return dict(out, status=f"not run: no share price is on file for {sym} to set the "
                                "credit against")
    exp, t = _to_date(c.get("expiration")), _to_date(today) or date.today()
    if exp is None or (exp - t).days <= 0:
        return dict(out, status="not run: the expiry on the contract is not a date in the future")
    dte = (exp - t).days
    rent = credit / spot * 365.0 / dte * 100.0
    shown = (f"{credit:g} a share against a share price of {spot:g}, over {dte} days — the "
             "credit as given on the contract, the share price delayed")
    out.update(status="ran", rent_ann_pct=rent)
    if rent < floor:
        out["break"] = {"status": "under_rent_floor", "reason": (
            f"pays about {rent:.1f}% a year on the share price, under your {floor:g}% floor — "
            f"the default is not to write it ({shown}). Your exemption for a re-write of a "
            "call that has just closed on the same shares was not tested: if this is one, "
            "the floor does not bind it and that is yours to say")}
    else:
        out["plain"] = (f"Rent: pays about {rent:.1f}% a year on the share price, at or over "
                        f"your {floor:g}% floor ({shown}).")
    return out


# ------------------------------------------ one new put against buying power
#
# A cash-secured put is only that if the cash is there. The search returned
# "pass" for puts that each obligated several times the account's cash, and
# `record` froze them (review 2026-11-24).

def _one_put(sym, strike, expiry):
    return {"symbol": sym, "instrument": "option", "quantity": 1, "broker": "(candidate)",
            "option": {"type": "put", "side": "short", "strike": float(strike),
                       "expiration": expiry}}


def _at_account(positions, account):
    """The positions on file at one account (all of them when no account is given)."""
    if not account:
        return list(positions or [])
    return [p for p in positions or [] if str(p.get("broker")).lower() == str(account).lower()]


def _known_accounts(memory_dir, positions, snaps):
    """Every account anything on file names: a position, a snapshot, an
    assignment ruling, an options approval. What "which account could a cash
    figure be for" is answered from (review pass 5)."""
    known = {str(p.get("broker")).lower() for p in positions or [] if p.get("broker")}
    known |= {str(b).lower() for b in snaps or {} if b}
    try:
        fact = get_fact(str(memory_dir), _ASSIGNMENT_FACT)
        known |= set(parse_assignment_rulings(fact["body"])) if fact else set()
    except ValueError:
        pass
    try:
        approvals, _note = screener._account_approvals_from_memory(str(memory_dir))
        known |= {str(b).lower() for b in approvals or {}}
    except Exception:  # noqa: BLE001 — unreadable approvals name no account
        pass
    return sorted(known)


def _cash_account(is_put, available_cash, broker, memory_dir, positions, snaps):
    """(account, known accounts, ambiguous) for a put's cash figure handed in by hand.

    A cash figure belongs to an account. With `broker=` it is that account's.
    With none, it can only be read as one account's when exactly ONE account
    is named anywhere on file; otherwise which account it is for is a question
    (`ambiguous` True) — the figure used to be tested as given beside whichever
    account's assignment ruling happened to be on file (review pass 5).
    """
    if broker:
        return str(broker).lower(), [], False
    if not is_put or available_cash is None:
        return None, [], False
    known = _known_accounts(memory_dir, positions, snaps)
    if len(known) == 1:
        return known[0], known, False
    return None, known, True


def _cash_sentence(res, where):
    """One plain sentence for a `bookrisk.new_put_cash_check` result: what the
    new put needs, the puts already open at the account (named), what is left
    of the cash figure (`where` says which figure), and whether it covers."""
    held, cash, new = res["open_puts"], res["available_cash"], res["new_put_obligation"]
    if res["cash_basis"] == "buying_power":
        said = (f"the new put needs ${new:,.0f} against ${cash:,.0f} {where}, taken as buying "
                "power already net of the puts open there")
    elif held:
        names = ", ".join(f"{r['symbol']} {r['strike']:g} put ({r['expiration']}"
                          + (f", {r['contracts']} contracts" if r["contracts"] != 1 else "") + ")"
                          for r in held)
        said = (f"{_n(len(held), 'put')} already open there ({names}) "
                f"{'obligates' if len(held) == 1 else 'obligate'} "
                f"${res['open_put_obligation']:,.0f} at the same time, leaving "
                f"${res['cash_after_open_puts']:,.0f} of ${cash:,.0f} {where}; the new put needs "
                f"${new:,.0f}")
    else:
        said = f"the new put needs ${new:,.0f} against ${cash:,.0f} {where}"
    return said + (" — the cash covers it" if res["covered"]
                   else f" — short by ${res['shortfall']:,.0f}")


def _buying_power(sym, strike, expiry, *, positions, perr, snaps, named, available_cash,
                  ruled=None, cash_basis="cash", approvals=None):
    """Test ONE new short put (one contract) against buying power.

    The obligation is strike x 100. It is tested with `bookrisk.new_put_cash_check`:
    her puts are cash-secured, so EVERY short put already open at the account
    — all expiries — is collateral at the same time and comes out of the cash
    first (review pass 5: only the same expiry used to count, so a new put on
    a nearer expiry than one already open read as funded on cash that was
    taken). The cash is that of the account being used: `named` when the
    account is known, otherwise EACH account on its own snapshot cash, never
    pooled (the row is funded when one account alone can fund it, and says
    which). A figure the caller supplied (`available_cash`) is `named`'s, is
    read as cash unless `cash_basis` says "buying_power" (already net of the
    open puts — the caller's statement), and `plain` says which basis was used.

    A PUT IS FUNDED ONLY WHERE ASSIGNMENT IS RULED ACCEPTABLE. `ruled` is her
    ruling for the name per account ({account: True | False}, `_put_rulings`)
    when no account was named: an account with the cash and a "yes" line funds
    it; an account with the cash and NO line does not — it is listed under
    `cash_but_no_ruling`, and its ruling is asked for, never assumed (one
    account's "yes" used to be read beside another account's cash — review
    2026-11-25). `ruled=None` — an account was named, a cash figure was
    supplied, or she answered in this conversation — counts every account
    tested, as before.

    Returns {"status": "ran" | "not run: …", "funded": True | False | None,
    "obligation", "funded_at": [accounts], "cash_but_no_ruling": [accounts],
    "by_account": {account: {"cash", "needed", "shortfall", "covered",
    "worst_expiration", "as_of", "open_put_obligation", "cash_basis"}},
    "untested": [accounts with no cash figure], "plain"}. `needed` is the new
    put plus every put open at the account (the new put alone on a
    buying-power figure). `funded` None means NOT TESTED — which is never a
    pass. Every figure is for ONE contract, and `plain` says so.
    """
    if cash_basis not in CASH_BASES:
        raise ValueError(f"cash_basis {cash_basis!r} is not one of {', '.join(CASH_BASES)}")
    out = {"status": None, "funded": None, "obligation": float(strike) * 100.0, "funded_at": [],
           "cash_but_no_ruling": [], "cash_not_approved": [], "by_account": {}, "untested": [],
           "plain": None}
    lead = (f"a {float(strike):g} put obligates ${out['obligation']:,.0f} a contract (every "
            "figure here is for one contract)")
    if perr:
        return dict(out, status=f"not run: {perr}",
                    plain=f"not tested against buying power: {perr}")
    hyp = [_one_put(sym, strike, expiry)]

    def one(account, res, as_of):
        out["by_account"][account] = {
            "cash": res["available_cash"], "needed": res["needed"],
            "shortfall": res["shortfall"], "covered": res["covered"],
            "worst_expiration": res["worst_expiration"], "as_of": as_of,
            "open_put_obligation": res["open_put_obligation"], "cash_basis": res["cash_basis"]}
        where = (("(the cash figure supplied" + (f" for {named}" if named else "")
                  + (", read as cash before any collateral)" if res["cash_basis"] == "cash"
                     else ")"))
                 if account == "supplied" else f"cash on its snapshot dated {as_of}")
        return _cash_sentence(res, where)

    if available_cash is not None:
        res = bookrisk.new_put_cash_check(_at_account(positions, named), hyp, available_cash,
                                          cash_is_net_of_collateral=cash_basis == "buying_power")
        said = [one("supplied", res, None)]
    else:
        pool = {named: snaps.get(named)} if named else dict(snaps)
        funded = {b: s for b, s in pool.items() if s and s["cash"] is not None}
        out["untested"] = sorted(str(b) for b in pool if b not in funded)
        if not funded:
            gap = (f"no snapshot is on file for {named}" if named and not snaps.get(named)
                   else "no account snapshot is on file" if not snaps
                   else "no account snapshot on file states a cash figure")
            return dict(out, status=f"not run: {gap} to read cash from",
                        plain=f"not tested against buying power: {gap} to read cash from — "
                              "a put with no cash figure behind it is not shown as passing")
        said = []
        for b in sorted(funded):
            res = bookrisk.new_put_cash_check(_at_account(positions, b), hyp, funded[b]["cash"])
            said.append(f"at {b}, " + one(b, res, funded[b]["as_of"]))
    covered = sorted(b for b, a in out["by_account"].items() if a["covered"])
    # AND ONLY WHERE OPTIONS ARE APPROVED (review pass 6). `approvals` is her
    # `account-approvals` reading ({account: "yes" | "no" | ...}, lower-case) or
    # None when no such fact is on file — then there is nothing to apply, as for a
    # call. An account with the cash and no "yes" funds nothing and is named
    # under `cash_not_approved` (a key of the result). A figure she supplied is
    # tested as given: the account it is for is checked by `gate`, which knows it.
    if approvals is not None:
        out["cash_not_approved"] = [b for b in covered if b != "supplied"
                                    and approvals.get(str(b).lower()) != "yes"]
        covered = [b for b in covered if b not in out["cash_not_approved"]]
    barred = " and ".join(readout._acct_words(str(b), approvals.get(str(b).lower()))
                          for b in out["cash_not_approved"]) if approvals is not None else ""
    if ruled is None:
        out["funded_at"] = covered
    else:
        out["funded_at"] = [b for b in covered if ruled.get(str(b).lower()) is True]
        out["cash_but_no_ruling"] = [b for b in covered if str(b).lower() not in ruled]
    out["funded"] = bool(out["funded_at"])
    out["status"] = "ran"
    tail = (f"; no cash figure for {', '.join(out['untested'])}, so not tested there"
            if out["untested"] else "")
    unruled = ", ".join(out["cash_but_no_ruling"])
    if out["funded"]:
        out["plain"] = f"{lead}: " + "; ".join(said) + tail
        if unruled:
            out["plain"] += (f"; funded at {', '.join(out['funded_at'])}, where assignment is on "
                             f"file as acceptable — {unruled} also has the cash, but no "
                             f"assignment ruling for {sym} is on file there")
        if barred:
            out["plain"] += f"; {barred} also has the cash — a put is not offered there"
    elif barred and not unruled:
        out["plain"] = (f"not funded at an account approved for options — {lead}: "
                        + "; ".join(said) + tail + f"; the cash that covers it sits at {barred}, "
                        "and a put is not written there")
    elif unruled:
        out["plain"] = (f"not funded where assignment is on file as acceptable — {lead}: "
                        + "; ".join(said) + tail + f"; {unruled} has the cash, but no assignment "
                        f"ruling for {sym} is on file there, and a ruling is never assumed")
    else:
        out["plain"] = (f"over buying power — {lead}: " + "; ".join(said) + tail
                        + ("; each account is tested on its own cash, never pooled"
                           if len(out["by_account"]) > 1 else ""))
    return out


# ------------------------------- her short-put cluster cap, WITH the new put in it
#
# One factor can carry the book while every name passes its own limit, so her
# `book-risk-params` fact caps the short-put obligations of each cluster. The
# gate computed it — and a breach was only a line of `plain`, while the search
# gated the name with no contract at all and so never counted the new put
# (review pass 5). One helper now, for a strike she names and for every row.

def _cap_basis(memory_dir):
    """The `cap_basis` line of her `book-risk-params` fact: the account whose value
    her cluster cap is measured against (lower-case), "household", or None when
    the line — or a readable fact — is not on file. Never defaulted."""
    try:
        fact = get_fact(str(memory_dir), _BOOK_RISK_FACT)
        return bookrisk.parse_book_risk_params(fact["body"]).get("cap_basis") if fact else None
    except Exception:  # noqa: BLE001 — an unreadable fact names no basis
        return None


def _cluster_cap_state(sym, kind, new_puts, *, positions, perr, memory_dir, account_value,
                       value_gap=None, basis_unstated=False):
    """Her short-put cluster cap against the open puts PLUS `new_puts`.

    Returns {"status", "applies", "not_run", "detail", "exposure", "warnings",
    "break", "untested", "unmapped", "plain"}. `break` is the {status:
    "over_cluster_cap", reason} entry when a cluster `sym` belongs to is over
    her cap with the new put counted (the open puts in it are named); it is
    None when no new put is given. `untested` is the plain reason when her cap
    IS on file for a cluster the name is in and could not be applied (no
    account value to measure it against, positions unreadable, or the fact on
    file but unreadable) — never a pass for a new put. With no cap, no cluster
    map, or a name that is in no cluster there is nothing to apply: "not run",
    said in `plain`, as before. `not_run` / `detail` are the reason and the
    extra words for the gate's "not run" line.
    """
    out = {"status": None, "applies": kind == "put", "not_run": None, "detail": "",
           "exposure": None, "warnings": [], "break": None, "untested": None, "unmapped": False,
           "unavailable": False, "plain": []}

    def skip(why, detail="", **more):
        return dict(out, status=f"not run: {why}", not_run=why, detail=detail, **more)

    if kind != "put":
        return skip("your cluster caps are written for short puts and long-dated calls; a call "
                    "against shares already held adds no exposure", applies=False)
    fact = get_fact(str(memory_dir), _BOOK_RISK_FACT)
    if fact is None:
        return skip("no book-risk-params fact on file")
    try:
        params = bookrisk.parse_book_risk_params(fact["body"])
    except ValueError as exc:
        return skip(f"book-risk-params is malformed ({_plain(exc, 100)})", untested=(
            f"your short-put cluster cap could not be read ({_BOOK_RISK_FACT} is on file but "
            "malformed), so this put has not been tested against it"))
    clusters, cap = params.get("clusters") or {}, params.get("cluster_shortput_cap_pct")
    mine = sorted(name for name, members in clusters.items() if sym in members)
    bound = bool(mine) and cap is not None      # her cap is on file for a cluster the name is in
    if perr:
        return skip(perr, untested=(
            f"your {_pc(cap)} short-put cluster cap has not been applied to this put ({sym} is "
            f"in your {', '.join(mine)} cluster): {perr}") if bound else None)
    if not clusters:
        return skip("no cluster map in book-risk-params")
    if cap is None:
        return skip("no short-put cluster cap set in book-risk-params")
    if basis_unstated and account_value is None:
        # her cap is on file and the account value it is measured against is not
        # (`cap_basis`): UNAVAILABLE — not a breach, not a pass, and not "untested"
        # either, because there is nothing yet to test it against. The caller
        # declares it (`_basis_entry`) so it is said, never silently skipped.
        return skip("unavailable — your cluster cap is on file, and which account value it "
                    "is measured against is not (the cap_basis line of your "
                    f"{_BOOK_RISK_FACT} fact), so it is neither passed nor broken",
                    unavailable=bound)
    if account_value is None or not account_value > 0:
        # no figure, or one that cannot be a share's denominator (a zero would make
        # every cluster read as inside the cap): untested either way, never a pass
        missing = account_value is None
        if missing and value_gap:
            # her fact names the basis account and it has no snapshot (`value_gap`)
            return skip(value_gap, untested=(
                f"your {_pc(cap)} short-put cluster cap has not been applied to this put "
                f"({sym} is in your {', '.join(mine)} cluster): {value_gap}") if bound else None)
        return skip("account value not supplied" if missing
                    else "the account value on file is not above zero",
                    ", and no account snapshot is on file to read it from" if missing else "",
                    untested=(
                        f"your {_pc(cap)} short-put cluster cap has not been applied to this put "
                        f"({sym} is in your {', '.join(mine)} cluster): no account value is on "
                        "file to measure the cluster against") if bound else None)
    new_puts = list(new_puts or [])
    notional = bookrisk.short_put_assignment_notional(list(positions) + new_puts)
    exposure = bookrisk.cluster_exposure(
        {"by_symbol": notional, "basis": "short-put assignment notional"}, clusters)
    warnings = bookrisk.check_cluster_caps(exposure, account_value, cap_pct=cap)
    plain = [_plain(w["message"]) for w in warnings]
    if not warnings:
        plain.append(f"No cluster is over your {_pc(cap)} short-put cap on the figures supplied"
                     + ("." if new_puts else " — these are the puts already open only: a new put "
                        "is not in this figure until a strike is named."))
    unmapped = sym in exposure["unmapped"] or not mine
    if unmapped:
        plain.append(f"{sym} is not in any cluster on your map — map it, or confirm it "
                     "stands alone.")
    out.update(status="ran", exposure=exposure, warnings=warnings, unmapped=unmapped, plain=plain)
    over = [w for w in warnings if w["cluster"] in mine]
    if over and new_puts:
        w = over[0]
        new_usd = sum(abs(p["quantity"]) * 100 * p["option"]["strike"] for p in new_puts)
        n, k = abs(new_puts[0]["quantity"]), new_puts[0]["option"]["strike"]
        members = clusters[w["cluster"]]
        held = [p for p in positions if p.get("instrument") == "option" and is_open(p)
                and _d(p.get("option")).get("type") == "put" and option_side(p) == "short"
                and str(p.get("symbol", "")).upper() in members]
        names = ", ".join(
            f"{str(p.get('symbol')).upper()} {_num(_d(p['option']).get('strike')) or 0:g} put "
            f"({_d(p['option']).get('expiration')}, {p.get('broker')})" for p in held)
        what = (f"a {k:g} put (${new_usd:,.0f})" if n == 1 else
                f"{n:g} contracts of the {k:g} put (${new_usd:,.0f})")
        out["break"] = {"status": "over_cluster_cap", "reason": (
            f"{what} would take your {w['cluster']} cluster to ${w['exposure']:,.0f} of "
            f"short-put obligations — {w['pct']:.1%} of the ${account_value:,.0f} account value, "
            f"over your {_pc(cap)} cluster cap"
            + (f"; counted with the puts already open in it: {names}" if held else
               "; it would be the only short put in the cluster")
            + " — the default is not to write it")}
    return out


# ------------------------------------ what these checks do NOT apply (review pass 5)
#
# Five reviews in a row each found a result that read `pass` / `presentable`
# while one of her rules had not been applied. Closing each gap as it is found
# does not stop the class: the result has to SAY, itself, which of her standing
# rules these checks never test — so that nothing reads as fully cleared when
# it is not. ONE table, keyed by the kind of structure; an entry belongs here
# only while no code in this module tests the rule (each was checked against
# the code on 2026-11-25). A rule that gets a test must leave the table.
#
# No number of hers is restated here: each entry names the rule and where it
# is written (`source`), and the figure stays in that source.

_RL = "reference/RISK-LEVELS.md"
_NOT_APPLIED = {
    "put": [
        {"rule": "total_put_collateral_cap",
         "source": f"{_RL}, Level 2 sizing (line 1); fact csp-cap-structure",
         "plain": "your put caps as shares of the LIVE account value: the cap on total "
                  "short-put collateral across all names was not tested, and the per-name limit "
                  "was tested at the figure pinned in your csp-lens-params fact, not re-derived "
                  "from the account value as it stands",
         "how": "Add strike x 100 x contracts for every short put open at any account "
                "(datastore.load_positions) and for this one, and set the total against the "
                "share of the account value that fact csp-cap-structure states — the value of "
                "the account it names, from that account's latest snapshot "
                "(datastore.load_snapshots). Set the pinned per-name figure in fact "
                "csp-lens-params against its own share of that same value: if the account has "
                "shrunk, the lower figure is the limit."},
        {"rule": "full_size_names_and_small_sleeve",
         "source": f"{_RL}, Level 2 sizing (line 3); fact csp-cap-structure",
         "plain": "your count of full-size put names and the small sleeve beside them",
         "how": "Group the open short puts by name (datastore.load_positions), size each name's "
                "collateral against the two size lines in fact csp-cap-structure, and count the "
                "full-size names and the small-sleeve total with this put added."},
        {"rule": "sector_concentration", "when": "level_3_up",
         "source": f"{_RL}, Level 3 concentration",
         "plain": "at most one new trade in a sector where you already have an open position "
                  "(Level 3's own line; at a higher level, that level's line governs)",
         "how": "The name's sector is its cluster in fact book-risk-params. See whether a "
                "position is already open in it (datastore.load_positions) and whether a new "
                "trade was already opened in it (datastore.load_trades); a second new one "
                "breaks the line."},
        {"rule": "no_new_semis_while_a_semis_put_is_in_the_money", "when": "level_2_down",
         "source": f"{_RL}, Level 2 concentration; fact risk-level-framework (it does not bind "
                   "at Level 3)",
         "plain": "no new semiconductor position while a semiconductor put of yours is at or "
                  "in the money",
         "how": "List the short puts open on names in the ai-semis cluster of fact "
                "book-risk-params and set each strike against the name's price in today's scan "
                "(advise.load_scan): a price at or under a strike stops a new position in a "
                "semiconductor name."},
        {"rule": "exit_rules_before_entry",
         "source": f"{_RL}, execution rule 2",
         "plain": "the exit written before entry — the profit target and the point at which "
                  "the put is cut",
         "how": "State the cut point that line of the file names with the proposal. Her "
                "files state a profit target for spreads and for calls, not for a plain put: "
                "ask her for one rather than assume it."},
        {"rule": "campaign_cash_first",
         "source": "fact csp-cap-structure; fact share-campaigns",
         "plain": "at the account that funds your share campaigns, the cash those campaigns "
                  "need comes first — the whole of the account's cash was counted",
         "how": "If the put is funded at the account whose cash funds her share campaigns, "
                "read fact share-campaigns for what the open campaigns still need there and "
                "take it out of the cash before the put is sized; say the figure used."},
    ],
    "call": [
        {"rule": "pmcc_recap_rule_as_amended", "when": "pmcc",
         "source": f"fact pmcc-underwater-recap-rule (as amended); {_RL}, execution rule 2a",
         "plain": "your rule for a call over a long-dated call, as you amended it: the pair "
                  "closing at no loss in every assignment branch, judged on the live mark — "
                  "the checks ran the older and stricter strike-against-breakeven test, on "
                  "the stored mark, with every closed call at the account counted",
         "how": "Read fact pmcc-underwater-recap-rule in full and apply its current test to "
                "this strike. Keep the results of calls that were written against shares out "
                "of the long call's basis, reassess first a long call whose written "
                "invalidation level has fired, and say which branch binds."},
        {"rule": "resting_buy_back",
         "source": "fact overwrite-profit-take-rule; " + _RL + ", execution rule 2",
         "plain": "the resting buy-to-close order placed at entry, and the level it rests at",
         "how": "Read fact overwrite-profit-take-rule and state, with the proposal, the "
                "buy-to-close level that rests from entry on this credit — it is part of the "
                "trade, not a later step."},
    ],
    "both": [
        {"rule": "earnings_within_expiry", "when": "earnings",
         "source": f"{_RL}, market-condition gates (earnings within expiry)",
         "plain": "a trade whose expiry spans the name's earnings counts as one level above its "
                  "own, so it needs you to be at that higher level",
         "how": "Her level is the risk-level line under the assumptions of this result. A trade "
                "whose expiry spans the name's own earnings date needs her to be one level "
                "above the level the trade belongs to: say so and ask, never assume the higher "
                "level."},
        {"rule": "risk_off_day",
         "source": f"{_RL}, market-condition gates (broad risk-off)",
         "plain": "on a broad risk-off day you drop to Level 1 for the day — today's market was "
                  "not read",
         "how": "Find the S&P 500 fund's change on the day — its price now against the last "
                "close, from a quote, or ask her — and whether names are falling together, "
                "which only she or the day's tape can say. At the size of drop that line of the "
                "file names, today is a Level 1 day and takes no new trade. If you cannot read "
                "it, say so and ask."},
        {"rule": "gap_day_first_30_minutes",
         "source": f"{_RL}, market-condition gates (first 30 minutes of a gap day)",
         "plain": "no new orders in the first 30 minutes of a gap day — the time of day and the "
                  "open were not read",
         "how": "Work out which session the order would fill in — today's, or the next one if "
                "the market is shut (a weekend, a holiday, after an early close). The rule "
                "binds in the first half hour after that session's 9:30 Eastern open, on a day "
                "it opens with a gap; an order going in before then waits until the half hour "
                "has passed."},
        {"rule": "auto_demotion",
         "source": f"{_RL}, moving between levels (auto-demotion)",
         "plain": "the drop in level after two max-loss trades in a row — your trade results "
                  "were not read for it",
         "how": "Read her two most recently closed trades (datastore.load_trades, and the "
                "realized result on each closed position): two in a row closed at their maximum "
                "loss lower her level as that line of the file says, for the time it says."},
        {"rule": "roll_budget", "when": "replaces",
         "source": "fact overwrite-roll-budget",
         "plain": "your roll budget for a short-option position (how many times this one has "
                  "already been rolled was not read)",
         "how": "Read fact overwrite-roll-budget, then count the earlier rolls of this position "
                "in her trade history (datastore.load_trades: a buy-to-close and a sell-to-open "
                "on the name the same day)."},
        {"rule": "roll_terms", "when": "replaces",
         "source": "fact overwrite-roll-budget",
         "plain": "what a roll must be — for a credit or close to it, and never into or past "
                  "an earnings date: the roll's net was not computed and the new expiry was "
                  "not set against the next earnings date for this",
         "how": "Price both legs from a live quote and state the roll's net; set the new "
                "expiry against the name's next earnings date (the earnings line of this "
                "result). A material debit, or an expiry on or past that date, means close or "
                "accept instead of rolling. Read the notes in fact account-approvals for the "
                "account as well: a resting buy-back order can make a broker refuse a roll "
                "ticket."},
        {"rule": "standing_rules_for_this_name", "when": "name",
         "source": "her facts that name the symbol",
         "plain": "your standing rules for {sym} itself and for the account it is traded at — "
                  "an exclusion, a delta cap or band of its own, a contract limit, a ruling to "
                  "leave it idle, an account you have said to leave alone. {facts}",
         "how": "Read each fact listed as about the name, search each fact listed as "
                "mentioning it for the symbol and read those lines, and read fact account-roles "
                "for the account the trade is at. A rule there about this name or account "
                "overrides the general band and size. If none is listed, account-roles is still "
                "read."},
        {"rule": "panic_day_no_new_premium_below_level_3", "when": "level_2_down",
         "source": f"{_RL}, market-condition gates (panic day in your sector)",
         "plain": "on a panic day in the name's sector, selling premium is for Level 3 and "
                  "above — today's sector move was not read",
         "how": "Read the day's move in the name's sector (the names in its cluster in fact "
                "book-risk-params, from today's scan or a quote): on a drop of the size that "
                "line of the file names, with volatility jumping, nothing new is sold below "
                "Level 3."},
        {"rule": "panic_day_no_buy_back", "when": "replaces",
         "source": f"{_RL}, market-condition gates (panic day in your sector)",
         "plain": "no buying back short premium on a panic day in the name's sector — a roll "
                  "buys the old leg back, and today's sector move was not read",
         "how": "Read the day's move in the name's sector (the names in its cluster in fact "
                "book-risk-params, from today's scan or a quote): on a drop of the size that "
                "line of the file names, with volatility jumping, the buy-back half of the "
                "roll waits a day."},
        {"rule": "rows_tested_one_at_a_time", "when": "several_puts",
         "source": f"{_RL}, Level 2 sizing (cash-secured); fact book-risk-params",
         "plain": "each put here was tested alone — the cash at the account and your cluster "
                  "cap were not tested for two or more of these puts together",
         "how": "Add the obligations (strike x 100 x contracts) of the puts you would show "
                "together and set the total against the cash at the account that funds them, "
                "and, for names in one cluster, against the cluster cap. Offer together only "
                "what fits together; otherwise offer them as alternatives and say so."},
        {"rule": "cluster_cap_basis", "when": "basis",
         "source": "fact book-risk-params (the cap_basis line); fact book-risk-parameters (why "
                   "the cap is unavailable until it is re-picked)",
         "plain": "your short-put cluster cap is unavailable: which account value it is "
                  "measured against is not on file (the cap_basis line), so it was neither "
                  "passed nor broken here",
         "how": "Say the cap is unavailable until she re-picks it — never that it passed or "
                "broke. On a planning turn, ask which account value it is measured against "
                "and, on her word, write a cap_basis line (an account name, or household) in "
                "fact book-risk-params."},
    ],
}
_NOT_APPLIED_HEAD = "Not applied by these checks — yours to apply before calling this cleared: "
# A structure the checks do not cover ran NOTHING: that is the widest gap of all,
# and it used to carry an empty list (review pass 6).
_NOTHING_RAN = {
    "rule": "no_check_ran_for_this_structure",
    "source": f"{_RL} (the level that allows the structure, its sizing and concentration "
              "lines, the market-condition gates, and the long-dated-call or share-lot "
              "checklist where it is one)",
    "plain": "none of these checks covers this structure, so every rule of yours for it is "
             "unapplied",
    "how": f"Work through {_RL} by hand: the level that allows the structure, that level's "
           "sizing and concentration lines, every market-condition gate, and the checklist for "
           "a long-dated call or a share lot where it is one. Say each leg as passed, failed "
           "or not looked at, and label the whole answer as worked by hand.",
}
_NOT_APPLIED_KEYS = ("rule", "source", "plain", "how")


def _earnings_not_applied(entry, sym, event, expiry, today):
    """The earnings-within-expiry entry for one result, or None when the checks
    DID settle it: a confirmed date on file that falls after the expiry is not
    inside it, so her one-level-higher rule has nothing to apply to."""
    exp, t = _to_date(expiry), _to_date(today) or date.today()
    ev = _to_date(_d(event).get("date"))
    confirmed = _d(event).get("status") == "confirmed"
    if exp is None:
        said = (f"{entry['plain']} — no expiry is named yet, so whether {sym}'s earnings fall "
                "inside it was not looked at")
    elif ev is not None and confirmed and ev > exp:
        return None
    elif ev is not None and t <= ev <= exp:
        said = (f"{sym}'s earnings date of {ev.isoformat()} "
                f"({'confirmed' if confirmed else 'an estimate'}) falls inside this expiry "
                f"({exp.isoformat()}): by your rule the trade counts as one level above its "
                "own, so it needs you to be at that higher level — and that was not applied")
    else:
        said = (f"{entry['plain']} — no confirmed earnings date ahead is on file for {sym}, so "
                f"whether one falls inside this expiry ({exp.isoformat()}) is not known")
    return {"rule": entry["rule"], "source": entry["source"], "plain": said, "how": entry["how"]}


def _extra_entry(rule):
    """One of the entries a caller adds itself (`when`: "basis", "several_puts")."""
    entry = next(x for x in _NOT_APPLIED["both"] if x["rule"] == rule)
    return {k: entry[k] for k in _NOT_APPLIED_KEYS}


def _basis_entry(accounts=None):
    """The declared `cluster_cap_basis` entry: her cluster cap is on file for the
    name's cluster and no basis line is, so the cap is UNAVAILABLE — her own
    words for it: never a breach and never a pass."""
    entry = next(x for x in _NOT_APPLIED["both"] if x["rule"] == "cluster_cap_basis")
    return {k: entry[k] for k in _NOT_APPLIED_KEYS}


_RULE_FACT_TYPES = ("parameter", "rule", "preference", "user", "feedback")
# registries the checks themselves read line by line: naming a symbol there is data
# these checks already applied, not a rule left for the reader
_REGISTRIES_READ_HERE = ("earnings-calendar", "assignment-rulings", "account-approvals",
                         "watch-universe", "book-risk-params", "csp-lens-params",
                         "weekly-risk-level")
_FACT_HEADS = {}


def _fact_heads(memory_dir):
    """[(name, type, description, body)] for every fact on file. Re-read when the
    folder changes (a fact added or rewritten)."""
    from pathlib import Path
    root = Path(str(memory_dir))
    try:
        files = sorted(f for f in root.glob("*.md") if f.name != "INDEX.md")
        stamp = (len(files), max((f.stat().st_mtime_ns for f in files), default=0))
    except OSError:
        return []
    hit = _FACT_HEADS.get(str(root))
    if hit and hit[0] == stamp:
        return hit[1]
    heads = []
    for f in files:
        try:
            text = f.read_text(errors="ignore")
        except OSError:
            continue
        m = re.match(r"\A---\n(.*?)\n---\n?(.*)\Z", text, re.S)
        fm = {}
        for line in (m.group(1).splitlines() if m else []):
            key, sep, val = line.partition(":")
            if sep:
                fm[key.strip()] = val.strip()
        heads.append((fm.get("name") or f.stem, fm.get("type"), fm.get("description") or "",
                      m.group(2) if m else text))
    _FACT_HEADS[str(root)] = (stamp, heads)
    return heads


def _facts_naming(memory_dir, sym):
    """Names of her rule-bearing facts that are ABOUT the symbol — every one, uncut.

    A standing rule about ONE name (never write it, a delta cap of its own, a
    contract limit, leave it idle) lives in a fact about that name; no check
    here reads those. A fact is listed when its NAME carries the symbol, when
    its DESCRIPTION names the ticker (as a ticker: upper-case, so the word
    "net" is not NET), or when its BODY has a line keyed by it — `TSLA: …`,
    `- **TSLA** — …`, a registry line `tsla-…: …` — which is how a fact about
    several names states one name's rule (review pass 7: such a line was
    missed, and the list was cut at twelve). Facts whose names carry it come
    first. Dated analyses, reviews and research hold no standing rule and are
    left out by their type."""
    if not sym or memory_dir is None:
        return []
    tick = re.escape(str(sym).upper())
    in_name = re.compile(rf"(?<![a-z0-9]){tick.lower()}(?![a-z0-9])")
    in_desc = re.compile(rf"(?<![A-Za-z0-9]){tick}(?![A-Za-z0-9])")
    keyed = re.compile(rf"(?mi)^[\s>*\-\d.`_#|]*\**{tick}\**\s*(:|—|–|-|\(|\|)")
    first, rest = [], []
    for name, typ, desc, body in _fact_heads(memory_dir):
        if (typ is not None and typ not in _RULE_FACT_TYPES) or name in _REGISTRIES_READ_HERE:
            continue
        if in_name.search(str(name).lower().replace("-", " ")):
            first.append(name)
        elif in_desc.search(desc) or keyed.search(body):
            rest.append(name)
    return sorted(first) + sorted(rest)


def _facts_mentioning(memory_dir, sym):
    """Her rule-bearing facts that mention the ticker ANYWHERE else in their body —
    a shared line ("NVDA, AMD: …"), an `=` line, a sentence — and are not already
    in `_facts_naming`. A second tier: a rule about the name can sit in any of
    them (review pass 8), so they are listed to be searched for the symbol,
    not read in full. Upper-case ticker only; the registries the checks read
    themselves are left out."""
    if not sym or memory_dir is None:
        return []
    about = set(_facts_naming(memory_dir, sym))
    word = re.compile(rf"(?<![A-Za-z0-9]){re.escape(str(sym).upper())}(?![A-Za-z0-9])")
    return sorted(name for name, typ, _desc, body in _fact_heads(memory_dir)
                  if name not in about and name not in _REGISTRIES_READ_HERE
                  and (typ is None or typ in _RULE_FACT_TYPES) and word.search(body))


def _not_applied(kind, sym=None, *, replaces=None, event=None, expiry=None, today=None,
                 generic=False, level=None, pmcc=False, memory_dir=None):
    """Her standing rules these checks do NOT test, for one result: a list of
    {"rule", "source", "plain", "how"} built from `_NOT_APPLIED` and nowhere else.

    `kind` is "call" | "put". Which entries a result carries depends on what it
    is (`when`): a roll's new leg (`replaces`) carries her roll budget, what a
    roll must be, and the panic-day buy-back line; a call against a long-dated
    call (`pmcc`) carries her re-cap rule as amended; her risk `level` picks
    the concentration line that is hers (Level 3's own, or Level 2's — never
    both) and, below Level 3, the panic-day selling line (an
    unknown level lists them all); the earnings rule is worded for this expiry
    and left out when a confirmed date on file falls after it; and the facts
    about `sym` are listed. (The gap-day rule was once left out by the clock;
    no clock here knows a market holiday or an early close, so it is always
    listed — review pass 8.)
    `generic=True` is the search-wide list: the earnings rule in its general
    words and no per-name entry (each row carries its own)."""
    out = []
    for entry in _NOT_APPLIED.get(kind, []) + _NOT_APPLIED["both"]:
        when = entry.get("when")
        if when == "replaces" and not replaces:
            continue
        if when in ("basis", "several_puts"):   # added by the caller that knows (`_extra_entry`)
            continue
        if when == "pmcc" and not pmcc:
            continue
        if when == "level_3_up" and level is not None and level < 3:
            continue
        if when == "level_2_down" and level is not None and level >= 3:
            continue
        if when == "earnings" and not generic:
            item = _earnings_not_applied(entry, sym, event, expiry, today)
            if item:
                out.append(item)
            continue
        if when == "name":
            if generic:
                continue                # each row carries its own, worded for its name
            facts, more = _facts_naming(memory_dir, sym), _facts_mentioning(memory_dir, sym)
            said = (("Facts on file about it: " + ", ".join(facts)) if facts
                    else f"No fact on file names {sym}")
            if more:
                said += (". Facts that mention it somewhere in their text (search each for "
                         f"{sym}): " + ", ".join(more))
            out.append(dict({k: entry[k] for k in _NOT_APPLIED_KEYS},
                            plain=entry["plain"].format(sym=sym, facts=said)))
            continue
        out.append({k: entry[k] for k in _NOT_APPLIED_KEYS})
    return out


def _not_applied_line(items):
    return _NOT_APPLIED_HEAD + "; ".join(x["plain"] for x in items) + "." if items else None


# --------------------------------------------- pacing across the whole answer

def _pacing_room(kind, store_dir, memory_dir, t, positions):
    """How many NEW call-writing tickets still fit — for the search as a whole.

    Each row is tested against her caps on its own, so with two of three
    weekly tickets used, four names can each come back `pass` (each true
    alone). This says the part no single row can: the tickets left this week,
    today and open, per cluster, and the smallest of them in one plain line.
    Counts and caps are `readout._pacing`'s own; a cap that is not on file
    stays None and bounds nothing.
    """
    out = {"status": None, "applies": True, "week": None, "today": None, "open": None,
           "clusters": None, "new_tickets_left": None, "binds": None, "plain": None}
    if kind != "call":
        why = "the ticket caps are call-writing rules"
        return dict(out, status=f"not run: {why}", applies=False,
                    plain=f"Ticket room is not counted for this search: {why}.")
    if get_fact(str(memory_dir), _FLOOR_FACT) is None:
        why = f"the {_FLOOR_FACT} fact (your ticket caps) is not on file"
        return dict(out, status=f"not run: {why}", plain=f"Ticket caps not checked: {why}.")
    p = _pacing(store_dir, memory_dir, t, positions)
    if p is None:
        why = "your trade history could not be read"
        return dict(out, status=f"not run: {why}", plain=f"Ticket caps not checked: {why}.")
    if all(p[key] is None for key, _line in _PACING_CAPS):
        why = f"{_FLOOR_FACT} states no ticket cap"
        return dict(out, status=f"not run: {why}", plain=f"Ticket caps not checked: {why}.")

    def slot(used, cap):
        left = max(0, cap - used) if cap is not None and used is not None else None
        return {"used": used, "cap": cap, "left": left}

    out.update(status="ran", week=slot(p["week"], p["week_cap"]),
               today=slot(p["day"], p["day_cap"]), open=slot(p["open"], p["open_cap"]))
    if p["cluster_cap"] is not None and p.get("cluster_counts") is not None:
        out["clusters"] = {name: slot(n, p["cluster_cap"])
                           for name, n in sorted(p["cluster_counts"].items())}
    words = {"week": ("this week", "used this week"), "today": ("today", "used today"),
             "open": ("to hold open", "open")}
    bound = [(out[k]["left"], i, k) for i, k in enumerate(("week", "today", "open"))
             if out[k]["left"] is not None]
    if not bound:
        out["plain"] = "No weekly, daily or open ticket cap is on file, so ticket room is not bounded."
        return out
    left, _i, key = min(bound)
    out["new_tickets_left"], out["binds"] = left, key
    counts = "; ".join(f"{out[k]['used']} of {out[k]['cap']} {words[k][1]}"
                       for k in ("week", "today", "open") if out[k]["left"] is not None)
    head = (f"Room for {left} more new ticket{'' if left == 1 else 's'} {words[key][0]}" if left
            else f"No room for a new ticket {words[key][0]}")
    out["plain"] = f"{head} ({counts})."
    if out["clusters"]:
        out["plain"] += " Open in each cluster: " + ", ".join(
            f"{name} {c['used']} of {c['cap']}" for name, c in out["clusters"].items()) + "."
    return out


# ------------------------------------- the bands, for the search AND a named strike
#
# One test, two callers. `find_trades` keeps a chain row only inside the regime
# table's delta band (tightened by the gate's own ceiling) and days band; a
# strike she NAMES went through `gate(contract=...)`, which never looked — a
# 0.45-delta call at 5 days read presentable on a name capped at 0.15 (review
# 2026-11-24). Both now ask these two functions.

def _delta_fail(delta, band):
    """Why |delta| is outside the band, or None when it is inside. `band` is
    {"delta": (lo, hi) | None, "dte": (lo, hi), "delta_ceiling": x | None}; with
    no delta band only the ceiling is tested (`_band_state`'s by-hand case)."""
    a, ceiling = abs(delta), band.get("delta_ceiling")
    if band["delta"]:
        dlo, dhi = band["delta"]
        if not (dlo <= a <= dhi):
            return f"delta {a:.2f} is outside the {dlo:.2f}–{dhi:.2f} band"
    if ceiling is not None and a > ceiling:
        return (f"delta {a:.2f} is above the {ceiling:.2f} ceiling the pre-trade checks set, "
                "and the band is not stretched below its own floor")
    return None


def _days_fail(dte, band):
    """Why the days to expiry are outside the days band, or None when inside."""
    tlo, thi = band["dte"]
    if not (tlo <= dte <= thi):
        return f"{dte} days to expiry is outside the {tlo}–{thi} day band"
    return None


def _band_state(kind, c, has_contract, st, spot, today, r):
    """The delta and days bands against ONE contract she named — `find_trades`' own test.

    Delta is the contract's when it carries one; else it is computed with
    `optmath.delta` from the contract's IV, the delayed share price and the
    days to expiry (at `r`, or r=0 and saying so); else the check reads "not
    run: no delta or IV on the contract". A strike on the in-the-money side of
    the share price is outside every band whatever delta is typed beside it.

    THE BY-HAND CASE. Where the regime band does not reach down to the ceiling
    the pre-trade checks set — no band at all (a slow downtrend with rich
    premium), or a band that starts above the ceiling (a fast fall on shares
    already held) — the search offers nothing and never stretches the band.
    That is the readout's "a small defensive call only": a strike she names
    by hand is held to the gate's own ceiling and the days band, and the line
    says it is a by-hand call. With no band and no ceiling nothing can be
    inside either: an `outside_band` break.

    Returns {"status", "applies", "delta", "delta_from", "dte", "by_hand",
    "break", "plain"}: `break` is the {status: "outside_band", reason} entry;
    a status other than "ran" means the bands were NOT applied — which is
    never a pass.
    """
    out = {"status": None, "applies": has_contract, "delta": None, "delta_from": None,
           "dte": None, "by_hand": False, "break": None, "plain": None}
    if not has_contract:
        return dict(out, status="not run: no strike chosen yet")
    band = {"delta": st["delta_band"], "dte": st["dte_band"],
            "delta_ceiling": _d(st.get("gate_limits")).get("delta_max")}
    ceiling = band["delta_ceiling"]
    if not band["delta"] and ceiling is None:
        return dict(out, status="ran", **{"break": {"status": "outside_band", "reason": (
            "the regime table gives no delta band for this trend, so no strike sits inside one "
            "— anything here is a by-hand decision")}})
    if not band["delta"] or ceiling is not None and ceiling < band["delta"][0]:
        why = ("the regime table gives no delta band for this trend" if not band["delta"] else
               f"the regime band starts at {band['delta'][0]:.2f} delta, above the "
               f"{ceiling:.2f} ceiling the pre-trade checks set")
        out["by_hand"], band["delta"] = why, None       # the ceiling alone binds the delta
    strike, fails, gaps = float(c["strike"]), [], []
    exp, t = _to_date(c.get("expiration")), _to_date(today) or date.today()
    if exp is None:
        gaps.append("no expiry on the contract")
    elif (exp - t).days <= 0:
        gaps.append("the expiry on the contract is not a date in the future")
    else:
        out["dte"] = (exp - t).days
    has_spot = _num(spot) is not None and spot > 0
    delta, iv = _num(c.get("delta")), _num(c.get("iv"))
    if delta is not None:
        out["delta"], out["delta_from"] = abs(delta), "the delta given on the contract"
    elif iv is not None and iv > 0:
        if not has_spot:
            gaps.append("no delta on the contract, and no share price on file to compute one "
                        "from its IV")
        elif out["dte"] is None:
            gaps.append("no delta on the contract, and its IV needs a future expiry to compute one")
        else:
            out["delta"] = abs(optmath.delta(spot, strike, iv, optmath.year_fraction(out["dte"], "calendar"),
                                             r or 0.0, kind=kind))
            out["delta_from"] = (f"computed from the contract's IV of {iv:.0%} and the delayed "
                                 f"share price, at {'r=%g' % r if r is not None else 'r=0 (no rate supplied)'}")
    else:
        gaps.append("no delta or IV on the contract")
    if out["delta"] is not None:
        fails.append(_delta_fail(out["delta"], band))
    if out["dte"] is not None:
        fails.append(_days_fail(out["dte"], band))
    if has_spot and (strike <= spot if kind == "call" else strike >= spot):
        fails.append(f"the {strike:g} strike is at or {'below' if kind == 'call' else 'above'} "
                     f"the share price of {spot:g} (delayed) — in the money, which no delta "
                     "band reaches")
    fails = [f for f in fails if f]
    if fails:
        out["break"] = {"status": "outside_band", "reason": (
            "; ".join(fails) + " — outside the band the search itself uses, so the default is "
            "not to write it")}
    out["status"] = "ran" if not gaps else "not run: " + "; ".join(gaps)
    if out["status"] == "ran" and not fails:
        tlo, thi = band["dte"]
        if out["by_hand"]:
            out["plain"] = (f"Band: a by-hand call — {out['by_hand']}, so the search offers "
                            f"nothing here. Delta {out['delta']:.2f} ({out['delta_from']}) is at "
                            f"or under that {ceiling:.2f} ceiling, and {out['dte']} days to "
                            f"expiry sit inside the {tlo}–{thi} day band.")
        else:
            dlo, dhi = band["delta"]
            cap = f" (capped at {ceiling:.2f})" if ceiling is not None else ""
            out["plain"] = (f"Band: delta {out['delta']:.2f} ({out['delta_from']}) and "
                            f"{out['dte']} days to expiry sit inside the {dlo:.2f}–{dhi:.2f} "
                            f"delta band{cap} and the {tlo}–{thi} day band.")
    return out


# ------------------------------ what is free to write: the readout's own decision
#
# THE DESIGN RULE: a name, an account and a
# contract count are eligible here ONLY IF the same scan and store make them
# available in the readout, computed by the SAME functions. Three reviews in a
# row found this module holding its own copy of those rules, each copy missing
# one more: a covered call "passed" on a name she does not hold, on a lot
# already written against, at an account with no options approval; a put
# "passed" over her per-name cash limit. Nothing below decides any of that —
# it asks `readout.eligibility` / `income_for` / `put_for`.

def _resolve_eligibility(bundle, scan, store_dir, memory_dir):
    """(eligibility, where it came from, None) or (None, None, why it could not be read).

    Today's scan when one is passed in or on file (`load_scan`) — the same
    scan the readout renders. With none, and a bundle whose market context
    was fetched, the scan's own blocks are built now from that context and
    the store (`readout.eligibility_blocks`). A bundle built from a scan
    entry with no scan to go with it cannot be answered: not run, not passed.
    """
    ctx = _d(_d(bundle).get("context"))
    today = ctx.get("today")
    if not isinstance(scan, dict):
        scan = load_scan(store_dir, today)
    if isinstance(scan, dict):
        return readout.eligibility(scan, memory_dir, store_dir, today), "today's scan", None
    mc = ctx.get("market_context")
    if isinstance(mc, dict):
        blocks = readout.eligibility_blocks([mc], store_dir, memory_dir, today)
        return (readout.eligibility(blocks, memory_dir, store_dir, today),
                "your positions and a market context fetched now — no scan from today is on file",
                None)
    return None, None, ("no scan from today is on file, and none was passed in, to read what "
                        "is available from")


def _replacement_capacity(elig, sym, pmcc, replaces):
    """How many contracts replacing the open call `replaces` frees at its account.

    The readout's own tally (`readout.account_capacity`), run twice over the
    positions it read: as they stand, and with that one call left out. The
    difference — contracts of THIS structure that could be written at an
    approved account — is what the old call uses, never more than its count."""
    positions = _d(elig).get("positions")
    if positions is None:
        return 0
    approvals = elig.get("approvals") if isinstance(elig.get("approvals"), dict) else None

    def backing(pos):
        cap = _d(readout.account_capacity(pos, approvals).get(sym))
        for b, a in _d(cap.get("accounts")).items():
            if str(b).lower() == replaces["broker"]:
                have = (int(_num(a.get("long_calls")) or 0) if pmcc
                        else int(_num(a.get("shares")) or 0) // 100)
                return min(int(_num(a.get("executable")) or 0), have)
        return 0

    try:
        freed = backing([p for p in positions if not _is_leg(p, replaces)]) - backing(positions)
    except Exception:  # noqa: BLE001 — an unreadable book frees nothing
        return 0
    return max(0, min(replaces["contracts"], freed))


def _eligibility_state(bundle, kind, structure_n, strike, resolved, contracts=1, replaces=None,
                       loss_line_clear=True):
    """What the readout makes available for this candidate, as the gate carries it.

    `resolved` is `_resolve_eligibility`'s triple. For a call: is there free,
    executable capacity for this structure at the account used, and how many
    contracts (`readout.income_for`). For a put: is the name on today's put
    list, and — when a `strike` is named — is strike x 100 x `contracts`
    inside her per-name cash limit, with every put already open on the name
    counted beside it (`readout.put_for`). Returns {"name", "status",
    "applies", "ok", "state", "reason", "contracts_available", "source",
    "cautions", "account", "accounts", "kind", "cap_usd", "fit_strike",
    "open_puts", "open_put_obligation", "cap_break", "plain"}. `ok` None
    means NOT READ — never a pass.

    A ROLL'S NEW LEG (`replaces`, `_replaced_call`): the capacity the open
    call uses is treated as free for the new leg — up to the count being
    replaced, and no further (`_replacement_capacity`; anything more is an
    add-on, tested without `replaces`). Only a "no" that is about capacity is
    lifted: every lot already written, a size that fits under one more
    contract, or — when no OTHER call on the name is past her loss line
    (`loss_line_clear`) — the readout's own loss-line block on the name. A
    "no" that comes from a reading (trend, earnings window, approval, a name
    not scanned today) stands, as it would for any call.
    """
    elig, source, why_not = resolved
    sym = _d(_d(bundle).get("candidate")).get("symbol")
    broker = _d(_d(bundle).get("context")).get("broker") or _d(replaces).get("broker")
    out = {"name": "put_view" if kind == "put" else "capacity", "status": "ran", "applies": True,
           "ok": None, "state": None, "reason": None,
           "contracts_available": None if kind == "put" else 0, "source": source, "cautions": [],
           "account": str(broker).lower() if broker else None, "accounts": {}, "kind": None,
           "cap_usd": None, "fit_strike": None, "open_puts": None, "open_put_obligation": None,
           "cap_break": None, "plain": [], "why": None}
    if elig is None:
        return dict(out, status=f"not run: {why_not}", reason=why_not)
    if kind == "put":
        if replaces:
            # a roll buys the old put back: it no longer counts beside the new one
            elig = dict(elig, positions=_without_replaced(elig.get("positions"), replaces,
                                                          contracts))
        p = readout.put_for(elig, sym, strike, contracts=contracts)
        name_ok = p["ok"] or p["why"] == "cap"          # her cash limit binds on the strike
        out.update(ok=name_ok, state="available" if name_ok else p["status"],
                   reason=None if name_ok else p["reason"], cautions=list(p["cautions"]),
                   cap_usd=p["cap_usd"], fit_strike=p["fit_strike"],
                   open_puts=p.get("open_puts"), open_put_obligation=p.get("open_obligation"))
        if name_ok and strike is not None and not p["ok"]:
            out["cap_break"] = {"status": "over_name_cap", "reason": p["reason"]}
        if name_ok:
            beside = " beside the puts already open on the name" if p.get("open_puts") else ""
            limit = ""
            if p["cap_usd"] is not None and p["fit_strike"] is not None:
                limit = (f" Your per-name cash limit is ${p['cap_usd']:,.0f}, so a put at or below "
                         f"the {p['fit_strike']:g} strike fits it{beside}.")
            elif p["cap_usd"] is not None and p.get("open_puts"):
                limit = (f" Your per-name cash limit is ${p['cap_usd']:,.0f}, and the puts already "
                         f"open on {sym} leave no room under it for another.")
            out["plain"].append(f"On the cash-secured put list read from {source}.{limit}")
        else:
            out["plain"].append(f"Not available as a cash-secured put today: {p['reason']}.")
        return out
    pmcc = structure_n in _PMCC_STRUCTURES
    res = readout.income_for(elig, sym, "pmcc" if pmcc else "covered", broker=broker)
    out.update(ok=res["ok"], state=res["status"], reason=res["reason"],
               contracts_available=res["contracts_available"], cautions=list(res["cautions"]),
               account=res["account"], accounts=res["accounts"], kind=res["kind"],
               why=res.get("why"))
    if replaces:
        inc = _d(elig.get("income"))
        household = _d(readout.account_capacity(elig.get("positions") or [], None).get(sym))
        unscanned = _d(inc.get("names")).get(sym) is None and (
            sym in (inc.get("held_no_context") or []) or (_num(household.get("writable")) or 0) > 0)
        lifted = (res["ok"] or res.get("why") == "size"
                  or (res.get("why") == "capacity" and not unscanned)
                  or (res.get("why") == "loss_line" and loss_line_clear))
        if lifted:
            freed = _replacement_capacity(elig, sym, pmcc, replaces)
            what = _n(replaces["contracts"], "contract")
            if freed < 1:
                why = (f"replacing your open {replaces['leg']} frees nothing that can be written "
                       f"against at {replaces['broker']} — nothing on file there backs it as "
                       f"{'a call against a long-dated call' if pmcc else 'a covered call'} at "
                       "an account approved for options")
                out.update(ok=False, state="no_capacity", reason=why, contracts_available=0,
                           why="capacity", cautions=[],
                           plain=[f"Nothing to write this against: {why}."])
                return out
            out.update(ok=True, state="available", reason=None, contracts_available=freed,
                       account=replaces["broker"], accounts={replaces["broker"]: freed},
                       why=None, cautions=[],
                       plain=[f"Free to write against as a replacement: the {what} your open "
                              f"{replaces['leg']} covers — up to {freed} for the new leg, and "
                              f"nothing beyond that is offered here (read from {source})."])
            return out
    if res["ok"]:
        where = (f" at {res['account']}" if res["account"] else
                 f" ({', '.join(f'{n} at {b}' for b, n in res['accounts'].items())})"
                 if len(res["accounts"]) > 1 else "")
        out["plain"].append(f"Free to write against: up to "
                            f"{_n(res['contracts_available'], res['kind'], _plural(res['kind']))}"
                            f"{where} — read from {source}.")
        out["plain"] += [c[0].upper() + c[1:] + "." for c in res["cautions"]]
    else:
        out["plain"].append(f"Nothing to write this against: {res['reason']}.")
    return out


def _account_to_search(elig, sym, structure, memory_dir):
    """(account, other free accounts) for a call search with no account named.

    The accounts are the ones `readout.income_for` says have something free.
    One such account: that one. Several: the one account among them whose
    assignment ruling for the name is "yes", with the rest returned so the
    answer can name them. Anything else — none free, several ruled on, none
    ruled on — returns (None, []) and the candidate is built as before, so her
    rulings are still asked for and never assumed.
    """
    res = readout.income_for(
        elig, sym, "pmcc" if _norm_structure(structure) in _PMCC_STRUCTURES else "covered")
    free = sorted(a for a, n in _d(_d(res).get("accounts")).items() if a and n)
    if len(free) == 1:
        return free[0], []
    if len(free) < 2:
        return None, []
    fact = get_fact(str(memory_dir), _ASSIGNMENT_FACT)
    try:
        rulings = parse_assignment_rulings(fact["body"]) if fact else {}
    except ValueError:
        return None, []
    yes = [a for a in free if rulings.get(a, {}).get(str(sym).upper()) is True]
    if len(yes) == 1:
        return yes[0], [a for a in free if a != yes[0]]
    return None, []


def _nothing_to_cover(el):
    """True when a call has physically nothing to write against at an approved
    account (`readout.income_for` why "capacity" or "approval") — as opposed to
    a name the readout holds back on a reading (trend, loss line, missing data)."""
    return (_d(el).get("name") == "capacity" and el.get("ok") is False
            and el.get("why") in ("capacity", "approval"))


def _plural(kind):
    return "calls against your long-dated calls" if "long-dated" in str(kind) else None


def gate(candidate_bundle, *, store_dir, memory_dir, account_value=None, prices=None,
         available_cash=None, contract=None, scan=None, r=None, cash_basis="cash",
         _eligibility=None):
    """Run one candidate through completeness, the gates, the regime table and the book checks.

    Returns {"verdict", "presentable", "presentable_reason", "unsupported",
    "plain", "raw", "structure", "checks", "ran", "skipped", "ask", "assumed",
    "open_questions", "inputs", "call_rules", "call_rule_breaks",
    "rule_breaks" (the same list — a put can break a rule too), "eligibility",
    "contracts_available", "contracts_by_account", "buying_power", "contract",
    "contracts", "contracts_defaulted", "peer_prints", "peer_prints_plain",
    "account_searched", "also_free_at", "cautions", "replaces",
    "not_applied"}. `verdict` is "unsupported" (a structure
    outside `SUPPORTED_STRUCTURES` — nothing is run), "incomplete" (not gated
    — `ask` says what is needed, each entry with `ask_her`: True for what only
    she can supply, False for what the market data lacks, and `plain` lists
    the two on separate lines), or the engine's own "trade" / "modify" /
    "reject". `plain` carries no internal ids; the engine's text is kept
    untouched under `raw`.

    `presentable` IS THE FIELD TO READ BEFORE SHOWING IT AS PASSING — AND IT
    MEANS EXACTLY THIS: the result passed every check that ran, and no check
    that had something of hers to apply failed to run. It does NOT mean every
    rule of hers was applied: the standing rules these checks never test are
    listed under `not_applied` (below), and a presentable result is cleared
    only once those have been applied by whoever reads it. A
    "trade" or "modify" verdict is about the NAME; it is presentable only
    when nothing that had to be tested was skipped and nothing broke:
    False for unsupported / incomplete / reject, for a chosen contract that
    breaks one of her call-writing rules, for a cash-secured put that has
    not been tested against buying power (no strike given, or no cash figure
    on file) or is over it, and for a chosen call when her rent floor is on
    file but the contract carries nothing to test it with (no credit).
    `presentable_reason` says which; `record` refuses to freeze a result that
    is not presentable as a proposal. A rule whose own FACT is not on file
    (no floor, no caps, no loss multiple) has nothing to apply: it reads
    "not run", is named in the "Did not run" line, and does not by itself
    make the result unpresentable.

    WHAT WAS NOT APPLIED (`not_applied`, review passes 5 and 6). Every
    result carries a list of {"rule", "source", "plain", "how"}: her standing
    rules that these checks do not test for this result, from ONE table
    (`_NOT_APPLIED`) that `scripts/ruleinventory.py` ties to where her rules
    are written. `how` says what to read to settle the rule. Which entries a
    result carries depends on what it is — a put, a call, a call against a
    long-dated call, a roll's new leg — on her risk level (it picks the
    concentration line that is hers), on the expiry (the earnings rule is
    worded for it, and left out when a confirmed date falls after it), on
    which facts of hers are about the symbol or mention it (they are
    listed), on whether her cluster cap has a stated basis, and — for a put
    search of several names — on the rows having been tested one at a time
    (`_not_applied`, `_basis_entry`, `_extra_entry`). The last line of `plain` lists them ("Not applied by
    these checks — yours to apply before calling this cleared: …"). An
    UNSUPPORTED result ran nothing: it carries the one entry
    `no_check_ran_for_this_structure`, and says so the same way. `record`
    refuses a proposal with no verdict on every entry (`verdicts=`).

    REVIEW PASS 6 AND THE RULE INVENTORY (2026-11-27) — more that is not a pass:
    her breakeven rule or a ticket cap that had something to apply and could
    not run (`presentable_reason` says which; rows read `not_tested_breakeven`
    / `not_tested_pacing`), and a ticket-cap, rent-floor or approvals line that
    is on file and cannot be read; a declared Level 1, for anything but a
    roll's new leg (`level_1_no_new_trades`); a put at an account that is not
    approved for options (`not_approved_account` — named, or the only account
    with the cash); a name with NO strike tested (`presentable` is False: the
    name cleared, nothing more). A put roll is gated as a replacement
    (`contract["replaces"]` names the open put): what the old put ties up —
    her per-name limit, the cash at its account, its cluster — is free for
    the count replaced. Her cluster cap is measured against the account value
    the `cap_basis` line of `book-risk-params` names (an account, or
    `household`); with no line it is UNAVAILABLE — not a breach and not a
    pass — and declared as `cluster_cap_basis`. An earnings window
    cleared by her answer in this conversation is said in `plain`.

    REVIEW PASSES 7 AND 8 (2026-11-27). A risk level that cannot be read — the
    fact missing, unparseable, or stating two different levels — leaves
    Level 1 unapplied: not presentable (`not_tested_risk_level` on a search
    row), for a new trade and for a put roll that obligates more than the put
    it replaces; at a declared Level 1 such a roll is `level_1_no_new_trades`
    here and on every search row. A call-opening trade whose date cannot be
    read leaves the ticket caps untested. Every put states its 30-day
    expected move, the price one sigma down and its collateral
    (`_put_move_line`). The gap-day rule is always listed: no clock here
    knows a holiday or an early close. `record` takes a search's verdicts per
    name, and a rule judged broken drops only the rows that carry it
    (`context["not_applied_by_row"]`).

    WHAT THE READOUT MAKES AVAILABLE (`eligibility`, the rebuild of
    2026-11-24). It is also False when the readout — on the same scan and
    store — does not make the trade available: a call with no free,
    executable capacity for this structure at the account used
    (`eligibility["state"]` "no_capacity" / "not_approved_account", with the
    readout's plain reason), a put on a name that is not on today's put list
    or is over her IV ceiling ("not_in_put_view" / "over_iv_ceiling"). The
    answer is `readout.income_for` / `readout.put_for` over `scan` — today's
    scan, passed in or, when omitted, the one on file (`load_scan`); with
    neither, a bundle whose market context was fetched has the scan's own
    blocks built now, and any other bundle reads "not run" — never a pass.
    `contracts_available` is the most contracts on offer for a call (the
    readout's count, capped at what is free at the account used; None for a
    put).

    A STRIKE SHE NAMES (`contract=`) IS TESTED LIKE A SEARCH ROW: against
    the same delta band (the regime band tightened by the gate's own
    ceiling) and days band `find_trades` uses — delta from the contract's
    `delta`, else computed with `optmath.delta` from its `iv` (at `r`, or
    r=0 and saying so), else "not run: no delta or IV on the contract" and
    NOT presentable; a strike on the in-the-money side of the share price is
    outside every band — and, for a put, against her per-name cash limit
    (strike x 100 over `cap_usd`, with the strike that would fit). Either
    failure is a `rule_breaks` / `call_rule_breaks` entry (`outside_band`,
    `over_name_cap`).

    THE PLAIN CALL RUNS WHAT IT CAN. `prices` ({symbol: spot}),
    `account_value` and `available_cash` are optional: omitted, the gate
    loads them itself — prices from today's scan on file plus the candidate's
    own spot, account value and cash per account from the latest snapshots
    (`inputs` says where each came from). `contract` cannot be sourced here:
    {"strike", "expiration" (or "expiry", as a chain row names it), "delta"
    (or "iv", to compute one), "credit_est" (or "credit" / "price" / "mid" /
    "bid" + "ask", a share), "credit_basis", "listed_expirations",
    "contracts" (how many; one when left out)}. A check
    whose input is still missing reads
    "not run: <input>", and ONE plain line ("Did not run, so not cleared: …")
    names every such check — a cash-secured put with no cash figure never
    reads as cleared, and for a put the first line after the verdict says
    whether the new put itself was tested against buying power.

    `open_questions` never stall the verdict: her undeclared risk level, an
    IV percentile not yet read for a call against a holding (which is said
    here AND, since review pass 5, keeps the result from being presentable),
    and a confirmed earnings date that came from a broker rather than the
    company.
    `call_rule_breaks` lists the rules a chosen contract breaks (an open call
    past her loss line, a strike under the breakeven of an underwater long
    call, a strike or expiry outside the bands, a put strike over her
    per-name cash limit, a credit under her rent floor, a new ticket over a
    pacing cap).

    REVIEW PASS 4 (2026-11-25) — what a named strike is also held to:

    THE COUNT. `contract["contracts"]` is how many contracts the strike is
    tested for: a positive whole number (anything else raises ValueError
    naming the field). Left out it is ONE, `contracts_defaulted` is True and
    `plain` says "Checked for one contract". `contracts` is the count tested
    (None when no strike is named). For a call, a count over
    `contracts_available` is the rule break `over_contracts_available`
    (both numbers in its reason). For a put, the per-name cash limit, the
    buying-power test and the assignment-cash and cluster checks all use
    strike x 100 x contracts.

    A PUT IS FUNDED ONLY WHERE ASSIGNMENT IS RULED ACCEPTABLE. With an
    account named (`broker=` on the bundle) the ruling read is that
    account's. With none, `buying_power["funded_at"]` holds only accounts
    whose own `assignment-rulings` line for the name is "yes";
    `also_free_at` lists the accounts that have the cash and no ruling line
    (named in `plain`), and `account_searched` is the one account it is
    funded at. When ONLY such unruled accounts can fund it, the result is
    `verdict: "incomplete"` with one `ask` entry naming the account — what
    naming that account would have asked — and a ruling is never assumed.
    Her answer in this conversation (`overrides={"assignment_acceptable":
    …}`) is hers for this ask at whichever account, as before. (A cash
    figure supplied with no account named is no longer tested as given —
    see "A CASH FIGURE BELONGS TO AN ACCOUNT" below.)

    AN ADD-ON. On a name with a short call already open: (a) when her loss
    line is on file and could not be applied to that call (no cost basis or
    mark on its record, or `book-risk-params` on file but unreadable) the
    result is not presentable, contract or no contract, and
    `presentable_reason` says what is missing — untested is not a rule
    break, so `rule_breaks` stays empty; with no loss line on file there is
    nothing to apply, as before. (b) Her IV-percentile coverage rule
    (`call_rules["coverage_binding"]`, `checks["coverage_binding"]`): when
    a short call is open on the name — at ANY account, since review pass 5
    — and the candidate's IV
    percentile is under its floor (the gate module's semiconductor or
    general floor), or has not been read, `rule_breaks` leads with
    `coverage_bound` and the result is not presentable — unless the bundle
    carries her `coverage_bound_override`, in which case it is tested as
    usual and `plain` says the binding was overridden on her word. A new
    ticket (no short call open on the name at any account) is never bound.

    PEER EARNINGS. With an expiry on the contract, `peer_prints` is the
    list of {symbol, date, status} for the name's cluster peers whose
    earnings date falls inside the expiry's life — [] when there are none,
    None when the cluster map or the calendar could not be read — and
    `peer_prints_plain` (also a line of `plain`, starting "Peer earnings")
    says which in one sentence. The same helper feeds the search rows. A
    readout line: it gates nothing.

    THE CREDIT IS PER SHARE. A credit at or above the share price (for a
    put, at or above the strike) raises ValueError saying so; a
    `credit_basis` that is not one of `ledger.CREDIT_BASES` raises
    ValueError listing them (it says where the price came from, never its
    unit). A credit with NO basis is still gated; `record` refuses to
    freeze it and lists the accepted values. With no `listed_expirations`
    the roll-path line reads "not run" and says to pass
    `listed_expirations=[...]`.

    REVIEW PASS 5 (2026-11-25) — six more ways a result read as passing:

    THE PUTS ALREADY OPEN COUNT. Her per-name cash limit is tested on the
    new contracts PLUS every short put already open on the name, at any
    account and on any expiry (`eligibility["open_puts"]`,
    `["open_put_obligation"]`; `fit_strike` is what fits beside them). And
    the cash test is `bookrisk.new_put_cash_check`: every short put open AT
    THE ACCOUNT, all expiries, comes out of the cash figure before the new
    put is funded from it (`checks["assignment_cash"]` results carry
    `open_put_obligation`, `new_put_obligation`, `cash_after_open_puts`,
    `needed`, `cash_basis`). Snapshot cash is cash. A figure handed in
    (`available_cash=`) is read as cash too — nothing on file can tell
    whether it is already net of that collateral — unless
    `cash_basis="buying_power"` says it is the broker's buying power; the
    plain line says which basis was used. Both lines name the puts counted.

    A CASH FIGURE BELONGS TO AN ACCOUNT. For a put, `available_cash=` with
    no account on the bundle (`broker=`) is `verdict: "incomplete"` with ONE
    `ask` entry (`field: "cash_account"`, `accounts`: the accounts on file)
    — unless exactly one account is named anywhere on file, in which case
    the figure is read as that account's and `plain` says so. With the
    account named, only that account's open puts are counted against it.

    THE CLUSTER CAP COUNTS THE NEW PUT. A named put (for the count named)
    that takes a cluster it belongs to over her short-put cluster cap is the
    rule break `over_cluster_cap` (the reason names the puts already open in
    the cluster) and is not presentable. When her cap is on file for the
    name's cluster and could not be applied — no account value to measure
    against, or the fact unreadable — the result is not presentable and
    `presentable_reason` says so (untested, so `rule_breaks` stays empty).

    THE IV PERCENTILE IS READ FIRST (her `overwrite-entry-floor` rule: the
    read is mandatory for every name a call is written on). For a call
    structure with no `iv_percentile` on the candidate the result is not
    presentable, contract or no contract; `checks["iv_percentile"]` reads
    "not run: …" and `presentable_reason` says the read comes first. With it
    read and UNDER its floor on a new ticket, `cautions` (a new key: plain
    sentences about the size) says a smaller size fits and that NO FIGURE
    for that smaller size is computed anywhere — so `contracts_available`
    is not cut by it, and the size is hers to set.

    ONE OPEN TICKET, TWO CAREFUL READINGS (`_open_ticket`). For the coverage
    binding an add-on is a call on a name with a short call open at ANY
    account. For the ticket caps a call at an account with no short call
    open on that name and expiry is a NEW ticket at that account and is
    counted (`checks["pacing"]["ticket"]` says which it was).
    `contracts_by_account` is `contracts_available` split by account
    ({account: n}; None for a put).

    A ROLL'S NEW SHORT LEG. `contract["replaces"] = {"strike": k,
    "expiration": d}` names the open short call on this name that the new
    leg replaces (at the bundle's account, or the one account it is open
    at). It must match an open position — otherwise ValueError naming what
    IS open. When it matches (`replaces` on the result: the leg, its account
    and its contract count): the capacity that call uses is free for the new
    leg, up to the count being replaced (`contracts_available`; more is the
    break `over_contracts_available`); the open-loss-line block is not
    applied to the call being replaced (rolling it IS the decision); it is
    not a new ticket; and it is not an add-on, so coverage is not bound.
    Everything else still binds the new leg — the pre-trade checks and the
    earnings window, the bands, the rent floor, the breakeven, the IV
    percentile read, peer earnings. `plain` says it was tested as a
    replacement and that the cost to buy the old call back and the roll's
    net debit or credit were NOT computed; her roll budget is listed under
    `not_applied`.
    """
    if cash_basis not in CASH_BASES:
        raise ValueError(f"cash_basis {cash_basis!r} is not one of {', '.join(CASH_BASES)} — "
                         "'cash' (the default: the puts already open are taken out of the "
                         "figure first) or 'buying_power' (already net of them)")
    bundle = _d(candidate_bundle)
    cand = dict(_d(bundle.get("candidate")))
    sym = cand.get("symbol")
    ctx = _d(bundle.get("context"))
    structure_n = _norm_structure(cand.get("structure"))
    is_put = structure_n in _PUT_STRUCTURES
    # the chosen contract, with the expiry under ONE name whichever the caller used
    c = dict(contract) if isinstance(contract, dict) else {}
    if not c.get("expiration") and c.get("expiry"):
        c["expiration"] = c["expiry"]
    contract = c if isinstance(contract, dict) else None
    # how many contracts the strike she named is tested for: hers, or one — said
    count, count_defaulted = _contract_count(c)
    named_strike = _num(c.get("strike")) is not None
    out = {"symbol": sym, "structure_name": cand.get("structure"), "verdict": None,
           "presentable": False, "presentable_reason": None, "unsupported": False,
           "plain": [],
           "raw": None, "structure": None, "checks": {}, "ran": [], "skipped": [], "ask": [],
           "assumed": list(bundle.get("assumed") or []),
           "call_rules": None, "call_rule_breaks": [], "rule_breaks": [], "inputs": {},
           # the count a named strike was tested for (None: no strike named), and
           # whether that count was the default of one rather than hers
           "contracts": count if named_strike else None,
           "contracts_defaulted": count_defaulted,
           # the cluster peers' earnings dates inside a named expiry (None: not read)
           "peer_prints": None, "peer_prints_plain": None,
           # the account the trade was tested at, and — for a put with no account
           # named — the accounts that have the cash but no assignment ruling on file
           "account_searched": str(ctx["broker"]).lower() if ctx.get("broker") else None,
           "also_free_at": [],
           # what the readout makes available (None until the name passes its checks)
           "eligibility": None, "contracts_available": None if is_put else 0,
           # the same count split by account ({account: n}; None for a put)
           "contracts_by_account": None if is_put else {},
           "buying_power": {"applies": is_put, "tested": False, "funded": None, "funded_at": [],
                            "reason": None},
           # plain sentences about the SIZE on offer that gate nothing (a thin IV reading)
           "cautions": [],
           # the open call a roll's new leg replaces (None: not a replacement)
           "replaces": None,
           # her standing rules these checks do not test (`_NOT_APPLIED`): set below
           "not_applied": [],
           # asked for, but never a gate input (her risk level): stated, not stalled on
           "open_questions": [dict(a, kind="ask", detail=a.get("question"))
                              for a in bundle.get("asked") or []
                              if a.get("field") not in set(_AUTO_FIELDS) | set(_USER_FIELDS)
                              | {"event_within_15d"}],
           "contract": contract}
    if bundle.get("unsupported") or structure_n not in SUPPORTED_STRUCTURES:
        # Nothing is run for a structure these checks do not cover — whatever
        # the bundle claims about itself, the structure is what is trusted.
        reason = bundle.get("reason") or _unsupported_reason(cand.get("structure"))
        nothing = [dict(_NOTHING_RAN)]
        out.update(verdict="unsupported", unsupported=True,
                   plain=[reason, _not_applied_line(nothing)],
                   presentable_reason=reason, open_questions=[], assumed=[],
                   not_applied=nothing)
        return out
    if contract is not None:
        # a credit that cannot be a per-share figure, or a basis the ledger does
        # not define, is a caller's slip: refused here, never tested as given
        _check_contract(c, "put" if is_put else "call", ctx.get("spot"))
    try:
        positions = [p for p in load_positions(str(store_dir)) if isinstance(p, dict)]
        perr = None
    except Exception as exc:  # noqa: BLE001
        positions, perr = [], f"the position store could not be read ({type(exc).__name__})"
    # a roll's new leg: the open call it replaces must BE open (ValueError otherwise)
    replaced = _replaced_call(sym, "put" if is_put else "call", c.get("replaces"), positions,
                              perr, ctx.get("broker"))
    out["replaces"] = replaced
    # her standing rules these checks do not test, for this structure and expiry
    out["not_applied"] = _not_applied("put" if is_put else "call", sym, replaces=replaced,
                                      event=bundle.get("event"), expiry=c.get("expiration"),
                                      today=ctx.get("today"), level=bundle.get("risk_level"),
                                      pmcc=structure_n in _PMCC_STRUCTURES, memory_dir=memory_dir)
    still = (["Still to ask: " + " ".join(q["detail"] for q in out["open_questions"])]
             if out["open_questions"] else [])
    # Two more things are said and never stall the verdict: where a confirmed
    # earnings date came from, and an IV percentile that has not been read.
    event = _d(bundle.get("event"))
    if (event.get("status") == "confirmed" and _num(event.get("days")) is not None
            and event["days"] >= 0):
        src = bundle.get("event_source")
        # a bundle that does not say where the date came from is not read as a relay
        caution = (earnings_source_caution(event.get("date"), src.get("text"))
                   if isinstance(src, dict) else None)
        if caution:
            out["open_questions"].append({"field": "event_within_15d", "kind": "check",
                                          "detail": caution})
            still.append("Earnings: " + caution + ".")
    held_here = any(_d(h).get("shares") or _d(h).get("long_calls")
                    for h in _d(ctx.get("held_at")).values())
    if not is_put and held_here and cand.get("iv_percentile") is None:
        line = "IV percentile not read yet — it sizes the trade"
        out["open_questions"].append({"field": "iv_percentile", "kind": "read", "detail": line})
        still.append(line + ".")
    book = (("size_caps", "Size check"), ("roll_path", "Roll-path check"),
            ("assignment_cash", "Assignment-cash check"), ("cluster_caps", "Cluster check"))
    elig_name = "put_view" if is_put else "capacity"
    later = (("gates", "The pre-trade checks"), ("structure", "The structure defaults")) + book + (
        ("open_loss_line", "Open-loss-line guard"), ("pacing", "Ticket-cap check"),
        ("breakeven", "Breakeven check"), ("rent_floor", "Rent-floor check"),
        ("band", "Band check"), ("name_cap", "Per-name cash limit check"),
        ("coverage_binding", "Coverage-binding check"), ("iv_percentile", "IV-percentile read"),
        (elig_name, _ELIG_LABELS[elig_name][0].upper() + _ELIG_LABELS[elig_name][1:]))

    def stop(verdict, reason, names):
        out["verdict"] = verdict
        out["presentable_reason"] = ("the pre-trade checks did not pass" if verdict == "reject"
                                     else "not checked yet — the candidate is incomplete")
        for name, label in names:
            _not_run(out, name, reason, label)
        return out

    def incomplete():
        """Not gated. What only SHE can supply and what the market data lacks
        are two different jobs, so they are listed on separate lines."""
        def said(items, strip=""):
            texts = []
            for a in items:
                text = _plain(a["detail"])
                text = text[len(strip):] if strip and text.startswith(strip) else text
                texts.append(text if text.endswith(("?", ".")) else text + ".")
            return " ".join(dict.fromkeys(texts))                 # each said once
        hers = [a for a in out["ask"] if a["ask_her"]]
        data = [a for a in out["ask"] if not a["ask_her"]]
        out["plain"] = ["Not checked yet — the candidate is incomplete."]
        if hers:
            out["plain"].append("Ask her: " + said(hers))
        if data:
            out["plain"].append("Not available from market data: "
                                + said(data, "market data unavailable: "))
        out["plain"] += still
        stop("incomplete", "the candidate is incomplete", later)
        # A call with physically nothing to write against — not held, every lot
        # already written, or no approved account — is said so before any
        # question: there is nothing to ask her about yet. Only those count. A
        # "no" that comes from a reading (trend, history, a feed that is down)
        # leaves the questions and the data gaps standing, and so does a put.
        try:
            el = _eligibility_state(
                bundle, "put" if is_put else "call", structure_n,
                float(c["strike"]) if _num(c.get("strike")) is not None else None,
                _eligibility or _resolve_eligibility(bundle, scan, store_dir, memory_dir),
                replaces=replaced)
        except Exception:  # noqa: BLE001 — eligibility never turns "incomplete" into a crash
            el = None
        if el and _nothing_to_cover(el):
            out["eligibility"] = el
            out["contracts_available"] = el["contracts_available"]
            out["presentable_reason"] = el["reason"]
            out["plain"] = [el["reason"][0].upper() + el["reason"][1:] + "."] + still
            out["ask"] = []
        return out

    # --- completeness: a half-filled candidate never reaches the gate
    report = completeness.check_candidate(cand)
    out["ran"].append("completeness.check_candidate")
    out["checks"]["completeness"] = {"status": "ran", "plain": [], "result": report}
    hers_only = set(_USER_FIELDS) | {"event_within_15d", "risk_level"}
    known = {}
    for m in bundle.get("missing") or []:
        known[m["field"]] = dict(m, kind="missing",
                                 ask_her=bool(m.get("ask_her", m["field"] in hers_only)))
    for a in bundle.get("asked") or []:
        known[a["field"]] = dict(a, kind="ask", detail=a.get("question"), ask_her=True)
    if report["required_missing"]:
        for item in report["required_missing"]:
            f = item["field"]
            out["ask"].append(known.get(f) or {"field": f, "kind": "missing",
                                               "detail": f"{item['label']} — {item['why']}",
                                               "ask_her": f in hers_only})
        return incomplete()

    # --- the gates
    if cand.get("iv_percentile") is not None:
        _check_iv_percentile(cand["iv_percentile"])     # a hand-built bundle is held to it too
    try:
        raw = _filter.evaluate_candidate(cand)
    except ValueError as exc:
        field = "iv_regime" if "iv_regime" in str(exc) else "price_regime"
        out["ask"].append({"field": field, "kind": "missing", "ask_her": False,
                           "detail": f"the scan's {field.replace('_', ' ')} label is not one the "
                                     f"gate reads ({cand.get(field)!r}) — fetch a market context"})
        return incomplete()
    out["ran"].append("filter.evaluate_candidate")
    out["raw"] = raw
    out["verdict"] = raw["decision"]
    out["checks"]["gates"] = {"status": "ran", "plain": [_plain_reason(r) for r in raw["reasons"]]}
    if raw["decision"] == "trade":
        out["plain"] = list(out["checks"]["gates"]["plain"])     # the one line says it
    else:
        head = ("Passes the pre-trade checks, with adjustments:" if raw["decision"] == "modify"
                else "Does not pass the pre-trade checks:")
        out["plain"] = [head] + out["checks"]["gates"]["plain"]
    after_verdict = len(out["plain"])       # where a put's buying-power line goes: right here

    event = _d(bundle.get("event"))
    stale_event = (event.get("status") == "confirmed" and _num(event.get("days")) is not None
                   and event["days"] < 0)
    if stale_event:
        out["plain"].append(f"Earnings: the last confirmed date on file ({event['date']}) is in "
                            "the past — the next date is not on file, so nothing beyond it is "
                            "cleared.")
    if out["assumed"]:
        said = {"assignment_acceptable": ("assignment is acceptable", "assignment is not acceptable"),
                "own_business_6_18mo": ("you would own it for 6–18 months",
                                        "you would not own it for 6–18 months")}
        bits = []
        for a in out["assumed"]:
            if a["field"] == _COVERAGE_OVERRIDE:    # her word for this ask: said on the coverage line
                continue
            if a["field"] == "is_semi":         # which IV-percentile floor was used, and why
                bits.append(a["text"] + f" (your fact {a['fact']}"
                            + (", not yet confirmed by you" if a.get("note") == _UNCONFIRMED
                               and not a.get("unread") else "") + ")")
                continue
            if a["field"] == "risk_level":
                what, where = f"risk {a['text']}", f"your fact {a['fact']}, updated {a.get('updated')}"
            else:
                what = said.get(a["field"], (a["field"],) * 2)[0 if a["value"] else 1]
                where = (f"your fact {a['fact']}" + (f": {a['line']}" if a.get("line")
                                                     and a["field"] == "assignment_acceptable" else "")
                         if a.get("fact") else a.get("source") or "on file")
                if a.get("fact") and a.get("source"):
                    where = f"{a['source']}, {where}"
            if a.get("note") == _UNCONFIRMED:
                where += ", not yet confirmed by you"
            bits.append(f"{what} ({where})")
        if bits:
            out["plain"].append("Assuming, as before: " + "; ".join(bits) + ".")
    out["plain"] += still
    if any(o.get("field") == "event_within_15d" and o.get("value") is False
           for o in bundle.get("overridden") or []):
        out["plain"].append(
            "Earnings window: read as clear on her word in this conversation, not from a "
            "confirmed date on file — only a confirmed date clears it by your rule, so the date "
            "is checked against the company's notice before anything is written.")
    if raw["decision"] == "reject":
        return stop("reject", "the pre-trade checks did not pass", later[1:])

    # --- structure defaults: the regime table's own, plus the gate's own limits
    rec = regime.recommend(cand["price_regime"], cand["iv_regime"])
    out["ran"].append("regime.recommend")
    limits = {k: raw["adjustments"][k] for k in ("coverage_max", "delta_max")
              if k in raw["adjustments"]}
    out["structure"] = {"delta_band": rec["delta_range"], "dte_band": rec["dte_range"],
                        "dte_target": rec["dte_target"], "coverage_range": rec["coverage_range"],
                        "gate_limits": limits, "note": _plain(rec["note"]),
                        "source": "regime.recommend"}
    if rec["delta_range"]:
        lo, hi = rec["delta_range"]
        text = (f"Structure from the regime table: {lo:.2f}–{hi:.2f} delta, "
                f"{rec['dte_range'][0]}–{rec['dte_range'][1]} days out (target {rec['dte_target']}), "
                f"coverage {_pc(rec['coverage_range'][0])}–{_pc(rec['coverage_range'][1])}.")
    else:
        text = "The regime table gives no delta band for this trend — any call here is a by-hand decision."
    if limits:
        text += " The checks above cap it at " + ", ".join(
            f"{'delta' if k == 'delta_max' else 'coverage'} {v:.2f}" if k == "delta_max"
            else f"coverage {_pc(v)}" for k, v in sorted(limits.items())) + "."
    out["checks"]["structure"] = {"status": "ran", "plain": [text]}
    out["plain"].append(text)
    if named_strike:
        # the count this strike was tested for is said, so one contract's test is
        # never read as covering the count she has in mind
        out["plain"].append(
            "Checked for one contract — no count was given on the contract, so the capacity, "
            "cash and limit tests below are for one; name the count (contracts=N) to test more."
            if count_defaulted else f"Checked for {_n(count, 'contract')}, the count named.")
    if replaced:
        # said once, near the top: what kind of test this was, and what it did not price
        out["plain"].append(
            f"Tested as a replacement for your open {replaced['leg']} — a roll's new short leg, "
            f"for up to the {_n(replaced['contracts'], 'contract')} that {replaced['type']} "
            f"covers. The cost to buy that {replaced['type']} back, and the net debit or credit "
            "of the roll, were not computed here.")

    if is_put and named_strike:
        # stated at entry for every put (her file asks for it on a name with rich premium)
        out["plain"].append(_put_move_line(sym, ctx.get("spot"), ctx.get("atm_iv"),
                                           c.get("strike"), count))

    # --- a cash figure handed in belongs to an account: for a put, with no
    #     account named and more than one on file, that is the one question
    snaps = _snapshot_inputs(store_dir)
    cash_account, known_accounts, cash_ambiguous = _cash_account(
        is_put, available_cash, ctx.get("broker"), memory_dir, positions, snaps)
    if cash_ambiguous:
        q = (f"Which account is the cash figure of ${available_cash:,.0f} for"
             + (f" — {', '.join(known_accounts[:-1])} or {known_accounts[-1]}"
                if len(known_accounts) > 1 else "") + "?")
        why = ("A cash figure was supplied with no account named. A put is funded at one "
               "account — against that account's own assignment ruling and the puts already "
               "open there — so the figure is not tested until it has an account.")
        out["verdict"] = "incomplete"
        out["ask"] = [{"field": "cash_account", "kind": "ask", "ask_her": True, "question": q,
                       "detail": q, "accounts": known_accounts,
                       "note": "a cash figure was passed with no account (broker) named"}]
        out["presentable_reason"] = ("not checked yet — the candidate is incomplete: "
                                     + why[0].lower() + why[1:])
        out["plain"] = ["Not checked yet — the candidate is incomplete.", "Ask her: " + q,
                        why] + still
        for name, label in later[2:]:
            _not_run(out, name, "the candidate is incomplete", label)
        return out
    if is_put and cash_account and not ctx.get("broker"):
        out["account_searched"] = cash_account
    # a put roll is tested at the account the old put sits at, and against the book
    # as it stands once that put is bought back (review pass 6)
    put_named = ctx.get("broker") or (replaced["broker"] if is_put and replaced else None)
    if is_put and replaced and not ctx.get("broker"):
        out["account_searched"] = replaced["broker"]
    held_positions = positions
    if is_put and replaced:
        positions = _without_replaced(positions, replaced, count)
    resolved = _eligibility or _resolve_eligibility(bundle, scan, store_dir, memory_dir)
    approvals = _d(resolved[0]).get("approvals") if isinstance(
        _d(resolved[0]).get("approvals"), dict) else None
    if approvals is not None:
        approvals = {str(k).lower(): v for k, v in approvals.items()}

    def approved(account):
        """Her options approval for an account — with no approvals fact on file
        there is nothing to apply (the readout says so), exactly as for a call."""
        return approvals is None or approvals.get(str(account).lower()) == "yes"

    # --- her call-writing rules: an open call past her loss line, the ticket
    #     caps, the breakeven of an underwater long call
    rules = _call_rules(sym, "put" if is_put else "call", cand.get("structure"),
                        store_dir=store_dir, memory_dir=memory_dir, today=ctx.get("today"),
                        positions=held_positions, perr=perr, replaces=replaced)
    out["call_rules"] = rules
    c = _d(contract)
    has_contract = _num(c.get("strike")) is not None
    chosen = has_contract and bool(c.get("expiration"))
    kind = "put" if is_put else "call"

    # --- what the readout makes available: free capacity at an approved account
    #     for a call, the put list and her per-name cash limit for a put. Asked
    #     of `readout`, never decided here.
    el = _eligibility_state(bundle, kind, structure_n, float(c["strike"]) if has_contract else None,
                            resolved, contracts=count, replaces=replaced,
                            loss_line_clear=not rules["open_loss_line"].get("fired"))
    out["eligibility"] = el
    out["contracts_available"] = el["contracts_available"]
    if not is_put:
        out["account_searched"] = el["account"]
        # the count on offer, by account: the one account used, or each account's own
        # free count (never more than the total on offer) when none was settled
        n_free = el["contracts_available"] or 0
        out["contracts_by_account"] = (
            {} if not n_free else {el["account"]: n_free} if el["account"]
            else {b: min(n, n_free) for b, n in sorted(_d(el["accounts"]).items())})
    # a call for more contracts than are free to write against is not a trade:
    # the count on offer is the readout's own, and the count she named is tested
    over_count = None
    if (not is_put and has_contract and el["status"] == "ran" and el["ok"]
            and count > (el["contracts_available"] or 0)):
        free = el["contracts_available"] or 0
        over_count = {"status": "over_contracts_available", "reason": (
            (f"{count} contracts were asked for and {free} {'is' if free == 1 else 'are'} free "
             f"to write as a replacement for your open {replaced['leg']} — a replacement covers "
             "the count being replaced, and anything past it is an add-on, tested on its own")
            if replaced else
            (f"{count} contracts were asked for and {free} {'is' if free == 1 else 'are'} free "
             "to write against" + (f" at {el['account']}" if el["account"] else "")
             + " — the count on offer is the one today's readout gives, and nothing past it has "
             "anything to cover it"))}
    if is_put and replaced and has_contract and count > replaced["contracts"]:
        over_count = {"status": "over_contracts_available", "reason": (
            f"{count} contracts were asked for as a replacement for your open {replaced['leg']}, "
            f"which is {_n(replaced['contracts'], 'contract')} — a replacement covers the count "
            "being replaced, and anything past it is a new put, tested on its own")}
    # Level 1 is "manage existing positions only — no new trades" (review pass 6: a
    # declared Level 1 was read, said under the assumptions, and never applied).
    # A roll's new leg manages what is open; anything else is a new trade.
    level_break, level_untested = None, None
    # a put roll obligates more than the put it replaces (a higher strike, or more
    # contracts): that much is NEW risk, whatever the rest of the roll manages
    roll_adds = bool(is_put and replaced and has_contract and float(c["strike"]) * count * 100.0
                     > replaced["strike"] * replaced["contracts"] * 100.0 + 1e-9)
    if bundle.get("risk_level") is None:
        # No level could be read — the fact is missing, or on file and unreadable
        # (a level written "L1" used to read as "no level", and the result passed:
        # review pass 7). Level 1 takes no new trade, so with the level unknown
        # that line has not been applied: untested, never a pass. Her word in this
        # conversation (`overrides={"risk_level": n}`) settles it.
        level_untested = (
            "your risk level could not be read from your weekly-risk-level fact, so Level 1's "
            "no-new-trades line has not been applied — nothing is shown as passing until the "
            "level is known")
    if bundle.get("risk_level") == 1:
        old_usd = (replaced["strike"] * replaced["contracts"] * 100.0) if replaced else None
        if (replaced and is_put and has_contract
                and float(c["strike"]) * count * 100.0 > old_usd + 1e-9):
            # Level 1 is no new RISK: a put roll that obligates more than the put it
            # replaces adds some (a higher strike, or more contracts)
            level_break = {"status": "level_1_no_new_trades", "reason": (
                "your risk level is Level 1 — no new risk — and this roll adds some: the new "
                f"put obligates ${float(c['strike']) * count * 100.0:,.0f} against "
                f"${old_usd:,.0f} for the put it replaces")}
        elif replaced:
            out["plain"].append(
                "Your risk level is Level 1, which takes no new trade but allows managing what "
                "is open: this is a roll's new leg, so Level 1 does not stop it.")
        else:
            level_break = {"status": "level_1_no_new_trades", "reason": (
                "your risk level is Level 1 — manage what is open (roll, close, take "
                "assignment) and open nothing new — and this would be a new trade")}
    # a cash-secured put is written only at an account approved for options, as a
    # call is (review pass 6: a put named at an unapproved account read as passing)
    approval_break = None
    put_account = put_named or cash_account
    if (approvals is None and resolved[0] is not None
            and get_fact(str(memory_dir), screener._ACCOUNT_APPROVALS_FACT) is not None):
        # her approvals are ON FILE and could not be read: no account can be confirmed
        # (a missing fact has nothing to apply; an unreadable one is not "every
        # account may write" — rule inventory, 2026-11-27)
        approval_break = {"status": "not_approved_account", "reason": (
            "your account approvals are on file and could not be read, so no account can be "
            "confirmed as approved for options — fix the account-approvals fact first")}
    elif is_put and put_account and not approved(put_account):
        approval_break = {"status": "not_approved_account", "reason": (
            "a cash-secured put cannot be written at "
            + readout._acct_words(str(put_account).lower(),
                                  approvals.get(str(put_account).lower())))}
    # her IV-percentile coverage rule: an add-on to an open ticket is bound at the
    # first tranche while the reading is under its floor (or has not been read)
    rules["risk_level"] = {"status": "ran" if not level_untested else
                           "not run: no risk level could be read", "applies": True,
                           "level": bundle.get("risk_level"), "untested": level_untested}
    rules["coverage_binding"] = cb = _coverage_binding(
        sym, kind, cand, bundle.get(_COVERAGE_OVERRIDE), positions, perr, el["account"],
        el["accounts"], replaces=replaced)
    # the IV percentile is read FIRST for every name a call is written on (her
    # `overwrite-entry-floor` rule): unread is its own state, never a pass, and a
    # reading under its floor on a new ticket is said where the size is read
    ivp = _num(cand.get("iv_percentile"))
    ivp_floor = _filter._IVP_FLOOR_SEMIS if cand.get("is_semi") else _filter._IVP_FLOOR_DEFAULT
    if is_put:
        rules["iv_percentile"] = {"status": "not run: the mandatory IV-percentile read is a "
                                            "call-writing rule", "applies": False,
                                  "untested": None, "caution": None}
    elif ivp is None:
        rules["iv_percentile"] = {
            "status": f"not run: the IV percentile has not been read for {sym}", "applies": True,
            "caution": None, "untested": (
                f"the IV percentile has not been read for {sym}, and that read comes first: it "
                "is mandatory for every name a call is written on, and it sizes the trade — no "
                "strike is offered until it has been read")}
    else:
        thin = ivp < ivp_floor and not cb["break"]
        rules["iv_percentile"] = {
            "status": "ran", "applies": True, "untested": None, "iv_percentile": ivp,
            "floor": ivp_floor, "caution": (
                f"IV percentile {ivp:g} is under its {ivp_floor:g} floor "
                f"({'the semiconductor floor' if cand.get('is_semi') else 'the general floor'}): "
                "premium is thin, so a smaller size fits — no figure for that smaller size is "
                "computed by these checks, so the count on offer is not cut by it and the size "
                "is yours to set") if thin else None}
    if rules["iv_percentile"]["caution"]:
        out["cautions"].append(rules["iv_percentile"]["caution"])
    if not is_put and el["ok"] is not True:
        # nothing is free to write against (or that was not read): there is no
        # add-on to bind, and the reason given is the capacity one
        rules["coverage_binding"] = cb = dict(
            cb, status="not run: nothing is on offer to add to the open ticket", applies=False,
            bound=False, overridden=False, plain=None, caution=None, **{"break": None})
    out["checks"][elig_name] = {"status": el["status"], "applies": True, "plain": list(el["plain"])}
    if el["status"] == "ran":
        out["ran"].append("readout.put_for" if is_put else "readout.income_for")
    else:
        out["skipped"].append(elig_name)
        label = _ELIG_LABELS[elig_name]
        out["checks"][elig_name]["plain"] = [f"{label[0].upper()}{label[1:]} {el['status']}."]
    rules["name_cap"] = {
        "status": ("not run: your per-name cash limit is a rule for a cash-secured put" if not is_put
                   else "not run: no strike chosen yet" if not has_contract
                   else el["status"] if el["status"] != "ran"
                   else "not run: the name is not on today's put list" if not el["ok"]
                   else "ran"),
        "applies": is_put and has_contract, "cap_usd": el["cap_usd"],
        "fit_strike": el["fit_strike"], "break": el["cap_break"]}
    # the delta and days bands bind a strike she names exactly as they bind a search row
    rules["band"] = band = _band_state(kind, c, has_contract, out["structure"], ctx.get("spot"),
                                       ctx.get("today"), r)
    # the rent floor binds a strike she names exactly as it binds a search row
    rules["rent_floor"] = rent = _rent_state(sym, kind, c, chosen,
                                             ctx.get("spot"), ctx.get("today"), memory_dir)
    breaks, _row = _row_rules(rules, sym, _num(c.get("strike")), c.get("expiration"),
                              positions=None if perr else positions, account=el["account"],
                              accounts=el["accounts"], replaces=replaced)
    if not chosen:                 # no contract yet: only the name-level block can be judged
        breaks = [b for b in breaks if b["status"] == "blocked_open_loss_line"]
    # reported where the search reports them: the band, her cash limit and the
    # rent floor before the pacing cap
    found = [x for x in (band["break"], rules["name_cap"]["break"],
                         rent["break"] if chosen else None) if x]
    # the name-level blocks lead: an open call past her loss line, then a ticket
    # whose coverage is bound (both stand whether or not a contract is chosen)
    first = [x for x in (level_break,) if x]
    first += [b for b in breaks if b["status"] == "blocked_open_loss_line"]
    first += [x for x in (approval_break, cb["break"], over_count) if x]
    breaks = (first + [b for b in breaks if b["status"] not in ("blocked_open_loss_line",
                                                               "over_pacing_cap")]
              + found + [b for b in breaks if b["status"] == "over_pacing_cap"])
    out["call_rule_breaks"] = out["rule_breaks"] = breaks      # one list, under both names
    rule_names = ("open_loss_line", "coverage_binding", "iv_percentile", "breakeven", "band",
                  "name_cap", "rent_floor", "pacing")
    for name in rule_names:
        out["checks"][name] = {"status": rules[name]["status"], "plain": [],
                               "applies": rules[name].get("applies", True)}
        if rules[name]["status"] == "ran":
            out["ran"].append(f"advise.{name}")
        else:
            out["skipped"].append(name)
            if out["checks"][name]["applies"]:      # a rule with nothing to apply to says nothing
                label = _RULE_LABELS[name]
                out["checks"][name]["plain"].append(
                    f"{label[0].upper()}{label[1:]} {rules[name]['status']}.")
    out["checks"]["rent_floor"].update(rent_ann_pct=rent["rent_ann_pct"], floor=rent["floor"])
    if rent["plain"]:
        out["checks"]["rent_floor"]["plain"].append(rent["plain"])
    out["checks"]["band"].update(delta=band["delta"], delta_from=band["delta_from"], dte=band["dte"])
    if band["plain"]:
        out["checks"]["band"]["plain"].append(band["plain"])
    out["checks"]["coverage_binding"].update(
        add_on=cb["add_on"], iv_percentile=cb["iv_percentile"], floor=cb["floor"],
        bound=cb["bound"], overridden=cb["overridden"])
    if cb["plain"]:
        out["checks"]["coverage_binding"]["plain"].append(cb["plain"])
    out["checks"]["iv_percentile"].update(iv_percentile=ivp, floor=None if is_put else ivp_floor)
    if rules["iv_percentile"]["caution"]:
        c_ = rules["iv_percentile"]["caution"]
        out["checks"]["iv_percentile"]["plain"].append("Size: " + c_[0].upper() + c_[1:] + ".")
    # was this contract a new ticket, an add-on to one open at this account, or a
    # replacement? (`_open_ticket`'s answer, as the ticket-cap check read it)
    out["checks"]["pacing"]["ticket"] = _row.get("pacing") if chosen else None
    gone = rules["open_loss_line"].get("replaced_fired")
    if gone:
        out["checks"]["open_loss_line"]["plain"].append(
            f"Open-loss-line: your open {replaced['leg']} is marked at {gone['ratio']:.2f}× its "
            f"credit on your records, at or past your {rules['open_loss_line']['multiple']:g}× "
            "loss line. This roll would replace it, which is the decision that line asks for, "
            "so the block is not applied to the new leg.")
    for b in breaks:
        key = {"blocked_open_loss_line": "open_loss_line", "below_breakeven": "breakeven",
               "under_rent_floor": "rent_floor", "over_pacing_cap": "pacing",
               "outside_band": "band", "over_name_cap": "name_cap",
               "coverage_bound": "coverage_binding",
               "over_contracts_available": elig_name,
               "not_approved_account": elig_name}.get(b["status"])
        if b["status"] == "level_1_no_new_trades":
            # no check of its own: said straight after the verdict on the name
            out["plain"].insert(after_verdict, "No new trade at your risk level: "
                                + b["reason"] + ".")
            continue
        head = ("A decision comes first: " if b["status"] == "blocked_open_loss_line"
                else "Not written by default — coverage is bound at the first tranche: "
                if b["status"] == "coverage_bound"
                else "This contract breaks one of your rules for a cash-secured put: " if is_put
                else "This contract breaks one of your call-writing rules: ")
        out["checks"][key]["plain"].append(head + b["reason"] + ".")
    floor_leg = rules["breakeven"].get("floor_leg")
    if floor_leg and not chosen:
        out["checks"]["breakeven"]["plain"].append(
            f"Any short strike belongs at or above {floor_leg['breakeven']:.2f}: your "
            f"{floor_leg['leg']} is marked at {floor_leg['mark_per_share']:.2f} on your records, "
            f"under its effective basis of {floor_leg['effective_basis_per_share']:.2f} a share, "
            f"and {floor_leg['strike']:g} plus that basis is the breakeven.")
    pc = rules["pacing"]
    if pc["status"] == "ran" and not chosen:
        for key, what in (("week", "used this week"), ("day", "used today"), ("open", "open")):
            n, cap = pc["counts"][key], pc["caps"][key]
            if cap is not None and n is not None and n >= cap:
                out["checks"]["pacing"]["plain"].append(
                    f"Pacing: {n} of {cap} call-writing tickets are already {what} — a new ticket "
                    "would go over your limit; an add-on to a ticket already open would not.")
                break
    if el["status"] == "ran" and el["ok"]:          # what is free to write leads what the rules found
        out["plain"] += out["checks"][elig_name]["plain"]
        if is_put:
            out["plain"] += [x[0].upper() + x[1:] + "." for x in el["cautions"]]
    for name in rule_names:                         # what a rule FOUND is said before the book checks
        if out["checks"][name]["status"] == "ran":
            out["plain"] += out["checks"][name]["plain"]

    # --- the size and book inputs: the caller's when given, else loaded here
    held = sorted({p["symbol"] for p in positions if p.get("quantity") not in (0, None)})
    inputs = out["inputs"]
    price_gap = price_from = None
    if prices is not None:
        inputs["prices"] = {"source": "supplied"}
    else:
        scan = load_scan(store_dir, ctx.get("today"))      # prices: the scan ON FILE, as before
        prices = _scan_spots(scan) if scan else {}
        if sym and _num(ctx.get("spot")) is not None:
            prices.setdefault(sym, ctx["spot"])
        priced = [s for s in held if prices.get(s) is not None]
        if not held:
            price_gap = "no open position is on file to size against"
        elif scan is None and len(priced) < len(held):
            price_gap = (f"no scan from today is on file to price the held book "
                         f"({len(held) - len(priced)} of {len(held)} held names have no price)")
        elif not priced:
            price_gap = "today's scan prices none of the names you hold"
        price_from = ("today's scan on file (delayed)" if scan
                      else "the candidate's own delayed price")
        inputs["prices"] = {"source": None if price_gap else price_from, "priced": len(priced),
                            "held": len(held)}
    value_note = None            # (`snaps`, each account's latest snapshot, was read above)
    # WHICH account value her cluster cap is measured against is hers to state: the
    # `cap_basis` line of `book-risk-params` (an account name, or "household").
    # With no line and more than one account, the accounts are added together as
    # before — and the result DECLARES that the basis was not hers (review pass 6).
    value_gap, basis_unstated = None, False
    cap_basis = _cap_basis(memory_dir)
    totals = {b: s for b, s in snaps.items() if s["total_value"] is not None}
    if account_value is not None:
        # a figure the caller hands in is the caller's statement of the basis
        inputs["account_value"] = {"value": account_value, "source": "supplied"}
    elif cap_basis is None:
        # NO BASIS ON FILE: her cap values were set for one account while the
        # exposure is counted across all of them, and which value they are measured
        # against is hers to re-pick. Until she does, the cap is UNAVAILABLE — her
        # own words: "never as a breach and never as a pass". Nothing is measured.
        basis_unstated = True
        inputs["account_value"] = {"value": None, "source": None, "basis": "unstated"}
    elif cap_basis != "household":
        mine = {b: s for b, s in totals.items() if str(b).lower() == cap_basis}
        if mine:
            (b, s_), = mine.items()
            account_value = s_["total_value"]
            src = (f"your {b} account snapshot dated {s_['as_of']} — the account your "
                   f"{_BOOK_RISK_FACT} fact names as the basis of your cluster cap")
            inputs["account_value"] = {"value": account_value, "source": src,
                                       "as_of": s_["as_of"], "basis": cap_basis}
            value_note = f"Account value read from {src}: ${account_value:,.0f}."
        else:
            value_gap = (f"your {_BOOK_RISK_FACT} fact names the {cap_basis} account as the "
                         "basis of your cluster cap, and no snapshot with a total value is on "
                         "file for that account")
            inputs["account_value"] = {"value": None, "source": None, "basis": cap_basis}
    elif totals:
        account_value = sum(s["total_value"] for s in totals.values())
        oldest = min(s["as_of"] for s in totals.values())
        src = (f"your account snapshots ({len(totals)} account{'s' if len(totals) != 1 else ''}, "
               f"oldest dated {oldest}) — every account together, the basis your "
               f"{_BOOK_RISK_FACT} fact names")
        inputs["account_value"] = {"value": account_value, "source": src, "as_of": oldest,
                                   "basis": "household"}
        value_note = f"Account value read from {src}: ${account_value:,.0f}."
    else:
        inputs["account_value"] = {"value": None, "source": None, "basis": "household"}
    inputs["available_cash"] = ({"value": available_cash, "source": "supplied"}
                                if available_cash is not None else {"value": None, "source": None})

    # --- size caps
    if perr:
        _not_run(out, "size_caps", perr, "Size check")
    elif price_gap:
        _not_run(out, "size_caps", price_gap, "Size check")
    else:
        summary = portfolio.build_portfolio_summary(str(store_dir), price_fn=lambda s: prices.get(s))
        cap = _max_single_name_pct(memory_dir)
        warnings = portfolio.check_caps(summary, max_single_name_pct=cap)
        out["ran"].append("portfolio.check_caps")
        unpriced = [s for s in held if prices.get(s) is None]
        mine = [w for w in warnings if w["symbol"] == sym]
        plain = [_plain(w["message"]) for w in mine]
        if len(warnings) > len(mine):
            plain.append(f"{len(warnings) - len(mine)} other name(s) on the book are over the "
                         "same cap.")
        if not warnings:
            plain.append("No name on the existing book is over the single-name cap"
                         + (" (the default placeholder — no cap of yours is on file)."
                            if cap is None else "."))
        if unpriced:
            plain.append(f"Not priced, so left out of the weights: {', '.join(unpriced)}.")
        if price_from:
            plain.append(f"Prices for the weights come from {price_from}.")
        plain.append("Existing book only — the new position's own size is not in these weights.")
        out["checks"]["size_caps"] = {"status": "ran", "warnings": warnings, "unpriced": unpriced,
                                      "default_cap": cap is None, "plain": plain}

    # --- roll path: is there anywhere to go later that does not cross the print?
    #     An expiry on the contract is enough to run it wherever the answer does
    #     not depend on the listing: with no confirmed date ahead it cannot be
    #     assessed, and an expiry that runs through the print has no later
    #     expiry before it, whatever is listed. Only an expiry BEFORE the print
    #     needs the list of later expiries — and says so.
    c = _d(contract)
    ev_date = event.get("date") if (event.get("status") == "confirmed" and not stale_event) else None
    listed = c.get("listed_expirations") if isinstance(c.get("listed_expirations"), (list, tuple)) else None
    exp_d, ev_d = _to_date(c.get("expiration")), _to_date(ev_date)
    if not c.get("expiration"):
        _not_run(out, "roll_path", "no expiry chosen yet", "Roll-path check")
    elif listed is None and ev_d is not None and (exp_d is None or exp_d < ev_d):
        gap = (f" — the {ev_date} earnings date falls {(ev_d - exp_d).days} days after this "
               "expiry, so whether a later expiry sits before it depends on what is listed"
               if exp_d is not None else "")
        # ... and what to pass to run it: the chain's own listed expiries
        _not_run(out, "roll_path", "no list of later expiries supplied", "Roll-path check",
                 detail=gap + ". To run it, pass the expiries the chain lists on the contract: "
                              "listed_expirations=[...]")
    else:
        later_exp = sorted(str(x) for x in listed or [] if str(x) > str(c["expiration"]))
        res = bookrisk.roll_path_feasibility(str(c["expiration"]), ev_date, later_exp)
        out["ran"].append("bookrisk.roll_path_feasibility")
        if res["has_clean_path"] is None:
            plain = ["Roll path cannot be assessed: the next earnings date is not confirmed."]
        elif res["has_clean_path"]:
            plain = [f"{len(res['clean'])} later expiry(ies) fall before the {res['event_date']} "
                     f"earnings date, so there is somewhere to roll: {', '.join(res['clean'])}."]
        elif listed is None:
            plain = [f"This expiry runs through the {res['event_date']} earnings date, and so "
                     "would every later one: this position could only be closed or accepted, "
                     "never rolled — a size and strike input, not a veto."]
        else:
            plain = [f"No later expiry falls before the {res['event_date']} earnings date: this "
                     "position could only be closed or accepted, never rolled — a size and "
                     "strike input, not a veto."]
        out["checks"]["roll_path"] = {"status": "ran", "result": res, "plain": plain}

    # --- the cluster peers' earnings dates inside this expiry's life: her rule
    #     for every call or put proposal, and the same helper a search row uses.
    #     A readout line — it gates nothing, and it is never silently empty.
    if c.get("expiration"):
        out["peer_prints"], out["peer_prints_plain"] = _peer_prints(
            _peers(memory_dir, sym), sym, ctx.get("today"), c["expiration"])

    # --- assignment cash (puts): is the new put cash-secured, with every put
    #     already open at the account? (`bookrisk.new_put_cash_check` — every open
    #     put is collateral at once, whatever its expiry; review pass 5)
    hyp = _hypothetical_put(sym, contract)

    def cash_line(res, where):
        """One sentence for an account's result, whichever case it is."""
        if res["worst_expiration"] is None:
            return f"no short put on file and no strike given — nothing to fund against {where}"
        if not hyp:
            return (f"the puts already open there obligate ${res['open_put_obligation']:,.0f} "
                    f"against ${res['available_cash']:,.0f} {where}"
                    + (" — covered" if res["covered"] else
                       f" — a shortfall of ${res['shortfall']:,.0f}"))
        if res["covered"]:
            return _cash_sentence(res, where)
        return (" ".join(_plain(w["message"]) for w in res["warnings"])
                + f" ({where.strip('()')})")

    if not is_put:
        _not_run(out, "assignment_cash", "applies to put structures only", "Assignment-cash check",
                 applies=False)
    elif perr:
        _not_run(out, "assignment_cash", perr, "Assignment-cash check")
    elif available_cash is None:
        # No figure from the caller: each account's own snapshot cash, against
        # that account's own short puts plus the new one. Cash is per account —
        # it is never pooled across accounts to make a put look funded.
        named = put_named
        pool = {named: snaps.get(named)} if named else dict(snaps)
        funded = {b: s for b, s in pool.items() if s and s["cash"] is not None}
        if not funded:
            gap = (f"no snapshot is on file for {named}" if named and not snaps.get(named)
                   else "no account snapshot is on file" if not snaps
                   else "no account snapshot on file states a cash figure")
            _not_run(out, "assignment_cash", "buying power not supplied", "Assignment-cash check",
                     detail=f", and {gap} to read cash from — this put is NOT tested against "
                            "buying power")
        else:
            by, plain = {}, []
            for b in sorted(funded):
                res = bookrisk.new_put_cash_check(_at_account(positions, b), hyp,
                                                  funded[b]["cash"])
                by[b] = res
                line = cash_line(res, f"cash on your {b} snapshot dated {funded[b]['as_of']}")
                plain.append(f"At {b}: {line}" + ("" if line.endswith(")") else "."))
            bare = sorted(str(b) for b in pool if b not in funded)
            if bare:
                plain.append(f"No cash figure on the snapshot for {', '.join(bare)} — not tested there.")
            plain.append("That is snapshot cash, not the broker's buying-power figure, so the "
                         "puts already open at an account are taken out of its cash first"
                         + ("." if named else "; no account was named for this put, so each "
                            "account is tested on its own cash."))
            if not hyp:
                plain.append("Existing short puts only — no strike was given for the new one.")
            out["ran"] += ["bookrisk.assignment_cash_check", "bookrisk.new_put_cash_check"]
            out["checks"]["assignment_cash"] = {"status": "ran", "result": by.get(named),
                                                "by_account": by, "plain": plain}
            inputs["available_cash"] = {"value": {b: s["cash"] for b, s in funded.items()},
                                        "source": "snapshot cash, per account"}
    else:
        # the caller's own figure, for ONE account (`cash_account`): only that
        # account's open puts are counted against it
        net = cash_basis == "buying_power"
        res = bookrisk.new_put_cash_check(_at_account(positions, cash_account), hyp,
                                          available_cash, cash_is_net_of_collateral=net)
        out["ran"] += ["bookrisk.assignment_cash_check", "bookrisk.new_put_cash_check"]
        line = cash_line(res, "(the cash figure supplied"
                         + (f" for {cash_account}" if cash_account else "") + ")")
        plain = [line[0].upper() + line[1:] + ("" if line.endswith(")") else ".")]
        plain.append(
            "The cash figure supplied is taken as the broker's buying power, already net of "
            "the puts open at the account — on the caller's word; nothing is taken out of it."
            if net else
            "The cash figure supplied is read as cash, before the collateral of any put already "
            "open at the account: nothing on file can tell whether a figure handed in is already "
            "net of those puts, so they are taken out of it first (say it is the broker's "
            "buying power, already net of them, only when it is).")
        if not ctx.get("broker") and cash_account:
            plain.append(f"No account was named for the cash figure; {cash_account} is the only "
                         "account on file, so it was read as that account's.")
        if not hyp:
            plain.append("Existing short puts only — no strike was given for the new one.")
        out["checks"]["assignment_cash"] = {"status": "ran", "result": res, "plain": plain}
        inputs["available_cash"]["account"] = cash_account
        inputs["available_cash"]["basis"] = cash_basis

    # --- cluster caps (puts): one factor can carry the book while every name
    #     passes — her cap is tested WITH the new put (for the count named), and
    #     a breach is a rule break, not a line (`_cluster_cap_state`)
    cl = _cluster_cap_state(sym, kind, hyp, positions=positions, perr=perr,
                            memory_dir=memory_dir, account_value=account_value,
                            value_gap=value_gap, basis_unstated=basis_unstated)
    rules["cluster_caps"] = cl
    if cl.get("unavailable"):
        out["not_applied"].append(_basis_entry())
    if cl["status"] != "ran":
        _not_run(out, "cluster_caps", cl["not_run"], "Cluster check", applies=cl["applies"],
                 detail=cl["detail"])
    else:
        out["ran"] += ["bookrisk.cluster_exposure", "bookrisk.check_cluster_caps"]
        plain = list(cl["plain"])
        if value_note:
            plain.append(value_note)
        if cl["break"]:
            plain.append("This contract breaks one of your rules for a cash-secured put: "
                         + cl["break"]["reason"] + ".")
            breaks.append(cl["break"])          # the one list, under both names
        out["checks"]["cluster_caps"] = {"status": "ran", "exposure": cl["exposure"],
                                         "warnings": cl["warnings"], "plain": plain}

    # --- ONE line names every check that lacked an input. "Not run" is never
    #     "cleared"; a check that simply does not apply to this structure is left out.
    short = {"size_caps": "size check", "roll_path": "roll-path check",
             "assignment_cash": "buying-power check", "cluster_caps": "cluster check"}
    short.update(_RULE_LABELS)
    short.update(_ELIG_LABELS)
    lacking = [short[n] for n in tuple(n for n, _ in book) + rule_names + (elig_name,)
               if out["checks"][n]["status"] != "ran" and out["checks"][n].get("applies", True)]
    if lacking:
        out["plain"].append("Did not run, so not cleared: " + ", ".join(lacking)
                            + " — each says below what it lacked.")
    for name in (elig_name,) + rule_names:
        if out["checks"][name]["status"] != "ran":
            out["plain"] += out["checks"][name]["plain"]
    for name, _label in book:
        out["plain"] += out["checks"][name]["plain"]
    if out["peer_prints_plain"]:
        out["plain"].append(out["peer_prints_plain"])

    # --- a put: was the NEW put itself tested against buying power? Said as the
    #     first line after the verdict, because a "trade" verdict on the name
    #     says nothing about whether the cash is there.
    if is_put:
        bp, chk = out["buying_power"], out["checks"]["assignment_cash"]
        untested = "The new put itself has not been tested against buying power"
        if not hyp:
            bp["reason"] = (f"{untested}, because no strike was given — this is not a passing "
                            "trade until a strike is tested.")
        elif chk["status"] != "ran":
            bp["reason"] = (f"{untested}: " + chk["status"][len("not run: "):]
                            + (", and no cash figure is on file to read instead"
                               if "not supplied" in chk["status"] else "")
                            + " — this is not a passing trade until it is.")
        else:
            bp["tested"] = True
            by = chk.get("by_account")
            no_ruling, barred = [], []
            if by is None:                                  # the caller's own figure, one account's
                bp["funded"] = bool(chk["result"]["covered"])
                bp["funded_at"] = [cash_account] if bp["funded"] and cash_account else []
            else:
                covered = sorted(str(b) for b, r in by.items() if r["covered"])
                # ... and only where options are approved: an account with the cash and
                # no approval funds nothing, and is named (review pass 6)
                barred = [b for b in covered if not approved(b)]
                covered = [b for b in covered if b not in barred]
                # A put is funded only where assignment is ruled acceptable. With an
                # account named the ruling read IS that account's; with none, an
                # account that has the cash and no ruling line funds nothing — its
                # ruling is asked for, never borrowed from another account's "yes".
                ruled = None
                if not put_named and not any(
                        o.get("field") == "assignment_acceptable"
                        for o in bundle.get("overridden") or []):
                    ruled = _put_rulings(memory_dir, sym)
                if ruled is None:
                    bp["funded_at"] = covered
                else:
                    bp["funded_at"] = [b for b in covered if ruled.get(b.lower()) is True]
                    no_ruling = [b for b in covered if b.lower() not in ruled]
                bp["funded"] = bool(bp["funded_at"])
                out["also_free_at"] = no_ruling
                if bp["funded"] and len(bp["funded_at"]) == 1:
                    out["account_searched"] = bp["funded_at"][0]
                if bp["funded"] and no_ruling:
                    out["plain"].append(
                        f"Funded at {', '.join(bp['funded_at'])}, where assignment is on file as "
                        f"acceptable. {', '.join(no_ruling)} also has the cash, but no assignment "
                        f"ruling for {sym} is on file there — ask before offering the put there.")
                if barred:
                    words = " and ".join(readout._acct_words(b, approvals.get(b.lower()))
                                         for b in barred)
                    if bp["funded"]:
                        out["plain"].append(
                            f"{words[0].upper()}{words[1:]} also has the cash — a put is not "
                            "offered there.")
            total = float(c["strike"]) * 100 * count
            what = (f"a {float(c['strike']):g} put obligates ${total:,.0f} a contract"
                    if count == 1 else
                    f"{count} contracts of the {float(c['strike']):g} put obligate ${total:,.0f}")
            if not bp["funded"] and no_ruling:
                short = [f"${r['shortfall']:,.0f} at {b}" for b, r in sorted(by.items())
                         if not r["covered"]]
                why = (f"{what}. "
                       + ("Where assignment is on file as acceptable the cash is short by "
                          f"{' and '.join(short)}. " if short else "")
                       + f"{', '.join(no_ruling)} has the cash, but no assignment ruling for {sym} "
                       "is on file there, and a ruling is never assumed.")
                bp["reason"] = why[0].upper() + why[1:]
            if (not bp["funded"] and no_ruling and not out["call_rule_breaks"]
                    and el["ok"] is True):
                # the only account(s) that can fund it have no ruling line: one
                # question, naming the account — exactly what naming it would ask.
                # (A put that breaks a rule, or is not on the put list, is turned
                # down for that below; there is nothing to ask about it yet.)
                q = _question("assignment_acceptable", sym, "put", " or ".join(no_ruling))
                out["verdict"] = "incomplete"
                out["ask"] = [{"field": "assignment_acceptable", "kind": "ask", "ask_her": True,
                               "question": q, "detail": q, "accounts": no_ruling,
                               "note": f"{_ASSIGNMENT_FACT} has no '{no_ruling[0].lower()} {sym}: "
                                       "yes|no' line"}]
                out["presentable_reason"] = ("not checked yet — the candidate is incomplete: "
                                             + why[0].lower() + why[1:])
                out["plain"] = ["Not checked yet — the candidate is incomplete.",
                                "Ask her: " + q, bp["reason"]] + still
                return out
            if not bp["funded"] and barred and not no_ruling:
                short = [f"${r['shortfall']:,.0f} at {b}" for b, r in sorted(by.items())
                         if not r["covered"]]
                words = " and ".join(readout._acct_words(b, approvals.get(b.lower()))
                                     for b in barred)
                bp["reason"] = (
                    f"Not funded at an account approved for options: {what}. "
                    + (f"Where options are approved the cash is short by {' and '.join(short)}. "
                       if short else "")
                    + f"The cash that covers it sits at {words}, and a put is not written there.")
            elif not bp["funded"] and not no_ruling:
                short_by = ([f"${chk['result']['shortfall']:,.0f}"] if by is None else
                            [f"${r['shortfall']:,.0f} at {b}" for b, r in sorted(by.items())
                             if not r["covered"]])
                counted = any(r["open_put_obligation"] and r["cash_basis"] == "cash"
                              for r in ([chk["result"]] if by is None else by.values()))
                bp["reason"] = (
                    f"Over buying power: {what}, and the cash on file is short "
                    f"by {' and '.join(short_by)}"
                    + (" once the puts already open there are counted — every open put is "
                       "collateral at the same time, whatever its expiry" if counted else "")
                    + (" (each account on its own cash, never pooled)"
                       if by is not None and len(by) > 1 else "") + "."
                ) if short_by else (
                    f"Not funded: {what}, and the only cash that covers it sits where "
                    "assignment is on file as not acceptable.")
        if bp["reason"]:
            out["plain"].insert(after_verdict, bp["reason"])
    # --- and whichever structure: when the readout does not make it available,
    #     that is said first of all, straight after the verdict on the name
    if el["status"] == "ran" and not el["ok"]:
        out["plain"][after_verdict:after_verdict] = out["checks"][elig_name]["plain"]

    # --- presentable: the one field to read before showing this as passing
    loss_untested = rules["open_loss_line"].get("untested")
    if out["call_rule_breaks"]:
        b = out["call_rule_breaks"][0]
        out["presentable_reason"] = (
            ("a decision comes first: " if b["status"] == "blocked_open_loss_line"
             else "no new trade at your risk level: " if b["status"] == "level_1_no_new_trades"
             else "not written by default — coverage is bound at the first tranche: "
             if b["status"] == "coverage_bound"
             else "the chosen contract breaks one of your rules for a cash-secured put: " if is_put
             else "the chosen contract breaks one of your call-writing rules: ") + b["reason"])
    elif el["ok"] is not True:
        # not available in the readout (or not read at all) is never a passing trade
        out["presentable_reason"] = (
            ("What is available has not been read: " + el["status"][len("not run: "):]
             + " — it is not a passing trade until it is.") if el["status"] != "ran"
            else ("Not available as a cash-secured put today: " if is_put
                  else "Nothing to write this against: ") + str(el["reason"]) + ".")
    elif loss_untested:
        # her loss line is on file and could not be applied to a call open on the
        # name: untested, not broken — and not a passing trade, contract or no contract
        out["presentable_reason"] = loss_untested[0].upper() + loss_untested[1:] + "."
    elif rules["iv_percentile"]["untested"]:
        # the mandatory read has not been done: untested, not broken — and no strike
        # is shown as passing until it has, contract or no contract
        why = rules["iv_percentile"]["untested"]
        out["presentable_reason"] = why[0].upper() + why[1:] + "."
    elif level_untested and (not replaced or roll_adds):
        # (a roll that adds nothing manages what is open, which every level allows; one
        # that adds obligation is new risk, and Level 1 was never applied to it)
        out["presentable_reason"] = (level_untested[0].upper() + level_untested[1:]
                                     + (" — and this roll adds obligation, which would be new "
                                        "risk under Level 1." if replaced else "."))
    elif rules["breakeven"].get("untested") or (rules["pacing"].get("untested")
                                                and not replaced):
        # her breakeven rule or a ticket cap of hers had something to apply and could
        # not run (review pass 6): untested, not broken — and never a passing trade.
        # (A roll's new leg adds no ticket, so the ticket caps have nothing to apply.)
        why = rules["breakeven"].get("untested") or rules["pacing"]["untested"]
        out["presentable_reason"] = (why[0].upper() + why[1:]
                                     + " — it is not a passing trade until it is.")
    elif is_put and out["buying_power"]["reason"]:
        out["presentable_reason"] = out["buying_power"]["reason"]
    elif is_put and has_contract and cl["untested"]:
        # her cluster cap is on file for this name's cluster and could not be applied
        out["presentable_reason"] = (cl["untested"][0].upper() + cl["untested"][1:]
                                     + " — it is not a passing trade until it is.")
    elif has_contract and band["status"] != "ran":
        # a strike she named that the bands could not be applied to
        out["presentable_reason"] = (
            "The delta and days bands have not been applied to this contract: "
            + band["status"][len("not run: "):] + " — it is not a passing trade until they are.")
    elif chosen and rent.get("untested"):
        # her floor is on file and could not be READ: untested, never a pass
        out["presentable_reason"] = (rent["untested"][0].upper() + rent["untested"][1:]
                                     + " — it is not a passing trade until it is.")
    elif chosen and rent["floor"] is not None and rent["status"] != "ran":
        # her floor is on file and the contract carries nothing to test it with
        out["presentable_reason"] = (
            f"Your rent floor of {rent['floor']:g}% has not been applied to this contract: "
            + rent["status"][len("not run: "):] + " — it is not a passing trade until it is.")
    elif not has_contract:
        # the NAME clears its checks; no strike has been through the bands, the rent
        # floor, the ticket caps or the breakeven. A call used to end `presentable`
        # here while a put did not (rule inventory, 2026-11-27).
        out["presentable_reason"] = (
            "No strike has been tested yet: the name clears its own checks, and a strike and "
            "an expiry are needed before anything is shown as a passing trade.")
    else:
        out["presentable"] = True
    # --- the closing line: her standing rules these checks did NOT apply. Passing
    #     every check that ran is not the same as cleared, and the result says so.
    line = _not_applied_line(out["not_applied"])
    if line:
        out["plain"].append(line)
    return out


# -------------------------------------------------------------- find_trades

def _flat_contract(c, today):
    """A chain row as {strike, expiry, type, delta, iv, price, open_interest, dte} or None."""
    if not isinstance(c, dict):
        return None
    strike, exp, kind = _num(c.get("strike")), _to_date(c.get("expiry")), c.get("type")
    if strike is None or exp is None or kind not in ("call", "put"):
        return None
    price = next((c[k] for k in ("price", "close", "last") if _num(c.get(k)) is not None), None)
    return {"strike": strike, "expiry": exp.isoformat(), "type": kind, "delta": _num(c.get("delta")),
            "iv": _num(c.get("iv")), "price": price, "open_interest": c.get("open_interest"),
            "dte": (exp - today).days}


def _ledger_row(sym, kind, c, spot, r):
    """One proposal-ledger row for a contract (or the symbol alone when `c` is None)."""
    if c is None:
        return {"label": f"{sym} short {kind}", "type": kind, "side": "short", "strike": None,
                "expiry": None, "delta": None, "p_itm": None, "credit_est": None,
                "credit_basis": "delayed", "rent_ann_pct": None}
    p_itm = None
    if c["iv"] and _num(spot) and c["dte"] > 0:
        p_itm = optmath.prob_itm(spot, c["strike"], c["iv"],
                                 optmath.year_fraction(c["dte"], "calendar"), r or 0.0, kind=kind)
    denom = spot if kind == "call" else c["strike"]
    rent = (c["price"] / denom * 365.0 / c["dte"] * 100.0
            if c["price"] is not None and _num(denom) and c["dte"] > 0 else None)
    return {"label": f"{sym} {c['expiry']} {c['strike']:g}{'C' if kind == 'call' else 'P'}",
            "type": kind, "side": "short", "strike": c["strike"], "expiry": c["expiry"],
            "delta": c["delta"], "p_itm": p_itm, "credit_est": c["price"],
            "credit_basis": "delayed", "rent_ann_pct": rent}


def _peers(memory_dir, sym):
    """The symbol's cluster peers against the earnings calendar, or None when
    either fact is missing or cannot be read: {"peers": [every peer], "dated":
    [(date, peer, status)], "undated": [peers with no date on the calendar]}."""
    try:
        params = bookrisk.parse_book_risk_params(get_fact(str(memory_dir), "book-risk-params")["body"])
        calendar = screener.parse_earnings_calendar(
            get_fact(str(memory_dir), screener._EARNINGS_FACT)["body"])
    except Exception:  # noqa: BLE001 — either fact missing or malformed: no readout
        return None
    peers = set()
    for members in (params.get("clusters") or {}).values():
        if sym in members:
            peers.update(m for m in members if m != sym)
    return {"peers": sorted(peers),
            "dated": sorted((calendar[p]["date"], p, calendar[p]["status"])
                            for p in peers if p in calendar),
            "undated": sorted(p for p in peers if p not in calendar)}


def _peer_prints(peers, sym, today, expiry):
    """Her rule: every call or put proposal names the
    earnings dates of the other names in the same cluster that fall inside the
    expiry's life — or says there are none on the calendar. ONE helper for a
    search row and for a strike she names (`gate` used not to compute it at
    all). Readout only: it gates, sizes and ranks nothing.

    `peers` is `_peers(...)`. Returns (peer_prints, plain): the list of
    {symbol, date, status} inside today..expiry — [] when there are none, None
    when it could not be read — and ONE sentence that is never silently empty:
    it names the dates, or says none are on the calendar inside this expiry,
    or says the cluster map or the calendar could not be read.
    """
    exp, t = _to_date(expiry), _to_date(today) or date.today()
    if exp is None:
        return None, ("Peer earnings: not read — the contract carries no expiry to read your "
                      "earnings calendar against.")
    if peers is None:
        return None, ("Peer earnings: your cluster map or your earnings calendar could not be "
                      f"read, so whether another name in {sym}'s cluster reports inside this "
                      f"expiry ({exp.isoformat()}) is not known — that is not the same as none.")
    if not peers["peers"]:
        return [], (f"Peer earnings: {sym} is in no cluster on your map, so there are no cluster "
                    f"peers to name for this expiry ({exp.isoformat()}).")
    inside = [{"symbol": p, "date": d, "status": s} for d, p, s in peers["dated"]
              if t.isoformat() <= d <= exp.isoformat()]
    tail = (f" No date is on the calendar for {', '.join(peers['undated'])}."
            if peers["undated"] else "")
    if inside:
        said = ", ".join(f"{x['symbol']} on {x['date']} "
                         f"({'confirmed' if x['status'] == 'confirmed' else 'an estimate'})"
                         for x in inside)
        return inside, f"Peer earnings inside this expiry ({exp.isoformat()}): {said}.{tail}"
    return inside, (f"Peer earnings: none on the calendar inside this expiry ({exp.isoformat()}) "
                    f"for {sym}'s cluster peers ({', '.join(peers['peers'])}).{tail}")


def _control_for_reject(sym, kind, cand, chain_for, today, spot, r):
    """Price the mechanical control for a symbol the gate REJECTED, or say why not.

    For the scorer only (was the rejection right?): the contract nearest the
    regime band's midpoint on the nearest expiry in band. It produces no pass
    row and nothing she is shown as available. Returns (ledger row | None, note).
    """
    try:
        rec = regime.recommend(cand.get("price_regime"), cand.get("iv_regime"))
    except ValueError as exc:
        return None, f"no regime band to price a control in ({_plain(exc, 80)})"
    if not rec.get("delta_range"):
        return None, "the regime table gives no delta band for this trend, so no control exists"
    try:
        got = chain_for(sym)
    except Exception as exc:  # noqa: BLE001
        return None, f"the chain could not be read: {_plain(exc, 100)}"
    if isinstance(got, tuple) and len(got) == 2:
        got = got[0]
    dlo, dhi = rec["delta_range"]
    band = {"delta": rec["delta_range"], "dte": rec["dte_range"], "delta_ceiling": None}
    rows_ = got if isinstance(got, (list, tuple)) else []
    flat = [c for c in (_flat_contract(x, today) for x in rows_)
            if c and c["type"] == kind and c["delta"] is not None
            and _days_fail(c["dte"], band) is None and _delta_fail(c["delta"], band) is None]
    if not flat:
        return None, "the chain holds no contract inside the regime band to price a control with"
    first = min(c["expiry"] for c in flat)
    mid = (dlo + dhi) / 2.0
    pick = min((c for c in flat if c["expiry"] == first),
               key=lambda c: (round(abs(abs(c["delta"]) - mid), 6), c["strike"]))
    return _ledger_row(sym, kind, pick, spot, r), "priced for the record only — not a candidate"


@usagelog.engine_entry("advise", "find-trades", symbols="symbols")
def find_trades(symbols, structure, *, scan, memory_dir, store_dir, chain_for, today=None,
                max_per_symbol=4, overrides=None, account_value=None, available_cash=None,
                r=None, control_for_rejects=False, context_for=None, broker=None,
                replaces=None, cash_basis="cash"):
    """The bounded forward search (module docstring). Writes nothing.

    `chain_for(symbol)` returns contracts ({strike, expiry, type, delta, iv,
    price|close|last, open_interest}), or (contracts, clipped). `overrides`
    holds her answers from this conversation, PER SYMBOL:
    {"NVDA": {"iv_percentile": 58}}. A flat dict ({"iv_percentile": 58}) is
    one name's answer and is accepted only when the search covers exactly one
    name; with several it raises ValueError naming the field and showing the
    per-symbol form (one name's IV percentile used to be applied to every
    name). Her `risk_level` alone may be passed flat to a search of several.
    `r` is the risk-free rate for P(ITM); without it
    the figure is computed at r=0 and says so. `control_for_rejects=True`
    also fetches the chain of a symbol the gate REJECTED, solely to price its
    mechanical control for the ledger (`record`); it never yields a pass row.
    `broker` names the ONE account the search is for: every symbol is built
    with it, so the assignment ruling read is that account's, a call needs
    free capacity AT that account, and a put is tested against that
    account's cash alone.

    `available_cash` is a cash figure to test every put row against, in place
    of the snapshot cash. It is how an account whose snapshot states no cash
    is searched: the caller reads the figure from her deployable-cash fact
    (the cash she has said is free to deploy at that account) and passes it
    here with `broker=` — it is never estimated in this module, and without
    it such a row is `not_tested_buying_power`. The figure is read as CASH:
    every put already open at that account is taken out of it before a new
    put is funded from it. When the figure is a broker's BUYING POWER —
    already net of that collateral — say so with `cash_basis="buying_power"`,
    or the open puts are counted twice (the careful error, and `plain` says
    which basis was used). Without `broker=` it is not tested at all when
    more than one account is on file: the row is `incomplete` and asks which.

    `scan` is today's scan (`load_scan(store_dir)`), or None — then, and for
    any name the scan does not carry, the market context is fetched per name
    (`context_for(symbol)` when injected, else marketdata's own).

    WHAT CAN PASS IS WHAT THE READOUT LISTS AS AVAILABLE (the design rule,
    2026-11-24). The eligibility of every name is `readout.eligibility` over
    the same scan and store the readout renders — today's scan when passed
    or on file; with none, the scan's own blocks built now from the fetched
    contexts. A symbol-level row says so when it is not available:
      no_capacity            a call with nothing free to write against at the
                             account used — not held, every lot or long call
                             already written against, the wrong holding for the
                             structure (shares for a covered call, a long call
                             for a PMCC), under one contract at the size that
                             fits, or not in today's income view;
      not_approved_account   the capacity sits where no options approval is on
                             file (`account-approvals`);
      over_iv_ceiling        a put on a name over her IV ceiling;
      not_in_put_view        a put on a name that is not on today's put list.
    And a put ROW whose obligation (strike x 100) is over her per-name cash
    limit (`cap_usd` of `csp-lens-params`) is `over_name_cap`, with the strike
    that would fit in its reason. None of these is `pass`; none is recorded.
    Every call row inside the band carries `contracts_available`: the most
    contracts on offer, capped at the free capacity (None on a put row).

    Returns {"evaluated": [...], "by_symbol": {...}, "statuses": [...],
    "decisions_first": [...], "pacing_room": {...}, "unsupported": bool,
    "unsupported_reason": str | None, "supported_structures": [...]}: one
    row per contract considered, or one symbol-level row (contract None) when
    the symbol never reached a chain; each row has a `status` and a `reason`,
    a contract row also `checks` (rent_floor, buying_power, name_cap,
    open_loss_line, breakeven, pacing — each "ran…" or "not run: <what is
    missing>") and `also` when it breaks more than one rule. A contract row
    inside the band also carries `cautions` (plain strings — a confirmed
    earnings date that came from a broker, not the company; an expiry that
    runs past the name's OWN confirmed earnings date; what the readout says
    about the capacity or her cash limit), `new_ticket` (True / False for a
    call: would it be a NEW name + expiry ticket; None for a put) and, for a
    put, `buying_power` (`_buying_power`'s result). The row tagged
    `shield_end` is her far strike: the lowest delta inside the band on the
    nearest in-band expiry (one extra row when the midpoint rows leave it
    out; calls only). `by_symbol` carries the gate result, the band used, the
    mechanical control (the contract nearest the band midpoint on the nearest
    expiry in band), `shield_end` / `shield_note`, and `call_rules` (what the
    call-writing rules read). `decisions_first` lists every name whose open
    short call is past her loss line.

    A PUT ROW IS A PASS ONLY ONCE IT IS FUNDED: `over_buying_power` when the
    account's cash does not cover it (the shortfall is in `reason`),
    `not_tested_buying_power` when no cash figure is on file — neither is
    `pass`, and `record` freezes neither. Likewise a call row with no price
    to test against a rent floor that IS on file is `not_tested_rent_floor`.
    Every put figure is for ONE contract — the row's `buying_power["plain"]`
    and a passing row's `reason` say so, and the reason names the account it
    is funded at.

    WITH NO ACCOUNT NAMED, A PUT IS FUNDED ONLY WHERE ASSIGNMENT IS RULED
    ACCEPTABLE (review pass 4, 2026-11-25). `buying_power["funded_at"]`
    holds only accounts whose own `assignment-rulings` line for the name is
    "yes"; an account that has the cash and no ruling line is listed under
    `buying_power["cash_but_no_ruling"]`. A row only such an account could
    fund is `incomplete` — a contract row, with `ask`: one question naming
    the account — never `pass`. A row a ruled account funds says so in
    `cautions` when an unruled account also has the cash. `by_symbol` then
    carries `account_searched` (the one account the passing rows are funded
    at, else None) and `also_free_at` (the accounts with the cash and no
    ruling), as it does for a call search. `broker=`, `available_cash=` or
    her answer in this conversation leave every tested account counting.

    AN ADD-ON (same review). On a name with a short call already open, an
    in-band row is `not_tested_loss_line` when her loss line is on file and
    could not be applied to that call (the reason names what is missing),
    and `coverage_bound` when a call is open on the name (at any account —
    review pass 5) and
    the name's IV percentile is under its floor or has not been read — her
    rule holds coverage at the first tranche. `overrides={"NVDA":
    {"coverage_bound_override": True}}` is her word for this ask: the row is
    then tested as usual and carries a caution saying the binding was
    overridden. Neither status is `pass`; `record` freezes neither. A new
    ticket — no short call open on the name anywhere — is not bound.

    Every in-band row carries `peer_prints` (the cluster peers' earnings
    dates inside its expiry: a list, [] for none, None when the cluster map
    or the calendar could not be read) and `peer_prints_plain`, the one
    sentence for it — the same a named strike gets from `gate`.

    `pacing_room` is about the answer as a WHOLE (`_pacing_room`): tickets
    left this week, today and open, per cluster, the smallest of them as
    `new_tickets_left`, how many new tickets the passing rows span, and one
    plain sentence. Row statuses are unchanged by it — each row is tested
    alone — so read it before showing several names together.

    A structure outside `SUPPORTED_STRUCTURES` is not searched: one row per
    symbol with status `unsupported`, and no chain is read. The result's
    `unsupported_reason` names the structure strings that ARE accepted
    (`supported_structures`).

    REVIEW PASS 5 (2026-11-25). Four more row statuses, none of them `pass`
    and none ever frozen by `record`:
      not_tested_iv_percentile  a call on a name whose IV percentile has not
                                been read — the read is mandatory and comes
                                first (pass it per symbol: `overrides={"NVDA":
                                {"iv_percentile": 58}}`, a number from 0 to 100);
      over_cluster_cap          a put that, counted with the short puts already
                                open, takes a cluster it belongs to over her
                                short-put cluster cap (`checks["cluster_caps"]`);
      not_tested_cluster_cap    her cluster cap is on file for the name's
                                cluster and could not be applied (no account
                                value on file, or the fact unreadable);
    and `incomplete` as a symbol-level row when `available_cash=` is passed
    for a put with no `broker=` and more than one account is on file — `ask`
    holds the one question (`field: "cash_account"`); no chain is read.
    A put row's per-name limit counts every put already open on the name, and
    its cash test takes every put open at the account out of the cash first
    (`gate`'s docstring; `cash_basis="buying_power"` says a figure handed in is
    already net of them). A call row carries `contracts_by_account`, and
    `new_ticket` is `_open_ticket`'s answer AT THE ACCOUNT SEARCHED: the same
    name and expiry open at another account does not make it an add-on, and
    it is `coverage_bound` whenever a call is open on the name at ANY account.
    A reading under its floor on a new ticket rides on the row as a caution
    that says no smaller size is computed.

    `replaces={"MSFT": {"strike": 120, "expiration": "2026-12-18"}}` searches
    that name for a ROLL'S NEW LEG: the open short call it names (ValueError
    when it is not open, or the name is not in this search) is searched at
    its own account, its capacity is what the rows offer
    (`contracts_available`: the count being replaced), her loss line does not
    block the name on account of that call, no row is a new ticket or an
    add-on, and every row says in `cautions` that it was tested as a
    replacement and that the buy-back cost and the net debit or credit were
    not computed. `by_symbol[sym]["replaces"]` is the matched leg.

    WHAT WAS NOT APPLIED. The result carries `not_applied` — her standing
    rules these checks do not test for this structure, as {"rule", "source",
    "plain", "how"} (`_NOT_APPLIED`; see `gate`) — and `not_applied_plain`, the one
    sentence for it. Every in-band row carries ITS OWN COPY (`not_applied`),
    because the earnings-within-expiry rule is worded for that row's expiry
    (and left out where a confirmed date on file falls after it). A `pass`
    row passed every check that ran; it is cleared only once those are applied.
    """
    t = _to_date(today) or date.today()
    searched = list(dict.fromkeys(str(s).upper() for s in symbols))     # each name once, in order
    per_symbol, flat_ov = _split_overrides(overrides, searched)
    accepted = sorted(SUPPORTED_STRUCTURES)
    if cash_basis not in CASH_BASES:
        raise ValueError(f"cash_basis {cash_basis!r} is not one of {', '.join(CASH_BASES)}")
    if replaces is not None and not isinstance(replaces, dict):
        raise ValueError('replaces must be a dict per symbol: {"MSFT": {"strike": 120, '
                         '"expiration": "2026-12-18"}}')
    replaces = {str(k).upper(): v for k, v in (replaces or {}).items()}
    stray = sorted(k for k in replaces if k not in searched)
    if stray:
        raise ValueError(f"replaces names {', '.join(stray)}, which is not in this search "
                         f"({', '.join(searched)}) — a roll's new leg is searched on its own name")
    if _norm_structure(structure) not in SUPPORTED_STRUCTURES:
        rows, by_symbol = [], {}
        for raw_sym in symbols:
            sym = str(raw_sym).upper()
            if sym in by_symbol:
                continue
            g = gate(build_candidate(sym, structure, memory_dir=memory_dir, store_dir=store_dir,
                                     today=t.isoformat(), broker=broker),
                     store_dir=store_dir, memory_dir=memory_dir)
            by_symbol[sym] = {"gate": g, "band": None, "mechanical_control": None,
                              "expiries_used": [], "shield_end": None, "shield_note": None,
                              "call_rules": None,
                              "not_considered": {"other_expiries": 0, "other_type": 0,
                                                 "unreadable": 0}}
            rows.append({"symbol": sym, "status": "unsupported", "reason": g["plain"][0],
                         "plain": list(g["plain"]), "contract": None})
        why = "the structure is not one these checks cover"
        return {"evaluated": rows, "by_symbol": by_symbol, "statuses": list(_STATUSES),
                "structure": structure, "contract_type": None, "as_of": t.isoformat(),
                "decisions_first": [], "unsupported": True,
                "unsupported_reason": _unsupported_reason(structure),
                "supported_structures": accepted,
                # nothing was run — which is the widest gap, and is declared as one
                "not_applied": [dict(_NOTHING_RAN)],
                "not_applied_plain": _not_applied_line([_NOTHING_RAN]),
                "pacing_room": {"status": f"not run: {why}", "applies": False, "week": None,
                                "today": None, "open": None, "clusters": None,
                                "new_tickets_left": None, "binds": None,
                                "new_tickets_in_passing_rows": 0,
                                "plain": f"Ticket room is not counted for this search: {why}."}}
    kind = _contract_type(structure)
    prices = _scan_spots(scan) if isinstance(scan, dict) else None    # None: the gate loads its own
    floor, floor_note = (screener._rent_floor_from_memory(str(memory_dir)) if kind == "call"
                         else (None, "the rent floor is a call-writing rule"))
    rows, by_symbol, decisions_first = [], {}, []
    level_seen = []                     # her risk level, as each candidate read it
    basis = f"r={r:g}" if r is not None else "r=0 (no rate supplied)"
    # What the row-level tests read, loaded once: the positions (an add-on is
    # not a new ticket; open short puts count against the same cash) and, for
    # puts, each account's own snapshot cash.
    try:
        positions, perr = [p for p in load_positions(str(store_dir)) if isinstance(p, dict)], None
    except Exception as exc:  # noqa: BLE001
        positions, perr = [], f"the position store could not be read ({type(exc).__name__})"
    snaps = _snapshot_inputs(store_dir) if kind == "put" and available_cash is None else {}
    # What the readout makes available, read ONCE from the scan it renders —
    # today's, passed in or on file. With no scan at all it is built per name
    # from the context each candidate fetches (`_resolve_eligibility`).
    elig_scan = scan if isinstance(scan, dict) else load_scan(store_dir, t)
    shared = ((readout.eligibility(elig_scan, memory_dir, store_dir, t), "today's scan", None)
              if isinstance(elig_scan, dict) else None)

    for sym in searched:
        ov = dict(flat_ov, **per_symbol.get(sym, {})) or None
        entry = scan_entry_for(scan, sym)
        # With no account named, a call is searched at the account the readout
        # says has something free — not at every account that holds the name.
        use_broker, also_free = broker, []
        rep_spec = replaces.get(sym)
        if rep_spec is not None:
            # a roll's new leg is searched where the call it replaces sits (ValueError
            # when that call is not open — nothing is searched against a guess)
            use_broker = _replaced_call(sym, kind, rep_spec, positions, perr, broker)["broker"]
        elif broker is None and kind == "call" and shared:
            use_broker, also_free = _account_to_search(shared[0], sym, structure, memory_dir)
        bundle = build_candidate(sym, structure, scan_entry=entry, memory_dir=memory_dir,
                                 store_dir=store_dir, today=t.isoformat(), overrides=ov,
                                 context_for=context_for, broker=use_broker)
        resolved = shared or _resolve_eligibility(bundle, None, store_dir, memory_dir)
        g = gate(bundle, store_dir=store_dir, memory_dir=memory_dir, account_value=account_value,
                 prices=prices, available_cash=available_cash, scan=elig_scan, r=r,
                 cash_basis=cash_basis, _eligibility=resolved,
                 contract={"replaces": rep_spec} if rep_spec is not None else None)
        el, replaced = g["eligibility"], g["replaces"]
        # the broker-sourced-date caution rides on every row, not only under the gate result
        cautions = [q["detail"] for q in g["open_questions"]
                    if q.get("field") == "event_within_15d" and q.get("kind") == "check"]
        if el and el["ok"] and kind == "call":
            cautions += el["cautions"]             # what the readout says about the capacity
        cautions += g["cautions"]                  # a thin IV reading: said where the size is read
        if replaced:
            cautions.append(
                f"tested as a replacement for your open {replaced['leg']} — a roll's new short "
                f"leg; the cost to buy that {replaced['type']} back and the net debit or credit "
                "of the roll were not computed")
        if also_free:
            cautions.append(
                f"searched at {use_broker}; {sym} is also free to write at "
                f"{', '.join(also_free)}, where no assignment ruling is on file — "
                "ask her before offering a call there")
        # A put with no account named is funded only at an account whose own
        # assignment ruling for the name is "yes" (`_buying_power`). Her answer in
        # this conversation, a named account or a supplied cash figure leave every
        # tested account counting, as before.
        ruled = None
        if (kind == "put" and broker is None and available_cash is None
                and not any(o.get("field") == "assignment_acceptable"
                            for o in bundle.get("overridden") or [])):
            ruled = _put_rulings(memory_dir, sym)
        # A cash figure handed in belongs to ONE account: the one named, or — with
        # none named — the only account on file (the gate asked which, and the row
        # is `incomplete`, when more than one is: `gate`'s `cash_account` question).
        cash_account = broker or (g["account_searched"] if kind == "put"
                                  and available_cash is not None else None)
        if kind == "put" and broker is None and available_cash is not None and cash_account:
            cautions.append(
                f"the cash figure supplied named no account; {cash_account} is the only account "
                "on file, so it was read as that account's")
        if kind == "put" and replaced:
            ruled, cash_account = None, cash_account or replaced["broker"]
        put_named = (cash_account if available_cash is not None or (kind == "put" and replaced)
                     else broker)
        # what a put row is tested against: the positions once a roll's old put is
        # bought back (one contract a row), and her options approvals
        row_positions = _without_replaced(positions, replaced, 1) if kind == "put" else positions
        row_elig = resolved[0]
        if kind == "put" and replaced and isinstance(row_elig, dict):
            row_elig = dict(row_elig, positions=_without_replaced(
                row_elig.get("positions"), replaced, 1))
        approvals = _d(resolved[0]).get("approvals") if isinstance(
            _d(resolved[0]).get("approvals"), dict) else None
        if approvals is not None:
            approvals = {str(k).lower(): v for k, v in approvals.items()}
        funded_accounts, unruled_accounts, barred_accounts = set(), set(), set()
        spot = _d(bundle.get("context")).get("spot")
        info = {"gate": g, "band": None, "mechanical_control": None, "expiries_used": [],
                "shield_end": None, "shield_note": None, "call_rules": None, "eligibility": el,
                "not_considered": {"other_expiries": 0, "other_type": 0, "unreadable": 0},
                "account_searched": use_broker or cash_account, "also_free_at": also_free,
                "replaces": replaced}
        by_symbol[sym] = info
        # the value the gate measured her cluster cap against (supplied, or read from
        # the snapshots): the rows are tested against the same figure
        cluster_value = _d(_d(g.get("inputs")).get("account_value")).get("value")
        cluster_unstated = _d(_d(g.get("inputs")).get("account_value")).get("basis") == "unstated"
        level_seen.append(bundle.get("risk_level"))
        here = _d(el).get("account") if kind == "call" else None
        free_at = _d(el).get("accounts") if kind == "call" else None

        def symbol_row(status, reason, **extra):
            rows.append(dict({"symbol": sym, "status": status, "reason": reason,
                              "plain": list(g["plain"]), "contract": None}, **extra))

        if g["verdict"] == "incomplete":
            if el and _nothing_to_cover(el):
                # nothing to write against: said so, not asked about
                symbol_row(el["state"], el["reason"], contracts_available=0)
            else:
                symbol_row("incomplete", " ".join(g["plain"]), ask=g["ask"])
            continue
        if g["verdict"] == "reject":
            symbol_row("rejected", " ".join(g["checks"]["gates"]["plain"]),
                       ledger_row=_ledger_row(sym, kind, None, spot, r))
            if control_for_rejects:
                info["mechanical_control"], info["control_note"] = _control_for_reject(
                    sym, kind, bundle["candidate"], chain_for, t, spot, r)
            else:
                info["control_note"] = ("no control was priced for it — the chain of a rejected "
                                        "name is not fetched unless control_for_rejects is set")
            continue

        # Two blocks are about the whole name, whatever the strike (review pass 6):
        # a declared Level 1 takes no new trade, and a put named at an account that
        # is not approved for options cannot be written there. No chain is read.
        whole = next((b for b in g["rule_breaks"]
                      if b["status"] in ("level_1_no_new_trades", "not_approved_account")), None)
        if whole:
            symbol_row(whole["status"], whole["reason"])
            continue
        if _d(g["call_rules"].get("risk_level")).get("untested") and not replaced:
            # no level could be read: Level 1 was never applied — not a pass, no chain read
            symbol_row("not_tested_risk_level", g["call_rules"]["risk_level"]["untested"])
            continue
        rules = g["call_rules"]
        info["call_rules"] = rules
        if rules["open_loss_line"].get("fired"):
            # Her rule: a fired loss line means no add-on at all. Nothing is
            # searched for the name — the decision on the open call comes first.
            why = rules["open_loss_line"]["plain"]
            symbol_row("blocked_open_loss_line", why)
            decisions_first.append({"symbol": sym, "plain": why[0].upper() + why[1:] + ".",
                                    "legs": rules["open_loss_line"]["fired"],
                                    "multiple": rules["open_loss_line"].get("multiple")})
            continue
        if el["ok"] is not True:
            # Not available in the readout — nothing free to write against at the
            # account used, an account with no approval on file, a put the put
            # view does not list — or not read at all. Never a pass; no chain is read.
            status = el["state"] if el["ok"] is False else (
                "not_in_put_view" if kind == "put" else "no_capacity")
            symbol_row(status, el["reason"] if el["ok"] is False else
                       "not read: " + el["status"][len("not run: "):],
                       **({} if kind == "put" else {"contracts_available": 0}))
            continue

        st = g["structure"]
        ceiling = _d(st.get("gate_limits")).get("delta_max")
        info["band"] = band = {"delta": st["delta_band"], "dte": st["dte_band"],
                               "delta_ceiling": ceiling, "source": "regime.recommend"}
        if not st["delta_band"]:
            symbol_row("outside_band", "the regime table gives no delta band for this trend, so "
                       "there is no band to search — any call here is a by-hand decision"
                       + (f" (the checks cap it at {ceiling:.2f} delta)" if ceiling is not None else ""))
            continue
        try:
            got = chain_for(sym)
        except ChainUnusable as exc:       # the adapter's own refusal, in its own words
            info["chain_clipped"] = True
            symbol_row("no_chain", _plain(exc, 320))
            continue
        except Exception as exc:  # noqa: BLE001 — one bad chain never kills the search
            symbol_row("no_chain", f"the chain could not be read: {_plain(exc, 120)}")
            continue
        if isinstance(got, tuple) and len(got) == 2:
            got, info["chain_clipped"] = got[0], bool(got[1])
        contracts = []
        for c in got if isinstance(got, (list, tuple)) else []:
            flat = _flat_contract(c, t)
            if flat is None:
                info["not_considered"]["unreadable"] += 1
            elif flat["type"] != kind:
                info["not_considered"]["other_type"] += 1
            else:
                contracts.append(flat)
        if not contracts:
            symbol_row("no_chain", f"the chain holds no readable {kind} contract for {sym}")
            continue

        (dlo, dhi), (tlo, thi) = st["delta_band"], st["dte_band"]
        mid = (dlo + dhi) / 2.0
        listed = sorted({c["expiry"] for c in contracts})
        in_days = sorted({c["expiry"] for c in contracts if _days_fail(c["dte"], band) is None})
        if not in_days:
            info["not_considered"]["other_expiries"] = len(contracts)
            symbol_row("outside_band", f"no listed expiry falls {tlo}–{thi} days out (listed: "
                       f"{', '.join(listed)}); the days band is not stretched to reach one")
            continue
        used = in_days[:2]
        info["expiries_used"] = used
        considered = [c for c in contracts if c["expiry"] in used]
        info["not_considered"]["other_expiries"] = len(contracts) - len(considered)

        def dist(c):
            return (round(abs(abs(c["delta"]) - mid), 6), c["dte"], c["strike"])

        # the same band test a strike she names goes through (`_delta_fail`)
        in_band = sorted((c for c in considered if c["delta"] is not None
                          and _delta_fail(c["delta"], band) is None), key=dist)
        chosen = in_band[:max_per_symbol]
        band_rows = len(chosen)
        nearest = [c for c in in_band if c["expiry"] == used[0]]
        if nearest:
            info["mechanical_control"] = _ledger_row(sym, kind, nearest[0], spot, r)
        peers = _peers(memory_dir, sym)

        # Her rule is two rows per name: a band strike and the far "shield"
        # end — the LOWEST delta still inside the regime's band, on the nearest
        # expiry that has one. Nothing is widened to reach it.
        shield, shield_note = None, None
        if kind != "call":
            shield_note = "the shield-end row is a call-writing rule"
        elif ceiling is not None and ceiling < dlo:
            shield_note = (f"the pre-trade checks cap delta at {ceiling:.2f}, below the band's "
                           f"{dlo:.2f} floor — nothing qualifies, and the band is not stretched "
                           "down to reach a shield strike")
        elif not in_band:
            shield_note = "no contract sits inside the band, so there is no shield-end strike"
        else:
            first = min(c["expiry"] for c in in_band)
            shield = min((c for c in in_band if c["expiry"] == first),
                         key=lambda c: (abs(c["delta"]), -c["strike"]))
        info["shield_end"] = _ledger_row(sym, kind, shield, spot, r) if shield else None
        info["shield_note"] = shield_note
        if shield is not None and not any(c is shield for c in chosen):
            chosen = chosen + [shield]             # the one extra row, after the band rows

        for c in chosen:
            led = _ledger_row(sym, kind, c, spot, r)
            checks = {}
            status, reason = "pass", (f"inside the {dlo:.2f}–{dhi:.2f} delta band and the "
                                      f"{tlo}–{thi} day band; the pre-trade checks "
                                      f"{'passed' if g['verdict'] == 'trade' else 'passed with adjustments'}")
            fails = []
            if kind != "call":
                checks["rent_floor"] = f"not run: {floor_note}"
            elif floor is None:
                checks["rent_floor"] = f"not run: {_plain(floor_note, 140)}"
                unread = _rent_floor_unreadable(memory_dir, floor_note)
                if unread:      # on file and unreadable: untested, never a pass
                    fails.append({"status": "not_tested_rent_floor", "reason": unread})
            elif led["rent_ann_pct"] is None:
                # Her floor is on file and this row has nothing to test it with:
                # untested is its own status — it is never read as clearing the floor.
                checks["rent_floor"] = "not run: no delayed price or spot for this contract"
                fails.append({"status": "not_tested_rent_floor", "reason": (
                    f"not tested against your rent floor of {floor:g}%: the chain row carries no "
                    "delayed price (or there is no share price to set it against) — it is not "
                    "shown as passing until it is priced")})
            else:
                checks["rent_floor"] = "ran"
                if led["rent_ann_pct"] < floor:
                    fails.append({"status": "rejected", "reason": (
                        f"pays about {led['rent_ann_pct']:.1f}% a year on the share price, "
                        f"under your {floor:g}% floor — the default is not to write it")})
            # Her call-writing rules bind the row too. Reported in this order:
            # a strike under the breakeven, the rent floor, a ticket over a cap.
            breaks, rule_checks = _row_rules(rules, sym, c["strike"], c["expiry"],
                                             positions=None if perr else positions,
                                             account=here, accounts=free_at, replaces=replaced)
            checks.update(rule_checks)
            fails = ([b for b in breaks if b["status"] == "below_breakeven"] + fails
                     + [b for b in breaks if b["status"] == "over_pacing_cap"])
            # Two name-level rules lead whatever else the row breaks. Her loss line,
            # on file, that could not be applied to a call open on the name: untested
            # is its own status, as it is for the rent floor — the row used to read
            # `pass` with the gap visible only under `checks`. And her IV-percentile
            # rule: an add-on to an open ticket is bound at the first tranche.
            bp, row_cautions, row_ask = None, list(cautions), None
            cb = rules["coverage_binding"]
            checks["coverage_binding"] = cb["status"]
            lead = []
            if rules["open_loss_line"].get("untested"):
                lead.append({"status": "not_tested_loss_line",
                             "reason": rules["open_loss_line"]["untested"]})
            # ... and so is her breakeven rule, or a ticket cap of hers, that had
            # something to apply and could not run (review pass 6). A roll's new leg
            # adds no ticket, so the ticket caps have nothing to apply to it.
            if rules["breakeven"].get("untested"):
                lead.append({"status": "not_tested_breakeven",
                             "reason": rules["breakeven"]["untested"]})
            if rules["pacing"].get("untested") and not replaced:
                lead.append({"status": "not_tested_pacing",
                             "reason": rules["pacing"]["untested"]})
            if cb["break"]:
                lead.append(cb["break"])
            elif cb["overridden"]:
                row_cautions.append(cb["caution"])
            # The IV percentile is read FIRST (her rule: mandatory for every name a
            # call is written on). Unread is its own status — the row used to read
            # `pass` at the full count with "not read yet" only under the gate result.
            # (An add-on with no reading is already `coverage_bound`, which says so.)
            ivp_state = rules["iv_percentile"]
            checks["iv_percentile"] = ivp_state["status"]
            if ivp_state["untested"] and not cb["break"]:
                lead.append({"status": "not_tested_iv_percentile",
                             "reason": ivp_state["untested"]})
            fails = lead + fails
            # A put is tested against her per-name cash limit — strike x 100, the
            # readout's own rule (`readout.put_for`) — and against buying power, one
            # contract, per account. Untested is its own status, never read as funded.
            if kind != "put":
                checks["buying_power"] = "not run: buying power is tested for a put structure only"
                checks["name_cap"] = ("not run: your per-name cash limit is a rule for a "
                                      "cash-secured put")
                checks["cluster_caps"] = rules["cluster_caps"]["status"]
            else:
                if replaced and c["strike"] > replaced["strike"] + 1e-9:
                    # a roll's row that obligates more than the put it replaces is new
                    # risk: held to Level 1 here as the single check holds it (review
                    # pass 8 — the search gates with no strike, so that test never ran)
                    lvl = bundle.get("risk_level")
                    more = (f"the {c['strike']:g} strike obligates more than the "
                            f"{replaced['strike']:g} put it replaces")
                    if lvl == 1:
                        fails.insert(0, {"status": "level_1_no_new_trades", "reason": (
                            f"your risk level is Level 1 — no new risk — and this roll adds "
                            f"some: {more}")})
                    elif lvl is None:
                        fails.insert(0, {"status": "not_tested_risk_level", "reason": (
                            f"{rules['risk_level']['untested']} — and {more}, which would be "
                            "new risk under Level 1")})
                row_cautions.append(_put_move_line(sym, spot, _d(bundle.get("context")).get("atm_iv"),
                                                   c["strike"]))
                # her per-name limit, with every put already open on the name counted
                fit = readout.put_for(row_elig, sym, c["strike"])
                checks["name_cap"] = "ran" if fit["cap_usd"] is not None or fit["fit_strike"] \
                    is not None else "not run: no per-name cash limit is on file"
                row_cautions += fit["cautions"]
                if not fit["ok"]:
                    fails.append({"status": fit["status"], "reason": fit["reason"]})
                # her short-put cluster cap, with THIS put counted (one contract): a
                # breach is a status, and so is a cap on file that could not be applied
                cl = _cluster_cap_state(sym, kind, [_one_put(sym, c["strike"], c["expiry"])],
                                        basis_unstated=cluster_unstated,
                                        positions=row_positions, perr=perr, memory_dir=memory_dir,
                                        account_value=cluster_value)
                checks["cluster_caps"] = cl["status"]
                if cl["break"]:
                    fails.append(cl["break"])
                elif cl["untested"]:
                    fails.append({"status": "not_tested_cluster_cap", "reason": cl["untested"]})
                if cl["unmapped"]:
                    row_cautions.append(f"{sym} is not in any cluster on your map, so your "
                                        "cluster cap was not applied to it — map it, or confirm "
                                        "it stands alone")
                bp = _buying_power(sym, c["strike"], c["expiry"], positions=row_positions,
                                   perr=perr, snaps=snaps, named=put_named,
                                   available_cash=available_cash, ruled=ruled,
                                   cash_basis=cash_basis, approvals=approvals)
                checks["buying_power"] = bp["status"]
                unruled_accounts.update(bp["cash_but_no_ruling"])
                if bp["funded"] and bp["cash_not_approved"]:
                    row_cautions.append(
                        " and ".join(readout._acct_words(str(b), _d(approvals).get(str(b).lower()))
                                     for b in bp["cash_not_approved"])
                        + " also has the cash — a put is not offered there")
                if bp["funded"] is None:
                    fails.append({"status": "not_tested_buying_power", "reason": bp["plain"]})
                elif not bp["funded"] and bp["cash_but_no_ruling"]:
                    # the only account(s) that can fund it have no ruling line: not a
                    # pass, and one question naming the account — never an assumed "yes"
                    q = _question("assignment_acceptable", sym, "put",
                                  " or ".join(bp["cash_but_no_ruling"]))
                    row_ask = [{"field": "assignment_acceptable", "kind": "ask", "ask_her": True,
                                "question": q, "detail": q,
                                "accounts": list(bp["cash_but_no_ruling"])}]
                    fails.append({"status": "incomplete",
                                  "reason": f"{bp['plain']}. Ask her: {q}"})
                elif not bp["funded"] and bp["cash_not_approved"]:
                    # the cash that covers it sits where options are not approved
                    fails.append({"status": "not_approved_account", "reason": bp["plain"]})
                elif not bp["funded"]:
                    fails.append({"status": "over_buying_power", "reason": bp["plain"]})
                elif bp["cash_but_no_ruling"]:
                    row_cautions.append(
                        f"funded at {', '.join(bp['funded_at'])}; "
                        f"{', '.join(bp['cash_but_no_ruling'])} also has the cash, where no "
                        f"assignment ruling for {sym} is on file — ask her before offering the "
                        "put there")
            if fails:
                status, reason = fails[0]["status"], fails[0]["reason"]
            elif c is shield:
                reason += ("; the shield end — the lowest delta inside the band on the nearest "
                           "expiry")
            if not fails and bp is not None:
                # where a passing put is funded, and that the test was for ONE contract
                funded_accounts.update(bp["funded_at"])
                reason += ("; tested for one contract (strike x 100), funded "
                           + ("on the cash figure supplied"
                              + (f" for {cash_account}" if cash_account else "")
                              if bp["funded_at"] == ["supplied"]
                              else "at " + ", ".join(bp["funded_at"])))
            later_exp = [e for e in listed if e > c["expiry"]]
            event = _d(bundle.get("event"))
            ev_ok = (event.get("status") == "confirmed" and _num(event.get("days")) is not None
                     and event["days"] >= 0)
            if not ev_ok:
                roll = {"status": "not run: the next earnings date is not confirmed"}
            else:
                res = bookrisk.roll_path_feasibility(c["expiry"], event["date"], later_exp)
                if res["has_clean_path"]:
                    roll = {"status": "ran", "clean": res["clean"],
                            "plain": f"somewhere to roll before the {event['date']} earnings "
                                     f"date: {', '.join(res['clean'])}"}
                else:
                    roll = {"status": "not run: the chain passed in lists no later expiry before "
                                      f"the {event['date']} earnings date (it may be cut at the "
                                      "band's far end)"}
            # Readout only: the gate tests the 15-day ENTRY window; an expiry that
            # spans the name's own print is said out loud, never silently passed over.
            own = None
            if event.get("date"):
                inside = t.isoformat() <= event["date"] <= c["expiry"]
                own = {"date": event["date"], "status": event.get("status")} if inside else False
            if own and own["status"] == "confirmed":
                # said ON the row: this expiry runs past the name's own print
                row_cautions.append(
                    f"this expiry ({c['expiry']}) runs past {sym}'s own earnings date of "
                    f"{event['date']} (confirmed) — the {kind} would be open through the print")
            row = {"symbol": sym, "status": status, "reason": reason, "contract": c,
                   "ledger_row": led, "p_itm_basis": basis, "checks": checks,
                   "roll_path": roll, "own_print_inside_expiry": own,
                   "cautions": row_cautions,
                   # the most contracts on offer: the readout's count, capped at what is
                   # free at the account used (None for a put — cash decides that)
                   "contracts_available": el["contracts_available"] if kind == "call" else None,
                   # the same count by account ({account: n}; None for a put)
                   "contracts_by_account": (dict(g["contracts_by_account"]) if kind == "call"
                                            else None),
                   # a NEW ticket is a name + expiry with no short call open on it AT THE
                   # ACCOUNT it would be written at (`_open_ticket`); an add-on to a ticket
                   # open there, or a roll's replacement leg, is not one
                   "new_ticket": (_open_ticket(sym, None if perr else positions, account=here,
                                               accounts=free_at, expiry=c["expiry"],
                                               replaces=replaced)["new_ticket"]
                                  if kind == "call" else None),
                   # her standing rules these checks did not apply, worded for THIS expiry
                   "not_applied": _not_applied(
                       kind, sym, replaces=replaced, event=event, expiry=c["expiry"], today=t,
                       level=bundle.get("risk_level"), memory_dir=memory_dir,
                       pmcc=_norm_structure(structure) in _PMCC_STRUCTURES)
                   # ... and whatever the gate declared for the name beyond the table's
                   # standing entries (the basis her cluster cap was measured on)
                   + [x for x in g["not_applied"] if x["rule"] == "cluster_cap_basis"]}
            if bp is not None:
                row["buying_power"] = bp
            if row_ask and any(f["status"] == "incomplete" for f in fails):
                row["ask"] = row_ask
            if fails[1:]:
                row["also"] = fails[1:]        # every other rule the same row breaks
            if c is shield:
                row["shield_end"] = True
            # the cluster peers' earnings dates inside this expiry — the same
            # helper, and the same sentence, a strike she names gets from `gate`
            row["peer_prints"], row["peer_prints_plain"] = _peer_prints(peers, sym, t, c["expiry"])
            rows.append(row)
        picked = {id(c) for c in chosen}
        for c in considered:
            if id(c) in picked:
                continue
            if c["delta"] is None:
                why = "no delta on the chain row — never guessed"
            elif _delta_fail(c["delta"], band):
                why = _delta_fail(c["delta"], band)
                if "ceiling" in why and ceiling < dlo:
                    why += " — so there is no shield-end row either"
            else:
                why = (f"inside the band but further from its midpoint than the "
                       f"{band_rows} evaluated (limit of {max_per_symbol} per name)")
            rows.append({"symbol": sym, "status": "outside_band", "reason": why, "contract": c})
        if kind == "put" and broker is None:
            # the put search's mirror of `_account_to_search`: the one account the
            # passing rows are funded at, and the accounts that have the cash for
            # a row but no assignment ruling on file
            if len(funded_accounts) == 1 and "supplied" not in funded_accounts:
                info["account_searched"] = next(iter(funded_accounts))
            info["also_free_at"] = sorted(unruled_accounts)

    # --- pacing across the answer as a whole: each row passed alone
    room = _pacing_room(kind, store_dir, memory_dir, t, None if perr else positions)
    new = sorted({(r_["symbol"], r_["contract"]["expiry"]) for r_ in rows
                  if r_["status"] == "pass" and r_.get("new_ticket")})
    room["new_tickets_in_passing_rows"] = len(new)
    left = room["new_tickets_left"]
    if room["status"] == "ran" and new:
        names = len({s for s, _e in new})
        room["plain"] += (f" The passing rows span {len(new)} new ticket{'' if len(new) == 1 else 's'} "
                          f"on {names} name{'' if names == 1 else 's'} — each passes alone"
                          + (f", and only {left} of them fit{'s' if left == 1 else ''}"
                             if left is not None and len(new) > left else "")
                          + "; an add-on to a ticket already open is not a new ticket.")
    # Puts on several names each passed ALONE — the cash at the account and her cluster
    # cap were tested one row at a time (review pass 8). Calls have `pacing_room` for
    # this; a put search declares it, on every passing row and for the search.
    several = kind == "put" and len({r_["symbol"] for r_ in rows if r_["status"] == "pass"}) > 1
    if several:
        for r_ in rows:
            if r_["status"] == "pass":
                r_["not_applied"] = list(r_["not_applied"]) + [_extra_entry("rows_tested_one_at_a_time")]
    # her standing rules these checks do not test, for the search as a whole (each
    # in-band row carries its own copy, worded for its expiry)
    not_applied = _not_applied(kind, replaces=bool(replaces), generic=True,
                               level=level_seen[0] if len(set(level_seen)) == 1 else None,
                               pmcc=_norm_structure(structure) in _PMCC_STRUCTURES)
    for info_ in by_symbol.values():
        for x in _d(info_.get("gate")).get("not_applied") or []:
            if x["rule"] == "cluster_cap_basis" and x not in not_applied:
                not_applied.append(x)
    if several:
        not_applied.append(_extra_entry("rows_tested_one_at_a_time"))
    return {"evaluated": rows, "by_symbol": by_symbol, "statuses": list(_STATUSES),
            "structure": structure, "contract_type": kind, "as_of": t.isoformat(),
            "decisions_first": decisions_first, "pacing_room": room, "unsupported": False,
            "unsupported_reason": None, "supported_structures": accepted,
            "not_applied": not_applied, "not_applied_plain": _not_applied_line(not_applied)}


def _split_overrides(overrides, searched):
    """({SYMBOL: {field: value}}, {field: value for the whole search}).

    A key whose value is a dict is a symbol's own answers. Anything else is
    flat: her risk level is one answer for the whole search; every other
    field is ONE NAME'S answer, so it is accepted flat only when the search
    covers exactly one name. With several it raises ValueError naming the
    field and showing the per-symbol form — a flat `iv_percentile` used to
    be applied to every symbol, and silenced the "not read yet" note for the
    names it was never read for (review 2026-11-24).
    """
    if overrides is None:
        return {}, {}
    if not isinstance(overrides, dict):
        raise ValueError("overrides must be a dict of her answers, per symbol: "
                         '{"NVDA": {"iv_percentile": 58}}')
    per = {str(k).upper(): dict(v) for k, v in overrides.items() if isinstance(v, dict)}
    flat = {k: v for k, v in overrides.items() if not isinstance(v, dict)}
    one_name = [k for k in flat if k not in _SEARCH_WIDE_OVERRIDES]
    if one_name and len(searched) != 1:
        field = one_name[0]
        first = searched[0] if searched else "NVDA"
        raise ValueError(
            f"override {field!r} is one name's answer, and this search covers {len(searched)} "
            f"names ({', '.join(searched)}) — it is not applied to all of them. Pass it per "
            f'symbol: overrides={{"{first}": {{"{field}": {flat[field]!r}}}}}')
    return per, flat


# ---------------------------------------------------------- the ledger glue

class Recorded(list):
    """The proposal ids written, plus `unrecordable`: [{symbol, reason}] for
    everything the result held that could not be frozen."""

    def __init__(self, *args):
        super().__init__(*args)
        self.unrecordable = []


def _for_ledger(row, label=True):
    """A ledger row with exactly the ledger's keys; an unstated number stays None."""
    import ledger
    out = {k: row.get(k) for k in ledger._ROW_KEYS}
    if not label:
        out["label"] = None
    return out


def _gate_for_ledger(g):
    import ledger
    if g.get("verdict") not in ledger.GATE_VERDICTS:
        return None
    return {"verdict": g["verdict"], "reasons": list(_d(g.get("raw")).get("reasons") or [])}


def _assumed_for_ledger(g):
    return [{k: a.get(k) for k in ("field", "value", "fact", "source", "note") if a.get(k) is not None}
            for a in g.get("assumed") or []]


VERDICTS = ("holds", "broken", "open")


def _verdicts_for(verdicts, sym, searched):
    """(the verdicts given for ONE name of a search, why none can be used).

    A verdict is about a rule AS IT BEARS ON ONE NAME — her standing rules for
    that name, the earnings date inside that expiry — so a search of several
    names takes `verdicts={"NVDA": {rule: {...}}, "META": {...}}`. Given flat
    for several names, one name's reading was frozen on every proposal (review
    pass 7); that is refused. A search of one name may be given flat."""
    if verdicts is None:
        return None, None
    per_name = {str(k).upper(): v for k, v in verdicts.items()
                if str(k).upper() in searched and isinstance(v, dict)
                and "verdict" not in v}
    if per_name or not verdicts:
        return per_name.get(sym), None
    if len(searched) == 1:
        return verdicts, None
    return None, ("verdicts for a search of several names are given per name — "
                  "verdicts={\"" + sym + "\": {rule: {\"verdict\": ..., \"basis\": ...}}, ...} — "
                  "a verdict on one name's rules is never read as another's")


def _read_verdicts(verdicts):
    """`verdicts` as {rule: {"verdict", "basis"}}, or ValueError naming what is wrong.

    The verdict on each rule the checks DECLARED and did not test (`not_applied`)
    is the model's own, so it is recorded in the model's own words: one of
    `VERDICTS` — "holds" (looked at; the rule is met), "broken" (looked at; it
    is not — nothing is then recorded as a proposal) or "open" (could not be
    settled: said to her as open) — and a `basis`, a short sentence saying what
    was read to reach it. A bare word with no basis is how a step gets skipped
    and recorded as done, so it is refused."""
    if verdicts is None:
        return None
    if not isinstance(verdicts, dict):
        raise ValueError('verdicts must be {rule: {"verdict": "holds" | "broken" | "open", '
                         '"basis": "what you read"}} — one entry for each rule under not_applied')
    out = {}
    for rule, v in verdicts.items():
        word = _d(v).get("verdict")
        basis = _d(v).get("basis")
        if word not in VERDICTS:
            raise ValueError(f"verdict for {rule!r} must be one of {', '.join(VERDICTS)} "
                             f"(got {word!r})")
        if not isinstance(basis, str) or not basis.strip():
            raise ValueError(f"verdict for {rule!r} needs a basis — one short sentence saying "
                             "what was read to reach it")
        out[str(rule)] = {"verdict": word, "basis": _plain(basis.strip(), 240)}
    return out


def _verdict_gap(rules, verdicts, missing_only=False):
    """Why a proposal carrying these declared `rules` cannot be frozen yet, or None.
    (`missing_only`: report a rule with no verdict, not one judged broken — a
    search decides row by row what a broken rule drops.)

    Every rule named needs a verdict; one judged "broken" means the trade is
    not a passing one, whatever the checks that ran said."""
    rules = list(dict.fromkeys(rules or []))
    missing = [r for r in rules if r not in (verdicts or {})]
    if missing:
        return ("no verdict was recorded for " + _n(len(missing), "rule") + " the checks did "
                "not apply (" + ", ".join(missing) + ") — nothing is cleared until each has "
                "one: pass verdicts={rule: {\"verdict\": \"holds\" | \"broken\" | \"open\", "
                "\"basis\": ...}}")
    broken = [] if missing_only else [r for r in rules if verdicts[r]["verdict"] == "broken"]
    if broken:
        return ("a rule of hers the checks do not test was judged broken ("
                + "; ".join(f"{r}: {verdicts[r]['basis']}" for r in broken)
                + ") — not recorded as a proposal")
    return None


@usagelog.engine_entry("advise", "record")
def record(store_dir, result, *, shown=None, skill_sha=None, model=None, made_at=None,
           verdicts=None):
    """Freeze what was said, before any outcome exists. One of the module's writers
    (with `record_ruling` and `resolve`; all three write only through `ledger`).

    `verdicts` IS REQUIRED FOR A PROPOSAL (review pass 6). Every result lists
    the rules of hers the checks did not test (`not_applied`); `verdicts` is
    the verdict reached on each — {rule: {"verdict": "holds" | "broken" |
    "open", "basis": "<what was read>"}} (`VERDICTS`). A proposal whose rows
    carry a declared rule with no verdict is NOT recorded (the reason names
    the rules); one with a rule judged "broken" is not a passing trade and is
    not recorded either; "open" is recorded as open. The verdicts are frozen
    under `context["not_applied_verdicts"]`. A malformed entry raises
    ValueError before anything is written. A `gate_reject` needs none.
    FOR A SEARCH THE VERDICTS ARE PER NAME — {"NVDA": {rule: {...}}, "META":
    {...}} — because a verdict is about a rule as it bears on one name; flat
    verdicts for a search of several names record nothing (`_verdicts_for`),
    and a name with none given is not recorded while the others are.

    `shown` says which rows she was actually SHOWN: an optional list of
    (symbol, strike, expiry). When given, only those pass rows are frozen as
    a proposal's rows — in the search's own order, the first of them the
    default — and the pass rows she was not shown are named under
    `context.not_shown`; a name whose pass rows were all left out is not
    recorded (it is listed under `.unrecordable`), and an entry that names a
    row which did not pass is never recorded and is listed there too. With
    `shown=None` every pass row is frozen, as before. For a single gate
    result, a `shown` that leaves its contract out records nothing.

    `result` is a `find_trades` result, or one `gate` result that was given a
    chosen `contract`. Writes through `ledger.record_proposal` and nowhere
    else — append-only lines under `<store_dir>/ledger/`:

      * one `proposal` per symbol that has pass rows: rows = its pass rows
        (in the search's own order), `default_label` = the row nearest the
        band midpoint, `controls.mechanical` = the search's mechanical
        control, `controls.no_write` True for a call structure;
      * one `gate_reject` per symbol the gate rejected, IF a mechanical
        control row was priced for it (`find_trades(control_for_rejects=True)`);
      * everything else — incomplete, nothing in band, no chain, a reject
        with no priced control, a name blocked by an open call past her loss
        line — is counted under `.unrecordable` with the reason, never
        written and never filled in.

    Only a `pass` row is ever a proposal row. A row the search turned down
    under one of her rules (rent floor, breakeven, pacing cap, buying power —
    over it or never tested) is named under `context.not_proposed`; a single
    gate result whose chosen contract breaks a call-writing rule
    (`call_rule_breaks`), or whose `presentable` is False for any other
    reason (a put not tested against buying power, or over it), is not
    recorded as a proposal, and an `unsupported` result is not recorded at
    all. A rejected candidate with a chosen contract is still frozen as a
    `gate_reject`: the rejection is what is on record, not a proposal.
    The same holds for the statuses of review pass 4: a `not_tested_loss_line`
    or `coverage_bound` row, a put row left `incomplete` for a ruling, and a
    gate result that carries either (or asks for more contracts than are
    free) are never frozen as a proposal.

    For a single gate result the count the strike was tested for is frozen
    under `context` (`contracts`, and `contracts_defaulted` True when no
    count was given) — beside the row, not on it: the ledger's row shape
    refuses a key it does not define. A credit with no `credit_basis` (or one
    the ledger does not define) is not recorded, and the reason lists the
    accepted values.

    `made_at` must be an explicit UTC stamp (ends with Z) when given; it
    defaults to the present moment and may not precede the last recorded
    proposal. A bad stamp raises before anything is written.
    Returns a list of proposal ids (a `Recorded`, with `.unrecordable`).
    """
    import ledger
    if not isinstance(result, dict) or not ("evaluated" in result or "verdict" in result):
        raise ValueError("record() takes a find_trades result or a gate result — got neither")
    stamp = ledger._utc_stamp(made_at, "made_at")          # raises on a naive or non-UTC stamp
    searched = [str(k).upper() for k in _d(result.get("by_symbol"))] if isinstance(result, dict) else []
    if "evaluated" in (result if isinstance(result, dict) else {}) and isinstance(verdicts, dict):
        # a search: per name (`_verdicts_for`). Every entry is checked before anything is written.
        nested = {k: v for k, v in verdicts.items()
                  if isinstance(v, dict) and "verdict" not in v}
        stray = sorted(str(k) for k in nested if str(k).upper() not in searched)
        if stray:
            raise ValueError(f"verdicts names {', '.join(stray)}, which is not in this search "
                             f"({', '.join(searched)})")
        for v in nested.values():
            _read_verdicts(v)
        if not nested:
            _read_verdicts(verdicts)
    else:
        verdicts = _read_verdicts(verdicts)                # raises on a malformed verdict
    existing = ledger.read_proposals(store_dir)
    if existing and stamp < str(existing[-1].get("made_at", "")):
        raise ValueError(f"made_at: {stamp} would be backdated — the last recorded proposal is "
                         f"{existing[-1].get('made_at')}; forecasts are recorded in order")
    done = Recorded()
    seen = None
    if shown is not None:
        try:
            seen = {(str(s).upper(), float(k), str(e)[:10]) for s, k, e in shown}
        except (TypeError, ValueError):
            raise ValueError("shown must be a list of (symbol, strike, expiry) — the rows she was "
                             "shown, e.g. [(\"NVDA\", 250, \"2026-12-18\")]") from None

    def was_shown(sym, strike, expiry):
        return seen is None or (str(sym).upper(), float(strike), str(expiry)[:10]) in seen

    def write(sym, **kw):
        try:
            done.append(ledger.record_proposal(store_dir, symbol=sym, skill_sha=skill_sha,
                                               model=model, made_at=stamp, **kw))
        except ValueError as exc:      # the ledger refused the row: nothing was written for it
            done.unrecordable.append({"symbol": sym, "reason": f"the ledger refused it: {exc}"})

    if "evaluated" not in result:                           # one gate result + a chosen contract
        g, sym = result, result.get("symbol")
        c = _d(g.get("contract"))
        kind = None
        try:
            kind = _contract_type(g.get("structure_name"))
        except ValueError:
            pass
        if not c.get("expiration") and c.get("expiry"):
            c = dict(c, expiration=c["expiry"])            # a chain row's name for it
        if g.get("verdict") == "unsupported" or kind is None:
            done.unrecordable.append({"symbol": sym, "reason": _plain(
                g.get("presentable_reason") or _unsupported_reason(g.get("structure_name")), 320)})
        elif g.get("verdict") not in ledger.GATE_VERDICTS:
            done.unrecordable.append({"symbol": sym, "reason": "the candidate is incomplete — "
                                      "there is no verdict to freeze yet"})
        elif _num(c.get("strike")) is None or not c.get("expiration"):
            done.unrecordable.append({"symbol": sym, "reason": "no contract was chosen (a strike "
                                      "and an expiry), so there is no row to freeze"})
        elif g.get("call_rule_breaks") and g["verdict"] != "reject":
            # a contract that breaks one of her rules is never a proposal
            done.unrecordable.append({"symbol": sym, "reason": (
                "the chosen contract breaks a "
                + ("rule of hers for a cash-secured put" if kind == "put"
                   else "call-writing rule of hers")
                + " and is not recorded as a proposal — "
                + _plain(g["call_rule_breaks"][0]["reason"], 260))})
        elif g.get("presentable") is False and g["verdict"] != "reject":
            # not presentable is not recordable: nothing free to write against, a
            # put never tested against buying power or over it, bands never applied
            done.unrecordable.append({"symbol": sym, "reason": (
                "not presentable as a passing trade, so not recorded as a proposal — "
                + _plain(g.get("presentable_reason") or "no reason was given", 320))})
        elif not was_shown(sym, c["strike"], c["expiration"]):
            done.unrecordable.append({"symbol": sym, "reason": (
                "this contract is not among the rows marked as shown to her, so it is not "
                "recorded")})
        elif (g["verdict"] != "reject" and _contract_credit(c)[0] is not None
              and c.get("credit_basis") not in ledger.CREDIT_BASES):
            # a price with no stated source is how a guess gets recorded as a quote
            done.unrecordable.append({"symbol": sym, "reason": (
                "the credit on the contract has no credit_basis"
                + (f" the ledger accepts ({c.get('credit_basis')!r})"
                   if c.get("credit_basis") is not None else "")
                + " — say where the price came from before it is recorded: one of "
                + ", ".join(ledger.CREDIT_BASES))})
        else:
            row = {"label": f"{sym} {c['expiration']} {float(c['strike']):g}{'C' if kind == 'call' else 'P'}",
                   "type": kind, "side": "short", "strike": float(c["strike"]),
                   "expiry": str(c["expiration"]), "delta": c.get("delta"), "p_itm": c.get("p_itm"),
                   # the credit the rent check read (whatever key it came under); its
                   # basis is the caller's to state — the ledger refuses a credit without one
                   "credit_est": _contract_credit(c)[0], "credit_basis": c.get("credit_basis"),
                   "rent_ann_pct": c.get("rent_ann_pct")}
            # The count she named is frozen beside the row, under `context`: the
            # ledger's row shape (`ledger._ROW_KEYS`) refuses any key it does not
            # define, and it is left as it is. `contracts_defaulted` True means no
            # count was given and one contract is what was tested.
            try:
                n, defaulted = _contract_count(c)
            except ValueError as exc:      # a hand-made result: never frozen on a made-up count
                done.unrecordable.append({"symbol": sym, "reason": _plain(exc, 240)})
                return done
            context = {"source": "advise.gate", "assumed": _assumed_for_ledger(g),
                       "contracts": n, "contracts_defaulted": defaulted,
                       # her standing rules the checks did not apply (names only): what
                       # was frozen passed every check that ran, and no more than that
                       "not_applied": [x["rule"] for x in g.get("not_applied") or []]}
            if g.get("replaces"):
                context["replaces"] = g["replaces"]["leg"]     # a roll's new leg, and of what
            gap = None if g["verdict"] == "reject" else _verdict_gap(
                context["not_applied"], verdicts)
            if g["verdict"] == "reject":
                write(sym, kind="gate_reject", structure=str(g.get("structure_name")), rows=[row],
                      gate=_gate_for_ledger(g), context=context)
            elif gap:
                done.unrecordable.append({"symbol": sym, "reason": gap})
            else:
                context["not_applied_verdicts"] = {r: verdicts[r] for r in context["not_applied"]}
                write(sym, kind="proposal", structure=str(g.get("structure_name")), rows=[row],
                      default_label=row["label"], gate=_gate_for_ledger(g), context=context,
                      controls={"mechanical": None, "no_write": True if kind == "call" else None})
        return done

    kind, structure = result.get("contract_type"), str(result.get("structure"))
    for sym, info in _d(result.get("by_symbol")).items():
        g = _d(info.get("gate"))
        mine = [r for r in result["evaluated"] if r.get("symbol") == sym]
        passes = [r for r in mine if r.get("status") == "pass"]
        mech = info.get("mechanical_control")
        context = {"source": "advise.find_trades", "as_of": result.get("as_of"),
                   "band": info.get("band"), "assumed": _assumed_for_ledger(g)}
        if seen is not None:
            # only the rows she was shown are frozen; the rest are named, not recorded
            for r in mine:
                c = _d(r.get("contract"))
                if c and r.get("status") != "pass" and was_shown(sym, c["strike"], c["expiry"]):
                    done.unrecordable.append({"symbol": sym, "reason": (
                        f"the {c['strike']:g} strike ({c['expiry']}) was marked as shown but is "
                        f"not a passing row ({str(r.get('status')).replace('_', ' ')}) — it is "
                        "never recorded as a proposal")})
            hidden = [r for r in passes
                      if not was_shown(sym, r["contract"]["strike"], r["contract"]["expiry"])]
            if passes and len(hidden) == len(passes):
                done.unrecordable.append({"symbol": sym, "reason": (
                    f"{_n(len(passes), 'row')} passed, but none of them was marked as shown to "
                    "her — nothing is frozen for it")})
                continue
            if passes:
                context["not_shown"] = [r["ledger_row"]["label"] for r in hidden]
                passes = [r for r in passes if r not in hidden]
        if passes:
            context["p_itm_basis"] = passes[0].get("p_itm_basis")
            # evaluated and turned down by a rule of hers: named, never a proposal row
            context["not_proposed"] = [r["ledger_row"]["label"] for r in mine
                                       if r.get("status") not in ("pass", "outside_band")
                                       and r.get("contract") and r.get("ledger_row")]
            context["shield_end"] = next((r["ledger_row"]["label"] for r in passes
                                          if r.get("shield_end")), None)
            # her standing rules the checks did not apply to the rows frozen (names only)
            context["not_applied"] = list(dict.fromkeys(
                x["rule"] for r in passes for x in r.get("not_applied") or []))
            if info.get("replaces"):
                context["replaces"] = info["replaces"]["leg"]
            mine_v, refused = _verdicts_for(verdicts, str(sym).upper(), searched)
            mine_v = _read_verdicts(mine_v)
            gap = refused or _verdict_gap(context["not_applied"], mine_v, missing_only=True)
            if gap:
                done.unrecordable.append({"symbol": sym, "reason": gap})
                continue
            # A verdict reaches only the rows that CARRY the rule (review pass 8): a rule
            # judged broken drops those rows and no others — the earnings rule sits on
            # the expiry that spans the date, not on the one that ends before it.
            broken = [r for r in context["not_applied"] if mine_v[r]["verdict"] == "broken"]
            kept = [r for r in passes
                    if not any(x["rule"] in broken for x in r.get("not_applied") or [])]
            if not kept:
                done.unrecordable.append({"symbol": sym, "reason": _verdict_gap(
                    context["not_applied"], mine_v)})
                continue
            context["not_proposed"] += [r["ledger_row"]["label"] for r in passes if r not in kept]
            passes = kept
            context["shield_end"] = next((r["ledger_row"]["label"] for r in passes
                                          if r.get("shield_end")), None)
            context["not_applied"] = list(dict.fromkeys(
                x["rule"] for r in passes for x in r.get("not_applied") or []))
            # which rows each verdict was about: frozen beside it, row by row
            context["not_applied_by_row"] = {
                r["ledger_row"]["label"]: [x["rule"] for x in r.get("not_applied") or []]
                for r in passes}
            context["not_applied_verdicts"] = {r: mine_v[r] for r in context["not_applied"]}
            rows = [_for_ledger(r["ledger_row"]) for r in passes]
            write(sym, kind="proposal", structure=structure, rows=rows,
                  default_label=rows[0]["label"],      # pass rows come nearest-the-midpoint first
                  gate=_gate_for_ledger(g), context=context,
                  controls={"mechanical": _for_ledger(mech, label=False) if mech else None,
                            "no_write": True if kind == "call" else None})
        elif g.get("verdict") == "reject":
            if mech:
                write(sym, kind="gate_reject", structure=structure, rows=[_for_ledger(mech)],
                      gate=_gate_for_ledger(g), context=context)
            else:
                done.unrecordable.append({"symbol": sym, "reason": (
                    "rejected by the checks with no control contract priced — "
                    + str(info.get("control_note") or "no control available"))})
        else:
            why = mine[0].get("reason") if mine else "nothing was evaluated for it"
            what = {"incomplete": "the candidate is incomplete",
                    "unsupported": "nothing was checked",
                    "blocked_open_loss_line": "nothing was searched",
                    "not_tested_loss_line": "your loss line could not be applied",
                    "not_tested_breakeven": "the breakeven could not be computed",
                    "not_tested_pacing": "your ticket caps could not be applied",
                    "level_1_no_new_trades": "your Level 1 takes no new trade",
                    "not_tested_risk_level": "your risk level could not be read",
                    "coverage_bound": "coverage stays at the first tranche",
                    "not_tested_iv_percentile": "the IV percentile has not been read",
                    "over_cluster_cap": "over your short-put cluster cap",
                    "not_tested_cluster_cap": "your cluster cap could not be applied",
                    "no_capacity": "nothing to write against",
                    "not_approved_account": "no approved account to write it at",
                    "over_iv_ceiling": "not available as a cash-secured put today",
                    "not_in_put_view": "not available as a cash-secured put today"}.get(
                mine[0].get("status") if mine else None, "no contract passed")
            done.unrecordable.append({"symbol": sym, "reason": f"{what} — {_plain(why, 160)}"})
    return done


# ------------------------------------------- position rulings ("should I close this?")
#
# A ruling on a position she already holds — hold, exit, roll or close — had
# no path that could be followed as written: nothing split a long call's
# price the way her rules read it, and nothing put the ruling or what she then
# did on the ledger. Three small functions; the two that write go through
# `ledger` and nowhere else.

def loss_side_review_for(position, store_dir, memory_dir):
    """`bookrisk.loss_side_review` for ONE short option she holds, with its inputs read here.

    `bookrisk.loss_side_review(credit, mark, contracts=1, trigger_multiple=None)`
    takes four numbers a caller had to assemble by hand. This reads them:

        credit    |cost_basis| / (100 x contracts)   from the position record
        mark      |mark| / (100 x contracts), else the record's option.mark
        contracts the record's count
        multiple  `loss_trigger_multiple` of her `book-risk-params` fact

    `position` is a store position record (`datastore.load_positions`' shape).
    When the same leg (account, name, type, side, strike, expiry) is on file
    under `store_dir`, the record ON FILE is what is read — a stale copy
    handed in never outvotes the store; `from_store` says which was used.

    Returns `loss_side_review`'s own result plus `reason` and `from_store`.
    `reason` is None when every input was there. With no multiple on file the
    arithmetic is still reported (`triggered` None) and `reason` says the line
    is missing; with no credit or no mark nothing is computed — every figure is
    None and `reason` names what the record lacks. Never a guess, never an order.
    """
    empty = {"credit": None, "mark": None, "contracts": None, "open_pl": None,
             "mark_multiple": None, "loss_multiple": None, "trigger_multiple": None,
             "triggered": None, "required_paths": [], "note": None, "from_store": False}
    if not isinstance(position, dict) or position.get("instrument") != "option":
        return dict(empty, reason="loss_side_review_for takes the position record of a short "
                                  "option — this is not an option record")
    o = _d(position.get("option"))

    def same(p):
        po = _d(p.get("option"))
        return (isinstance(p, dict) and p.get("instrument") == "option"
                and str(p.get("broker")).lower() == str(position.get("broker")).lower()
                and str(p.get("symbol", "")).upper() == str(position.get("symbol", "")).upper()
                and po.get("type") == o.get("type") and option_side(p) == option_side(position)
                and _num(po.get("strike")) == _num(o.get("strike"))
                and str(po.get("expiration")) == str(o.get("expiration")) and is_open(p))
    rec, from_store = position, False
    try:
        on_file = [p for p in load_positions(str(store_dir)) if same(p)]
    except Exception:  # noqa: BLE001 — an unreadable store leaves the record as given
        on_file = []
    if on_file:
        rec, from_store = on_file[0], True
    empty["from_store"] = from_store
    leg = (f"{str(rec.get('symbol', '')).upper()} {_num(o.get('strike')) or 0:g} {o.get('type')} "
           f"({o.get('expiration')}, {rec.get('broker')})")
    if option_side(rec) != "short":
        return dict(empty, reason=f"the {leg} is not a short option — the loss-side review is "
                                  "for a short leg and the credit it was sold for")
    qty = abs(signed_contracts(rec) or 0)
    if not qty:
        return dict(empty, reason=f"the {leg} record carries no contract count")
    basis = _num(rec.get("cost_basis"))
    top, nested = _num(rec.get("mark")), _num(_d(rec.get("option")).get("mark"))
    mark = abs(top) / (100.0 * qty) if top is not None else nested
    if not basis or mark is None:
        what = "cost basis (the credit it was sold for)" if not basis else "mark"
        return dict(empty, contracts=int(qty) if float(qty).is_integer() else qty,
                    reason=f"the {leg} has no {what} on the record, so nothing is computed — "
                           "fix the record, never guess")
    multiple, why = None, None
    fact = get_fact(str(memory_dir), _BOOK_RISK_FACT)
    if fact is None:
        why = f"the {_BOOK_RISK_FACT} fact (your loss line) is not on file"
    else:
        try:
            multiple = bookrisk.parse_book_risk_params(fact["body"]).get("loss_trigger_multiple")
        except ValueError as exc:
            why = f"{_BOOK_RISK_FACT} could not be read ({_plain(exc, 100)})"
        else:
            if multiple is None:
                why = f"{_BOOK_RISK_FACT} states no loss_trigger_multiple"
    res = bookrisk.loss_side_review(abs(basis) / (100.0 * qty), mark, contracts=qty,
                                    trigger_multiple=multiple)
    return dict(res, from_store=from_store, reason=(
        None if why is None else f"{why}, so the arithmetic is reported with no verdict"))


def long_call_premium_split(position, spot, r, today=None):
    """Split the price of a long call SHE HOLDS into what it is made of, from HER stored mark.

    `position` is the store's position record; `spot` the share price; `r`
    the risk-free rate as a decimal (0.04). Per share:

        intrinsic          = max(0, spot - strike)
        extrinsic          = mark - intrinsic
        interest carry     = strike x (1 - exp(-r x T))      T = days to expiry / 365.25
        volatility premium = extrinsic - interest carry

    (the same split her long-dated-call entry rule reads, on the same day
    count), and each as a share of the mark (`*_share`, a fraction). The mark
    is hers — the record's `mark` (a position total, divided by 100 x
    contracts) or the per-share `option.mark` — NEVER a model price: with no
    mark, no share price or no rate, the fields that cannot be computed are
    None and `reason` says what is missing. Reads only its arguments.

    Returns {"symbol", "strike", "expiration", "contracts", "days_to_expiry",
    "mark_per_share", "mark_as_of", "spot", "r", "intrinsic", "extrinsic",
    "interest_carry", "volatility_premium", "intrinsic_share",
    "extrinsic_share", "interest_carry_share", "volatility_premium_share",
    "reason", "plain"}.
    """
    p = _d(position)
    o = _d(p.get("option"))
    parts = ("intrinsic", "extrinsic", "interest_carry", "volatility_premium")
    out = {"symbol": str(p.get("symbol") or "").upper() or None, "strike": _num(o.get("strike")),
           "expiration": o.get("expiration"), "contracts": None, "days_to_expiry": None,
           "mark_per_share": None, "mark_as_of": p.get("as_of"), "spot": _num(spot),
           "r": _num(r), "reason": None, "plain": None}
    out.update({k: None for k in parts})
    out.update({k + "_share": None for k in parts})

    def stop(reason):
        out["reason"] = reason
        out["plain"] = f"Premium split not made: {reason}."
        return out

    try:
        qty = abs(signed_contracts(p)) if p else 0
        long_call = (p.get("instrument") == "option" and o.get("type") == "call"
                     and option_side(p) == "long" and qty > 0)
    except Exception:  # noqa: BLE001 — an unreadable record is not a long call
        qty, long_call = 0, False
    if not long_call or out["strike"] is None:
        return stop("this is for a long call you hold (an open option record, type call, side "
                    "long, with a strike) — the record passed in is not one")
    out["contracts"] = qty
    top, nested = _num(p.get("mark")), _num(o.get("mark"))
    mark = abs(top) / (100.0 * qty) if top is not None else nested
    if mark is None or mark <= 0:
        return stop("no mark is on the record for this call — the split is made from your own "
                    "mark, never from a model price")
    out["mark_per_share"] = mark
    exp, t = _to_date(o.get("expiration")), _to_date(today) or date.today()
    out["days_to_expiry"] = (exp - t).days if exp is not None else None
    if out["spot"] is None or out["spot"] <= 0:
        return stop("no share price was supplied, so the intrinsic value cannot be set against "
                    "your mark")
    strike = out["strike"]
    out["intrinsic"] = max(0.0, out["spot"] - strike)
    out["extrinsic"] = mark - out["intrinsic"]
    gap = None
    if out["r"] is None:
        gap = ("no interest rate was supplied, so the time value cannot be split into interest "
               "carry and volatility premium")
    elif out["days_to_expiry"] is None or out["days_to_expiry"] <= 0:
        gap = ("the expiry on the record is missing or already past, so there is no time left "
               "to split — the call has expired or the record needs its expiration")
    else:
        years = out["days_to_expiry"] / 365.25
        out["interest_carry"] = strike * (1.0 - math.exp(-out["r"] * years))
        out["volatility_premium"] = out["extrinsic"] - out["interest_carry"]
    for k in parts:
        if out[k] is not None:
            out[k + "_share"] = out[k] / mark
    head = (f"Your mark of {mark:.2f} a share (as of {out['mark_as_of'] or 'a date not on file'}) "
            f"against a share price of {out['spot']:g}: intrinsic {out['intrinsic']:.2f} "
            f"({out['intrinsic_share']:.0%}), time value {out['extrinsic']:.2f} "
            f"({out['extrinsic_share']:.0%})")
    if gap:
        out["reason"] = gap
        out["plain"] = head + f". Not split further: {gap}."
    else:
        out["plain"] = (
            head + f" — of which interest carry {out['interest_carry']:.2f} "
            f"({out['interest_carry_share']:.0%}) at r={out['r']:g} over "
            f"{out['days_to_expiry']} days, and volatility premium "
            f"{out['volatility_premium']:.2f} ({out['volatility_premium_share']:.0%}).")
    return out


@usagelog.engine_entry("advise", "ruling")
def record_ruling(store_dir, symbol, label, *, ref_price, review_date=None, structure=None,
                  skill_sha=None, model=None, made_at=None):
    """Freeze a ruling on a position she holds — hold / exit / roll / close — and return its id.

    A WRITER: one line under `<store_dir>/ledger/`, through
    `ledger.record_proposal(kind="ruling")` in the one-row shape the ledger
    requires. `label` is one of `ledger.RULING_LABELS`; `ref_price` is the
    price the ruling was made against (required, greater than zero) and
    `review_date` (YYYY-MM-DD) when it is to be looked at again; `structure`
    names what the position is ("covered_call", "pmcc", …; "position" when
    not given). `made_at` is an explicit UTC stamp (ends with Z) or the
    present moment. Raises ValueError naming the bad field; nothing is
    written on failure.
    """
    import ledger
    row = {"label": label, "ref_price": ref_price}
    if review_date is not None:
        row["review_date"] = review_date
    return ledger.record_proposal(store_dir, kind="ruling", symbol=str(symbol or "").upper(),
                                  structure=structure or "position", rows=[row],
                                  skill_sha=skill_sha, model=model, made_at=made_at,
                                  context={"source": "advise.record_ruling"})


def resolve(store_dir, symbol, status, *, label=None, fill=None, at=None):
    """Record what she did with the latest unresolved proposal on a name, and return its id.

    A WRITER: one line under `<store_dir>/ledger/`, through
    `ledger.record_resolution`. Finds the most recent entry for `symbol` that
    she can respond to — a proposal, a ruling or a gate rejection — with no
    resolution yet, and records `status` (followed / modified / declined /
    overridden, `ledger.STATUSES`) against it; `label` names the row she
    took (required for "followed") and `fill` is {"price", "quantity",
    "date"}. Returns None, writing nothing, when the name has nothing
    unresolved. Raises ValueError (nothing written) on a bad status, label
    or fill.
    """
    import ledger
    sym = str(symbol or "").upper()
    resolved = ledger.latest_resolutions(store_dir)
    for p in reversed(ledger.read_proposals(store_dir)):
        if (str(p.get("symbol", "")).upper() == sym and p.get("kind") != "search_candidate"
                and p.get("proposal_id") not in resolved):
            ledger.record_resolution(store_dir, p["proposal_id"], status, label=label, fill=fill,
                                     at=at)
            return p["proposal_id"]
    return None


# -------------------------------------------------------- the chain adapter

class ChainUnusable(RuntimeError):
    """The chain page came back in a shape the search must not read as a chain.
    `find_trades` turns it into a `no_chain` row carrying this message."""


def chain_from_marketdata(structure, *, today=None, client=None, spot_for=None, scan=None):
    """A `chain_for` over Polygon's chain snapshot. UNTESTED against the network.

    Arguments:
      structure  REQUIRED, positional — the same structure passed to
                 `find_trades` ("covered_call", "pmcc", "cash_secured_put");
                 it sets the contract type fetched.
      spot_for   keyword, a callable `symbol -> share price`. Optional in the
                 signature but NEEDED IN PRACTICE: it starts the page at the
                 money. Without it the page starts at the lowest strike (the
                 highest, for puts) and on a liquid name fills up before it
                 gets near the share price.
      today      keyword, YYYY-MM-DD or a date; defaults to the wall clock.
      client     keyword, a `marketdata.PolygonClient`; one is made (reading
                 the API key) on the first call when omitted.

    Usage:
        chain_for = advise.chain_from_marketdata("covered_call", spot_for=spots.get)
        out = advise.find_trades(["NVDA"], "covered_call", scan=scan, memory_dir="memory", store_dir="store", chain_for=chain_for)

    One request per symbol: the structure's contract type, expiries inside the
    regime table's own days band, strikes on the out-of-the-money side of
    `spot_for(symbol)` when a spot is supplied, sorted nearest-the-money first
    so a full page keeps the strikes that matter. Returns (contracts, clipped);
    `clipped` is True when the page came back full. A full page that never
    reaches the money — or one with no share price to judge that by — raises
    `ChainUnusable`, which `find_trades` reports as `no_chain` with the
    reason: a clipped page is never passed off as a thin chain. Prices are
    the DELAYED day close — never a quote.
    """
    kind = _contract_type(structure)
    t = _to_date(today) or date.today()
    lo, hi = regime.recommend("sideways", "normal")["dte_range"]

    def chain_for(symbol):
        from marketdata import _CHAIN_PAGE_LIMIT, PolygonClient
        c = client or PolygonClient()
        kw = {"exp_gte": (t + timedelta(days=lo)).isoformat(),
              "exp_lte": (t + timedelta(days=hi)).isoformat(),
              "contract_type": kind, "sort": "strike_price",
              "order": "asc" if kind == "call" else "desc"}
        spot = spot_for(symbol) if spot_for else None
        if spot is None and scan is not None:
            # The day's scan already knows the share price; without one the page
            # for a liquid name starts deep in the money and is refused.
            spot = _num(_d(scan_entry_for(scan, symbol)).get("spot"))
        if spot is not None:
            kw["strike_gte" if kind == "call" else "strike_lte"] = spot
        raw = c.option_chain(str(symbol).upper(), **kw)
        if len(raw) == _CHAIN_PAGE_LIMIT and spot is None:
            # No starting strike was given, so the page began at the far
            # in-the-money end. Did it get as far as the share price?
            strikes = [s for s in (_num(_d(_d(row).get("details")).get("strike_price"))
                                   for row in raw) if s is not None]
            seen = next((p for p in (_num(_d(_d(row).get("underlying_asset")).get("price"))
                                     for row in raw) if p is not None), None)
            fix = "pass spot_for= so the page starts at the money"
            if seen is None or not strikes:
                raise ChainUnusable(
                    f"the chain came back as a full page of {len(raw)} {kind} contracts with no "
                    f"share price to tell whether it reached the money — {fix}")
            short = max(strikes) < seen if kind == "call" else min(strikes) > seen
            if short:
                edge = max(strikes) if kind == "call" else min(strikes)
                raise ChainUnusable(
                    f"the chain came back as a full page of {len(raw)} {kind} contracts that "
                    f"stops at the {edge:g} strike and never reaches the money (shares near "
                    f"{seen:g}, delayed) — {fix}")
        flat = []
        for row in raw:
            details = _d(_d(row).get("details"))
            flat.append({"strike": details.get("strike_price"),
                         "expiry": details.get("expiration_date"),
                         "type": details.get("contract_type"),
                         "delta": _d(row.get("greeks")).get("delta"),
                         "iv": row.get("implied_volatility"),
                         "price": _d(row.get("day")).get("close"),
                         "open_interest": row.get("open_interest")})
        return flat, len(raw) == _CHAIN_PAGE_LIMIT

    return chain_for
