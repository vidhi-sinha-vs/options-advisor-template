"""Outcome scorer for the forecast ledger (audit 2026-11-24, phase 2).

A forecast graded by the hand that wrote it, at the moment it is remembered,
is not graded. So scoring is a separate module with a separate file: it reads
the frozen proposals, is handed completed daily closes by its caller, and
appends what actually happened to `<store_dir>/ledger/outcomes.jsonl`. It
never writes to the proposals or resolutions files.

What makes the result trustworthy:

* **Scored once.** A row already in the outcomes file for a given
  (proposal, row label) is never recomputed, whatever a later close says.
* **Frozen or it does not count.** A row is scored only when the proposal was
  recorded on a date strictly BEFORE the outcome date. Otherwise the outcome
  is written as `invalid` with no result attached, so the scoreboard can
  count it but no statistic can use it. Dates are compared in UTC, which is
  never behind the US market date — so the check can wrongly exclude a
  forecast made late the evening before, and can never wrongly admit one.
* **Rejections are scored too.** Gate rejections and passed-over search
  candidates get the same arithmetic as proposals, as does the mechanical
  control row. Without that, a wrong "no" is invisible.
* **No invented numbers.** A row with no credit gets its in-the-money result
  and a blank P&L marked `unscorable`. A close the caller does not have yet
  means no row yet; `pending` lists what is overdue.

Expiry value only: results are the option's intrinsic value at the expiry
close against the credit stated on the row. Early closes, rolls and actual
fills are not modelled here — the resolutions file records what she did.

`close_on(symbol, date_iso)` must return the COMPLETED daily close of the
underlying on that date, or None (unknown, holiday, session still open).
`today` is injected; there is no hidden clock. Weekdays stand in for sessions:
exchange holidays are not known here, so a review date that lands on one
stays pending rather than being guessed around.
"""
import math
from datetime import date, timedelta

import ledger

NOT_FROZEN = "forecast not frozen before outcome"
NO_CREDIT = "no credit on the row"
OPTION_REF = ("ref_price is an option price; only underlying closes are "
              "available to score against")


def _day(value, field):
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ValueError(f"{field}: must be a YYYY-MM-DD date (got {value!r})")


def add_sessions(day_iso, n):
    """The date `n` weekdays after `day_iso` (holidays are not modelled)."""
    d = _day(day_iso, "day_iso")
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d.isoformat()


def _next_weekday(day_iso):
    d = _day(day_iso, "review_date")
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d.isoformat()


def _targets(proposal, horizon_sessions):
    """Every (label, row, outcome_date, is_control) this proposal owes."""
    made = str(proposal.get("made_at", ""))[:10]
    rows = proposal.get("rows") or []
    if proposal.get("kind") == "ruling":
        for row in rows:
            when = (_next_weekday(row["review_date"]) if row.get("review_date")
                    else add_sessions(made, horizon_sessions))
            yield row.get("label"), row, when, False
        return
    for row in rows:
        if row.get("type") in ("call", "put") and row.get("expiry"):
            yield row.get("label"), row, row["expiry"], False
    mech = (proposal.get("controls") or {}).get("mechanical")
    if mech and mech.get("type") in ("call", "put") and mech.get("expiry"):
        yield ledger.MECHANICAL_LABEL, mech, mech["expiry"], True


def _due(store_dir, today, horizon_sessions):
    """Rows whose outcome date has arrived and that have no outcome yet."""
    today = _day(today, "today").isoformat()
    done = {(o.get("proposal_id"), o.get("label"))
            for o in ledger.read_outcomes(store_dir)}
    for p in ledger.read_proposals(store_dir):
        for label, row, when, control in _targets(p, horizon_sessions):
            if (p.get("proposal_id"), label) in done or when > today:
                continue
            yield p, label, row, when, control


def _base(p, label, when, today, control):
    out = {"proposal_id": p.get("proposal_id"), "label": label,
           "kind": p.get("kind"), "symbol": p.get("symbol"),
           "outcome_date": when, "scored_on": today}
    if control:
        out["control"] = True
    return out


def score_option(row, s_t):
    """Expiry arithmetic for one option row against the underlying close.

    Short: credit kept minus what the option is worth at expiry.
    Long: what it is worth minus the debit paid (`credit_est` holds the debit).
    `vs_no_write` (short calls only) is the overlay's result against holding
    the shares unwritten: negative means the cap cost more than the rent.
    """
    strike, credit = row["strike"], row.get("credit_est")
    is_call, short = row["type"] == "call", row["side"] == "short"
    intrinsic = max(0.0, s_t - strike) if is_call else max(0.0, strike - s_t)
    itm = s_t > strike if is_call else s_t < strike
    out = {"type": row["type"], "side": row["side"], "strike": strike,
           "S_T": s_t, "itm": itm, "assigned": short and itm,
           "pnl_per_share": None, "vs_no_write": None}
    if credit is None:
        out["unscorable"] = NO_CREDIT
        return out
    out["pnl_per_share"] = credit - intrinsic if short else intrinsic - credit
    if short and is_call:
        out["vs_no_write"] = credit - max(0.0, s_t - strike)
    return out


def score_ruling(row, close):
    """Did the underlying move the way the ruling needed, by the review date?

    hold / roll were right if it did not fall; exit / close if it did.
    """
    out = {"ref_price": row["ref_price"], "close": close,
           "move_pct": None, "ruling_helped": None}
    if row.get("ref_kind") == "option":
        out["unscorable"] = OPTION_REF
        return out
    move = close / row["ref_price"] - 1
    out["move_pct"] = move
    out["ruling_helped"] = (move >= 0 if row["label"] in ("hold", "roll")
                            else move < 0)
    return out


def _close(close_on, symbol, when):
    """Ask the caller for a close; None passes through, junk is refused."""
    close = close_on(symbol, when)
    if close is None:
        return None
    if (isinstance(close, bool) or not isinstance(close, (int, float))
            or not math.isfinite(close) or close <= 0):
        raise ValueError(f"close_on({symbol!r}, {when!r}) must return a "
                         f"positive price or None (got {close!r})")
    return close


def score(store_dir, close_on, today, horizon_sessions=21):
    """Append an outcome for every due, unscored row; return the new rows.

    Idempotent: a second call with nothing newly due returns [] and leaves
    the outcomes file byte-for-byte unchanged.
    """
    today_iso = _day(today, "today").isoformat()
    new = []
    for p, label, row, when, control in list(
            _due(store_dir, today_iso, horizon_sessions)):
        out = _base(p, label, when, today_iso, control)
        if not str(p.get("made_at", ""))[:10] < when:
            out["invalid"] = NOT_FROZEN
        elif p.get("kind") == "ruling" and row.get("ref_kind") == "option":
            out.update(score_ruling(row, None))   # no close could score it
        else:
            close = _close(close_on, p.get("symbol"), when)
            if close is None:
                continue                      # not known yet — retry next run
            if p.get("kind") == "ruling":
                out.update(score_ruling(row, close))
            else:
                out.update(score_option(row, close))
        new.append(ledger.append(store_dir, ledger.OUTCOMES, out))
    return new


def pending(store_dir, today, horizon_sessions=21):
    """Rows past their outcome date that still have no outcome — the closes
    the caller has yet to supply. Read-only."""
    return [{"proposal_id": p.get("proposal_id"), "label": label,
             "kind": p.get("kind"), "symbol": p.get("symbol"),
             "outcome_date": when}
            for p, label, row, when, control in _due(store_dir, today,
                                                     horizon_sessions)]
