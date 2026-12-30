"""Regime -> default strike/DTE/coverage recommender.

Maps the price-trend regime (and IV regime) onto the research framework's
default overwrite tactics (reference/FRAMEWORK.md §Strategy design / Regime
adaptation). Pure function, no I/O.

price_regime: "strong_uptrend" | "uptrend" | "sideways" | "downtrend"
iv_regime:    "low" | "normal" | "high"

Returns: {delta_range, dte_range, dte_target, coverage_range, note}
  delta_range/coverage_range are (low, high) tuples; delta_range is None when
  no new overwrite is recommended. dte_range is the allowed (min, max) band;
  dte_target is the single preferred DTE (30).
"""

# DTE (CL-6, WEAKENED): target 30, allowed 21-45. 45 is NOT a co-equal optimum
# (the "30-45 optimal" framing was index-derived and didn't replicate on semis);
# weeklies are a gamma-risk argument, not an income one. The earnings gate pre-empts
# the calendar trigger every cycle anyway.
_DTE_TARGET = 30  # FW-2.2 (CL-6): 30 is the mode, not 45
_DTE = (21, 45)  # FW-2.2: (min, max) allowed band around the 30-DTE target

# Delta bands (CL-1, CL-2, WEAKENED). The bands were practitioner heuristics, never
# quantitatively derived; v2 widens them +/-0.05 to drop false precision and tightens
# the strong-uptrend ceiling (overwriting a secular winner is a net drag in a taxable
# account). Bands intentionally overlap - delta is a continuum and the *regime* (the
# function's input) is the disambiguator, so there is no run-time ambiguity.
_BASE = {  # FW-2.1 regime table; strong_uptrend row = FW-2.4 (CL-1)
    "strong_uptrend": {
        "delta_range": (0.10, 0.15),
        "coverage_range": (0.25, 0.50),
        "note": "Strong uptrend - default is NO new write (capping a secular winner costs more in tax + forfeited upside than the premium); if writing at all, partial low-delta (<=0.15) only.",
    },
    "uptrend": {
        "delta_range": (0.18, 0.32),
        "coverage_range": (1.0, 1.0),
        "note": "Healthy uptrend - standard ~0.18-0.32 delta covered call / PMCC.",
    },
    "sideways": {
        "delta_range": (0.22, 0.37),
        "coverage_range": (1.0, 1.0),
        "note": "Sideways/choppy - best overwrite environment; full coverage acceptable.",
    },
    "downtrend": {
        "delta_range": None,
        "coverage_range": (0.0, 0.0),
        "note": "Downtrend - reduce/hedge long exposure first; defensive overwrite only on names you still want.",
    },
}


_IV_REGIMES = ("low", "normal", "high")


def recommend(price_regime, iv_regime):
    if price_regime not in _BASE:
        raise ValueError(f"unknown price_regime: {price_regime!r}")
    if iv_regime not in _IV_REGIMES:
        raise ValueError(f"unknown iv_regime: {iv_regime!r}")

    rec = {k: v for k, v in _BASE[price_regime].items()}
    rec["dte_range"] = _DTE
    rec["dte_target"] = _DTE_TARGET

    if price_regime == "downtrend":
        return rec  # no new income overwrite regardless of IV

    if iv_regime == "low":
        # FW-1.4 v2.10 (RESEARCH §4p): sizing hint, not a timing rule. The
        # coverage clamp is unchanged; only the wording moved.
        lo, hi = rec["coverage_range"]
        rec["coverage_range"] = (0.0, min(hi, 0.5))
        rec["note"] = (
            rec["note"]
            + " Low IV vs 12-month realized vol - size down / lighter delta; favor"
            " stock/LEAP for new exposure. A sizing input, NOT a no-write rule"
            " (RESEARCH 4p: no validated single-name timing rule either way)."
        )
    elif iv_regime == "high":
        # CL-7 (WEAKENED): high IV is NOT a reason to shrink size or force
        # partial-only (the VRP logic argues for more notional, and the size cut
        # belongs to the earnings gate). The part that transfers cleanly is the
        # geometry: lean to the LOWER-delta / WIDER-strike end of the band.
        rec["note"] = (
            rec["note"]
            + " High IV - premium is rich; keep size (do not clamp on IV alone) and"
            " lean to the lower-delta / wider-strike end of the band."
        )

    return rec
