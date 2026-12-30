"""Monthly scoreboard over the forecast ledger (audit 2026-11-24, phase 2).

The audit's finding was not that the advice is bad but that nobody could
tell: no record of what was forecast, so no way to check a stated 20% against
how often it happened, and no way to see whether a rejected trade would have
been fine. This module is the read side of the fix. It joins the three ledger
files and reports:

* calibration — stated chance of finishing in the money vs how often it did;
* type 1 errors — trades she took on the advice that finished in the money;
* type 2 errors — trades the checks rejected that would have kept their
  whole credit (measurable only because rejections are recorded and scored);
* the advisor's pick against a mechanical default with no judgement applied;
* the call overlay against simply holding the shares unwritten;
* hold / exit rulings against where the underlying went.

The discipline that matters most is honesty about sample size. At roughly
twenty trades a month most of these questions are NOT answerable yet, and a
confident-looking number from six trades is worse than no number. So every
figure carries its n, every section says whether it is decidable yet and how
far short it is, and the reliability table is withheld below n=50. Rows
on the same symbol and expiry are settled by one close, so calibration also
reports how many separate closes stand behind its n.

Pure reader: it never writes. Rows the scorer marked invalid (forecast not on
record before its outcome) enter no statistic. The output carries per-share
dollar figures — show it; never persist it outside `store/`.

"Decidable" means, per section:
  calibration            n >= 50 (enough to fill the reliability bands)
  type 1 / type 2 / rulings
                         an exact two-sided binomial test of the observed
                         count against the reference rate gives p < 0.05
  advisor vs mechanical  n >= ceil((2.8 * sd / delta)^2), delta = 0.25 *
                         |mean control result| — the pairs needed to detect a
                         25% difference at 5% significance and 80% power
                         (2.8 = 1.96 + 0.84)
  overlay vs no-write    the same formula with delta = |observed mean|
"""
import math
import sys
from datetime import date

import ledger
import usagelog

RELIABILITY_MIN_N = 50
BINS = ((0.0, 0.1), (0.1, 0.2), (0.2, 0.3), (0.3, 0.5), (0.5, 1.0))
ALPHA = 0.05
FORMULA = ("n_needed = ceil((2.8 * sd / delta)^2), "
           "delta = 0.25 * |mean control pnl_per_share|")
NOT_YET = "not decidable yet"


# ----------------------------------------------------------------- statistics

def _mean(xs):
    return sum(xs) / len(xs) if xs else None


def _sd(xs):
    """Sample standard deviation; None for fewer than two values."""
    if len(xs) < 2:
        return None
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def binomial_p_value(k, n, p):
    """Exact two-sided binomial test: the chance, if the true rate were `p`,
    of a count at least as improbable as `k` out of `n`."""
    if n <= 0:
        return 1.0
    pmf = [math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(n + 1)]
    return min(1.0, sum(x for x in pmf if x <= pmf[k] * (1 + 1e-9)))


def n_needed(sd, delta):
    """Paired sample size to detect a mean difference of `delta` given a
    spread of `sd`: ceil((2.8 * sd / delta)^2). None when undefined."""
    if sd is None or not delta:
        return None
    return math.ceil(round((2.8 * sd / abs(delta)) ** 2, 9))


def rate_verdict(k, n, reference):
    """Is an observed rate k/n distinguishable from its reference rate yet?"""
    if n == 0:
        return {"decidable": False,
                "decidable_note": f"n=0, nothing scored yet — {NOT_YET}"}
    if reference is None:
        return {"decidable": False, "decidable_note":
                f"n={n}; no stated odds to compare against — {NOT_YET}"}
    p = binomial_p_value(k, n, reference)
    if p < ALPHA:
        return {"decidable": True, "decidable_note":
                f"n={n}; a gap this size would turn up by chance less than "
                f"{ALPHA:.0%} of the time — decidable"}
    return {"decidable": False, "decidable_note":
            f"n={n}; a gap this size turns up by chance about {p:.0%} of "
            f"the time — {NOT_YET}"}


def _mean_verdict(n, mean, sd):
    """Is an average distinguishable from zero yet?"""
    if n == 0:
        return {"decidable": False,
                "decidable_note": f"n=0, nothing scored yet — {NOT_YET}"}
    if sd is None:
        return {"decidable": False, "decidable_note":
                f"n={n}; at least 2 are needed to measure the spread — {NOT_YET}"}
    need = n_needed(sd, mean)
    if need is None:
        return {"decidable": False, "decidable_note":
                f"n={n}; the average is zero so far — {NOT_YET}"}
    ok = n >= need
    return {"decidable": ok, "decidable_note":
            f"n={n} of ~{need} needed to tell this average from zero — "
            + ("decidable" if ok else NOT_YET)}


# ------------------------------------------------------------------- joining

def _window_date(value, field):
    if value is None:
        return None
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError:
        raise ValueError(f"{field}: must be a YYYY-MM-DD date (got {value!r})")


def _is_short_option(row):
    return (row is not None and row.get("side") == "short"
            and row.get("type") in ("call", "put"))


def _usable(outcome):
    return outcome is not None and "invalid" not in outcome


def _default_label(proposal):
    """The row the advisor recommended: the named default, or the only row."""
    if proposal.get("default_label") is not None:
        return proposal["default_label"]
    rows = proposal.get("rows") or []
    return rows[0].get("label") if len(rows) == 1 else None


def _row(proposal, label):
    for r in proposal.get("rows") or []:
        if r.get("label") == label:
            return r
    return None


# ------------------------------------------------------------------- sections

def _counts(proposals, latest):
    by_kind = dict.fromkeys(ledger.KINDS, 0)
    by_status = dict.fromkeys(ledger.STATUSES + ("unresolved",), 0)
    for p in proposals:
        if p.get("kind") in by_kind:
            by_kind[p["kind"]] += 1
        r = latest.get(p.get("proposal_id"))
        status = r.get("status") if r else "unresolved"
        if status in by_status:
            by_status[status] += 1
    return {"total": len(proposals), "by_kind": by_kind, "by_status": by_status}


def _calibration(scored):
    """`scored` is [(stated P(ITM), finished in the money, (symbol, date))].

    `n_events` counts distinct (symbol, outcome date): rows that share one
    are settled by the same close, so n overstates the independent evidence.
    """
    pairs = [(p, y) for p, y, _ in scored]
    n = len(pairs)
    out = {"n": n, "n_events": len({e for _, _, e in scored}),
           "mean_p_itm": None, "realized_itm_rate": None,
           "brier": None, "base_brier": None, "brier_skill": None,
           "reliability": None,
           "reliability_note": f"n={n} of {RELIABILITY_MIN_N} needed",
           "decidable": False,
           "decidable_note": f"n={n} of {RELIABILITY_MIN_N} needed for a "
                             f"band-by-band check — {NOT_YET}"}
    if n == 0:
        return out
    rate = _mean([1.0 if y else 0.0 for _, y in pairs])
    out["mean_p_itm"] = _mean([p for p, _ in pairs])
    out["realized_itm_rate"] = rate
    out["brier"] = _mean([(p - (1.0 if y else 0.0)) ** 2 for p, y in pairs])
    # the score of forecasting the realized rate every single time
    out["base_brier"] = _mean([(rate - (1.0 if y else 0.0)) ** 2
                               for _, y in pairs])
    if out["base_brier"] > 0:
        out["brier_skill"] = 1 - out["brier"] / out["base_brier"]
    if n >= RELIABILITY_MIN_N:
        bins = []
        for lo, hi in BINS:
            inside = [(p, y) for p, y in pairs
                      if lo <= p < hi or (hi == 1.0 and p == 1.0)]
            bins.append({
                "lo": lo, "hi": hi, "n": len(inside),
                "mean_p_itm": _mean([p for p, _ in inside]),
                "realized_itm_rate": _mean([1.0 if y else 0.0
                                            for _, y in inside])})
        out.update(reliability=bins, reliability_note=None, decidable=True,
                   decidable_note=f"n={n}, enough for a band-by-band check "
                                  "— decidable")
    return out


def _error_rate(hits, stated, invert):
    """Share of `hits` that are True, beside the rate the stated odds imply."""
    n, k = len(hits), sum(1 for h in hits if h)
    stated_mean = _mean(stated)
    reference = None
    if stated_mean is not None:
        reference = 1 - stated_mean if invert else stated_mean
    out = {"n": n, "rate": k / n if n else None,
           "reference_rate": reference, "reference_n": len(stated)}
    out.update(rate_verdict(k, n, reference))
    return out


def _advisor_vs_mechanical(pairs):
    """`pairs` is [(advisor result, mechanical-control result)] per share."""
    n = len(pairs)
    diffs = [a - c for a, c in pairs]
    mean_control = _mean([c for _, c in pairs])
    sd = _sd(diffs)
    delta = None if mean_control is None else 0.25 * abs(mean_control)
    need = n_needed(sd, delta)
    if n == 0:
        note = f"n=0, no scored pairs yet — {NOT_YET}"
    elif sd is None:
        note = f"n={n}; at least 2 pairs are needed to measure the spread — {NOT_YET}"
    elif need is None:
        note = (f"n={n}; the mechanical default averaged zero, so a 25% "
                f"difference is undefined — {NOT_YET}")
    else:
        note = (f"n={n} of ~{need} needed to detect a 25% difference — "
                + ("decidable" if n >= need else NOT_YET))
    return {"n": n, "mean_diff": _mean(diffs), "sd_diff": sd,
            "mean_control_pnl": mean_control, "delta": delta,
            "n_needed": need, "formula": FORMULA,
            "decidable": need is not None and n >= need,
            "decidable_note": note}


def _overlay(values):
    n = len(values)
    mean = _mean(values)
    out = {"n": n, "sum": sum(values) if values else None, "mean": mean,
           "share_negative": (sum(1 for v in values if v < 0) / n) if n else None}
    out.update(_mean_verdict(n, mean, _sd(values)))
    return out


def _rulings(helped):
    n, k = len(helped), sum(1 for h in helped if h)
    out = {"n": n, "share_helped": k / n if n else None}
    out.update(rate_verdict(k, n, 0.5))          # the reference is a coin flip
    return out


def build(store_dir, since=None, until=None):
    """The whole scoreboard as a dict. `since` / `until` (inclusive,
    YYYY-MM-DD) select proposals by the day they were recorded."""
    since, until = _window_date(since, "since"), _window_date(until, "until")
    proposals = []
    for p in ledger.read_proposals(store_dir):
        made = str(p.get("made_at", ""))[:10]
        if (since is None or made >= since) and (until is None or made <= until):
            proposals.append(p)
    latest = ledger.latest_resolutions(store_dir)
    outcomes = {}
    for o in ledger.read_outcomes(store_dir):
        outcomes.setdefault((o.get("proposal_id"), o.get("label")), o)

    calibration, type1, type1_p, type2, type2_p = [], [], [], [], []
    pairs, overlay, helped = [], [], []
    invalid = unscorable = 0
    for p in proposals:
        pid, kind = p.get("proposal_id"), p.get("kind")
        mine = [o for (opid, _), o in outcomes.items() if opid == pid]
        invalid += sum(1 for o in mine if "invalid" in o)
        unscorable += sum(1 for o in mine if "unscorable" in o)

        if kind == "ruling":
            for row in p.get("rows") or []:
                o = outcomes.get((pid, row.get("label")))
                if _usable(o) and o.get("ruling_helped") is not None:
                    helped.append(o["ruling_helped"])
            continue

        for row in p.get("rows") or []:
            o = outcomes.get((pid, row.get("label")))
            if not (_is_short_option(row) and _usable(o)
                    and o.get("itm") is not None):
                continue
            if row.get("p_itm") is not None:
                calibration.append((row["p_itm"], o["itm"],
                                    (p.get("symbol"), o.get("outcome_date"))))
            if kind == "gate_reject":
                type2.append(not o["itm"])
                if row.get("p_itm") is not None:
                    type2_p.append(row["p_itm"])

        res = latest.get(pid)
        if res and res.get("status") == "followed":
            row = _row(p, res.get("label"))
            o = outcomes.get((pid, res.get("label")))
            if _is_short_option(row) and _usable(o) and o.get("itm") is not None:
                type1.append(o["itm"])
                if row.get("p_itm") is not None:
                    type1_p.append(row["p_itm"])
                if row.get("type") == "call" and o.get("vs_no_write") is not None:
                    overlay.append(o["vs_no_write"])

        if kind == "proposal":
            adv = outcomes.get((pid, _default_label(p)))
            ctl = outcomes.get((pid, ledger.MECHANICAL_LABEL))
            if (_usable(adv) and _usable(ctl)
                    and adv.get("pnl_per_share") is not None
                    and ctl.get("pnl_per_share") is not None):
                pairs.append((adv["pnl_per_share"], ctl["pnl_per_share"]))

    return {
        "window": {"since": since, "until": until},
        "counts": _counts(proposals, latest),
        "calibration": _calibration(calibration),
        "type1": _error_rate(type1, type1_p, invert=False),
        "type2": _error_rate(type2, type2_p, invert=True),
        "advisor_vs_mechanical": _advisor_vs_mechanical(pairs),
        "overlay_vs_no_write": _overlay(overlay),
        "rulings": _rulings(helped),
        "integrity": {"chain_problems": ledger.verify_chain(store_dir),
                      "invalid": invalid, "unscorable": unscorable},
    }


# ----------------------------------------------------------------------- text

def _pct(x):
    return f"{x:.0%}"


def _money(x):
    return f"{x:+.2f}"


def _plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def format_text(board):
    """The scoreboard in plain language: every figure with its n, every
    section ending with whether it can be decided yet. About 20 lines."""
    c = board["counts"]
    if c["total"] == 0:
        return ("Advice scoreboard: nothing has been recorded yet, so there "
                "is nothing to score.")
    k, s, w = c["by_kind"], c["by_status"], board["window"]
    span = ""
    if w["since"] or w["until"]:
        span = f" (recorded {w['since'] or 'start'} to {w['until'] or 'now'})"
    lines = [
        f"Advice scoreboard{span} — {c['total']} on record: "
        f"{_plural(k['proposal'], 'proposal')}, "
        f"{_plural(k['ruling'], 'hold/exit ruling')}, "
        f"{k['gate_reject']} rejected by the checks, "
        f"{k['search_candidate']} passed over in a search.",
        f"What she did: {s['followed']} followed, {s['modified']} modified, "
        f"{s['declined']} declined, {s['overridden']} overridden, "
        f"{s['expired_unacted']} lapsed unacted, {s['unresolved']} not yet "
        "answered.",
    ]

    cal = board["calibration"]
    if cal["n"] == 0:
        lines.append(f"Stated odds vs what happened: {cal['decidable_note']}.")
    else:
        lines.append(
            "Stated odds vs what happened: the stated chance of finishing in "
            f"the money averaged {_pct(cal['mean_p_itm'])}, and "
            f"{_pct(cal['realized_itm_rate'])} actually did (n={cal['n']} "
            f"rows settled by {cal['n_events']} separate "
            f"{'close' if cal['n_events'] == 1 else 'closes'}).")
        lines.append(
            f"  Forecast error {cal['brier']:.3f} against "
            f"{cal['base_brier']:.3f} for quoting the average every time "
            f"(lower is better, n={cal['n']}).")
        if cal["reliability"]:
            bands = []
            for b in cal["reliability"]:
                band = f"{b['lo'] * 100:.0f}-{b['hi'] * 100:.0f}%"
                if b["n"]:
                    bands.append(f"{band}: {_pct(b['mean_p_itm'])} stated, "
                                 f"{_pct(b['realized_itm_rate'])} happened "
                                 f"(n={b['n']})")
                else:
                    bands.append(f"{band}: none (n=0)")
            lines.append("  By band of stated odds — " + "; ".join(bands) + ".")
        lines.append(f"  Decidable: {cal['decidable_note']}.")

    def rate_section(title, sec, against):
        if sec["n"] == 0:
            lines.append(f"{title}: {sec['decidable_note']}.")
            return
        ref = (f", against {_pct(sec['reference_rate'])} {against} "
               f"(n={sec['reference_n']})"
               if sec["reference_rate"] is not None else "")
        lines.append(f"{title}: {_pct(sec['rate'])} (n={sec['n']}){ref}.")
        lines.append(f"  Decidable: {sec['decidable_note']}.")

    rate_section("Trades she took that finished in the money", board["type1"],
                 "expected from the stated odds")
    rate_section("Rejected trades that would have kept their full credit",
                 board["type2"], "expected from the stated odds")

    avm = board["advisor_vs_mechanical"]
    if avm["n"] == 0:
        lines.append("Advisor's pick vs the mechanical default: "
                     f"{avm['decidable_note']}.")
    else:
        spread = ("spread not measurable" if avm["sd_diff"] is None
                  else f"spread {avm['sd_diff']:.2f}")
        lines.append(
            "Advisor's pick vs the mechanical default: "
            f"{_money(avm['mean_diff'])} per share on average, {spread} "
            f"(n={avm['n']} pairs).")
        lines.append(
            f"  Decidable: {avm['decidable_note']} [needed = ceil((2.8 x "
            "spread / gap)^2), gap = 0.25 x the default's average result].")

    ov = board["overlay_vs_no_write"]
    if ov["n"] == 0:
        lines.append("Writing the call vs leaving the shares unwritten: "
                     f"{ov['decidable_note']}.")
    else:
        lines.append(
            "Writing the call vs leaving the shares unwritten: "
            f"{_money(ov['sum'])} per share in total, {_money(ov['mean'])} on "
            f"average; {_pct(ov['share_negative'])} cost more than they "
            f"earned (n={ov['n']} followed calls).")
        lines.append(f"  Decidable: {ov['decidable_note']}.")

    ru = board["rulings"]
    if ru["n"] == 0:
        lines.append("Hold/exit rulings that pointed the right way: "
                     f"{ru['decidable_note']}.")
    else:
        lines.append(
            "Hold/exit rulings that pointed the right way: "
            f"{_pct(ru['share_helped'])} (n={ru['n']}), against 50% for a "
            "coin flip.")
        lines.append(f"  Decidable: {ru['decidable_note']}.")

    integ = board["integrity"]
    problems = integ["chain_problems"]
    if problems:
        first = problems[0]
        where = str(first.get("file", "")).split(".")[0]
        state = (f"{_plural(len(problems), 'problem')} — saved records were "
                 f"altered or are incomplete (first: {where} file, line "
                 f"{first.get('line')}); treat the figures above as suspect")
    else:
        state = "saved records intact"
    lines.append(
        f"Record check: {state}; {integ['invalid']} recorded too late to "
        f"count; {integ['unscorable']} without a credit or usable price.")
    return "\n".join(lines)


if __name__ == "__main__":
    _store = sys.argv[1] if len(sys.argv) > 1 else "store"
    print(format_text(build(_store)))
    usagelog.engine_event("other", "scoreboard", script="scoreboard", store_dir=_store)
