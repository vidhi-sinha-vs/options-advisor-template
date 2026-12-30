"""Income-candidate screener (Workflow 6 — Discover). FRAMEWORK.md §7, RESEARCH.md §4g.

A funnel in front of the advise workflow, never a parallel advice path (FW-7.1):
`screen` is a pure function over market-context dicts (the shape
`marketdata.build_market_context` returns) that hard-filters and then orders the
survivors by the cross-sectional IV minus 12-MONTH realized-vol spread,
descending (FW-7.2, SCR-1/SCR-2; window per RESEARCH §4p VRP-T1/T2 — the
Goyal–Saretto construction, FRAMEWORK v2.11). The 30-day spread stays on every
entry as a labeled recent-quiet readout (`vrp_spread`); the sort key is
`vrp_spread_12m`, and a context with no 12-month figure is excluded with the
reason stated — never silently ordered on the 30-day number. Ordering only —
every profitability magnitude was killed in verification, so no expected-edge
claim attaches to a rank. Every entry carries an explicit
`event window: UNCONFIRMED` flag; the scan never pre-clears the FW-1.2 gate.
Since B-020 (FW-7.11, G-016 wiring) `run_scan` machine-reads the
`earnings-calendar` memory fact and replaces that blanket flag with a DATED,
provenance-carrying one wherever the calendar knows the name — only a CONFIRMED
date may ever read as outside the window; an estimate never clears FW-1.2.
Since G-028 (FW-7.12) a ranked/overwrite entry whose CONFIRMED print sits inside
the trailing RV window also carries a jump-adjusted readout (`rv_ex_print` /
`vrp_spread_ex_print`) beside the raw numbers — readout only on the 30-day
column, both always shown; the RAW 12-month spread sets every ordering.
Since G-030 (FW-7.13) `run_scan` also returns a `recovery_watch` block: the
`recovery-watch` memory fact (HER roster of names with a pass|marginal
fundamentals verdict on file, waiting out price/vol blockers) joined to
signals the scan already computes — a fired trigger yields a RE-GATE ON
MERITS prompt, never an entry.
Since G-029 (FW-7.14) `run_scan` also returns a `news_lens` block: an
unusual-news readout over HELD names (one news call per open position's
underlier, deduped by article id, deterministic unusual-filter). Readout
only — risk posture and context, never directional timing (RESEARCH §4i);
it never feeds gates, sizing, or ranking.

Three lenses over one scan: `ranked` (sell-side income), `leap_lens` (buy-side
LEAP entry, FW-7.7 — `run_scan` additionally attaches a contract-level B-005
extrinsic ESTIMATE from real chains, finder-only), and `csp_lens` (acquisition
CSP, FW-7.8 — "which names could I be paid to buy", parameterized by the user's
csp-lens-params memory fact and computed by `run_scan`).

`run_scan` additionally returns a `crash_speed` readout (FW-7.9, B-017) over ALL
fetched contexts: every ranked entry carries `return_20d` and a `crash_speed`
boolean, and the block lists the names below the FW-1.5/CL-10 decline-speed line.
No new rule and no new constant — the threshold is imported from `filter`; this
only makes an existing gate reachable at scan time, after 9 of 28 ranked names in
one scan turned out to be below the line while every one was labelled `sideways`.

`run_scan` also returns an `overwrite_lens` (FW-7.10, B-018): the same scan read
against the book ALREADY HELD, since the other three lenses all answer questions
about new capital or a new position. It joins held long deltas to the contexts,
nets out contracts already written, and maps a posture straight from FW-1.5 — plus
the ATM-IV window caveat that matters most: `build_market_context` samples IV off
the expiry nearest 30 days in a 14-50 day window (25-50 in the earlier sampling), a
window that can CONTAIN an earnings print while the expiry actually
sold sits outside it. The downtrend posture agrees with the gate
(a slow decline with high IV reads `defensive_partial`), and `blocked`
/ `defensive_partial` entries carry a flat-price `regate_path` readout.

Since B-034 (FW-7.16, RESEARCH §4s) `run_scan` also returns a `spread_lens`: an
index-ETF iron condor / vertical credit-spread VIEW over the user's `index_etfs`
plus the `csp_lens` names already marked `spreads_only` / `cap_blocked`. It emits
STRUCTURE + strikes + DTE on Cboe CNDR's constants only (0.20Δ short, 0.05Δ wings,
expiry closest to 30 DTE, hold to expiry — the only backed ones), a credit that is
a BSM ESTIMATE at each contract's own IV and never a quote, max loss vs HER
`max_loss_usd` shown with the arithmetic (never re-searched), and single-name
entries labelled extrapolation. Finds only — every pursued structure runs the full
Workflow 2 gates.
"""
import json
import math
import os
import re
from datetime import date, datetime, timedelta, timezone

import usagelog
from datastore import is_open, option_side, signed_contracts  # B-019 canonical long/short
# FW-7.10 amendment: the account whitelist is datastore's (the
# F-B4 widening) — a second copy here could drift from the store it gates.
from datastore import _SNAPSHOT_BROKERS
from optmath import price as _bsm_price

_STALE_AFTER_DAYS = 0  # FW-7.6 operational freshness default (RESEARCH.md §5c): stale unless scanned TODAY — not a strategy constant

_LEAP_VOL_EXTRINSIC_MAX_PCT = 12.0  # B-005 owner parameter (supersedes an earlier raw-15% choice, a zero-rate-era convention that passed zero candidates at 2026 rates): target-contract VOL-ONLY extrinsic — premium − intrinsic − K(1−e^(−rT)) rate carry — ≤ 12% of premium. Source of truth reference/RISK-LEVELS.md; change path = her word + doc sync. Deliberately NOT a memory fact: the value already lives in tracked docs and holds no private data
_LEAP_DELTA_BAND = (0.75, 0.85)  # core-LEAP-sleeve entry band (RISK-LEVELS.md checklist; FW-7.7 routes lens names through it)
_LEAP_DELTA_EXTENSION = 0.90  # conditional SEARCH extension bound (owner parameter, raised from an earlier 0.87; RESEARCH.md §4o, wf_7442203f-280): consulted ONLY when no 0.75–0.85Δ strike passes the ≤12% vol-only gate, and the LOWEST vol-extrinsic passer wins so shallower depths are preferred whenever they clear. Backing — practitioner delta conventions span 0.70–1.00 (endpoint conventions 3-0 each); §4o's measured case ran 14–36% vol-only across the band at IV ~51–55 while ≤12% was reachable at 0.86–0.87Δ. The primary band is UNCHANGED; extended results are labeled, never silently mixed. Known adjacency: 0.90 is also the FW-5.7 harvest-conversation threshold (RISK-LEVELS.md carries the note). Source of truth RISK-LEVELS.md
_LEAP_EXTENSION_NOTE = (
    "extended-band result (0.85–0.90Δ conditional fallback — owner parameter, "
    "RESEARCH.md §4o): no 0.75–0.85Δ strike passed the ≤12% "
    "vol-only gate, so the strike SEARCH extended to 0.90Δ. Sanctioned "
    "conditional extension, never the default; the primary band is unchanged. "
    "CAVEAT (§4o open question 2): the deeper strike trades leverage for "
    "lower extrinsic — whether reduced leverage at extended depths still beats staged "
    "shares is an OPEN question (owner call + modeling), not settled evidence.")

_EVENT_FLAG = ("event window: UNCONFIRMED — confirm earnings/peer events before "
               "any trade (FW-1.2); the scan never pre-clears the event gate")

_NOTES = ("Ranked by cross-sectional IV minus 12-MONTH realized-vol spread "
          "(vrp_spread_12m), descending (FW-7.2; Goyal–Saretto construction, "
          "RESEARCH §4p) — an ORDERING signal with no expected-edge claim; the "
          "30-day spread (vrp_spread) is a recent-quiet readout beside it, never "
          "the ordering input. Within-universe "
          "discrimination is untested (top-vs-bottom is meaningful, adjacent "
          "ranks are not). Candidates only: every pursued name runs the full "
          "FW-§1 gates. Directional richness (steep put skew, put-IV "
          "run-ups) is a red flag, never attractiveness (FW-7.4). Low-IV "
          "names are additionally surfaced under leap_lens (FW-7.7); own-worthy "
          "acquisition candidates under csp_lens (FW-7.8, run_scan only).")

_LEAP_FLAG = ("cheap-vol lens (FW-7.7): IV below realized — thin premium for "
              "selling, but a potential core-LEAP entry candidate. Route through "
              "the RISK-LEVELS.md core-LEAP checklist: value screen, support, "
              "written invalidation, IVP soft preference <~40-45 "
              "(author-synthesized). Convention, not evidence (RESEARCH 4j)")

_TECH_PARAMS_FACT = "technical-lens-params"  # user memory fact: rsi_floor / golden_cross_lens / death_cross_lens / cross_lookback_sessions
_TECH_NOTES = (
    "Technical lenses (B-016 — owner parameters, from the "
    "technical-lens-params memory fact). THREE SEPARATE lenses, never ANDed: "
    "rsi_lens (names under your RSI floor), recovery_lens (50/200 GOLDEN cross), "
    "drawdown_lens (50/200 DEATH cross). The split is deliberate — ANDing "
    "RSI with the cross flagged 49% of the measured universe read as a state, or "
    "fired twice a year read as an event. "
    "NO EXPECTED-EDGE CLAIM attaches to any of these: RESEARCH.md HLD-1 is "
    "directly negative on moving-average rules (Fang/Jacobsen/Qin found no "
    "out-of-sample predictability), and no RESEARCH claim supports ANY RSI level "
    "— the floor is an owner parameter, never a backtested number. "
    "READ THE BREADTH FIRST: on a broad risk-off day these fire across most of "
    "the universe and carry no name-level information (measured on one such day: "
    "the 20d-SMA flag hit 23 of 27 names). Unlike `ranked`, these lenses run over "
    "ALL fetched names including hard-filter exclusions — a downtrending or "
    "illiquid name is precisely what a drawdown lens exists to surface.")

_CSP_PARAMS_FACT = "csp-lens-params"  # user memory fact: own_worthy / cap_usd / iv_ceiling_pct

_EARNINGS_FACT = "earnings-calendar"  # user memory fact: TICKER: YYYY-MM-DD, confirmed|estimated[, source]
_EVENT_STATUSES = ("confirmed", "estimated")

# FW-7.9 imports the line rather than restating it: filter._CRASH_SPEED_20D is the
# single source of truth for CL-10/FW-1.5. A second copy here would be a NEW
# strategy constant that could drift out of step with the gate it mirrors.
# Same posture for the FW-1.2 event window (B-020): _EVENT_WINDOW_DAYS lives in
# filter, imported here, never re-declared.
from filter import _CRASH_SPEED_20D, _EVENT_WINDOW_DAYS  # noqa: E402  (module `filter`, not the builtin)
# The gate's own slow-decline clamps, imported for the overwrite lens's
# downtrend reason string — named, never restated.
from filter import _DOWNTREND_PARTIAL_COVERAGE_MAX, _DOWNTREND_PARTIAL_DELTA_MAX  # noqa: E402

_CRASH_FLAG = (
    f"crash speed: 20-day return below the {_CRASH_SPEED_20D:.0%} decline-speed line "
    "(FW-1.5/CL-10) — REGARDLESS of the price-regime label, which reads `sideways` "
    "until spot < SMA50 AND SMA50 < SMA200 and so lags a fast first break. Kept in "
    "the ranking deliberately (house rule): the FW-1.5 action is "
    "structure-aware — new capital (CSP) is a hard reject, a covered call on stock "
    "ALREADY HELD is clamped to a defensive partial-only write when VRP is positive")

_CRASH_NOTES = (
    "Decline-speed readout (FW-7.9, B-017 — makes the existing FW-1.5/CL-10 gate "
    f"reachable at scan time; threshold {_CRASH_SPEED_20D:.0%} over 20 sessions, "
    "imported from filter, NOT redefined here). Runs over ALL fetched contexts "
    "including hard-filter exclusions — a downtrending or illiquid name is exactly "
    "what a decline readout exists to surface. NO EXPECTED-EDGE CLAIM and NOT a "
    "rank input: this reports a measured return, never a verdict. The action it "
    "implies is STRUCTURE-AWARE (FW-1.5): a structure committing NEW capital (CSP, "
    "LEAP) is a hard reject, while a covered call on stock ALREADY HELD is clamped "
    "to a defensive partial-only write when VRP is positive. Missing return_20d is "
    "NOT a crash — such names are listed under `unevaluated`, never counted either "
    "way. READ THE BREADTH FIRST: in a broad drawdown this fires across most of the "
    "universe and carries no name-level information (measured on one such day: 9 "
    "of 28 ranked names, every one labelled `sideways`).")

_EXPECTED_MOVE_DAYS = 30  # FW-7.8 stated horizon for the underwritten-gap line (presentation, not a strategy constant)

_CSP_NOTES = ("Acquisition CSP lens (FW-7.8): own-worthy names the scan says "
              "could pay you to buy them. Candidates only — ordering reuses the "
              "FW-7.2 rank, IV minus 12-month RV (vrp_spread_12m; the 30-day "
              "spread is a recent-quiet readout; ordering only, no expected-edge "
              "claim) and "
              "every pursued name still runs the full FW-§1 gates (for CSPs the "
              "operative test is FW-1.6 assignment-acceptable, CL-14). Cap and "
              "IV-ceiling misses are shown with markers, never silently hidden; "
              "all three parameters are the user's recorded decisions "
              "(csp-lens-params memory fact), never hardcoded.")

# FW-7.16 (B-034, closes the G-027 recurrence): the ONLY condor constants with
# benchmark backing — RESEARCH §4s ST-1 (3-0, high; Cboe CNDR methodology):
# sell the monthly ~0.20Δ OTM put and call, buy ~0.05Δ protective wings, a
# ~30-DTE cycle, held to expiration with no adjustments. Index-level and gross
# of costs (ST-3); single-name use is EXTRAPOLATION (§4s caveats). A 16Δ short,
# a 45-DTE entry or an IV-rank entry gate would be author-guessed (ST-1) and is
# deliberately absent. The per-trade cap is HER parameter (spread-lens-params).
_CNDR_SHORT_DELTA = 0.20   # §4s ST-1: short strike = listed contract with |delta| closest to 0.20
_CNDR_WING_DELTA = 0.05    # §4s ST-1: protective wing = listed contract with |delta| closest to 0.05
_CNDR_DTE_TARGET = 30      # §4s ST-1: monthly cycle — the listed expiry with calendar DTE closest to 30
_SPREAD_PARAMS_FACT = "spread-lens-params"  # user memory fact: index_etfs / max_loss_usd
_SPREAD_ESTIMATE_BASIS = ("bsm_at_contract_iv — NOT a quote; this plan has no "
                          "bid/ask (§4s ST-4/ST-11); final check at her platform "
                          "quote")
_SPREAD_RATE_NOTE = ("risk-free rate unavailable — no authored default (B-005 "
                     "convention): strikes, deltas and widths are emitted; "
                     "credit_est / max_loss_usd / cap_blocked / prob_itm read "
                     "None until leap_r is passed at scan time")
_SPREAD_DIRECTIONAL_NOTE = ("a single vertical is a directional half of the "
                            "condor; §4s has no direct evidence for it")
_SPREAD_MANAGEMENT = {
    "backed": "hold to expiration, no adjustment (CNDR, §4s ST-1)",
    "house_convention": ("RISK-LEVELS: exit at 50–60% of credit / cut when the "
                         "short strike is touched — owner rule, NOT "
                         "evidence-backed (§4s ST-10)"),
}
_SPREAD_BASIS_NOTE = ("every surviving §4s figure is SPX/QQQ-level; single-name "
                      "use is extrapolation (RESEARCH §4s caveats)")
# Cap-fitted wing (FW-7.16 v2.13): an OWNER SIZING variant shown
# BESIDE the CNDR pick — the 0.20Δ short held fixed, the protective long sized
# to her RISK-LEVELS Level-3 max_loss_usd (the csp_lens cap_usd precedent). No
# constant of its own: the only number it reads is her cap.
_SPREAD_CAP_FIT_BASIS = "cap_fitted_sizing"
_SPREAD_CAP_FIT_NOTE = (
    "protective wing sized to her RISK-LEVELS Level-3 max-loss rule "
    "(max_loss_usd) with the CNDR 0.20Δ short strike held fixed — an OWNER "
    "sizing rule, NOT evidence (§4s has no cap-fitted or narrow-wing result); a "
    "narrower wing collects less credit and leaves everything beyond the long "
    "strike uncovered by construction (§4s ST-5: the floor never removes the "
    "tail)")
_SPREAD_ETF_EVENT_STATUS = ("n/a (ETF — no earnings; index-level macro events not "
                            "checked)")
_SPREAD_CLIP_NOTE = ("chain fetch clipped: a side returned exactly the "
                     "250-contract page limit, so the far tail of that side may "
                     "be missing — the strike-sorted fetch keeps the strikes "
                     "nearest spot, so treat the wing pick as a partial survey, "
                     "never exhaustive")
_SPREAD_NOTES = (
    "Index-ETF condor / vertical spread lens (FW-7.16, B-034; RESEARCH §4s). A "
    "VIEW over the scan — structure + strikes + DTE, never an order. Constants "
    "are Cboe CNDR's only (ST-1: 0.20Δ short, 0.05Δ wings, expiry closest to 30 "
    "DTE, hold to expiry); every surviving figure is index-level (SPX/QQQ) and "
    "gross of costs (ST-3), so single-name entries are labelled extrapolation. "
    "The credit is a BSM ESTIMATE at each contract's own IV — this plan has no "
    "bid/ask — and costs erode near-dated far-OTM wings most (ST-4), so the "
    "final check is her platform quote. The defined-risk floor does not remove "
    "the tail (ST-5). Level-3 caps (her per-trade and weekly caps in the "
    "risk-caps fact, 3 open — RISK-LEVELS) are cut in the advise path: the lens FINDS candidates only, "
    "cap misses are shown with the arithmetic (never re-searched, G-036), and "
    "every pursued structure runs the full Workflow 2 gates. Advice only, "
    "never an order.")


def screen(contexts):
    """Hard-filter then rank market contexts. Returns {ranked, excluded, notes}."""
    ranked, excluded = [], []
    for c in contexts:
        symbol = c.get("symbol", "?")
        atm_iv, rv = c.get("atm_iv"), c.get("realized_vol")
        # `not x` rejects None AND 0.0: a zero vol is a feed artifact, not "cheap"
        # (same idiom as marketdata.classify_iv_regime). Sub-normal-but-positive
        # post-earnings glitches (e.g. atm_iv=0.002, observed once) still
        # pass — FW-7.6: distrust and re-run any scan taken right after a print.
        if not atm_iv or not rv:
            excluded.append({"symbol": symbol, "reason":
                             "missing or invalid IV/RV data — cannot rank on guessed "
                             "inputs (FW-7.3)"})
            continue
        # FW-7.2 (v2.11): the ordering key is IV minus the 12-MONTH RV the
        # context carries from marketdata (RESEARCH §4p VRP-T1). No 12-month
        # figure -> excluded with the reason, NEVER a silent fall-back to the
        # 30-day spread (same `not x` idiom: None and 0.0 are both artifacts).
        rv_12m = c.get("realized_vol_12m")
        if not rv_12m:
            excluded.append({"symbol": symbol, "reason":
                             "missing 12-month realized vol — cannot order on the "
                             "literature's 12-month basis (ordering only) (FW-7.2/§4p)"})
            continue
        if c.get("chain_liquid") is not True:  # False AND unknown both fail (FW-7.3/SCR-3)
            excluded.append({"symbol": symbol, "reason":
                             "chain not liquid (or liquidity unknown) — mispricing in "
                             "illiquid names is not capturable (FW-7.3/SCR-3)"})
            continue
        if c.get("price_regime") == "downtrend":
            excluded.append({"symbol": symbol, "reason":
                             "downtrend — default no-write (FW-2.1); the decline-speed "
                             "exception path stays available via a full advise (FW-1.5)"})
            continue
        # FW-7.9: carry the decline-speed input onto the entry. Its absence here is
        # what made the FW-1.5 gate unreachable from a scan — the field was fetched
        # by build_market_context and then dropped on the floor.
        r20 = c.get("return_20d")
        entry = {
            "symbol": symbol,
            # The ORDERING key (FW-7.2, v2.11): IV minus 12-month RV.
            "vrp_spread_12m": atm_iv - rv_12m,
            # Recent-quiet READOUT: IV minus 30-day RV — labeled, never the sort key.
            "vrp_spread": atm_iv - rv,
            "atm_iv": atm_iv,
            "realized_vol": rv,
            "realized_vol_12m": rv_12m,
            "iv_regime": c.get("iv_regime"),
            "price_regime": c.get("price_regime"),
            "spot": c.get("spot"),
            "return_20d": r20,
            # None (not False) when absent: missing data is not a crash (FW-1.5).
            "crash_speed": None if r20 is None else r20 < _CRASH_SPEED_20D,
            "as_of": c.get("as_of"),
            "flags": [_EVENT_FLAG],
        }
        if entry["crash_speed"]:
            entry["flags"].append(_CRASH_FLAG)
        if entry["iv_regime"] == "low":
            entry["flags"].append(_LEAP_FLAG)
        ranked.append(entry)
    ranked.sort(key=lambda e: e["vrp_spread_12m"], reverse=True)
    # FW-7.7 dual lens: same hard screens, opposite vol lens — names the
    # premium ranking naturally buries are surfaced, not re-ranked.
    leap_lens = [e for e in ranked if e["iv_regime"] == "low"]
    # `ranking_basis` is a label (the same literal marketdata stamps as
    # `iv_regime_basis`), so a later reader of last_scan.json knows which
    # basis ordered the list — not a strategy constant.
    return {"ranked": ranked, "excluded": excluded, "leap_lens": leap_lens,
            "ranking_basis": "12m_hv", "notes": _NOTES}


_OVERWRITE_IV_WINDOW_FLAG = (
    "VRP CAVEAT: this spread uses the scan's ATM IV, sampled from the 25-50 DAY "
    "window — which can CONTAIN an earnings print while the expiry you would "
    "actually sell sits outside it. One measured case: the scan showed a name at "
    "+8.6 VRP; the expiry actually sold traded at +0.95, the whole difference "
    "being an earnings print inside the sampling window. Price the TRADED EXPIRY "
    "before acting, never this number, whenever an event sits between them.")

_OVERWRITE_NOTES = (
    "Held-long overwrite lens (FW-7.10, B-018). The other three lenses all answer "
    "questions about NEW capital or a NEW position; this one reads the same scan "
    "against the book already owned — without it a fully gateable overwrite on "
    "a held name is invisible in the read-out and has to be "
    "found by hand. Capacity is shares in round lots plus long calls as PMCC "
    "capacity, NET of contracts already written — it never proposes writing against "
    "covered shares. Postures map DIRECTLY to FW-1.5 (sideways -> standard; strong "
    "uptrend -> shield_only, partial and <=0.15 delta; crash speed WITH positive VRP "
    "-> defensive_partial for stock ALREADY HELD; crash speed WITHOUT -> blocked; "
    "SLOW downtrend (20-day return at or above the decline-speed line) WITH "
    "positive VRP -> defensive_partial, the gate's own slow-decline allowance "
    "(house rule: the lens agrees with filter.evaluate_candidate); "
    "any other downtrend -> blocked: reduce or hedge the long first): no new "
    "rule, no new constant. Ordering is by the FW-7.2 spread — IV minus 12-month RV "
    "(vrp_spread_12m, FRAMEWORK v2.11), the 30-day spread carried as a "
    "recent-quiet readout — ordering only, NO EXPECTED-EDGE CLAIM. "
    "Finder only: a pursued name runs the full FW-§1 path, and the earnings gate "
    "is never pre-cleared here. Blocked and defensive_partial entries carry a "
    "`regate_path` readout on a flat-price basis (every future close = the "
    "latest close): sessions until the existing rules' inputs change — a "
    "projection, not a forecast, and never a gate, size or rank input. A held "
    "name with no price_regime (fewer than 200 bars) and no crash-speed flag reads `no_gate_reading`: "
    "the gate refuses it, so it is neither standard nor blocked and is not "
    "counted as actionable — gate it by hand.")

_POSTURE_REASON = {
    "standard": "sideways — best overwrite environment (FW-1.5); standard delta/DTE per regime.recommend",
    "standard_uptrend": "uptrend — standard overwrite (FW-1.5 has no plain-uptrend row, so it maps to the standard posture, NOT the best-case environment); delta/DTE per regime.recommend",
    "shield_only": "strong uptrend — FW-1.5 default no-write; if writing, PARTIAL coverage and <=0.15 delta only (CL-1)",
    "defensive_partial": "crash speed WITH positive VRP (tested as iv_regime == high: ATM IV well above 12-month HV — the spread columns' sign alone is NOT the test, QF-058) — FW-1.5 structure-aware carve-out: on stock ALREADY HELD this is a defensive PARTIAL-ONLY write, never a full one",
    "blocked_crash": "crash speed WITHOUT positive VRP (tested as iv_regime != high: a positive vrp_spread column with a normal IV regime still reads blocked, QF-058) — FW-1.5 rejects: no edge to justify a defensive write",
    "blocked_downtrend": "downtrend — FW-1.5 default no-write; reduce or hedge the long BEFORE selling calls for income",
    # A context with no price_regime has no
    # gate reading at all (filter.evaluate_candidate raises on it), so the lens
    # must not print a posture nothing computed.
    "no_gate_reading": (
        "no price_regime (classify_price_regime labels nothing under 200 daily "
        "bars) and no crash-speed flag — filter.evaluate_candidate raises on the "
        "candidate: the gate has NO reading for this name. Neither standard nor "
        "blocked — gate it by hand (supply a trend read) before any write (FW-7.10)"),
    # The lens agrees with the gate's slow-decline
    # allowance (filter.evaluate_candidate, FW-1.5). Clamps imported from filter.
    "defensive_partial_downtrend": (
        "SLOW downtrend (20-day return at or above the "
        f"{_CRASH_SPEED_20D:.0%} decline-speed line) WITH positive VRP (tested as "
        "iv_regime == high) — FW-1.5 slow-decline allowance, the gate's own "
        "reading: a defensive PARTIAL-ONLY write (<= "
        f"{_DOWNTREND_PARTIAL_COVERAGE_MAX:.0%} coverage, <= "
        f"{_DOWNTREND_PARTIAL_DELTA_MAX:.2f} delta), never a full one; fix the "
        "long thesis first"),
}

# --- re-gate path readout (FW-7.10) -------------------------------------------
#
# A blocked entry used to print a posture and a reason and nothing forward-
# looking, so re-gate timing was quoted from memory and got wrong (the
# deliberation cites usage-log friction on five separate days).
# Everything below is
# IMPORTED from the rules it projects — no threshold, window or label is
# restated here, and nothing in it gates, sizes, ranks or prompts an entry.
import inspect  # noqa: E402
from marketdata import (_IV_HIGH_RATIO, _MIN_VRP_SPREAD,  # noqa: E402
                        classify_price_regime, return_20d)

# The decline-speed lookback, read off marketdata.return_20d's own default.
_REGATE_RETURN_SESSIONS = inspect.signature(return_20d).parameters["window"].default
# NOT a strategy constant and not tunable: the length of the short SMA window
# inside marketdata.classify_price_regime (`closes[-50:]`), mirrored only to
# bound the label projection. test_screener pins it to that source line.
_REGATE_SMA_SHORT_SESSIONS = 50
_REGATE_BASIS = (
    "flat-price assumption — a projection of when the existing rules' inputs "
    "change, not a forecast; counts trading sessions, not calendar dates; "
    "clearance by aging is not recovery (FW-7.13); re-gate on merits")


def regate_path(closes, atm_iv=None, realized_vol_12m=None):
    """When do the EXISTING rules' inputs change if the price goes nowhere?

    Pure readout for one name. FLAT-PRICE assumption: every future close equals
    the latest close in `closes` (oldest first). Offsets are TRADING SESSIONS
    from today (offset 0) — no holiday calendar, never a calendar date. Nothing
    here is a gate, a size, a rank input or an entry prompt; every number is
    produced by the rule it projects (`marketdata.return_20d` against
    `filter._CRASH_SPEED_20D`, `marketdata.classify_price_regime`, and the two
    conditions of `marketdata.classify_iv_regime`).

    Decline-speed flag — computed over the window in which a currently-known
    close is still the 20-session reference (offsets 0..20; at 20 the reference
    is the latest close itself):
      sessions_to_flag_clear    first offset at which the flat-price return is
                                not below the line; 0 if not flagged today.
      refire_sessions           later offsets at which it is below the line
                                (an older, higher close rolls into the
                                reference slot). Non-empty means the first
                                clear is NOT the re-gate point; when
                                sessions_to_flag_clear is 0 these are FIRST
                                fires — the flag would go up on a flat price.
      sessions_to_durable_clear first offset from which it stays clear for the
                                rest of that window.
    All three are None with fewer than 21 usable closes, or any non-numeric /
    non-positive close — never a guess.

    Price-regime label:
      sessions_to_regime_change / projected_price_regime
                                first offset at which classify_price_regime
                                returns a label different from today's, and
                                that label. None / None when there is no label
                                today (< 200 closes) or no change inside the
                                horizon. The horizon is offsets 1..48 — while
                                the SMA50 window still holds a known close
                                other than the latest. From offset 49 the
                                window is fifty copies of the flat price, so
                                the price sits exactly on its own average: a
                                degenerate artefact of the assumption (and
                                float-rounding prone), not information.

    IV (None when either input is missing, non-numeric, negative, or RV is not > 0):
      iv_rv_ratio               ATM IV / 12-month realized vol, today.
      iv_high_ratio_line        marketdata._IV_HIGH_RATIO (always present).
      vol_points_to_high        vol points (1.0 = one percentage point of
                                annualized vol, rounded to 0.01) between ATM IV
                                and the level at which classify_iv_regime
                                returns "high" given BOTH its conditions — the
                                larger of ratio-line x RV and RV + the minimum
                                spread. Positive = IV is below that level,
                                negative = above. RV held at today's figure.

      basis                     the fixed statement of what this is.
    """
    out = {"sessions_to_flag_clear": None, "refire_sessions": None,
           "sessions_to_durable_clear": None, "sessions_to_regime_change": None,
           "projected_price_regime": None, "iv_rv_ratio": None,
           "iv_high_ratio_line": _IV_HIGH_RATIO, "vol_points_to_high": None,
           "basis": _REGATE_BASIS}

    try:
        series = [float(c) for c in closes] if isinstance(closes, (list, tuple)) else []
    except (TypeError, ValueError, OverflowError):
        series = []
    if any(not math.isfinite(c) or c <= 0 for c in series):
        series = []

    w = _REGATE_RETURN_SESSIONS
    if len(series) > w:
        last = series[-1]
        proj = [return_20d(series + [last] * k) for k in range(w + 1)]
        if all(r is not None for r in proj):
            below = [k for k, r in enumerate(proj) if r < _CRASH_SPEED_20D]
            first_clear = next((k for k in range(w + 1) if k not in below), None)
            if first_clear is not None and (not below or below[-1] < w):
                out["sessions_to_flag_clear"] = first_clear
                out["refire_sessions"] = [k for k in below if k > first_clear]
                out["sessions_to_durable_clear"] = below[-1] + 1 if below else 0

        today_label = classify_price_regime(series)
        if today_label is not None:
            for k in range(1, _REGATE_SMA_SHORT_SESSIONS - 1):
                label = classify_price_regime(series + [last] * k)
                if label != today_label:
                    out["sessions_to_regime_change"] = k
                    out["projected_price_regime"] = label
                    break

    try:
        iv, rv = float(atm_iv), float(realized_vol_12m)
    except (TypeError, ValueError, OverflowError):
        iv = rv = None
    if iv is not None and math.isfinite(iv) and math.isfinite(rv) and iv >= 0 and rv > 0:
        level = max(_IV_HIGH_RATIO * rv, rv + _MIN_VRP_SPREAD)
        out["iv_rv_ratio"] = iv / rv
        out["vol_points_to_high"] = round((level - iv) * 100, 2)
    return out


def _regate_path_for(c):
    """`regate_path` for one scan context, off the bars it ALREADY carries.

    `daily_closes` omits a bar with no timestamp (marketdata), so it can be
    shorter than the series the context's `return_20d` / `price_regime` were
    computed on; when the context's `bars` count says so, no series is passed
    and the session fields read None rather than a projection off other bars.
    """
    rows = c.get("daily_closes")
    closes = None
    if isinstance(rows, list):
        closes = [r.get("close") for r in rows
                  if isinstance(r, dict) and r.get("close") is not None]
        if c.get("bars") is not None and c.get("bars") != len(closes):
            closes = None
    return regate_path(closes, c.get("atm_iv"), c.get("realized_vol_12m"))


def _held_capacity(positions):
    """Round-lot share capacity + long calls, net of short calls already written.

    Since the FW-7.10 per-account amendment each slot also keeps
    per-broker sub-tallies under `brokers` — the `broker` field already sits on
    every store record (datastore._REQUIRED_POSITION) and was discarded here,
    which is why "writable" could only ever be a household number.
    """
    cap = {}
    for p in positions or []:
        sym = p.get("symbol")
        if not sym:
            continue
        q = p.get("quantity") or 0
        try:
            q = float(q)
        except (TypeError, ValueError):
            continue
        slot = cap.setdefault(sym, {"shares": 0.0, "long_calls": 0,
                                    "covered_contracts": 0, "brokers": {}})
        bslot = slot["brokers"].setdefault(
            p.get("broker") or _NO_BROKER,
            {"shares": 0.0, "long_calls": 0, "covered_contracts": 0})
        inst = p.get("instrument") or p.get("type")
        if inst == "equity":
            if q > 0:                       # short stock is not overwrite capacity
                slot["shares"] += q
                bslot["shares"] += q
            continue
        opt = p.get("option") or {}
        if inst != "option" or opt.get("type") != "call" or q == 0:
            continue                        # a closed leg counts neither way
        # B-019: the store's two short-leg conventions are resolved in ONE place
        # (datastore.signed_contracts) rather than re-derived here. QF-013 patched
        # this consumer; the real fix was to stop every consumer having its own
        # opinion about what a negative quantity means.
        n = signed_contracts(p)
        if n < 0:
            slot["covered_contracts"] += int(-n)
            bslot["covered_contracts"] += int(-n)
        else:
            slot["long_calls"] += int(n)
            bslot["long_calls"] += int(n)
    return cap


_ACCOUNT_APPROVALS_FACT = "account-approvals"  # user memory fact: HER per-account options-approval statements
_APPROVAL_RULINGS = ("yes", "no", "unknown")
_APPROVAL_ASK_REASON = ("no approval ruling recorded — ask; record her answer "
                        "in the account-approvals fact (her statement only, "
                        "never an inference)")
_NO_BROKER = "(no broker on record)"  # a store record cannot lack broker (datastore requires it); reachable only via ad-hoc position lists
_NO_BROKER_REASON = ("position record carries no broker — the account cannot "
                     "be identified, so its approval cannot be evaluated; fix "
                     "the position record (datastore requires `broker`), not "
                     "the account-approvals fact")


def parse_account_approvals(body):
    """Parse the account-approvals fact body (FW-7.10 amendment).

    Format — pure `key: value` lines, `#` comments and blanks skipped (the
    B-016/parse_technical_lens_params conventions — prose appended to a pure
    fact once silently disabled a lens for days):

        broker-label: yes|no|unknown

    Returns {broker: "yes"|"no"|"unknown"}. Same never-guess contract as the
    other fact parsers: a malformed line raises ValueError naming the exact
    line; a broker label outside datastore's account whitelist
    (`_SNAPSHOT_BROKERS`, the F-B4 widening) raises naming it — an unknown
    label is a typo until she says otherwise; a duplicated broker is a
    CONFLICT to surface, never a silent overwrite. `unknown` is a legal,
    recordable ruling and still reads as ask downstream — it exists so "she
    has not said" is distinguishable from "nobody wrote the line".
    """
    out = {}
    for i, line in enumerate(str(body).splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        broker, ruling = key.strip().lower(), value.strip().lower()
        if not sep or not broker or not ruling or " " in broker:
            raise ValueError(
                f"line {i} is not a 'broker-label: yes|no|unknown' line: "
                f"{line.strip()!r}")
        if broker not in _SNAPSHOT_BROKERS:
            raise ValueError(
                f"line {i}: unknown broker label {key.strip()!r} — not one of "
                f"{_SNAPSHOT_BROKERS} (the store's account whitelist, "
                "datastore._SNAPSHOT_BROKERS); a label outside it is a typo "
                "until she says otherwise")
        if broker in out:
            raise ValueError(
                f"{broker} appears twice (line {i}) — two rulings for one "
                "account is a conflict to resolve, never a silent overwrite")
        if ruling not in _APPROVAL_RULINGS:
            raise ValueError(
                f"{broker} (line {i}): unknown ruling {value.strip()!r} — "
                "expected yes, no, or unknown ('unknown' still reads as ask "
                "downstream, never a guessed yes)")
        out[broker] = ruling
    return out


def _venue_split(slot, writable):
    """Per-broker writable capacity summing to at most the household number.

    Coverage nets at its OWN account first (a short call is covered where it
    lives); only excess shorts (more written at an account than it can back)
    reduce other accounts' capacity, in deterministic label order. Any
    household writable capacity left unattributable to a single account —
    round lots split across accounts, or coverage netted cross-account — is
    returned as `residual` so the caller can REPORT it, never hide it.
    """
    splits, excess = {}, 0
    for broker in sorted(slot["brokers"]):
        b = slot["brokers"][broker]
        w = int(b["shares"] // 100) + b["long_calls"] - b["covered_contracts"]
        if w < 0:
            excess += -w
            w = 0
        splits[broker] = w
    for broker in sorted(splits):
        take = min(splits[broker], excess)
        splits[broker] -= take
        excess -= take
    residual = writable - sum(splits.values())
    return splits, max(residual, 0)


def _apply_approvals(entry, slot, approvals):
    """Stamp executable/non_executable onto one candidate (FW-7.10 amendment).

    `writable_contracts` stays the household number (existing stamp readers
    depend on it); `executable_contracts` counts only capacity at accounts
    whose recorded ruling is `yes`. Everything else lands in `non_executable`
    with the venue reason — reported, never hidden (the held_no_context
    pattern), and an unrecorded or `unknown` account is an ASK, never a
    guessed yes.
    """
    splits, residual = _venue_split(slot, entry["writable_contracts"])
    executable, non_exec = 0, []
    for broker in sorted(splits):
        w = splits[broker]
        if w <= 0:
            continue
        ruling = (approvals or {}).get(broker)
        if broker == _NO_BROKER:
            non_exec.append({"broker": broker, "contracts": w,
                             "reason": _NO_BROKER_REASON})
        elif ruling == "yes":
            executable += w
        elif ruling == "no":
            non_exec.append({"broker": broker, "contracts": w, "reason":
                             f"options approval at {broker} is recorded 'no' "
                             "(account-approvals fact, her statement) — this "
                             "capacity is not executable there"})
        else:
            non_exec.append({"broker": broker, "contracts": w,
                             "reason": _APPROVAL_ASK_REASON})
    if residual > 0:
        non_exec.append({"broker": None, "contracts": residual, "reason":
                         "household capacity not attributable to a single "
                         "account (round lot split across accounts, or "
                         "coverage netted cross-account) — not executable at "
                         "any one venue as held; reported, never hidden"})
    entry["executable_contracts"] = executable
    entry["non_executable"] = non_exec


def overwrite_lens(positions, contexts, today=None, approvals=None):
    """Read the scan against the book already held (FW-7.10, B-018).

    Finder only, and warn-only: it never re-prices an expiry (that is the advise
    workflow's job) and never pre-clears the earnings gate. Its most important
    output may be the ATM-IV window caveat carried on every entry.

    `approvals` (FW-7.10 amendment) is `parse_account_approvals`
    output — HER per-account options-approval rulings. When present, every
    candidate keeps `writable_contracts` (household) and gains
    `executable_contracts` + `non_executable`, and `breadth` gains executable
    totals. When None (fact missing or malformed) the output is byte-identical
    to the pre-amendment lens: approval-awareness only activates when the fact
    parses (the B-020/G-026 convention).
    """
    cap = _held_capacity(positions)
    by_symbol = {c.get("symbol"): c for c in (contexts or [])}
    cands, no_ctx = [], []
    fully_covered = 0

    for sym, slot in cap.items():
        contracts = int(slot["shares"] // 100) + slot["long_calls"]
        writable = contracts - slot["covered_contracts"]
        if contracts <= 0:
            continue                        # sub-round-lot / no long delta to write against
        if writable <= 0:
            fully_covered += 1
            continue
        c = by_symbol.get(sym)
        if c is None:
            no_ctx.append({"symbol": sym, "writable_contracts": writable, "reason":
                           "held long delta but NO MARKET CONTEXT in this scan (not in the "
                           "watch universe, or its fetch failed) — reported, never dropped; "
                           "supply a context before gating it"})
            continue
        iv, rv = c.get("atm_iv"), c.get("realized_vol")
        rv_12m = c.get("realized_vol_12m")   # FW-7.2 v2.11 ordering leg
        r20 = c.get("return_20d")
        crash = None if r20 is None else r20 < _CRASH_SPEED_20D
        regime_ = c.get("price_regime")
        iv_regime = c.get("iv_regime")

        if regime_ == "downtrend":
            # Agree with the gate. filter's downtrend
            # branch admits ONLY a slow decline (a 20-day return on hand and
            # not below the line) with iv_regime high, as a partial-only
            # write; a crash-speed or missing return, or any other IV regime,
            # stays blocked. Parity with evaluate_candidate is test-enforced.
            if crash is False and iv_regime == "high":
                posture, why = "defensive_partial", _POSTURE_REASON["defensive_partial_downtrend"]
            else:
                posture, why = "blocked", _POSTURE_REASON["blocked_downtrend"]
        elif crash:
            if iv_regime == "high":
                posture, why = "defensive_partial", _POSTURE_REASON["defensive_partial"]
            else:
                posture, why = "blocked", _POSTURE_REASON["blocked_crash"]
        elif regime_ is None:
            # No 50/200 label (< 200 bars) and not crash-flagged: the gate
            # refuses this candidate, so there is no posture to report — say
            # so instead of falling through to `standard`.
            # Placed BELOW the crash branch on purpose: the speed
            # check is regime-independent, so a crash-flagged name with no
            # label keeps the reading it always had.
            posture, why = "no_gate_reading", _POSTURE_REASON["no_gate_reading"]
        elif regime_ == "strong_uptrend":
            posture, why = "shield_only", _POSTURE_REASON["shield_only"]
        elif regime_ == "uptrend":
            posture, why = "standard", _POSTURE_REASON["standard_uptrend"]   # QF-041: readout label only
        else:
            posture, why = "standard", _POSTURE_REASON["standard"]

        entry = {
            "symbol": sym,
            "shares": int(slot["shares"]) if float(slot["shares"]).is_integer() else slot["shares"],
            "long_calls": slot["long_calls"],
            "covered_contracts": slot["covered_contracts"],
            "writable_contracts": writable,
            "atm_iv": iv,
            "realized_vol": rv,
            "realized_vol_12m": rv_12m,
            # ORDERING key (FW-7.2, v2.11) and the 30-day recent-quiet READOUT.
            # A held name with no 12-month figure keeps None here and sorts
            # last — reported, never dropped (FW-7.10), never re-based on 30-day.
            "vrp_spread_12m": (iv - rv_12m) if (iv is not None and rv_12m is not None) else None,
            "vrp_spread": (iv - rv) if (iv is not None and rv is not None) else None,
            "iv_regime": iv_regime,
            "price_regime": regime_,
            "return_20d": r20,
            "crash_speed": crash,
            "posture": posture,
            "posture_reason": why,
            "flags": [_EVENT_FLAG, _OVERWRITE_IV_WINDOW_FLAG],
        }
        if posture in ("blocked", "defensive_partial"):
            # Readout only, and ONLY on these two postures — every other
            # entry keeps its pre-build shape (no key).
            entry["regate_path"] = _regate_path_for(c)
        if approvals is not None:   # venue-aware only when the fact parsed
            _apply_approvals(entry, slot, approvals)
        cands.append(entry)

    cands.sort(key=lambda e: (e["vrp_spread_12m"] is None, -(e["vrp_spread_12m"] or 0)))
    blocked = sum(1 for e in cands if e["posture"] == "blocked")
    no_reading = sum(1 for e in cands if e["posture"] == "no_gate_reading")
    breadth = {
        "held_names": len(cap),
        "writable_names": len(cands),
        "fully_covered": fully_covered,
        "no_context": len(no_ctx),
        "blocked": blocked,
        "no_gate_reading": no_reading,
        "actionable": len(cands) - blocked - no_reading,
    }
    if approvals is not None:
        breadth["executable_contracts"] = sum(e["executable_contracts"]
                                              for e in cands)
        breadth["non_executable_contracts"] = sum(
            ne["contracts"] for e in cands for ne in e["non_executable"])
        breadth["executable_names"] = sum(1 for e in cands
                                          if e["executable_contracts"] > 0)
    return {
        "candidates": cands,
        "held_no_context": no_ctx,
        "breadth": breadth,
        "notes": _OVERWRITE_NOTES,
    }


# --- held-long momentum sweep (FW-5.5 by code — G-042) -----------------------

from marketdata import _MOMENTUM_SMA_WINDOW as _MOMENTUM_SMA_WINDOW  # inherited, never re-declared
_MOMENTUM_MIN_CLOSES = _MOMENTUM_SMA_WINDOW + 1   # marketdata.held_long_momentum's own floor
_MOMENTUM_VOLUME_MIN_ROWS = 51   # marketdata.held_long_momentum's own volume floor (`>= 51`); SKILL.md: fewer -> say so
_HELD_LONG_MOMENTUM_NOTE = (
    "House heuristic (RESEARCH 4h): the SMA20 / distribution-day flags are "
    "uncalibrated by design — cheap false positives, a conversation trigger "
    "per FW-5.5. READOUT ONLY: never a gate, size, or rank input, never an "
    "auto-action, never an expected cushion. `checked` names every held long "
    "the sweep looked at — 'zero flags' with no roster is not a result. "
    "`uncovered_with_prompt` (prompt live AND no written short call) LEADS "
    "the overwrite-lens readout (SCREENER.md).")


def _momentum_series(ctx_):
    """(closes, volumes-or-None, volume_leg, dates) from a context's daily_closes.

    Volumes are handed over ONLY when every row carries a non-None volume AND
    there are >= 51 rows; otherwise None with the reason — the volume half of
    FW-5.5 then reports `None`, and `volume_leg` says why (never a silent
    False). A missing/short close series raises ValueError with the reason so
    the caller can file the name under `unavailable`.
    """
    rows = ctx_.get("daily_closes")
    if not isinstance(rows, list):
        raise ValueError("context has no daily_closes rows (fetch failed, or a "
                         "pre-G-028 context) — closes unavailable")
    closes = [float(r["close"]) for r in rows if isinstance(r, dict) and r.get("close") is not None]
    if len(closes) < _MOMENTUM_MIN_CLOSES:
        raise ValueError(f"only {len(closes)} daily closes (< {_MOMENTUM_MIN_CLOSES} "
                         "needed for the 20-day SMA test)")
    dates = [r.get("date") for r in rows if isinstance(r, dict) and r.get("close") is not None]
    vols = [r.get("volume") for r in rows if isinstance(r, dict) and r.get("close") is not None]
    missing = sum(1 for v in vols if v is None)
    if missing == len(vols):
        return closes, None, "unavailable: no daily_closes row carries a volume", dates
    if missing:
        return closes, None, (f"unavailable: {missing} of {len(vols)} rows lack a volume"), dates
    if len(vols) < _MOMENTUM_VOLUME_MIN_ROWS:
        return closes, None, (f"unavailable: only {len(vols)} bars (< "
                              f"{_MOMENTUM_VOLUME_MIN_ROWS} needed for the 50-day "
                              "volume test)"), dates
    return closes, [float(v) for v in vols], "ok", dates


def _momentum_days_live(closes, volumes, dates):
    """Consecutive sessions (ending today) whose prefix prompts.

    Walks the WHOLE available series back one session at a time and re-runs
    the SAME function on each prefix — no second formula, no cap constant.
    Stops at the first non-prompting session or when the prefix drops under
    the function's own SMA floor.
    Returns (days_live, prompt_since_date); (0, None) when today does not
    prompt.
    """
    from marketdata import held_long_momentum
    n, live, since = len(closes), 0, None
    for k in range(max(0, n - _MOMENTUM_MIN_CLOSES + 1)):
        end = n - k
        prefix = closes[:end]
        vprefix = volumes[:end] if volumes is not None else None
        r = held_long_momentum(prefix, vprefix)
        if not (r and r.get("prompt")):
            break
        live += 1
        since = dates[end - 1] if end - 1 < len(dates) else None
    return live, since


def held_long_momentum_sweep(positions, contexts, today=None):
    """FW-5.5 held-long momentum sweep, BY CODE (G-042).

    `marketdata.held_long_momentum` existed for weeks, but nothing in the
    scan called it; the daily sweep was hand-assembled and one
    readout said "zero flags" while a held name sat 9.5% under its SMA20 with
    prompt=True. Same duty-without-sweep family QF-027 closed for LEAP
    invalidation lines — closed the same way: reuse the B-018 held-long join
    (`_held_capacity`) and the existing function, no new constant, no gate,
    no rank input.

    Roster rule: every symbol with shares > 0 OR long_calls > 0 is checked
    (short-only and zero-quantity records never count). A held long with no
    context in this scan, or too few closes, is `unavailable` WITH a reason —
    reported, never dropped (the overwrite_lens `held_no_context` posture).
    Per-name isolation: an exception inside one name becomes its
    `unavailable` row, never the block's death.

    `uncovered_with_prompt` (prompt live AND covered_contracts == 0) is the
    readout's LEAD line (SCREENER.md); `days_live` / `prompt_since` say how
    long the prompt has been live so the line can read "live since <date>".
    """
    cap = _held_capacity(positions)
    by_symbol = {c.get("symbol"): c for c in (contexts or []) if isinstance(c, dict)}
    entries, unavailable, checked = [], [], []
    for sym in sorted(cap):
        slot = cap[sym]
        if not (slot["shares"] > 0 or slot["long_calls"] > 0):
            continue                        # short-only / zero-quantity: no long delta to watch
        checked.append(sym)
        c = by_symbol.get(sym)
        if c is None:
            unavailable.append({"symbol": sym, "reason":
                                "held long delta but NO MARKET CONTEXT in this scan (not in "
                                "the watch universe, or its fetch failed) — reported, never "
                                "dropped; supply a context before reading it as clean"})
            continue
        try:
            closes, volumes, volume_leg, dates = _momentum_series(c)
            from marketdata import held_long_momentum
            r = held_long_momentum(closes, volumes)
            if r is None:                   # cannot happen past the floor above; belt and braces
                raise ValueError(f"held_long_momentum returned None on {len(closes)} closes")
            days_live, since = (_momentum_days_live(closes, volumes, dates)
                                if r["prompt"] else (0, None))
        except Exception as exc:            # per-name isolation, the lens convention
            unavailable.append({"symbol": sym, "reason": f"sweep failed: {exc}"})
            continue
        contracts = int(slot["shares"] // 100) + slot["long_calls"]
        covered = int(slot["covered_contracts"])
        uncovered = covered == 0
        entries.append({
            "symbol": sym,
            "prompt": bool(r["prompt"]),
            "severity": r["severity"],
            "below_20d_sma": r["below_20d_sma"],
            "distribution_day": r["distribution_day"],
            "days_live": days_live,
            "prompt_since": since,
            "covered_contracts": covered,
            "writable_contracts": contracts - covered,
            "uncovered": uncovered,
            "uncovered_with_prompt": bool(uncovered and r["prompt"]),
            "volume_leg": volume_leg,
            "note": r["note"],
        })
    # Lead with the readout's lead line, then the rest of the prompts, then the quiet names.
    entries.sort(key=lambda e: (not e["uncovered_with_prompt"], not e["prompt"], e["symbol"]))
    return {
        "available": True,
        "entries": entries,
        "prompted": [e["symbol"] for e in entries if e["prompt"]],
        "uncovered_with_prompt": [e["symbol"] for e in entries if e["uncovered_with_prompt"]],
        "checked": checked,
        "unavailable": unavailable,
        "note": _HELD_LONG_MOMENTUM_NOTE,
    }


def _account_approvals_from_memory(memory_dir):
    """FW-7.10 amendment wiring: rulings live ONLY in the account-approvals fact.

    Returns (approvals-or-None, top-level note). Missing or malformed fact →
    approvals is None, so the overwrite lens stays byte-identical to its
    household-only output (test-enforced), and the note names the fact and the
    problem (the earnings_calendar convention). Never a guessed ruling.
    """
    from usermemory import get_fact
    fact = get_fact(memory_dir, _ACCOUNT_APPROVALS_FACT)
    if fact is None:
        return None, {"available": False, "reason":
                      f"memory fact '{_ACCOUNT_APPROVALS_FACT}' not found in "
                      f"{memory_dir}/ — write it from HER statements (Workflow "
                      "3; body format in SCREENER.md: 'broker-label: "
                      "yes|no|unknown' lines) to make the overwrite lens "
                      "venue-aware. Until then the lens reads household-only "
                      "capacity, unchanged (never guess an approval)."}
    try:
        approvals = parse_account_approvals(fact["body"])
    except ValueError as exc:
        return None, {"available": False, "reason":
                      f"memory fact '{_ACCOUNT_APPROVALS_FACT}' body is "
                      f"malformed — {exc}. Fix the body (format in "
                      "SCREENER.md); the lens reads household-only capacity, "
                      "unchanged (never guess an approval)."}
    return approvals, {"available": True, "count": len(approvals),
                       "updated": fact.get("updated")}


def crash_speed_scan(contexts):
    """Decline-speed readout over ALL fetched contexts (FW-7.9, B-017).

    Deliberately NOT restricted to `ranked`: the hard filters drop downtrends and
    illiquid chains, and those are exactly the names a decline readout exists to
    surface (same posture as `technical_lenses`). Reports a measured return, never
    a verdict — the FW-1.5 ACTION is structure-aware and is decided in the advise
    workflow, not here.

    A name with no `return_20d` goes to `unevaluated` with the reason. Missing
    data is not a crash (FW-1.5): it is never counted as passing or failing.
    """
    crashing, uneval = [], []
    for c in contexts:
        r20 = c.get("return_20d")
        if r20 is None:
            uneval.append({"symbol": c.get("symbol"), "reason":
                           "no return_20d on this context — not a crash, and not "
                           "counted either way (FW-1.5: missing data cannot fire "
                           "the gate). Supply it before running the §1 gates."})
            continue
        if r20 < _CRASH_SPEED_20D:
            crashing.append({
                "symbol": c.get("symbol"),
                "return_20d": r20,
                "price_regime": c.get("price_regime"),
                "spot": c.get("spot"),
                # The whole point: a name can be crashing AND ranked, because the
                # regime label lags a fast first break.
                "in_ranked_universe": (c.get("chain_liquid") is True
                                       and c.get("price_regime") != "downtrend"),
                "flag": _CRASH_FLAG,
            })
    crashing.sort(key=lambda e: e["return_20d"])  # most negative first
    evaluated = len(contexts) - len(uneval)
    return {
        "crashing": crashing,
        "unevaluated": uneval,
        "breadth": {
            "scanned": len(contexts),
            "evaluated": evaluated,
            "crashing": len(crashing),
            "crashing_pct": (round(100.0 * len(crashing) / evaluated, 1)
                             if evaluated else None),
            "threshold": _CRASH_SPEED_20D,
        },
        "notes": _CRASH_NOTES,
    }


_B005_CLIP_NOTE = ("chain fetch clipped: at least one expiry window returned "
                   "exactly the 250-contract page limit, so contracts may be "
                   "missing — treat the estimate as a partial survey, never "
                   "exhaustive")


def _b005_basis(r, q):
    """The estimate-basis label every B-005 enrichment must carry (honesty layer)."""
    q_part = ("q=0 conservative — ignoring dividends overstates est_price while "
              "the carry term is unaffected, so the vol share is overstated, "
              "biasing toward FAIL, never a false pass"
              if q == 0 else f"q={q:g} as supplied")
    return (f"BSM estimate at the contract's own implied vol (this Polygon plan "
            f"has no live option quotes); extrinsic decomposed as rate carry "
            f"K(1-e^(-rT)) + vol premium, and the gate reads the VOL share only "
            f"— the carry is the implicit financing cost of deferring K, offset "
            f"in practice by interest earned on the unspent capital; r={r:g} as "
            f"supplied at scan time; "
            f"{q_part}. Finding only — QF-001 fundamentals-first gates entry; "
            "the B-005 gate itself fires at decision time on live platform "
            "quotes; no expected-edge claim.")


def leap_extrinsic(contracts, spot, today, r, q=0.0):
    """B-005 extrinsic measure over a LEAP call chain (RISK-LEVELS.md).

    Pure over Polygon v3 option-snapshot dicts. Calls whose REPORTED delta sits
    in `_LEAP_DELTA_BAND` are priced with `optmath.price` at each contract's OWN
    implied vol (T = calendar days to expiry / 365.25). Raw extrinsic
    (estimate − intrinsic) is decomposed into the rate carry K(1−e^(−rT)) — the
    implicit financing cost of deferring K, offset in practice by interest
    earned on the unspent capital — and the vol premium: vol_extrinsic =
    estimate − (S−K) − carry = estimate − S + K·e^(−rT). Both decompositions are
    reported; the GATE reads only the vol share (rate-self-adjusting — the
    superseded raw-15% bar was a zero-rate-era convention whose carry floor
    alone ran 15–26% of premium at 2026 rates). Best = lowest VOL-extrinsic
    share of premium. Contracts missing greeks/IV are SKIPPED AND COUNTED,
    never guessed (FW-7.3 spirit). Boundary: vol extrinsic exactly 12.0% of
    premium PASSES (pass = ≤). This is an ESTIMATE for finding only — the B-005
    gate itself fires at decision time on live platform quotes (see the `basis`
    label).

    Conditional 0.87Δ search extension (§4o):
    when NO in-band strike passes the gate, passing strikes in
    (0.85, _LEAP_DELTA_EXTENSION] are consulted as a labeled fallback —
    `best` then carries `extended_band: True`, the failing in-band best is
    preserved under `in_band_best`, and `extension_note` states the §4o
    leverage caveat. An in-band pass never consults the extension; nothing
    passing anywhere leaves the output exactly as before (block/degrade
    unchanged). Extension rows never inflate `in_band_count`.
    """
    today = date.fromisoformat(today) if isinstance(today, str) else today
    lo, hi = _LEAP_DELTA_BAND
    skipped = 0
    candidates = []
    extension = []  # (hi, _LEAP_DELTA_EXTENSION] rows — consulted only on band failure
    for c in contracts:
        details = c.get("details") or {}
        if details.get("contract_type", "call") != "call":
            continue
        delta = (c.get("greeks") or {}).get("delta")
        iv = c.get("implied_volatility")
        strike = details.get("strike_price")
        expiry = details.get("expiration_date")
        if delta is None or not iv or not strike or not expiry:
            skipped += 1  # missing greeks/IV — counted, never guessed (FW-7.3)
            continue
        if not (lo <= delta <= _LEAP_DELTA_EXTENSION):
            continue
        T = (date.fromisoformat(expiry) - today).days / 365.25
        if T <= 0:
            skipped += 1  # expired/same-day row is unpriceable, not guessable
            continue
        estimate = _bsm_price(spot, strike, iv, T, r, q)
        extrinsic = estimate - max(spot - strike, 0.0)   # raw: kept for transparency
        carry = strike * (1.0 - math.exp(-r * T))        # rate floor K(1−e^(−rT))
        vol_extrinsic = extrinsic - carry                # = est − S + K·e^(−rT) (ITM)
        pct = 100.0 * extrinsic / estimate
        vol_pct = 100.0 * vol_extrinsic / estimate
        day = c.get("day") or {}
        last = day.get("last_updated")  # epoch NANOseconds; absent if never traded
        age = ((today - datetime.fromtimestamp(last / 1e9, tz=timezone.utc).date()).days
               if last else "never traded")
        row = {
            "strike": strike,
            "expiry": expiry,
            "delta": delta,
            "est_price": estimate,
            "extrinsic_usd": extrinsic,
            "extrinsic_pct": pct,
            "carry_usd": carry,
            "carry_pct": 100.0 * carry / estimate,
            "vol_extrinsic_usd": vol_extrinsic,
            "vol_extrinsic_pct": vol_pct,
            "passes": vol_pct <= _LEAP_VOL_EXTRINSIC_MAX_PCT,  # boundary: exactly 12.0 passes
            "open_interest": c.get("open_interest"),
            "last_trade_age_days": age,
        }
        (candidates if delta <= hi else extension).append(row)
    # best = lowest VOL share (the gated quantity), never the raw share
    best = min(candidates, key=lambda x: x["vol_extrinsic_pct"]) if candidates else None
    out = {
        "best": best,
        "in_band_count": len(candidates),
        "skipped_no_greeks": skipped,
        "delta_band": list(_LEAP_DELTA_BAND),
        "vol_extrinsic_max_pct": _LEAP_VOL_EXTRINSIC_MAX_PCT,
        "basis": _b005_basis(r, q),
    }
    # Conditional 0.87Δ extension (§4o): consulted ONLY
    # when no in-band strike passes, and only PASSING extended strikes ever
    # surface — labeled, with the in-band best preserved, never mixed. If
    # nothing passes anywhere the output above ships unchanged.
    if not any(x["passes"] for x in candidates):
        ext_passing = [x for x in extension if x["passes"]]
        if ext_passing:
            out["best"] = dict(
                min(ext_passing, key=lambda x: x["vol_extrinsic_pct"]),
                extended_band=True)
            out["in_band_best"] = best
            out["extended_band_used"] = True
            out["delta_band_extension"] = _LEAP_DELTA_EXTENSION
            out["extension_note"] = _LEAP_EXTENSION_NOTE
    return out


def _attach_b005(leap_entries, leap_chain_fn, leap_r, today):
    """FW-7.7 wiring: enrich leap_lens survivors with the B-005 extrinsic estimate.

    Lazy by construction: the chain fetcher runs for lens SURVIVORS only (never
    ranked-only or excluded names), and not at all when `leap_r` is missing —
    no fetch is spent on an estimate that cannot be computed. `leap_r` has NO
    authored default: the risk-free rate is a market observable the agent
    states at scan time, and since B-007 it also sets the carry term the gate
    subtracts — a guessed r silently mis-splits carry vs vol, the exact
    quantity being gated (FW-7.3: never guess market inputs). `leap_lens`
    entries are the same dicts
    as their `ranked` counterparts (see `screen`), so the sub-dict mirrors onto
    the ranked view automatically. A failure degrades that ONE entry, never
    the scan, and never drops the name from the lens (same per-name isolation
    posture as the context fetch in `run_scan`).
    """
    if not leap_entries:
        return
    if leap_r is None:
        for entry in leap_entries:
            entry["b005_extrinsic"] = {"available": False, "reason": (
                "leap_r missing — the risk-free rate is a market observable "
                "stated at scan time; there is no authored default (r sets "
                "both the BSM estimate and the carry term the vol-only gate "
                "subtracts, so a guessed r mis-splits the exact quantity "
                "being gated). Pass leap_r to run_scan to enable the B-005 "
                "estimate.")}
        return
    if leap_chain_fn is None:  # same lazy-import pattern as context_fn in run_scan
        from marketdata import leap_chain
        leap_chain_fn = leap_chain
    for entry in leap_entries:
        spot = entry.get("spot")
        if not spot:  # None AND 0.0: a zero spot is a feed artifact, not a price
            entry["b005_extrinsic"] = {"available": False, "reason": (
                "spot missing — the BSM estimate cannot run without it; "
                "blocked pending real data, never guessed (FW-7.3)")}
            continue
        try:
            contracts, clipped = leap_chain_fn(entry["symbol"], today, spot)
            enrichment = leap_extrinsic(contracts, spot, today, leap_r)
        except Exception as exc:  # per-name resilience: one bad chain never kills the scan
            entry["b005_extrinsic"] = {"available": False, "reason":
                                       f"chain fetch/estimate failed: {exc}"}
            continue
        enrichment["available"] = True
        enrichment["clipped"] = clipped
        if clipped:
            enrichment["clip_note"] = _B005_CLIP_NOTE  # surfaced, never silent
        entry["b005_extrinsic"] = enrichment


def csp_lens(ranked, own_worthy, cap_usd, iv_ceiling_pct):
    """Acquisition-intent CSP view over already-screened rows (FW-7.8).

    Pure: membership + cap fit + IV ceiling; all three parameters are the
    user's recorded decisions (csp-lens-params memory fact via `run_scan`),
    never hardcoded here. Only non-own-worthy names are absent — that filter
    IS the lens; cap and ceiling misses are SHOWN with markers (an earlier
    hand sweep buried two names exactly by hiding them). Input order (FW-7.2
    IV minus 12-month RV, descending, v2.11) is preserved — ordering only, no
    expected-edge claim; both spread columns ride along.
    """
    members = {t.upper() for t in own_worthy}
    entries = []
    for row in ranked:
        if row["symbol"].upper() not in members:
            continue
        spot, atm_iv = row.get("spot"), row["atm_iv"]
        # FW-7.8: state the 30-day expected move so the underwritten gap is explicit
        em_pct = atm_iv * math.sqrt(_EXPECTED_MOVE_DAYS / 365)
        entry = {
            "symbol": row["symbol"],
            "vrp_spread_12m": row["vrp_spread_12m"],   # the ordering key (FW-7.2)
            "vrp_spread": row["vrp_spread"],           # 30-day recent-quiet readout
            "atm_iv": atm_iv,
            "spot": spot,
            "as_of": row.get("as_of"),
            "flags": list(row["flags"]),  # event window: UNCONFIRMED rides along
            "expected_move_30d_pct": em_pct,
            "expected_move_30d_usd": spot * em_pct if spot else None,
        }
        # (b) ATM-collateral fit vs the per-name CSP cap: spot × 100 ≤ cap
        if not spot:  # None AND 0.0: a zero spot is a feed artifact, not a fit
            entry["collateral_usd"] = None
            entry["cap_blocked"] = True
            entry["cap_note"] = (f"spot missing — collateral fit vs the ${cap_usd:,.0f} "
                                 "cap cannot be computed; blocked pending real data, "
                                 "never guessed (FW-7.3)")
        else:
            collateral = spot * 100
            blocked = collateral > cap_usd
            entry["collateral_usd"] = collateral
            entry["cap_blocked"] = blocked
            entry["cap_note"] = (
                f"collateral ${collateral:,.0f} (spot ${spot:,.2f} × 100) "
                f"{'>' if blocked else '≤'} cap ${cap_usd:,.0f}"
                + (" — CSP blocked at current price; shown so the miss is "
                   "visible, not hidden (FW-7.8)" if blocked else ""))
            # QF-045: spot × 100 is the ATM proxy; the cap
            # binds on STRIKE × 100. Name the highest strike that fits so a
            # name whose spot × 100 sits just over the cap is not over-blocked — a
            # strike below spot can fit. Fit stated, never a strike pick (the gate run does that).
            if blocked:
                fit = math.floor(cap_usd / 100)
                entry["cap_fit_strike"] = fit
                entry["cap_fit_pct_below_spot"] = 1 - fit / spot
                entry["cap_note"] += (f"; on strike × 100 a put at or below the {fit} strike "
                                      f"({entry['cap_fit_pct_below_spot']:.1%} under spot) fits the cap")
        # (c) acquisition IV ceiling — over-ceiling shown spreads-only, never hidden
        over = atm_iv * 100 > iv_ceiling_pct
        entry["spreads_only"] = over
        if over:
            entry["spreads_only_note"] = (
                f"ATM IV {atm_iv:.0%} is over the {iv_ceiling_pct:.0f}% acquisition "
                "IV ceiling — defined-risk spreads only at this vol (via a full "
                "advise); shown, not hidden (FW-7.8)")
        entries.append(entry)
    return entries


def parse_csp_lens_params(body):
    """Parse the csp-lens-params fact body: simple `key: value` lines (SCREENER.md).

    Raises ValueError naming exactly what is malformed, so the lens can report
    itself unavailable rather than run on guessed parameters (repo guardrail
    "never guess data"; the parse_universe prose-body precedent).

    `#` comment lines and blanks are SKIPPED (audit 2026-08-07, F-B5): this was
    the ONLY parser of six that rejected comments, and that asymmetry — a
    dialect learned from any other fact — is the recorded cause of the third
    silent lens outage (a comment line; found at the next day's scan).
    The first fix edited the fact body; this back-port fixes the parser.
    """
    keys = ("own_worthy", "cap_usd", "iv_ceiling_pct")
    fields = {}
    for i, line in enumerate(body.splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        key = key.strip()
        if not sep or not key or " " in key:
            raise ValueError(f"line {i} is not a 'key: value' line: {line.strip()!r}")
        fields[key] = value.strip()
    unknown = sorted(k for k in fields if k not in keys)
    if unknown:
        raise ValueError(f"unknown key(s): {', '.join(unknown)} — expected "
                         "own_worthy / cap_usd / iv_ceiling_pct")
    missing = [k for k in keys if k not in fields]
    if missing:
        raise ValueError(f"missing key(s): {', '.join(missing)}")
    own_worthy = parse_universe(fields["own_worthy"])
    if not own_worthy:
        raise ValueError("own_worthy is empty — list the wheelable tickers")
    params = {"own_worthy": own_worthy}
    for key in ("cap_usd", "iv_ceiling_pct"):
        raw = fields[key].replace("$", "").replace(",", "").replace("%", "")
        try:
            params[key] = float(raw)
        except ValueError:
            raise ValueError(f"{key} is not a number: {fields[key]!r}") from None
        if params[key] <= 0:
            raise ValueError(f"{key} must be positive: {fields[key]!r}")
    return params


def parse_spread_lens_params(body):
    """Parse the spread-lens-params fact body (FW-7.16, B-034): `key: value` lines.

    Same never-guess contract as `parse_csp_lens_params`; `#` comment lines and
    blanks are SKIPPED (the F-B5 convention — every fact parser accepts them).
    Keys: `index_etfs` (ticker list via `parse_universe`) and `max_loss_usd`
    (positive number, `$`/`,` tolerated — HER per-trade cap for the index-ETF
    members), plus OPTIONAL `max_loss_usd_single_name` (QF-032 — her Level-3 cap
    for single-name members; absent → the lens falls back to `max_loss_usd` and
    says so). These are the only sizing numbers the lens reads. Anything else
    raises naming the key.
    """
    keys = ("index_etfs", "max_loss_usd")
    optional = ("max_loss_usd_single_name",)  # QF-032: her L3 cap for single-name members
    fields = {}
    for i, line in enumerate(body.splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        key = key.strip()
        if not sep or not key or " " in key:
            raise ValueError(f"line {i} is not a 'key: value' line: {line.strip()!r}")
        fields[key] = value.strip()
    unknown = sorted(k for k in fields if k not in keys and k not in optional)
    if unknown:
        raise ValueError(f"unknown key(s): {', '.join(unknown)} — expected "
                         f"{' / '.join(keys)} [+ optional {' / '.join(optional)}] "
                         "(the CNDR deltas/DTE are research constants, not fact "
                         "parameters)")
    missing = [k for k in keys if k not in fields]
    if missing:
        raise ValueError(f"missing key(s): {', '.join(missing)}")
    index_etfs = parse_universe(fields["index_etfs"])
    if not index_etfs:
        raise ValueError("index_etfs is empty — list the index ETFs (e.g. SPY, QQQ, IWM)")
    raw = fields["max_loss_usd"].replace("$", "").replace(",", "")
    try:
        cap = float(raw)
    except ValueError:
        raise ValueError(f"max_loss_usd is not a number: {fields['max_loss_usd']!r}") from None
    if cap <= 0:
        raise ValueError(f"max_loss_usd must be positive: {fields['max_loss_usd']!r}")
    params = {"index_etfs": index_etfs, "max_loss_usd": cap}
    if "max_loss_usd_single_name" in fields:
        raw = fields["max_loss_usd_single_name"].replace("$", "").replace(",", "")
        try:
            single_cap = float(raw)
        except ValueError:
            raise ValueError("max_loss_usd_single_name is not a number: "
                             f"{fields['max_loss_usd_single_name']!r}") from None
        if single_cap <= 0:
            raise ValueError("max_loss_usd_single_name must be positive: "
                             f"{fields['max_loss_usd_single_name']!r}")
        params["max_loss_usd_single_name"] = single_cap
    return params


def _spread_leg(c):
    """One leg of a spread, from a Polygon v3 snapshot row — raw, never derived."""
    details = c.get("details") or {}
    return {
        "strike": details.get("strike_price"),
        "delta": (c.get("greeks") or {}).get("delta"),   # ACTUAL delta, reported
        "iv": c.get("implied_volatility"),
        "oi": c.get("open_interest"),
        "expiry": details.get("expiration_date"),
        # last trade carried raw when present: a stale-able reference, NOT a quote
        "last_trade_ref": c.get("last_trade"),
    }


def _spread_pick_side(rows, kind, skipped):
    """Pick the CNDR short and wing for one side by delta — ONCE, no search.

    Eligible = delta present, OI > 0, IV present (each miss is counted under
    `skipped[kind]`, never guessed). Short = |delta| closest to
    `_CNDR_SHORT_DELTA`; wing = |delta| closest to `_CNDR_WING_DELTA` (ties →
    the first listed). Returns (short_leg, wing_leg, reason, eligible): `reason`
    is set when the side cannot be built — no eligible rows, or the wing pick is
    not beyond the short pick (a chain too sparse for a wing). It is never
    shifted to make a structure appear (G-036 gate-integrity). `eligible` (the
    raw rows that passed) is handed to the cap-fitted variant so it sizes over
    exactly the same contracts.
    """
    counts = {"no_delta": 0, "zero_oi": 0, "no_iv": 0}
    eligible = []
    for c in rows:
        details = c.get("details") or {}
        if details.get("contract_type") != kind:
            continue
        delta = (c.get("greeks") or {}).get("delta")
        if delta is None or details.get("strike_price") is None:
            counts["no_delta"] += 1
            continue
        if not c.get("open_interest"):        # None AND 0: no open interest
            counts["zero_oi"] += 1
            continue
        if not c.get("implied_volatility"):   # None AND 0.0: unpriceable
            counts["no_iv"] += 1
            continue
        eligible.append(c)
    skipped[kind] = counts
    if not eligible:
        return None, None, (f"no eligible {kind}s in this expiry (eligible = delta "
                            f"present, OI > 0, IV present; skipped {counts})"), eligible

    def dist(target):
        return lambda c: abs(abs(c["greeks"]["delta"]) - target)

    short = _spread_leg(min(eligible, key=dist(_CNDR_SHORT_DELTA)))
    wing = _spread_leg(min(eligible, key=dist(_CNDR_WING_DELTA)))
    ks, kw = short["strike"], wing["strike"]
    beyond = kw < ks if kind == "put" else kw > ks
    if not beyond:
        return short, wing, (
            f"the {_CNDR_WING_DELTA:.2f}Δ pick ({kw:g}) is not beyond the "
            f"{_CNDR_SHORT_DELTA:.2f}Δ pick ({ks:g}) — the chain is too sparse to "
            f"build a {kind} wing here; not shifted (G-036 gate-integrity)"), eligible
    return short, wing, None, eligible


def _cap_fit_side(eligible, kind, short, wing, spot, T, r, cap):
    """Cap-fitted vertical for one side: the CNDR short held, the long sized to `cap`.

    OWNER SIZING RULE, not evidence (FW-7.16 v2.13). Candidates are the eligible
    contracts strictly beyond `short` (further OTM) and no wider than the CNDR
    `wing` — walked from the wing inward; the pick is the WIDEST whose estimated
    max loss (width × 100 − BSM credit × 100, `_spread_economics`) is ≤ `cap`,
    inclusive. The short never moves and nothing wider than the CNDR wing is
    considered — this sizes to her rule, it does not search for a gate pass.
    When even the adjacent strike exceeds the cap the side is unavailable with
    that arithmetic. Caller guarantees `r` is not None (no credit → no fit).
    """
    from optmath import prob_itm
    ks, kw = short["strike"], wing["strike"]
    if kind == "put":
        rows = [c for c in eligible if kw <= c["details"]["strike_price"] < ks]
    else:
        rows = [c for c in eligible if ks < c["details"]["strike_price"] <= kw]
    ladder = sorted((_spread_leg(c) for c in rows),
                    key=lambda leg: -abs(ks - leg["strike"]))   # widest first
    base = {"directional": True, "directional_note": _SPREAD_DIRECTIONAL_NOTE,
            "basis": _SPREAD_CAP_FIT_BASIS, "basis_note": _SPREAD_CAP_FIT_NOTE}
    if not ladder:
        return dict(base, available=False, reason=(
            f"no listed {kind} between the {_CNDR_SHORT_DELTA:.2f}Δ short ({ks:g}) "
            f"and the CNDR wing ({kw:g}) to size to max_loss_usd ${cap:,.0f}"))
    tried = []
    for leg in ladder:
        width = abs(ks - leg["strike"])
        econ = _spread_economics(width, [(short, kind)], [(leg, kind)], spot, T, r,
                                 cap, "width")
        tried.append((leg, width, econ))
        if not econ["cap_blocked"]:
            econ["cap_note"] += (f" — widest listed {kind} long between the short "
                                 f"({ks:g}) and the CNDR wing ({kw:g}) that fits your "
                                 f"rule on file ({len(ladder)} rung(s) considered, short held)")
            v = dict(base, available=True, short=short, long=leg, width=width,
                     wing_delta_actual=leg["delta"],
                     estimate_basis=_SPREAD_ESTIMATE_BASIS)
            v.update(econ)
            v["credit_to_width_pct"] = econ["credit_est"] / width * 100.0
            v["prob_itm_short"] = prob_itm(spot, ks, short["iv"], T, r, kind=kind)
            return v
    leg, width, econ = tried[-1]   # the adjacent rung — the narrowest listed wing
    return dict(base, available=False, reason=(
        f"even the adjacent {kind} long ({leg['strike']:g}, width {width:g} from the "
        f"{ks:g} short) has estimated max loss ${econ['max_loss_usd']:,.0f} > "
        f"max_loss_usd ${cap:,.0f}; no listed wing between the short and the CNDR "
        f"wing ({kw:g}) fits your rule on file at this short strike — the short is not moved"))


def _spread_economics(width, shorts, longs, spot, T, r, cap, width_label):
    """Credit ESTIMATE, max loss and cap fit for a defined-risk credit structure.

    credit = Σ BSM(short) − Σ BSM(long), each at the contract's OWN IV
    (`_bsm_price`, q=0 conservative, calendar-day T); max loss = width × 100 −
    credit × 100; `cap_blocked` = max loss > `cap`, ALWAYS shown with the
    arithmetic (the csp_lens convention). With `r` None every rate-dependent
    figure reads None under `credit_note` — the structure never depends on r.
    """
    if r is None:
        return {"credit_est": None, "max_loss_usd": None, "cap_blocked": None,
                "cap_note": None, "credit_note": _SPREAD_RATE_NOTE}
    credit = (sum(_bsm_price(spot, leg["strike"], leg["iv"], T, r, kind=k) for leg, k in shorts)
              - sum(_bsm_price(spot, leg["strike"], leg["iv"], T, r, kind=k) for leg, k in longs))
    max_loss = width * 100.0 - credit * 100.0
    blocked = max_loss > cap
    note = (f"max loss ${max_loss:,.0f} = {width_label} {width:g} × 100 − credit est "
            f"${credit * 100:,.0f} {'>' if blocked else '≤'} max_loss_usd ${cap:,.0f}"
            + (" — over the cap at these CNDR strikes; shown, not re-searched "
               "(G-036 gate-integrity)" if blocked else "")
            + " (credit is an estimate, so the fit is too)")
    return {"credit_est": credit, "max_loss_usd": max_loss, "cap_blocked": blocked,
            "cap_note": note}


def condor_structure(contracts, spot, today, r, max_loss_usd):
    """The CNDR iron condor + its two vertical halves over ONE name's chain (FW-7.16).

    Pure over Polygon v3 snapshot rows (both sides, any expiries). Expiry = the
    listed expiry whose calendar DTE is closest to `_CNDR_DTE_TARGET` (ties →
    the nearer; expired/same-day rows never qualify). Per side the short is the
    contract with |delta| closest to `_CNDR_SHORT_DELTA` and the wing closest
    to `_CNDR_WING_DELTA` — picked ONCE, actual deltas reported, never widened
    or shifted to fit the cap (G-036). Credit is a BSM ESTIMATE at each leg's
    own IV with T = DTE/365 (calendar day-count, the optmath convention —
    quoted IVs reconcile on /365), labelled `estimate_basis`; P(ITM) at the
    short strikes is N(±d2) via `optmath.prob_itm`, never delta (§4e). A side
    that cannot be built says why; the condor then reads unavailable while the
    other vertical still ships. Raises ValueError on an empty chain — never a
    guessed structure.

    `cap_fitted` (v2.13) sits BESIDE the CNDR blocks and never alters them: the
    same shorts, the protective long sized inward from the CNDR wing to the
    widest listed strike whose estimated max loss fits `max_loss_usd` — an
    OWNER sizing rule (`_cap_fit_side`), labelled `basis: cap_fitted_sizing`,
    not evidence.
    """
    from optmath import prob_itm
    t = date.fromisoformat(today) if isinstance(today, str) else today
    dtes = {}
    for c in contracts:
        exp = (c.get("details") or {}).get("expiration_date")
        if not exp:
            continue
        try:
            days = (date.fromisoformat(exp) - t).days
        except ValueError:
            continue
        if days > 0:
            dtes[exp] = days
    if not dtes:
        raise ValueError("no listed expiry with positive DTE in the chain — nothing "
                         "to build on (never guessed)")
    expiry = min(dtes, key=lambda e: (abs(dtes[e] - _CNDR_DTE_TARGET), dtes[e]))
    dte = dtes[expiry]
    T = dte / 365.0   # calendar day-count: quoted IVs reconcile on /365 (optmath)
    rows = [c for c in contracts
            if (c.get("details") or {}).get("expiration_date") == expiry]
    skipped = {}
    put_short, put_wing, put_reason, put_rows = _spread_pick_side(rows, "put", skipped)
    call_short, call_wing, call_reason, call_rows = _spread_pick_side(rows, "call", skipped)

    def vertical(short, wing, kind, reason):
        base = {"directional": True, "directional_note": _SPREAD_DIRECTIONAL_NOTE}
        if reason:
            return dict(base, available=False, reason=reason)
        width = abs(short["strike"] - wing["strike"])
        v = dict(base, available=True, short=short, long=wing, width=width,
                 estimate_basis=_SPREAD_ESTIMATE_BASIS)
        v.update(_spread_economics(width, [(short, kind)], [(wing, kind)], spot, T,
                                   r, max_loss_usd, "width"))
        v["prob_itm_short"] = (None if r is None else
                               prob_itm(spot, short["strike"], short["iv"], T, r, kind=kind))
        return v

    verticals = {
        "put_credit_spread": vertical(put_short, put_wing, "put", put_reason),
        "call_credit_spread": vertical(call_short, call_wing, "call", call_reason),
    }
    if put_reason or call_reason:
        parts = [f"{k} side: {why}" for k, why in
                 (("put", put_reason), ("call", call_reason)) if why]
        condor = {"available": False, "reason": "; ".join(parts)}
    else:
        pw = abs(put_short["strike"] - put_wing["strike"])
        cw = abs(call_short["strike"] - call_wing["strike"])
        condor = {"available": True, "put_short": put_short, "put_long": put_wing,
                  "call_short": call_short, "call_long": call_wing,
                  "put_width": pw, "call_width": cw,
                  "estimate_basis": _SPREAD_ESTIMATE_BASIS}
        condor.update(_spread_economics(
            max(pw, cw), [(put_short, "put"), (call_short, "call")],
            [(put_wing, "put"), (call_wing, "call")], spot, T, r, max_loss_usd,
            "wider wing"))
        if r is None:
            condor["prob_itm_short_put"] = condor["prob_itm_short_call"] = None
        else:
            condor["prob_itm_short_put"] = prob_itm(
                spot, put_short["strike"], put_short["iv"], T, r, kind="put")
            condor["prob_itm_short_call"] = prob_itm(
                spot, call_short["strike"], call_short["iv"], T, r, kind="call")

    # --- cap-fitted variant (v2.13): OWNER sizing beside the CNDR pick ---------
    # The CNDR blocks above are final; this block only READS their shorts/wings.
    cap_fitted = {"basis": _SPREAD_CAP_FIT_BASIS, "basis_note": _SPREAD_CAP_FIT_NOTE}
    if r is None:
        cap_fitted.update(
            available=False, credit_note=_SPREAD_RATE_NOTE,
            reason=("no risk-free rate, so no credit estimate — and the fit is "
                    "max loss = width × 100 − credit × 100 ≤ max_loss_usd, which "
                    "cannot be computed without one (B-005 convention: no "
                    "authored default)"))
    else:
        def fitted(kind, short, wing, reason, eligible):
            if reason:
                return {"directional": True, "directional_note": _SPREAD_DIRECTIONAL_NOTE,
                        "basis": _SPREAD_CAP_FIT_BASIS, "basis_note": _SPREAD_CAP_FIT_NOTE,
                        "available": False,
                        "reason": f"CNDR {kind} side unavailable, no short to hold — {reason}"}
            return _cap_fit_side(eligible, kind, short, wing, spot, T, r, max_loss_usd)

        pcs = fitted("put", put_short, put_wing, put_reason, put_rows)
        ccs = fitted("call", call_short, call_wing, call_reason, call_rows)
        cap_fitted["put_credit_spread"] = pcs
        cap_fitted["call_credit_spread"] = ccs
        if not (pcs["available"] and ccs["available"]):
            parts = [f"{k} side: {v['reason']}" for k, v in (("put", pcs), ("call", ccs))
                     if not v["available"]]
            cap_fitted["condor"] = {"available": False, "reason": "; ".join(parts),
                                    "basis": _SPREAD_CAP_FIT_BASIS,
                                    "basis_note": _SPREAD_CAP_FIT_NOTE}
        else:
            pw, cw = pcs["width"], ccs["width"]
            cf_condor = {"available": True, "basis": _SPREAD_CAP_FIT_BASIS,
                         "basis_note": _SPREAD_CAP_FIT_NOTE,
                         "put_short": put_short, "put_long": pcs["long"],
                         "call_short": call_short, "call_long": ccs["long"],
                         "put_width": pw, "call_width": cw,
                         "wing_delta_actual": {"put": pcs["long"]["delta"],
                                               "call": ccs["long"]["delta"]},
                         "estimate_basis": _SPREAD_ESTIMATE_BASIS}
            cf_condor.update(_spread_economics(
                max(pw, cw), [(put_short, "put"), (call_short, "call")],
                [(pcs["long"], "put"), (ccs["long"], "call")], spot, T, r,
                max_loss_usd, "wider wing"))
            cf_condor["cap_note"] += (" — both wings are the widest listed longs that "
                                      "fit your rule on file per side, shorts held")
            cf_condor["credit_to_width_pct"] = cf_condor["credit_est"] / max(pw, cw) * 100.0
            cf_condor["prob_itm_short_put"] = condor["prob_itm_short_put"]     # same shorts
            cf_condor["prob_itm_short_call"] = condor["prob_itm_short_call"]
            cap_fitted["condor"] = cf_condor
        cap_fitted["management"] = dict(_SPREAD_MANAGEMENT)
    return {
        "expiry": expiry,
        "dte": dte,
        "expiry_note": (f"listed expiry with calendar DTE closest to the "
                        f"{_CNDR_DTE_TARGET}-DTE CNDR target (§4s ST-1); ties → "
                        "the nearer expiry"),
        "expiries_seen": sorted(dtes),
        "day_count": "calendar (T = DTE/365)",
        "condor": condor,
        "verticals": verticals,
        "cap_fitted": cap_fitted,
        "skipped": skipped,
        "management": dict(_SPREAD_MANAGEMENT),
    }


def spread_lens(members, chain_fn, today, r, max_loss_usd, max_loss_usd_single_name=None):
    """FW-7.16 view: one condor + two verticals per member (B-034, RESEARCH §4s).

    `members` are dicts the wiring assembled — {symbol, basis, spot, atm_iv,
    as_of, flags, [basis_note, csp_markers, event_status]}; a member arriving
    with `available: False` (an ETF the hard screens excluded, a failed
    context fetch) is passed through with its reason and costs no fetch.
    `chain_fn(symbol, today, spot) -> (contracts, clipped)` is injected
    (`marketdata.spread_chain` in production). Per-name isolation: one bad
    chain degrades that entry, never the lens. Ordering = input order (the
    fact's ETF order, then csp_lens order) — no ranking, no edge claim.
    """
    entries = []
    for m in members:
        spot, atm_iv = m.get("spot"), m.get("atm_iv")
        em_pct = atm_iv * math.sqrt(_EXPECTED_MOVE_DAYS / 365) if atm_iv else None
        entry = {
            "symbol": m["symbol"],
            "basis": m.get("basis"),
            "spot": spot,
            "atm_iv": atm_iv,
            "as_of": m.get("as_of"),
            "flags": list(m.get("flags") or []),
            "expected_move_30d_pct": em_pct,
            "expected_move_30d_usd": spot * em_pct if (spot and em_pct) else None,
        }
        for extra in ("basis_note", "csp_markers", "event_status"):
            if extra in m:
                entry[extra] = m[extra]
        if m.get("available") is False:
            entry["available"] = False
            entry["reason"] = m.get("reason")
            entries.append(entry)
            continue
        if not spot:  # None AND 0.0: a zero spot is a feed artifact, not a price
            entry["available"] = False
            entry["reason"] = ("spot missing — no strike or estimate can be built "
                               "without it; blocked pending real data, never "
                               "guessed (FW-7.3)")
            entries.append(entry)
            continue
        # QF-032: the fact's max_loss_usd is scoped to the
        # index-ETF members; single-name members size to max_loss_usd_single_name
        # when the fact carries it, else fall back to max_loss_usd and SAY SO.
        single = m.get("basis") == "single_name_extrapolation"
        if single and max_loss_usd_single_name is not None:
            cap, cap_basis = max_loss_usd_single_name, "max_loss_usd_single_name"
        elif single:
            cap, cap_basis = max_loss_usd, ("max_loss_usd (index-ETF cap) — fact has no "
                                            "max_loss_usd_single_name; add it to size "
                                            "single names to her L3 per-trade cap")
        else:
            cap, cap_basis = max_loss_usd, "max_loss_usd"
        entry["cap_basis"] = cap_basis
        entry["cap_applied_usd"] = cap
        try:
            contracts, clipped = chain_fn(m["symbol"], today, spot)
            structure = condor_structure(contracts, spot, today, r, cap)
        except Exception as exc:  # per-name resilience: one bad chain never kills the lens
            entry["available"] = False
            entry["reason"] = f"chain fetch/structure failed: {exc}"
            entries.append(entry)
            continue
        entry.update(structure)
        entry["available"] = True
        entry["clipped"] = clipped
        if clipped:
            entry["clip_note"] = _SPREAD_CLIP_NOTE  # surfaced, never silent
        entries.append(entry)
    return entries


def parse_technical_lens_params(body):
    """Parse the technical-lens-params fact body: `key: value` lines.

    Same never-guess contract as `parse_csp_lens_params` — raises ValueError
    naming exactly what is malformed so the lens reports itself unavailable
    rather than running on invented parameters.

    ONE DELIBERATE DIFFERENCE: `#` comment lines and blank lines are SKIPPED.
    `csp-lens-params` rejects any non-`key: value` line, and that is exactly how
    it was once silently disabled for days when prose was appended to it. Giving
    provenance notes a legal home is cheaper than relying on nobody ever
    annotating an owner-parameter fact again.
    """
    keys = ("rsi_floor", "golden_cross_lens", "death_cross_lens", "cross_lookback_sessions")
    fields = {}
    for i, line in enumerate(body.splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        key = key.strip()
        if not sep or not key or " " in key:
            raise ValueError(f"line {i} is not a 'key: value' line: {line.strip()!r}")
        fields[key] = value.strip()
    unknown = sorted(k for k in fields if k not in keys)
    if unknown:
        raise ValueError(f"unknown key(s): {', '.join(unknown)} — expected {' / '.join(keys)}")
    missing = [k for k in keys if k not in fields]
    if missing:
        raise ValueError(f"missing key(s): {', '.join(missing)}")
    params = {}
    try:
        params["rsi_floor"] = float(fields["rsi_floor"].replace("%", ""))
    except ValueError:
        raise ValueError(f"rsi_floor is not a number: {fields['rsi_floor']!r}") from None
    if not 0 < params["rsi_floor"] < 100:
        raise ValueError(f"rsi_floor must be between 0 and 100: {fields['rsi_floor']!r}")
    try:
        params["cross_lookback_sessions"] = int(fields["cross_lookback_sessions"])
    except ValueError:
        raise ValueError("cross_lookback_sessions is not a whole number: "
                         f"{fields['cross_lookback_sessions']!r}") from None
    if params["cross_lookback_sessions"] <= 0:
        raise ValueError("cross_lookback_sessions must be positive")
    params["golden_cross_lens"] = fields["golden_cross_lens"]
    params["death_cross_lens"] = fields["death_cross_lens"]
    return params


def parse_earnings_calendar(body):
    """Parse the earnings-calendar fact body (B-020 / FW-7.11, G-016 wiring).

    Format — pure `key: value` lines, one name per line, `#` comments and
    blanks skipped (the parse_technical_lens_params conventions):

        TICKER: YYYY-MM-DD, confirmed|estimated[, <free-text source>]

    Returns {TICKER: {"date", "status", "source"}} (source None when the
    optional third segment is absent). Same never-guess contract as the other
    fact parsers: any malformed line raises ValueError NAMING the ticker/line,
    so the scan degrades with the reason rather than run on a misread
    calendar. A duplicated ticker is a CONFLICT to surface, never a case of
    the later line silently winning (the two-conflicting-dates lesson).
    """
    out = {}
    for i, line in enumerate(str(body).splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        ticker, sep, rest = line.partition(":")
        ticker = ticker.strip().upper()
        if not sep or not _TICKER.match(ticker):
            raise ValueError(
                f"line {i} is not a 'TICKER: YYYY-MM-DD, confirmed|estimated"
                f"[, source]' line: {line.strip()!r}")
        if ticker in out:
            raise ValueError(
                f"{ticker} appears twice (line {i}) — two dates for one name "
                "is a conflict to resolve, never a silent overwrite")
        parts = [p.strip() for p in rest.split(",", 2)]
        if len(parts) < 2 or not parts[0] or not parts[1]:
            raise ValueError(
                f"{ticker} (line {i}): expected 'YYYY-MM-DD, "
                f"confirmed|estimated[, source]' after the colon, got {rest.strip()!r}")
        date_s, status = parts[0], parts[1].lower()
        try:
            date.fromisoformat(date_s)
        except ValueError:
            raise ValueError(
                f"{ticker} (line {i}): {parts[0]!r} is not an ISO date "
                "(YYYY-MM-DD)") from None
        if status not in _EVENT_STATUSES:
            raise ValueError(
                f"{ticker} (line {i}): unknown status {parts[1]!r} — expected "
                "'confirmed' or 'estimated' (an estimate never clears FW-1.2)")
        source = parts[2] if len(parts) == 3 and parts[2] else None
        out[ticker] = {"date": date_s, "status": status, "source": source}
    return out


# QF-044: the scan's ATM IV is sampled from the 25-50 DTE
# expiry (marketdata.build_market_context), so a print inside ~50 days inflates
# the rank for every lens, not just overwrite_lens — in one earnings month the
# whole top of the list was event-window IV. Readout caveat only.
_IV_WINDOW_MAX_DAYS = 50
_IV_WINDOW_FLAG = ("VRP CAVEAT: print {date} ({status}, {days}d) sits inside the 25-50d "
                   "ATM-IV sampling window — this spread may be event-window IV, not "
                   "richness; price the TRADED expiry before acting (FW-7.2 caveat)")


# Phase 1 (audit 2026-11-24, owner decision): a CONFIRMED print older than this
# no longer clears the event window. Earnings recur about quarterly, so a line
# this old says nothing about the NEXT print — which may already be inside the
# FW-1.2 window. Past it the entry reads None (unknown), never False.
_STALE_PRINT_DAYS = 60


def attach_event_windows(entries, calendar, today):
    """Stamp dated FW-1.2 event windows onto scan entries (B-020 / FW-7.11).

    Mutates each entry in place: `event_date` / `event_status` /
    `days_to_event` (negative = already printed) / `event_within_15d`, and
    REPLACES the blanket UNCONFIRMED flag only where the calendar has the
    name. Doctrine: only a CONFIRMED date may ever set `event_within_15d` to
    False — an estimate is not a clearance (SKILL.md Workflow 2), so it reads
    None with a confirm-before-entry flag. A confirmed print more than
    `_STALE_PRINT_DAYS` in the past reads None too: it clears nothing about
    the next print. A name absent from the calendar
    keeps the blanket flag and None fields — NEVER guessed. The FW-1.2 gate
    math in filter.py is untouched; this only carries its inputs, dated and
    provenance-marked, onto the read-out.
    """
    t = date.fromisoformat(today) if isinstance(today, str) else today
    for entry in entries:
        info = calendar.get(str(entry.get("symbol", "")).upper())
        if info is None:
            entry["event_date"] = None
            entry["event_status"] = None
            entry["days_to_event"] = None
            entry["event_within_15d"] = None   # unknown is unknown, not clear
            continue                            # absent name: entry stays byte-identical (QF-044 adds nothing)
        days = (date.fromisoformat(info["date"]) - t).days
        entry["event_date"] = info["date"]
        entry["event_status"] = info["status"]
        entry["days_to_event"] = days
        entry["print_in_iv_window"] = 0 <= days <= _IV_WINDOW_MAX_DAYS
        if entry["print_in_iv_window"] and isinstance(entry.get("flags"), list):
            entry["flags"].append(_IV_WINDOW_FLAG.format(
                date=info["date"], status=info["status"], days=days))
        if info["status"] == "estimated":
            entry["event_within_15d"] = None   # an estimate is not a clearance
            flag = (f"event ~{info['date']} (ESTIMATED — never clears FW-1.2; "
                    "confirm before entry)")
        elif -days > _STALE_PRINT_DAYS:
            entry["event_within_15d"] = None   # a stale print is not a clearance
            flag = (f"printed {info['date']} ({-days}d ago, over "
                    f"{_STALE_PRINT_DAYS}d) — next print UNCONFIRMED; this line "
                    "no longer clears FW-1.2, confirm the next earnings date "
                    "before entry")
        elif days < 0:
            entry["event_within_15d"] = False
            flag = (f"printed {info['date']} ({-days}d ago) — post-print "
                    "re-gate candidate")
        elif days <= _EVENT_WINDOW_DAYS:
            entry["event_within_15d"] = True
            flag = (f"EVENT-BLOCKED: earnings {info['date']} (confirmed, "
                    f"{days}d) — FW-1.2")
        else:
            entry["event_within_15d"] = False
            flag = (f"event {info['date']} (confirmed) outside the "
                    f"{_EVENT_WINDOW_DAYS}d window")
        flags = entry.get("flags")
        if isinstance(flags, list):
            try:
                flags[flags.index(_EVENT_FLAG)] = flag   # replace, keep position
            except ValueError:
                flags.append(flag)


def attach_rv_ex_print(entries, contexts):
    """Jump-adjusted RV readout (G-028 / FW-7.12) — a READOUT, never a rule.

    `realized_vol`'s trailing 30-session window keeps an earnings jump in the
    reading for ~30 sessions after the print, polluting `vrp_spread` by a
    measured 4.7-18.9 vol points (the scan's own code path: three names read
    -9.5 -> -2.7, -5.6 -> -0.9 and -16.9 -> +2.0 — a sign flip). Where
    an entry's FW-7.11 event stamp is a CONFIRMED print falling inside the
    trailing RV window, this attaches `rv_ex_print` / `vrp_spread_ex_print` /
    `excluded_print_date` beside the raw numbers, plus a labeled flag. BOTH
    numbers are always shown; the adjustment is a readout on the 30-DAY
    column only, and the RAW 12-month spread (FW-7.2, v2.11) sets every
    ordering — no gate, no threshold, and nothing in `filter` changes.

    Doctrine: an `estimated` date NEVER triggers the adjustment (an estimate
    is not a clearance, FW-7.11); a name with no confirmed print inside the
    window gets no adjusted number at all — never a guess. The exclusion is
    only defensible because the dropped pair is a KNOWN scheduled print:
    blind max-|move| exclusion was explicitly rejected in the G-028
    deliberation (it lowers RV on every name including unscheduled
    informed-flow days — exactly what FW-7.4 calls a red flag, never
    attractiveness). The D/D+1 pair drop is the house session-timing
    convention — see `marketdata.realized_vol_ex_event`.
    """
    from marketdata import realized_vol_ex_event
    by_symbol = {c.get("symbol"): c for c in (contexts or [])}
    for entry in entries:
        if entry.get("event_status") != "confirmed":
            continue                    # estimated or absent: NEVER adjusted
        iv, rv = entry.get("atm_iv"), entry.get("realized_vol")
        if not iv or not rv:
            continue                    # both raw numbers must exist to show adjusted-vs-raw
        dated = (by_symbol.get(entry.get("symbol")) or {}).get("daily_closes")
        if not dated:
            continue                    # no dated bars on this context — nothing to derive
        rv_ex = realized_vol_ex_event(dated, entry["event_date"])
        if rv_ex is None:
            continue                    # print not inside the trailing RV window
        entry["rv_ex_print"] = rv_ex
        entry["vrp_spread_ex_print"] = iv - rv_ex
        entry["excluded_print_date"] = entry["event_date"]
        flag = (f"RV window contains the confirmed {entry['event_date']} print — "
                f"jump-adjusted VRP {100 * (iv - rv_ex):+.1f} vs raw "
                f"{100 * (iv - rv):+.1f} vol pts on the 30-day column (readout "
                f"only, FW-7.12; house convention: print-day pair D/D+1 "
                f"excluded; the rank is set by the RAW 12-month spread, FW-7.2)")
        flags = entry.get("flags")
        if isinstance(flags, list):
            flags.append(flag)


_RECOVERY_WATCH_FACT = "recovery-watch"  # user memory fact: HER roster of fundamentals-passed names waiting out blockers
_RW_VERDICTS = ("pass", "marginal")      # the registry holds PASSES only (RESEARCH §4l)
_RW_STATES = ("active", "dormant")
_RW_REQUIRED = ("verdict", "pass_date", "refresh_by", "source", "state")
_RW_KEYS = _RW_REQUIRED + ("plan",)

_RECOVERY_WATCH_NOTES = (
    "Recovery watch (FW-7.13, G-030 — registry + readout; the roster is HER "
    "call, from the recovery-watch fact). Every listed name carries a "
    "fundamentals verdict ON FILE (pass|marginal only — RESEARCH §4l: an "
    "unscored or failed gate is not a passing gate) and is waiting out "
    "price/vol blockers; the scan joins the registry daily to signals it "
    "ALREADY computes. A fired trigger yields a RE-GATE ON MERITS via the "
    "full §1 path — never an entry prompt: aging can clear the crash flag at "
    "a FLAT price, and clearance is not recovery. Triggers are mechanical "
    "only — crash-flag aging (the workhorse), ATM IV vs her iv_ceiling_pct "
    "ladder (fact header, never defaulted), and the 50/200 golden cross as "
    "CORROBORATION only (G-024 measured crosses firing ~2x/yr universe-wide; "
    "HLD-1 records no out-of-sample predictivity; chart patterns excluded per "
    "G-025). Dormant names stay silent until the crash flag APPEARS. NO "
    "EXPECTED-EDGE CLAIM attaches to anything here.")


def parse_recovery_watch(body):
    """Parse the recovery-watch fact body (G-030 / FW-7.13).

    Format — `#` comments and blanks skipped (the parse_technical_lens_params
    conventions); an OPTIONAL header line carries her buy-ladder ceiling, and
    each name is one line of `key=value` pairs:

        iv_ceiling_pct: 80
        TICKER: verdict=pass|marginal, pass_date=YYYY-MM-DD,
                refresh_by=YYYY-MM-DD, source=<fact-or-report-slug>,
                state=active|dormant[, plan=<fact-slug>]

    Returns {"iv_ceiling_pct": float|None, "names": {TICKER: {...}}}. Same
    never-guess contract as the other fact parsers: any malformed line raises
    ValueError NAMING the ticker/line. Doctrine enforced here, not downstream:
    verdict is ONLY pass|marginal — the watch is a registry of PASSES, and a
    FAIL or INCOMPLETE name may not be listed (RESEARCH §4l: an unscored gate
    is not a passing gate). A duplicated ticker (or header) is a CONFLICT to
    surface, never a case of the later line silently winning. The header is
    HER ladder number: absent means the IV trigger reports unavailable —
    there is no default.
    """
    names = {}
    iv_ceiling = None
    for i, line in enumerate(str(body).splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, rest = line.partition(":")
        key_s = key.strip()
        if sep and key_s.lower() == "iv_ceiling_pct":
            if iv_ceiling is not None:
                raise ValueError(
                    f"iv_ceiling_pct appears twice (line {i}) — one ladder "
                    "number; a conflict to resolve, never a silent overwrite")
            raw = rest.strip().replace("%", "")
            try:
                iv_ceiling = float(raw)
            except ValueError:
                raise ValueError(
                    f"iv_ceiling_pct is not a number: {rest.strip()!r} "
                    f"(line {i})") from None
            if iv_ceiling <= 0:
                raise ValueError(
                    f"iv_ceiling_pct must be positive: {rest.strip()!r} (line {i})")
            continue
        ticker = key_s.upper()
        if not sep or not _TICKER.match(ticker):
            raise ValueError(
                f"line {i} is not an 'iv_ceiling_pct: <n>' header or a "
                "'TICKER: verdict=..., pass_date=..., refresh_by=..., "
                f"source=..., state=...[, plan=...]' line: {line.strip()!r}")
        if ticker in names:
            raise ValueError(
                f"{ticker} appears twice (line {i}) — two watch rows for one "
                "name is a conflict to resolve, never a silent overwrite")
        fields = {}
        for part in rest.split(","):
            k, psep, v = part.partition("=")
            k, v = k.strip(), v.strip()
            if not psep or not k or not v:
                raise ValueError(
                    f"{ticker} (line {i}): {part.strip()!r} is not a "
                    "'key=value' segment")
            if k not in _RW_KEYS:
                raise ValueError(
                    f"{ticker} (line {i}): unknown key {k!r} — expected "
                    f"{', '.join(_RW_KEYS)}")
            if k in fields:
                raise ValueError(f"{ticker} (line {i}): {k!r} appears twice")
            fields[k] = v
        missing = [k for k in _RW_REQUIRED if k not in fields]
        if missing:
            raise ValueError(
                f"{ticker} (line {i}): missing key(s): {', '.join(missing)}")
        if fields["verdict"].lower() not in _RW_VERDICTS:
            raise ValueError(
                f"{ticker} (line {i}): verdict {fields['verdict']!r} may not "
                "be listed — the recovery watch is a registry of PASSES: only "
                "'pass' or 'marginal' belongs here (RESEARCH §4l: an unscored "
                "or failed gate is not a passing gate; run the fundamentals "
                "gate to a pass before a name earns a watch row)")
        for dk in ("pass_date", "refresh_by"):
            try:
                date.fromisoformat(fields[dk])
            except ValueError:
                raise ValueError(
                    f"{ticker} (line {i}): {dk} {fields[dk]!r} is not an ISO "
                    "date (YYYY-MM-DD)") from None
        if fields["state"].lower() not in _RW_STATES:
            raise ValueError(
                f"{ticker} (line {i}): unknown state {fields['state']!r} — "
                "expected 'active' or 'dormant'")
        names[ticker] = {"verdict": fields["verdict"].lower(),
                         "pass_date": fields["pass_date"],
                         "refresh_by": fields["refresh_by"],
                         "source": fields["source"],
                         "state": fields["state"].lower(),
                         "plan": fields.get("plan")}
    return {"iv_ceiling_pct": iv_ceiling, "names": names}


def recovery_watch(watch, contexts, today, cross_lookback_sessions=None,
                   stamped_entries=None):
    """Join the recovery-watch registry to already-computed scan signals (FW-7.13).

    Pure: `watch` is `parse_recovery_watch` output, `contexts` the scan's
    fetched contexts, `stamped_entries` optionally the event-stamped `ranked`
    list (B-020 fields are carried onto watch entries where present). Nothing
    here fetches, re-ranks, or re-derives a threshold: the crash line is
    `filter._CRASH_SPEED_20D` (imported once, top of module), the IV ceiling
    is HER fact header, and the cross lookback is HER technical-lens-params
    number passed in by the caller — absent inputs make that trigger report
    unavailable, never a default.

    TRANSITIONS are the product: an active name whose crash flag is ABSENT
    reads as a RE-GATE ON MERITS prompt (aging can clear the flag at a FLAT
    price; clearance is not recovery); a dormant name reports NOTHING until
    the crash flag APPEARS. Missing return_20d neither fires nor clears the
    crash trigger (FW-1.5 posture). A watched name absent from the scan is
    reported with the reason, never dropped (B-016 convention).
    """
    t = date.fromisoformat(today) if isinstance(today, str) else today
    by_symbol = {c.get("symbol"): c for c in (contexts or [])}
    stamped = {e.get("symbol"): e for e in (stamped_entries or [])}
    ceiling = watch.get("iv_ceiling_pct")
    active, activated, no_context = [], [], []
    n_active = n_dormant = re_gate_prompts = 0

    for sym, w in (watch.get("names") or {}).items():
        if w["state"] == "active":
            n_active += 1
        else:
            n_dormant += 1
        c = by_symbol.get(sym)
        if c is None:
            no_context.append({"symbol": sym, "state": w["state"], "reason":
                               "watched but NO MARKET CONTEXT in this scan "
                               "(not in the watch universe, or its fetch "
                               "failed) — reported, never dropped (B-016); "
                               "triggers cannot be read without a context"})
            continue
        r20 = c.get("return_20d")
        crash = None if r20 is None else r20 < _CRASH_SPEED_20D

        if w["state"] == "dormant":
            if crash:  # only the flag APPEARING breaks a dormant name's silence
                activated.append({
                    "symbol": sym, "state": "dormant", "verdict": w["verdict"],
                    "pass_date": w["pass_date"], "refresh_by": w["refresh_by"],
                    "source": w["source"], "plan": w["plan"],
                    "return_20d": r20, "crash_flag": True,
                    "flags": [f"dormant watch name {sym} crash-flagged — now "
                              "active; re-look triggers armed. Flip its state "
                              "in the recovery-watch fact (owner call) and read "
                              "the crash breadth first (FW-7.9)."],
                })
            continue

        flags = []
        if crash is True:
            flags.append(f"crash flag still present (20d return {r20:+.1%} vs "
                         f"the {_CRASH_SPEED_20D:.0%} line) — blockers stand; "
                         "re-look triggers stay armed")
        elif crash is False:
            re_gate_prompts += 1
            flags.append(f"{sym}: crash flag no longer present — RE-GATE ON "
                         "MERITS at today's prices (aging can clear the flag "
                         "at a FLAT price; clearance is not recovery). Full "
                         "§1 gate path applies.")
        else:
            flags.append("no return_20d on this context — the crash trigger "
                         "is not evaluable; missing data neither fires nor "
                         "clears it (FW-1.5)")

        days_ref = (date.fromisoformat(w["refresh_by"]) - t).days
        if days_ref < 0:
            flags.append(f"verdict stale — refresh before acting on it "
                         f"(refresh_by {w['refresh_by']} was {-days_ref}d "
                         f"ago; the {w['verdict']} verdict of {w['pass_date']} "
                         "no longer speaks for today's fundamentals)")

        entry = {
            "symbol": sym, "state": "active",
            "verdict": w["verdict"], "pass_date": w["pass_date"],
            "refresh_by": w["refresh_by"], "source": w["source"],
            "plan": w["plan"],
            "return_20d": r20, "crash_flag": crash,
            "re_gate": crash is False,
            "days_to_refresh": days_ref, "verdict_stale": days_ref < 0,
            "flags": flags,
        }

        iv = c.get("atm_iv")
        entry["atm_iv"] = iv
        entry["iv_ceiling_pct"] = ceiling
        if ceiling is None:
            entry["iv_below_ceiling"] = None   # unknown is unknown, not clear
            entry["iv_note"] = ("IV trigger unavailable — no iv_ceiling_pct "
                                "header on the recovery-watch fact; her "
                                "buy-ladder ceiling is HER parameter and is "
                                "never given a default")
        elif not iv:  # None AND 0.0: a zero IV is a feed artifact
            entry["iv_below_ceiling"] = None
            entry["iv_note"] = ("atm_iv missing on this context — IV trigger "
                                "not evaluable, never guessed (FW-7.3)")
        else:
            below = iv * 100 <= ceiling
            entry["iv_below_ceiling"] = below
            entry["iv_note"] = (f"ATM IV {iv:.0%} {'at or under' if below else 'over'} "
                                f"her {ceiling:.0f}% ladder ceiling")

        cross_info = c.get("sma_cross") or {}
        since = cross_info.get("sessions_since")
        if cross_lookback_sessions is None:
            entry["golden_cross"] = {"fired": None, "sessions_since": since,
                                     "note": ("cross trigger unavailable — no "
                                              "lookback on hand (technical-lens-params "
                                              "fact missing or malformed); "
                                              "never invented")}
        else:
            fired = bool(cross_info.get("cross") == "golden"
                         and since is not None
                         and since <= cross_lookback_sessions)
            entry["golden_cross"] = {"fired": fired, "sessions_since": since,
                                     "note": ("corroboration ONLY, never a "
                                              "driver (G-024: crosses fire "
                                              "~2x/yr universe-wide; HLD-1: no "
                                              "out-of-sample predictivity)")}

        s = stamped.get(sym)
        if s is not None and s.get("event_date") is not None:
            for k in ("event_date", "event_status", "days_to_event",
                      "event_within_15d"):
                entry[k] = s.get(k)
            if s.get("event_within_15d"):
                flags.append(f"re-gate prompt lands inside the FW-1.2 event "
                             f"window — confirmed print {s['event_date']} in "
                             f"{s['days_to_event']}d; the event gate applies "
                             "to any re-gate verdict")
            else:
                flags.append(f"event window on file: {s['event_date']} "
                             f"({s['event_status']}, {s['days_to_event']:+d}d) "
                             "— FW-1.2 still applies at re-gate time")

        active.append(entry)

    return {
        "active": active,
        "activated": activated,
        "no_context": no_context,
        "breadth": {
            "watched": len(watch.get("names") or {}),
            "active": n_active,
            "dormant": n_dormant,
            "re_gate_prompts": re_gate_prompts,
            "activated": len(activated),
            "no_context": len(no_context),
            "iv_trigger_available": ceiling is not None,
            "cross_lookback_sessions": cross_lookback_sessions,
        },
        "notes": _RECOVERY_WATCH_NOTES,
    }


def _recovery_watch_from_memory(result, contexts, memory_dir, today):
    """G-030 wiring: the roster lives ONLY in the recovery-watch fact (HER call).

    Missing fact → the block reports unavailable naming the fact (the build
    ships with no roster). Malformed fact → the scan still runs; the block
    carries the parse error. The cross lookback is read off the scan's own
    `technical` block (HER technical-lens-params number) — unavailable there
    means the cross trigger reports unavailable here, never an invented one.
    """
    from usermemory import get_fact
    fact = get_fact(memory_dir, _RECOVERY_WATCH_FACT)
    if fact is None:
        return {"available": False, "reason":
                f"memory fact '{_RECOVERY_WATCH_FACT}' not found in {memory_dir}/ — "
                "write it from the owner's stated picks (Workflow 3; body format in "
                "SCREENER.md) to arm the recovery watch. The roster is the OWNER'S "
                "call: no fact means no watch, never a guessed roster."}
    try:
        watch = parse_recovery_watch(fact["body"])
    except ValueError as exc:
        return {"available": False, "reason":
                f"memory fact '{_RECOVERY_WATCH_FACT}' body is malformed — {exc}. "
                "Fix the body (format in SCREENER.md); the scan still ran, "
                "the watch is simply unreadable (never guess data)."}
    tech = result.get("technical") or {}
    lookback = ((tech.get("params") or {}).get("cross_lookback_sessions")
                if tech.get("available") else None)
    block = recovery_watch(watch, contexts, today,
                           cross_lookback_sessions=lookback,
                           stamped_entries=result.get("ranked"))
    block["available"] = True
    block["updated"] = fact.get("updated")   # roster age stays visible
    return block


# --- price-level sweep (B-025 / FW-7.15) -------------------------------------

_PRICE_LEVELS_FACT = "price-levels"  # user memory fact: HER written price levels, one key:value line per level
_PL_DIRS = ("below", "above")
_PL_KINDS = ("close", "manual")
_PL_KEYS = ("level", "dir", "kind", "set", "note")

_PRICE_LEVEL_NOTES = (
    "Written price levels machine-swept from the price-levels fact (FW-7.15, "
    "B-025) — house process, no edge claim. Every daily close SINCE each "
    "level's set date is evaluated, never the latest close only: a "
    "written invalidation once fired on FIVE closes in a row "
    "and the price was back above the level "
    "before anyone looked — a latest-close check reads that tape as NOT "
    "FIRED. A fired level is a REASSESSMENT PROMPT, never an auto-action "
    "(advice only); kind=manual levels are listed for visibility and never "
    "evaluated.")


def parse_price_levels(body):
    """Parse the price-levels fact body (FW-7.15 / B-025).

    Body = PURE key:value lines, one per level, semicolon-separated fields
    (the parse_recovery_watch conventions: `#` comments and blanks skipped,
    malformed raises NAMING the symbol/line, never a silent partial parse —
    prose in a fact body is exactly how one written invalidation became
    machine-unreadable):

        SYMBOL: level=100; dir=below; kind=close; set=YYYY-MM-DD; note=XYZ LEAP invalidation

    `dir` in {below, above}; `kind` in {close, manual}. For kind=close the
    level must be a positive number and `set` an ISO date (the sweep starts
    there). For kind=manual the level may be a free string (e.g.
    `delta 0.25/0.30`) — listed for visibility, NEVER evaluated. Multiple
    levels per symbol are allowed (repeat lines). Returns a list of level
    dicts: {symbol, kind, dir, level, set, note}.
    """
    levels = []
    for i, line in enumerate(str(body).splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, rest = line.partition(":")
        symbol = key.strip().upper()
        if not sep or not _TICKER.match(symbol):
            raise ValueError(
                f"line {i} is not a 'SYMBOL: level=...; dir=...; kind=...; "
                f"set=...[; note=...]' price-level line: {line.strip()!r}. "
                "Prose here is exactly how a written level goes machine-"
                "unread.")
        fields = {}
        for part in rest.split(";"):
            k, psep, v = part.partition("=")
            k, v = k.strip(), v.strip()
            if not psep or not k or not v:
                raise ValueError(
                    f"{symbol} (line {i}): {part.strip()!r} is not a "
                    "'key=value' segment")
            if k not in _PL_KEYS:
                raise ValueError(
                    f"{symbol} (line {i}): unknown key {k!r} — expected "
                    f"{', '.join(_PL_KEYS)}")
            if k in fields:
                raise ValueError(f"{symbol} (line {i}): {k!r} appears twice")
            fields[k] = v
        kind = fields.get("kind", "").lower()
        if kind not in _PL_KINDS:
            raise ValueError(
                f"{symbol} (line {i}): kind {fields.get('kind')!r} — expected "
                f"{' or '.join(_PL_KINDS)} (kind is required; only "
                "kind=close is ever evaluated, kind=manual is listed)")
        if "level" not in fields:
            raise ValueError(f"{symbol} (line {i}): missing key 'level'")
        direction = fields.get("dir", "").lower() or None
        if direction is not None and direction not in _PL_DIRS:
            raise ValueError(
                f"{symbol} (line {i}): dir {fields['dir']!r} — expected "
                f"{' or '.join(_PL_DIRS)}")
        level = fields["level"]
        set_date = fields.get("set")
        if kind == "close":
            if direction is None:
                raise ValueError(
                    f"{symbol} (line {i}): missing key 'dir' (below|above) — "
                    "a close-level has no meaning without a direction")
            try:
                level = float(level)
            except ValueError:
                raise ValueError(
                    f"{symbol} (line {i}): level {fields['level']!r} is not a "
                    "number — kind=close levels are evaluated and must be "
                    "numeric (free-string levels belong to kind=manual)"
                ) from None
            if level <= 0:
                raise ValueError(
                    f"{symbol} (line {i}): level must be positive, got "
                    f"{fields['level']!r}")
            if set_date is None:
                raise ValueError(
                    f"{symbol} (line {i}): missing key 'set' — the sweep "
                    "evaluates every close SINCE the set date and cannot "
                    "start without one")
            try:
                date.fromisoformat(set_date)
            except ValueError:
                raise ValueError(
                    f"{symbol} (line {i}): set {set_date!r} is not an ISO "
                    "date (YYYY-MM-DD)") from None
        levels.append({"symbol": symbol, "kind": kind, "dir": direction,
                       "level": level, "set": set_date,
                       "note": fields.get("note", "")})
    return levels


def price_level_sweep(levels, closes_by_symbol):
    """Sweep written price levels over dated daily closes (FW-7.15 / B-025).

    Pure. `levels` is `parse_price_levels` output; `closes_by_symbol` maps
    symbol -> list of (iso_date, close). NON-NEGOTIABLE: every kind=close
    level is evaluated against EVERY close on/after its `set` date — one
    written invalidation fired on five closes inside a week and the price
    had recovered well above it by the time anyone looked; a latest-close-only check
    reports NOT FIRED and reproduces that exact miss. A recovered price
    never unfires a fired level.

    Returns {"fired", "watch", "manual", "unevaluable", "notes"}:
    fired levels carry first_fired/fired_count/last_close and a message that
    is a REASSESSMENT PROMPT, never an auto-action (advice-only guardrail);
    unfired close-levels land in `watch` with the last close's distance_pct
    to the level; kind=manual entries are listed VERBATIM with a fixed
    "unswept — check by hand" reminder (visibility, never evaluation); a
    close-level whose symbol has no closes supplied is `unevaluable` with
    the reason — never silent.
    """
    fired, watch, manual, unevaluable = [], [], [], []
    for lv in levels or []:
        sym = lv["symbol"]
        if lv["kind"] == "manual":
            manual.append({"symbol": sym, "level": lv["level"],
                           "dir": lv["dir"], "set": lv["set"],
                           "note": lv["note"],
                           "reminder": "unswept — check by hand"})
            continue
        rows = sorted(closes_by_symbol.get(sym) or [], key=lambda r: r[0])
        if not rows:
            unevaluable.append({
                "symbol": sym, "level": lv["level"], "dir": lv["dir"],
                "set": lv["set"], "note": lv["note"],
                "reason": (f"no daily closes supplied for {sym} — not in this "
                           "scan's fetched universe, or its feed returned no "
                           "dated bars. The level is reported, never "
                           "silently skipped (never guess data).")})
            continue
        since = [(d, c) for d, c in rows if d >= lv["set"]]
        below = lv["dir"] == "below"
        hits = [(d, c) for d, c in since
                if (c < lv["level"] if below else c > lv["level"])]
        last_date, last_close = rows[-1]
        if hits:
            fired.append({
                "symbol": sym, "level": lv["level"], "dir": lv["dir"],
                "set": lv["set"], "note": lv["note"],
                "first_fired": hits[0][0], "fired_count": len(hits),
                "last_close": last_close, "last_close_date": last_date,
                "message": (
                    f"{sym}: written level {lv['level']:g} ({lv['dir']}, "
                    f"daily close, set {lv['set']}"
                    + (f", note: {lv['note']}" if lv["note"] else "")
                    + f") FIRED on {len(hits)} close(s) since {lv['set']} — "
                    f"first {hits[0][0]}; last close {last_close:g} "
                    f"({last_date}). REASSESSMENT PROMPT — re-read the "
                    "written thesis/invalidation at today's prices; never an "
                    "auto-action (advice only). A recovered price does not "
                    "unfire a fired level.")})
        else:
            watch.append({"symbol": sym, "level": lv["level"],
                          "dir": lv["dir"], "set": lv["set"],
                          "note": lv["note"], "last_close": last_close,
                          "last_close_date": last_date,
                          "distance_pct": (last_close / lv["level"] - 1.0) * 100.0})
    return {"fired": fired, "watch": watch, "manual": manual,
            "unevaluable": unevaluable, "notes": _PRICE_LEVEL_NOTES}


def _price_levels_from_scan(contexts, memory_dir):
    """B-025 wiring (FW-7.15): the levels live ONLY in the price-levels fact.

    Missing fact → the block reports unavailable naming the fact and the scan
    still runs. Malformed → unavailable carrying the parse error. Closes are
    the scan's ALREADY-FETCHED dated bars (`daily_closes` on each context) —
    no new API calls in v1; a listed symbol the scan did not fetch (or whose
    feed carried no dated bars) reads `unevaluable` with the reason.
    """
    from usermemory import get_fact
    fact = get_fact(memory_dir, _PRICE_LEVELS_FACT)
    if fact is None:
        return {"available": False, "reason":
                f"memory fact '{_PRICE_LEVELS_FACT}' not found in {memory_dir}/ — "
                "write it (Workflow 3; body format in SCREENER.md) to arm the "
                "price-level sweep. A written level outside the fact is "
                "machine-unread: an invalidation once fired on five closes "
                "unnoticed because it lived only in prose."}
    try:
        levels = parse_price_levels(fact["body"])
    except ValueError as exc:
        return {"available": False, "reason":
                f"memory fact '{_PRICE_LEVELS_FACT}' body is malformed — {exc}. "
                "Fix the body (format in SCREENER.md); the scan still ran, "
                "the sweep is simply unreadable (never guess data)."}
    closes = {}
    for c in contexts or []:
        rows = [(r["date"], r["close"]) for r in (c.get("daily_closes") or [])]
        if c.get("symbol") and rows:
            closes[c["symbol"]] = rows
    block = price_level_sweep(levels, closes)
    block["available"] = True
    block["updated"] = fact.get("updated")   # level-registry age stays visible
    return block


def leap_invalidation_gaps(positions, level_lines, today, min_days=365):
    """QF-027: every held long LEAP needs a written
    invalidation in the price-levels fact — one LEAP rode a −17%
    three-week slide with no machine-swept line while the others each had
    one. Pure join, report-only: a gap is an ASK-line (propose a
    support-anchored level for her ratification, Workflow 3), never a level
    the machine authors. ANY line for the symbol counts, kind=manual and
    unevaluable included — this checks presence, not quality. An unreadable
    expiry cannot prove LEAP tenor and is skipped, never guessed."""
    today = date.fromisoformat(today) if isinstance(today, str) else today
    covered = {l.get("symbol") for l in level_lines or [] if isinstance(l, dict)}
    gaps = []
    for p in positions or []:
        opt = p.get("option") or {}
        if (p.get("quantity") or 0) <= 0 or option_side(p) != "long":
            continue
        try:
            tenor = (date.fromisoformat(opt.get("expiration")) - today).days
        except (TypeError, ValueError):
            continue
        if tenor <= min_days or p.get("symbol") in covered:
            continue
        gaps.append({"symbol": p.get("symbol"), "strike": opt.get("strike"),
                     "expiration": opt.get("expiration"), "broker": p.get("broker"),
                     "reason": "held long LEAP with NO line in the price-levels "
                               "fact — propose a support-anchored invalidation "
                               "for her ratification (Workflow 3); ask-line, "
                               "never auto-set"})
    return gaps


# --- dated-plans sweep -------------------------------------------------------

_DATED_PLANS_FACT = "dated-plans"   # user memory fact: HER registry of dated plan items
_DP_KEYS = ("due", "action", "source")
# QF-048: a trigger written as a daily-close price level
# belongs in the machine-swept price-levels fact, never in an unswept manual
# line — one "close back above <level>" line fired 13 sessions unprompted.
_DP_CLOSE_LEVEL = re.compile(
    r"\bclos(?:e|es|ed|ing)\b.{0,30}?\b(?:above|below|under|over)\b.{0,12}?\d",
    re.I)
# A plan slug: fact-slug-shaped (letters/digits, dots/underscores/hyphens).
_DP_SLUG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

_DATED_PLAN_NOTES = (
    "Her dated-plan registry machine-swept from the dated-plans fact — house "
    "process, no edge claim, and never an input to any gate, size, or rank. "
    "An entry stays in `overdue` on EVERY sweep until she edits or removes "
    "its fact line: resolution is HER edit, never an auto-clear. Every line "
    "here is a report/reassessment line, never an auto-action (advice only); "
    "kind=manual plans are trigger-based, listed for visibility, never swept. "
    "The block LEADS the day's first advise/discover readout, before the "
    "lenses, overdue first (SCREENER.md).")


def parse_dated_plans(body):
    """Parse the dated-plans fact body.

    Body = PURE key:value lines, one per plan item, comma-separated fields
    (the parse_price_levels/parse_account_approvals conventions: `#` comments
    and blanks skipped, malformed raises NAMING the slug/line, never a silent
    partial parse — a dated plan living only in prose is exactly the
    duty-without-sweep pattern this build closes):

        SLUG: due=YYYY-MM-DD, action=<short imperative>, source=<plan-fact-slug-or-path>
        SLUG: manual, action=<...>, source=<...>

    `manual` marks a trigger-based item (no date): listed for visibility,
    NEVER swept. `action` and `source` are required on every line; `due` and
    `manual` are mutually exclusive and exactly one is required. Slugs are
    normalized to lowercase; a duplicate slug raises. Nothing is EVER
    auto-extracted from prose — a plan the sweep should see must be a line
    here. Returns a list of dicts: {slug, kind: dated|manual, due, action,
    source}.
    """
    plans, seen = [], set()
    for i, line in enumerate(str(body).splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, rest = line.partition(":")
        slug = key.strip().lower()
        if not sep or not _DP_SLUG.match(slug):
            raise ValueError(
                f"line {i} is not a 'SLUG: due=YYYY-MM-DD, action=..., "
                f"source=...' (or 'SLUG: manual, action=..., source=...') "
                f"dated-plan line: {line.strip()!r}. A plan in prose is "
                "machine-unread — the sweep never auto-extracts.")
        if slug in seen:
            raise ValueError(
                f"{slug} (line {i}): slug appears twice — one line per plan "
                "item; edit the existing line instead")
        fields, manual = {}, False
        for part in rest.split(","):
            part = part.strip()
            if part.lower() == "manual":
                if manual:
                    raise ValueError(
                        f"{slug} (line {i}): 'manual' appears twice")
                manual = True
                continue
            k, psep, v = part.partition("=")
            k, v = k.strip().lower(), v.strip()
            if not psep or not k or not v:
                raise ValueError(
                    f"{slug} (line {i}): {part!r} is not a 'key=value' "
                    "segment (or the bare 'manual' marker)")
            if k not in _DP_KEYS:
                raise ValueError(
                    f"{slug} (line {i}): unknown key {k!r} — expected "
                    f"{', '.join(_DP_KEYS)} or 'manual'")
            if k in fields:
                raise ValueError(f"{slug} (line {i}): {k!r} appears twice")
            fields[k] = v
        if manual and "due" in fields:
            raise ValueError(
                f"{slug} (line {i}): both 'manual' and 'due=' — a plan item "
                "is dated or trigger-based, never both")
        if not manual and "due" not in fields:
            raise ValueError(
                f"{slug} (line {i}): missing 'due=YYYY-MM-DD' (or the "
                "'manual' marker for a trigger-based item)")
        for req in ("action", "source"):
            if req not in fields:
                raise ValueError(f"{slug} (line {i}): missing key {req!r}")
        due = fields.get("due")
        if due is not None:
            try:
                date.fromisoformat(due)
            except ValueError:
                raise ValueError(
                    f"{slug} (line {i}): due {due!r} is not an ISO date "
                    "(YYYY-MM-DD)") from None
        seen.add(slug)
        if manual and _DP_CLOSE_LEVEL.search(fields["action"]) \
                and "price-levels" not in fields["action"].lower():
            raise ValueError(
                f"{slug} (line {i}): a 'manual' line whose trigger is a "
                "daily-close price level is NEVER swept (QF-048) — seed the "
                "level in the price-levels fact and let this line point at it")
        plans.append({"slug": slug, "kind": "manual" if manual else "dated",
                      "due": due, "action": fields["action"],
                      "source": fields["source"]})
    return plans


def dated_plan_sweep(plans, today, upcoming_days=3):
    """Bucket parsed plan items against `today`.

    Pure: `plans` is `parse_dated_plans` output and `today` an ISO date PASSED
    IN (the price_level_sweep convention — no hidden clock; run_scan hands it
    the scan's own `today`). Buckets:

    * `overdue` (due < today) — carries `days_overdue`, sorted most-overdue
      first. An entry PERSISTS here on every sweep until the fact line is
      edited or removed: resolution is HER edit, never an auto-clear.
    * `due_today` (due == today).
    * `upcoming` (today < due <= today + `upcoming_days`, default 3) — carries
      `days_until`.
    * `manual` — trigger-based items, listed verbatim, never swept.

    `counts` also carries `beyond_window` (dated items past the upcoming
    window — counted, not listed) and `total`, so nothing is silently
    invisible. Every message is a report line, never an auto-action.
    """
    t = date.fromisoformat(today)
    if upcoming_days < 0:
        raise ValueError(f"upcoming_days must be >= 0, got {upcoming_days!r}")
    overdue, due_today, upcoming, manual = [], [], [], []
    beyond = 0
    for p in plans or []:
        base = {"slug": p["slug"], "action": p["action"],
                "source": p["source"]}
        if p["kind"] == "manual":
            manual.append({**base, "reminder": "unswept — check by hand"})
            continue
        d = date.fromisoformat(p["due"])
        entry = {**base, "due": p["due"]}
        if d < t:
            n = (t - d).days
            entry["days_overdue"] = n
            entry["message"] = (
                f"{p['slug']}: due {p['due']}, {n} day(s) overdue — "
                f"{p['action']} (source: {p['source']}). Standing on every "
                "sweep until the dated-plans fact line is edited or removed "
                "— resolution is her edit, never an auto-clear; a report "
                "line, never an auto-action (advice only).")
            overdue.append(entry)
        elif d == t:
            due_today.append(entry)
        elif (d - t).days <= upcoming_days:
            entry["days_until"] = (d - t).days
            upcoming.append(entry)
        else:
            beyond += 1
    overdue.sort(key=lambda e: (-e["days_overdue"], e["slug"]))
    due_today.sort(key=lambda e: e["slug"])
    upcoming.sort(key=lambda e: (e["due"], e["slug"]))
    return {"overdue": overdue, "due_today": due_today, "upcoming": upcoming,
            "manual": manual, "upcoming_days": upcoming_days,
            "counts": {"overdue": len(overdue), "due_today": len(due_today),
                       "upcoming": len(upcoming), "manual": len(manual),
                       "beyond_window": beyond, "total": len(plans or [])},
            "notes": _DATED_PLAN_NOTES}


def _dated_plans_from_memory(memory_dir, today):
    """Wiring: the registry lives ONLY in the dated-plans fact.

    Missing fact → the block reports unavailable naming the fact and the scan
    still runs (the earnings-calendar/recovery-watch convention). Malformed →
    unavailable carrying the parse error. When available, the block carries
    the fact's `updated` stamp so registry age stays visible.
    """
    from usermemory import get_fact
    fact = get_fact(memory_dir, _DATED_PLANS_FACT)
    if fact is None:
        return {"available": False, "reason":
                f"memory fact '{_DATED_PLANS_FACT}' not found in {memory_dir}/ — "
                "write it (Workflow 3; line format in SCREENER.md) to arm the "
                "dated-plans sweep. A dated plan outside the fact is machine-"
                "unread: a duty with no sweep behind it gets missed "
                "(never guess data)."}
    try:
        plans = parse_dated_plans(fact["body"])
    except ValueError as exc:
        return {"available": False, "reason":
                f"memory fact '{_DATED_PLANS_FACT}' body is malformed — {exc}. "
                "Fix the body (format in SCREENER.md); the scan still ran, "
                "the sweep is simply unreadable (never guess data)."}
    block = dated_plan_sweep(plans, today)
    block["available"] = True
    block["updated"] = fact.get("updated")   # registry age stays visible
    return block


# --- news lens (G-029 / FW-7.14) ---------------------------------------------

# LABELED OPERATIONAL CONVENTION (RESEARCH §5c class — an engineering
# vocabulary, NOT a verified strategy claim; approved as a labeled convention
# in the G-029 deliberation). These regexes are the deterministic
# unusual-filter over title + description + keywords. Fail-safe by
# construction: a class this vocabulary misses degrades to the STATUS QUO — no
# readout, exactly what the scan showed before the lens existed — never to
# wrong advice; a false positive costs one extra line in a readout that feeds
# nothing (no gate, no sizing, no ranking; FW-7.14).
_UNUSUAL_NEWS_CLASSES = (
    ("M&A / stake-building", re.compile(
        r"\bm&a\b|\bacquisitions?\b|\bacquir(?:es?|ed|ing)\b|\bmergers?\b|"
        r"\btakeovers?\b|\btender offers?\b|\bactivist\b|\b13-?d\b|\bstakes?\b",
        re.IGNORECASE)),
    ("forced liquidation / unwind", re.compile(
        r"\bforced liquidations?\b|\bmargin calls?\b|\bunwind(?:s|ing)?\b|"
        r"\bfire sales?\b", re.IGNORECASE)),
    ("bankruptcy / default", re.compile(
        r"\bbankruptc\w+\b|\bchapter 11\b|\bdefault(?:s|ed|ing)?\b",
        re.IGNORECASE)),
    ("regulatory / legal", re.compile(
        r"\bdoj\b|\bftc\b|\bantitrust\b|\binvestigations?\b|\bprobes?\b|"
        r"\blawsuits?\b|\bsettlements?\b", re.IGNORECASE)),
    ("guidance", re.compile(
        r"\bguidance\b.{0,40}?\b(?:cut|cuts|lowered|withdrawn|withdraws|pulled)\b|"
        r"\b(?:cuts?|lowers?|withdraws?|pulls?)\b.{0,40}?\bguidance\b|"
        r"\bpreannounc\w+\b|\bprofit warnings?\b", re.IGNORECASE)),
    ("management departure", re.compile(
        r"\b(?:ceo|cfo)\b(?:\W+\w+){0,6}?\W+(?:depart\w*|resign\w*|"
        r"step(?:s|ped)?\s+down|stepping\s+down|exit\w*|ousted)\b",
        re.IGNORECASE)),
    ("short report", re.compile(
        r"\bshort[- ]sellers?\b|\bshort reports?\b", re.IGNORECASE)),
    # QF-061: a supply deal between two companies
    # touched two HELD names and matched nothing above. Tight on
    # purpose: a verb of commitment + deal/agreement/contract, or partner /
    # selects / taps / teams up. Bare "deal" and "collaboration" stay out
    # (routine coverage). Readout only, like every class here.
    ("commercial partnership / supply deal", re.compile(
        r"\b(?:signs?|signed|strikes?|struck|inks?|inked|wins?|won|awards?|"
        r"awarded)\b(?:\W+\w+){0,4}?\W+(?:deal|agreement|contract)s?\b|"
        r"\bsupply (?:deal|agreement|contract)s?\b|\bpartners? (?:with|to)\b|"
        r"\bpartnership\b|\b(?:selects?|selected|taps?|tapped)\b"
        r"(?:\W+\w+){0,3}?\W+to\s+(?:supply|build|power|provide|accelerate)\b|"
        r"\bteams? up with\b", re.IGNORECASE)),
    # QF-063: a held name's multi-billion private placement surfaced
    # under the wrong class. A dollar amount next to invest / stake /
    # placement, or the phrase "private placement". Bare "invest" stays out
    # (every listicle says it).
    ("strategic investment / private placement", re.compile(
        r"\bprivate placements?\b|"
        r"\binvest(?:s|ed|ing|ment)?\b(?:\W+\w+){0,3}?\W+\$\s?\d[\d.,]*\s?(?:billion|million|bn|mn|b|m)\b|"
        r"\$\s?\d[\d.,]*\s?(?:billion|million|bn|mn|b|m)\b(?:\W+\w+){0,4}?\W+(?:investment|stake|placement)s?\b|"
        r"\btakes? (?:a|an)\b(?:\W+\w+){0,3}?\W+stake\b", re.IGNORECASE)),
    # QF-063: product launches - a held name's product GA release matched
    # nothing. ISSUER-WIRE PUBLISHERS ONLY (gated in _unusual_news_class):
    # the same verbs on a Fool/Zacks piece are listicle filler.
    ("product launch (issuer wire)", re.compile(
        r"\bgeneral availability\b|\bgenerally available\b|\bnow shipping\b|"
        r"\b(?:launch(?:es|ed)?|unveil(?:s|ed)?|debut(?:s|ed)?|introduc(?:es|ed))\b"
        r"(?:\W+\w+){0,6}?\W+(?:processors?|chips?|platforms?|products?|gpus?|cpus?|"
        r"accelerators?|systems?|services?|models?)\b", re.IGNORECASE)),
)

# QF-063: classes that only count on an issuer wire (press-release publishers).
_ISSUER_WIRE_ONLY_CLASSES = {"product launch (issuer wire)"}
_ISSUER_WIRE_PUBLISHERS = re.compile(
    r"globe\s?newswire|business\s?wire|pr\s?newswire|accesswire|newsfile", re.IGNORECASE)


def _publisher_name(article):
    pub = article.get("publisher")
    if isinstance(pub, dict):
        return str(pub.get("name") or "")
    return str(pub or "")

# Same §5c-class convention: keywords that mark a DISCRETE event for the
# negative-sentiment pass-through (matched against the article's `keywords`
# field only). Routine tags (markets, price target, weekly recap, listicles)
# are deliberately absent — routine coverage stays out.
_DISCRETE_EVENT_KEYWORDS = re.compile(
    r"\brecalls?\b|\bhalts?\b|\bhalted\b|\bbreach\w*\b|\bcyber\w*\b|"
    r"\bhack\w*\b|\boutages?\b|\bfraud\w*\b|\brestatements?\b|\bdelist\w*\b|"
    r"\bsanction\w*\b|\bexport (?:ban|curb|control)s?\b|\bstrikes?\b|"
    r"\blayoffs?\b|\bexplosion\w*\b|\baccidents?\b", re.IGNORECASE)

_NEWS_LENS_MAX_ENTRIES = 10        # §5c operational cap per scan (readability), not a strategy number
_NEWS_FALLBACK_LOOKBACK_DAYS = 2   # §5c operational window when no prior scan stamp exists
_NEWS_FETCH_LIMIT = 50             # §5c per-name page size on the news endpoint

_NEWS_NOTES = (
    "Unusual-news readout over HELD names (FW-7.14, G-029). READOUT ONLY — "
    "risk posture and context, never directional timing (RESEARCH §4i): it "
    "never feeds gates, sizing, or ranking, and no directional-timing claim "
    "attaches to any entry. The surfaced classes are a labeled operational "
    "vocabulary (§5c class), fail-safe by construction: a filter miss "
    "degrades to the status quo — no readout — never wrong advice. Routine "
    "coverage (price-move recaps, analyst price-target changes, listicles) "
    "is filtered out on purpose. A single-source story carries "
    "unconfirmed=true — verify it before treating it as fact. Zero entries "
    "means nothing unusual was seen over held names: silence is the design "
    "(FW-7.13 posture). Headlines are the publisher's words, never the "
    "system's; a surfaced story is a prompt to read the source, never a "
    "verdict on the name.")


def _unusual_news_class(article, held_symbol):
    """The deterministic unusual-filter: matched class label, or None.

    Two paths, in order: (1) the class vocabulary over title + description +
    keywords; (2) the pass-through for an article whose per-ticker sentiment
    insight for THIS held name is negative AND whose keywords name a discrete
    event. No sentiment score ever reaches the output — the insight is a
    boolean filter input here, nothing more (approved scope, G-029).
    """
    text = " ".join(str(part) for part in (
        article.get("title"), article.get("description"),
        " ".join(str(k) for k in article.get("keywords") or [])) if part)
    for label, pattern in _UNUSUAL_NEWS_CLASSES:
        if pattern.search(text):
            if (label in _ISSUER_WIRE_ONLY_CLASSES
                    and not _ISSUER_WIRE_PUBLISHERS.search(_publisher_name(article))):
                continue  # QF-063: launch verbs on a non-issuer publisher = filler
            return label
    kw_text = " ".join(str(k) for k in article.get("keywords") or [])
    if kw_text and _DISCRETE_EVENT_KEYWORDS.search(kw_text):
        for ins in article.get("insights") or []:
            if (str(ins.get("ticker", "")).upper() == held_symbol
                    and str(ins.get("sentiment", "")).lower() == "negative"):
                return "negative-sentiment discrete event"
    return None


def news_lens(positions, news_fn, today, since):
    """Unusual-news readout over HELD names (G-029 / FW-7.14). Readout only.

    Held names are every OPEN position's symbol — equity and option underliers
    alike (`datastore.is_open`; the store records option positions under the
    underlier's symbol). One `news_fn(ticker, published_gte, limit)` call per
    held name, articles deduplicated by id across tickers (one article tags
    many names), then the deterministic unusual-filter. Per-name isolation:
    one failing fetch degrades that name (reported under `fetch_failures`
    with the reason), never the lens or the scan. Entries are capped at
    `_NEWS_LENS_MAX_ENTRIES` newest-first — the oldest are dropped and the
    drop count reported, never silent. A single-source story (no second
    surfaced article on the same name + class in this scan) is labeled
    `unconfirmed: true`. Zero hits return an available-but-empty block: the
    read-out stays SILENT (FW-7.13's "silence is the design"). Nothing here
    reads or writes `ranked`, any lens, or any gate input — test-enforced
    byte-identity with and without news hits.
    """
    held = sorted({str(p.get("symbol")).upper() for p in (positions or [])
                   if p.get("symbol") and is_open(p)})
    entries, failures = [], []
    seen = set()
    articles_seen = 0
    for sym in held:
        try:
            articles = news_fn(sym, since, _NEWS_FETCH_LIMIT) or []
        except Exception as exc:  # per-name isolation: one bad fetch never kills the lens
            failures.append({"symbol": sym, "reason": (
                f"news fetch failed: {exc} — this name's window went unread; "
                "the other names and the scan are unaffected (per-name "
                "isolation)")})
            continue
        articles_seen += len(articles)
        for a in articles:
            key = a.get("id") or (a.get("article_url"), a.get("published_utc"))
            if key in seen:
                continue                    # already surfaced via another ticker
            label = _unusual_news_class(a, sym)
            if label is None:
                continue                    # routine coverage stays out
            seen.add(key)
            tagged = {str(t).upper() for t in a.get("tickers") or []}
            desc = str(a.get("description") or a.get("title") or "").strip()
            entries.append({
                "tickers": sorted(tagged & set(held)) or [sym],
                "published": a.get("published_utc"),
                "publisher": (a.get("publisher") or {}).get("name"),
                "article_url": a.get("article_url"),
                "description": desc.splitlines()[0] if desc else None,
                "matched_class": label,
            })
    # Single-source labeling: corroboration = a SECOND surfaced article in this
    # scan naming the same held ticker and the same class (deterministic; a
    # story's wire pickups land as separate ids from separate publishers).
    pair_counts = {}
    for e in entries:
        for t in e["tickers"]:
            pair_counts[(t, e["matched_class"])] = \
                pair_counts.get((t, e["matched_class"]), 0) + 1
    for e in entries:
        single = all(pair_counts[(t, e["matched_class"])] < 2
                     for t in e["tickers"])
        e["unconfirmed"] = single
        if single:
            e["source_note"] = ("UNCONFIRMED — single-source story; verify it "
                                "before treating it as fact")
    entries.sort(key=lambda e: e["published"] or "", reverse=True)
    shown = entries[:_NEWS_LENS_MAX_ENTRIES]
    dropped = len(entries) - len(shown)
    return {
        "entries": shown,
        "since": since,
        "fetch_failures": failures,
        "breadth": {
            "held_names": len(held),
            "fetched": len(held) - len(failures),
            "failed_fetches": len(failures),
            "articles_seen": articles_seen,
            "surfaced": len(entries),
            "shown": len(shown),
            "dropped_oldest": dropped,
            "cap": _NEWS_LENS_MAX_ENTRIES,
        },
        "notes": _NEWS_NOTES,
    }


def _news_since(store_dir, today):
    """The news window's start: the LAST scan stamp's date, else 2 days back.

    Read BEFORE `run_scan` writes today's stamp, so it names the previous
    scan — the window covers exactly the gap since the book was last read.
    The fallback is a §5c operational window, not a strategy number.
    """
    t = date.fromisoformat(today) if isinstance(today, str) else today
    try:
        with open(os.path.join(store_dir, "scan", "last_scan.json")) as f:
            return str(json.load(f)["as_of"])
    except Exception:
        return (t - timedelta(days=_NEWS_FALLBACK_LOOKBACK_DAYS)).isoformat()


def _news_lens_from_scan(store_dir, today, news_fn=None):
    """G-029 wiring: held names from the store, feed from Polygon by default.

    Per-block isolation, the overwrite_lens convention: an unreadable store, a
    missing POLYGON_API_KEY, or a lens failure reports the block unavailable
    WITH the reason — the scan itself never dies on its news. The default
    client is constructed lazily and only when there ARE held names, so a
    bookless scan (and every hermetic test) makes no network attempt.
    """
    try:
        from datastore import load_positions
        positions = load_positions(store_dir)
    except Exception as exc:
        return {"available": False, "reason":
                f"could not read positions from {store_dir}/: {exc}"}
    since = _news_since(store_dir, today)
    if news_fn is None:
        if any(p.get("symbol") and is_open(p) for p in positions):
            try:
                from marketdata import PolygonClient
                news_fn = PolygonClient().news
            except Exception as exc:
                return {"available": False, "reason": (
                    f"news feed unavailable: {exc} — the scan still ran; the "
                    "held-name news window is simply unread (per-block "
                    "isolation)")}
        else:
            def news_fn(ticker, published_gte, limit):
                return []                   # no held names -> nothing to fetch
    try:
        block = news_lens(positions, news_fn, today, since)
    except Exception as exc:  # per-block isolation, same as every other lens
        return {"available": False, "reason": f"news lens failed: {exc}"}
    block["available"] = True
    return block


def _event_windows_from_memory(result, memory_dir, today):
    """B-020 wiring: the calendar lives ONLY in the `earnings-calendar` fact.

    Missing or malformed fact → the scan still runs; a top-level
    `earnings_calendar` note names the fact and the problem (the csp_lens
    unavailable convention) and every entry keeps the blanket UNCONFIRMED
    flag with None event fields. When available, the note carries the fact's
    `updated` stamp so calendar age stays visible in every read-out.
    """
    from usermemory import get_fact
    calendar = {}
    fact = get_fact(memory_dir, _EARNINGS_FACT)
    if fact is None:
        note = {"available": False, "reason":
                f"memory fact '{_EARNINGS_FACT}' not found in {memory_dir}/ — "
                "write it (Workflow 3; body format in SCREENER.md: 'TICKER: "
                "YYYY-MM-DD, confirmed|estimated[, source]' lines) to put dated "
                "event windows on scan entries. Until then every entry keeps "
                "the blanket UNCONFIRMED flag (never guess data)."}
    else:
        try:
            calendar = parse_earnings_calendar(fact["body"])
        except ValueError as exc:
            note = {"available": False, "reason":
                    f"memory fact '{_EARNINGS_FACT}' body is malformed — {exc}. "
                    "Fix the body (format in SCREENER.md); every entry keeps "
                    "the blanket UNCONFIRMED flag (never guess data)."}
        else:
            note = {"available": True, "count": len(calendar),
                    "updated": fact.get("updated")}
    result["earnings_calendar"] = note
    # leap_lens entries are the SAME dicts as their ranked twins (see screen),
    # so stamping `ranked` covers them without double-processing.
    targets = list(result.get("ranked") or [])
    csp = result.get("csp_lens") or {}
    if csp.get("available"):
        targets.extend(csp.get("entries") or [])
    overwrite = result.get("overwrite_lens") or {}
    targets.extend(overwrite.get("candidates") or [])
    # FW-7.16: single-name spread entries carry their own (copied) flag lists
    # and get the same dated stamp; ETF entries read a fixed `event_status`.
    spread = result.get("spread_lens") or {}
    if spread.get("available"):
        targets.extend(e for e in (spread.get("entries") or [])
                       if e.get("basis") == "single_name_extrapolation")
    attach_event_windows(targets, calendar, today)
    return calendar     # B-039: the share_path block joins the same calendar


_TECH_READOUT_FIELDS = ("spot", "as_of", "price_regime", "return_20d", "rsi_14",
                        "sma_50", "sma_200", "pct_vs_sma50", "pct_vs_sma200",
                        "sma50_vs_sma200", "sma_cross")


def technical_readout(contexts):
    """Per-name DESCRIPTIVE technical readout over ALL fetched contexts (QF-049).

    The `technical` lenses only persist a name when it trips one of her
    params, and `ranked` only carries hard-filter survivors — so two names
    dropped at the liquidity screen once had no RSI / SMA
    numbers anywhere in the scan and were pulled by hand. This block carries
    the B-015 fields for every context, ranked or excluded: numbers only, no
    threshold, no filter, no verdict, no edge claim; a missing field reads
    None (cold start / too few bars), never 0.
    """
    entries = []
    for c in contexts:
        sym = c.get("symbol")
        if not sym:
            continue
        entry = {k: c.get(k) for k in _TECH_READOUT_FIELDS}
        entry["symbol"] = sym
        entries.append(entry)
    entries.sort(key=lambda e: e["symbol"])
    return {"available": True, "count": len(entries), "entries": entries,
            "note": ("DESCRIPTIVE readout over every fetched context incl. names the "
                     "options lenses exclude (QF-049) — B-015: numbers only, no "
                     "threshold, no filter, no edge claim; None = not computed")}


# --- share-path block (B-039 — the Share-Path Checklist, QF-050, as a READOUT) ---

_SHARE_CAMPAIGNS_FACT = "share-campaigns"  # user memory fact: HER staged-share roster, one key:value line per name
_SC_VENUES = ("rollover", "hsa", "tradestation", "robinhood", "blink", "roth")
_SC_VERDICTS = ("pass", "marginal", "fail", "incomplete")   # fail/incomplete ARE listed: leg 1 reads them "no lot"
_SC_REQUIRED = ("venue", "verdict", "pass_date", "refresh_by", "source", "held", "target")
_SC_MARGIN_KEYS = ("gross_margin", "net_margin", "margin_basis", "margin_asof")  # QF-056: optional, ALL-OR-NONE; echoed beside leg 1 as numbers only
_SP_HAND_LEGS = {   # legs 5-7: UNADDRESSED by design, fixed reasons — never computed here
    "concentration": "cluster line stated by hand",
    "venue_cash": "no cash store record",
    "sizing": "per-name RV vs portfolio median not computed here",
}
_SHARE_PATH_NOTES = (
    "READOUT of the Share-Path Checklist (RISK-LEVELS.md, QF-050) over HER "
    "share-campaigns roster, in roster order — no ordering key, no edge claim "
    "(G-045/G-048: shares have no premium to order on; RESEARCH §4 names no "
    "key). Legs 5-7 (concentration, venue+cash, sizing) stay UNADDRESSED by "
    "design — leg 5 until her level-to-concentration line is stated (G-045), "
    "legs 6-7 until a cash store record exists; state them by hand. 'LEGS OPEN' "
    "means legs 1, 2 and 8 did not close the path; a leg-3 FAIL rides in the "
    "entry and the hand-stated legs still decide. Never an order (advice only).")


def parse_share_campaigns(body):
    """Parse the share-campaigns fact body (B-039). Roster ORDER is file order.

    One line per name, semicolon-separated (the parse_price_levels shape),
    `#` comments and blanks skipped; every key required; malformed raises
    NAMING the symbol/line/field (the proven parse_* never-guess contract):

        SYMBOL: venue=<rollover|hsa|tradestation|robinhood|blink|roth>; verdict=<pass|marginal|fail|incomplete>;
                pass_date=YYYY-MM-DD; refresh_by=YYYY-MM-DD; source=<fact-slug>; held=<int>; target=<int>

    Unlike recovery-watch, fail/incomplete verdicts ARE listed — a campaign
    she is still deciding on is on the roster and leg 1 reads it "no lot".
    """
    roster, seen = [], set()
    for i, line in enumerate(str(body).splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, rest = line.partition(":")
        symbol = key.strip().upper()
        if not sep or not _TICKER.match(symbol):
            raise ValueError(
                f"line {i} is not a 'SYMBOL: venue=...; verdict=...; pass_date=...; "
                f"refresh_by=...; source=...; held=...; target=...' share-campaign "
                f"line: {line.strip()!r}")
        if symbol in seen:
            raise ValueError(f"{symbol} appears twice (line {i}) — one campaign row "
                             "per name; a conflict to resolve, never a silent overwrite")
        fields = {}
        for part in rest.split(";"):
            k, psep, v = part.partition("=")
            k, v = k.strip(), v.strip()
            if not psep or not k or not v:
                raise ValueError(f"{symbol} (line {i}): {part.strip()!r} is not a 'key=value' segment")
            if k not in _SC_REQUIRED and k not in _SC_MARGIN_KEYS:
                raise ValueError(f"{symbol} (line {i}): unknown key {k!r} — expected {', '.join(_SC_REQUIRED)}"
                                 f" (optional: {', '.join(_SC_MARGIN_KEYS)})")
            if k in fields:
                raise ValueError(f"{symbol} (line {i}): {k!r} appears twice")
            fields[k] = v
        missing = [k for k in _SC_REQUIRED if k not in fields]
        if missing:
            raise ValueError(f"{symbol} (line {i}): missing key(s): {', '.join(missing)}")
        if fields["venue"].lower() not in _SC_VENUES:
            raise ValueError(f"{symbol} (line {i}): venue {fields['venue']!r} — expected one of {', '.join(_SC_VENUES)}")
        if fields["verdict"].lower() not in _SC_VERDICTS:
            raise ValueError(f"{symbol} (line {i}): verdict {fields['verdict']!r} — expected one of {', '.join(_SC_VERDICTS)}")
        for dk in ("pass_date", "refresh_by"):
            try:
                date.fromisoformat(fields[dk])
            except ValueError:
                raise ValueError(f"{symbol} (line {i}): {dk} {fields[dk]!r} is not an ISO date (YYYY-MM-DD)") from None
        for nk in ("held", "target"):
            if not fields[nk].isdigit():
                raise ValueError(f"{symbol} (line {i}): {nk} {fields[nk]!r} is not a whole share count")
        present = [k for k in _SC_MARGIN_KEYS if k in fields]
        margins = None
        if present:
            if len(present) != len(_SC_MARGIN_KEYS):
                raise ValueError(f"{symbol} (line {i}): margin keys are all-or-none — got {', '.join(present)}, "
                                 f"need {', '.join(_SC_MARGIN_KEYS)} (a number never travels without its basis and date)")
            try:
                margins = {"gross_margin": float(fields["gross_margin"]), "net_margin": float(fields["net_margin"])}
            except ValueError:
                raise ValueError(f"{symbol} (line {i}): gross_margin/net_margin must be numbers (percent) — "
                                 f"got {fields['gross_margin']!r} / {fields['net_margin']!r}") from None
            try:
                date.fromisoformat(fields["margin_asof"])
            except ValueError:
                raise ValueError(f"{symbol} (line {i}): margin_asof {fields['margin_asof']!r} is not an ISO date (YYYY-MM-DD)") from None
            margins.update(margin_basis=fields["margin_basis"], margin_asof=fields["margin_asof"])
        seen.add(symbol)
        roster.append({"symbol": symbol, "venue": fields["venue"].lower(),
                       "verdict": fields["verdict"].lower(), "pass_date": fields["pass_date"],
                       "refresh_by": fields["refresh_by"], "source": fields["source"],
                       "held": int(fields["held"]), "target": int(fields["target"]),
                       "margins": margins})
    return roster


def _sp_level_lines(price_levels, symbol, direction):
    """(fired, watch) kind=close lines for one name/direction, file order kept."""
    pick = lambda key: [l for l in (price_levels.get(key) or [])
                        if l.get("symbol") == symbol and l.get("dir") == direction]
    return pick("fired"), pick("watch")


def share_path(roster, contexts, price_levels, crash_speed, today, earnings=None):
    """The Share-Path Checklist legs, PASS / FAIL / UNADDRESSED per name (B-039).

    Pure join over blocks the scan already computed; nothing is re-derived
    and nothing is ordered. `roster` is parse_share_campaigns output,
    `price_levels` the scan's price_levels block, `crash_speed` its
    crash_speed block, `earnings` the parsed earnings-calendar dict (None =
    fact unavailable). Legs 5-7 are reported UNADDRESSED with fixed reasons.
    """
    t = date.fromisoformat(today) if isinstance(today, str) else today
    by_sym = {c.get("symbol"): c for c in contexts or [] if isinstance(c, dict)}
    crashing = {e.get("symbol") for e in (crash_speed or {}).get("crashing") or []}
    pl_up = bool((price_levels or {}).get("available", True)) and price_levels is not None
    pl_down = f"price_levels block unavailable — {(price_levels or {}).get('reason')}; legs 3/8/9 need its lines"
    entries = []
    for r in roster:
        sym, c = r["symbol"], by_sym.get(r["symbol"])
        legs = {}
        # leg 1 — fundamentals (verdict from the roster, her fact named in `source`)
        stale = t > date.fromisoformat(r["refresh_by"])
        f = {"verdict": r["verdict"], "pass_date": r["pass_date"], "refresh_by": r["refresh_by"],
             "verdict_stale": stale, "source": r["source"],
             "margins": r.get("margins")}   # QF-056: numbers only, never a status input (B-015)
        if stale:
            f.update(status="UNADDRESSED", note=f"verdict stale — refresh_by {r['refresh_by']} passed; re-run the gate before any tranche")
        elif r["verdict"] == "fail":
            f.update(status="FAIL", note="fundamentals FAIL — no lot (cheap price never rescues an open gate)")
        elif r["verdict"] == "incomplete":
            f.update(status="UNADDRESSED", note="fundamentals incomplete — no lot until the gate closes")
        else:
            f.update(status="PASS", note=("marginal — conviction line stated at the tranche"
                                          if r["verdict"] == "marginal" else "fundamentals PASS inside refresh_by"))
        legs["fundamentals"] = f
        # leg 2 — decline speed (same source as crash_speed: the context's return_20d)
        r20 = c.get("return_20d") if c else None
        d = {"return_20d": r20, "crash_flag": (sym in crashing) if c else None}
        if c is None:
            d.update(status="UNADDRESSED", note="not in this scan's fetched contexts — add it to the universe")
        elif r20 is None:
            d.update(status="UNADDRESSED", note="no return_20d on this context — missing data neither fires nor clears FW-1.5")
        elif r20 < _CRASH_SPEED_20D:
            d.update(status="FAIL", note=f"20d return {r20:+.1%} under the {_CRASH_SPEED_20D:.0%} line — hard reject for new capital (FW-1.5/CL-10)")
        else:
            d.update(status="PASS", note=f"20d return {r20:+.1%}, decline-speed line not tripped")
        legs["decline_speed"] = d
        # leg 3 — support: DESCRIPTIVE fields; status only from a written dir=below line
        s = {k: (c.get(k) if c else None) for k in ("spot", "sma_50", "sma_200", "pct_vs_sma50", "pct_vs_sma200", "rsi_14")}
        fired, watch = _sp_level_lines(price_levels or {}, sym, "below") if pl_up else ([], [])
        if not pl_up:
            s.update(status="UNADDRESSED", note=pl_down, level=None, distance_pct=None)
        elif fired:
            l = fired[0]
            s.update(status="FAIL", level=l.get("level"), distance_pct=None,
                     note=f"under its written line {l.get('level')} — fired {l.get('first_fired')} ({l.get('fired_count')} close(s)); a lot here is a thesis re-read, not a dip")
        elif watch:
            l = watch[0]
            s.update(status="PASS", level=l.get("level"), distance_pct=l.get("distance_pct"),
                     note=f"{l.get('distance_pct'):+.1f}% above its written line {l.get('level')} (unfired); name the level out loud (QF-046)")
        else:
            s.update(status="UNADDRESSED", level=None, distance_pct=None,
                     note="no level on file — state the support level by hand (descriptive only, B-015)")
        legs["support"] = s
        # leg 4 — event window: INFO only (shares are not FW-1.2 gated)
        stub = {"symbol": sym, "flags": []}
        if earnings is not None:
            attach_event_windows([stub], earnings, today)
        days = stub.get("days_to_event")
        ev = {"status": "INFO", "event_date": stub.get("event_date"), "event_status": stub.get("event_status"),
              "days_to_event": days, "inside_15d": None if days is None else 0 <= days <= _EVENT_WINDOW_DAYS}
        if earnings is None:
            ev["note"] = "earnings-calendar fact unavailable — state the next print date and status by hand"
        elif ev["event_date"] is None:
            ev["note"] = "no earnings-calendar line for this name — state the next print date by hand"
        else:
            tag = "ESTIMATED — confirm before any tranche" if ev["event_status"] == "estimated" else "confirmed"
            ev["note"] = (f"next print {ev['event_date']} ({tag}, {days:+d}d)"
                          + ("; a lot inside the window names the event risk as HERS to accept out loud" if ev["inside_15d"] else ""))
        legs["event"] = ev
        # legs 5-7 — hand-stated, fixed reasons
        for leg, reason in _SP_HAND_LEGS.items():
            legs[leg] = {"status": "UNADDRESSED", "note": reason}
        legs["venue_cash"]["venue"] = r["venue"]
        # leg 8 — written invalidation seeded? (presence of a dir=below line)
        if not pl_up:
            legs["invalidation"] = {"status": "UNADDRESSED", "level": None, "fired": None, "note": pl_down}
        elif fired or watch:
            l = (fired or watch)[0]
            legs["invalidation"] = {"status": "PASS", "level": l.get("level"), "fired": bool(fired),
                                    "note": f"seeded in price-levels (level {l.get('level')}, {'FIRED' if fired else 'unfired'})"}
        else:
            legs["invalidation"] = {"status": "FAIL", "level": None, "fired": None,
                                    "note": "no written invalidation in price-levels — seed before any fill (QF-047)"}
        # leg 9 — next-tranche trigger: a dir=above line
        a_fired, a_watch = _sp_level_lines(price_levels or {}, sym, "above") if pl_up else ([], [])
        if not pl_up:
            legs["next_tranche"] = {"status": "UNADDRESSED", "level": None, "distance_pct": None, "note": pl_down}
        elif a_fired or a_watch:
            l = (a_fired or a_watch)[0]
            legs["next_tranche"] = {"status": "PASS", "level": l.get("level"), "fired": bool(a_fired),
                                    "distance_pct": l.get("distance_pct"),
                                    "note": f"trigger on file at {l.get('level')} ({'FIRED' if a_fired else 'unfired'}) — numeric triggers live in price-levels, never a manual line (QF-048)"}
        else:
            legs["next_tranche"] = {"status": "UNADDRESSED", "level": None, "distance_pct": None,
                                    "note": "no dir=above trigger on file — write the next tranche's price as a price-levels line"}
        wait = (legs["fundamentals"]["status"] in ("FAIL", "UNADDRESSED")
                or legs["decline_speed"]["status"] in ("FAIL", "UNADDRESSED")
                or legs["invalidation"]["status"] == "FAIL")
        entries.append({"symbol": sym, "venue": r["venue"], "in_scan": c is not None,
                        "held": r["held"], "target": r["target"],
                        "campaign_open": r["held"] < r["target"], "legs": legs,
                        "summary": "WAIT" if wait else "LEGS OPEN"})
    return {"available": True, "reason": None, "entries": entries, "notes": _SHARE_PATH_NOTES}


def _share_path_from_memory(result, contexts, memory_dir, today, calendar):
    """B-039 wiring: the roster lives ONLY in the share-campaigns fact (HER call).

    Missing fact → unavailable naming the fact; malformed → unavailable
    carrying the parser's field/line message; the scan still runs either way.
    """
    from usermemory import get_fact
    fact = get_fact(memory_dir, _SHARE_CAMPAIGNS_FACT)
    if fact is None:
        return {"available": False, "reason":
                f"{_SHARE_CAMPAIGNS_FACT} fact missing — write it (Workflow 3; body format in "
                "SCREENER.md) from the owner's stated campaigns. The roster is the OWNER'S call: no fact "
                "means no readout, never a guessed roster."}
    try:
        roster = parse_share_campaigns(fact["body"])
    except ValueError as exc:
        return {"available": False, "reason":
                f"memory fact '{_SHARE_CAMPAIGNS_FACT}' body is malformed — {exc}. Fix the body "
                "(format in SCREENER.md); the scan still ran, the readout is simply "
                "unreadable (never guess data)."}
    block = share_path(roster, contexts, result.get("price_levels"), result.get("crash_speed"),
                       today, earnings=calendar)
    block["updated"] = fact.get("updated")   # roster age stays visible
    return block


def technical_lenses(contexts, rsi_floor, cross_lookback_sessions,
                     golden_cross_lens="recovery", death_cross_lens="drawdown"):
    """Three separate descriptive lenses over ALL fetched contexts (B-016).

    Runs over every context, INCLUDING hard-filter exclusions — `ranked` drops
    downtrends and illiquid chains, but those are exactly the names a drawdown
    lens exists to surface. Membership is a stated fact about the tape; it is
    never a recommendation and carries no expected-edge claim.

    A name with no `rsi_14` (cold start, too few bars) is reported under
    `unevaluated` with the reason — never counted as passing or failing.
    """
    rsi_l, rec_l, draw_l, uneval = [], [], [], []
    above = 0
    for c in contexts:
        sym = c.get("symbol")
        r = c.get("rsi_14")
        cross = (c.get("sma_cross") or {})
        entry = {"symbol": sym, "rsi_14": r,
                 "sma50_vs_sma200": c.get("sma50_vs_sma200"),
                 "pct_vs_sma200": c.get("pct_vs_sma200"),
                 "cross": cross.get("cross"),
                 "sessions_since": cross.get("sessions_since"),
                 "price_regime": c.get("price_regime"),
                 "in_ranked_universe": bool(c.get("chain_liquid")) and c.get("price_regime") != "downtrend"}
        if r is None:
            uneval.append({"symbol": sym, "reason": cross.get("reason")
                           or "no rsi_14 on this context (too few bars) — not counted either way"})
        else:
            if r < rsi_floor:
                rsi_l.append(entry)
        if c.get("sma50_vs_sma200") == "above":
            above += 1
        since = cross.get("sessions_since")
        if cross.get("cross") and since is not None and since <= cross_lookback_sessions:
            (rec_l if cross["cross"] == "golden" else draw_l).append(entry)

    evaluated = sum(1 for c in contexts if c.get("rsi_14") is not None)
    total = len(contexts)
    breadth = {
        "scanned": total,
        "rsi_evaluated": evaluated,
        "rsi_under_floor": len(rsi_l),
        "rsi_under_floor_pct": round(100.0 * len(rsi_l) / evaluated, 1) if evaluated else None,
        "rsi_floor": rsi_floor,
        "sma50_above_sma200": above,
        "golden_crosses": len(rec_l),
        "death_crosses": len(draw_l),
    }
    return {"rsi_lens": rsi_l, "recovery_lens": rec_l, "drawdown_lens": draw_l,
            "unevaluated": uneval, "breadth": breadth,
            "lens_names": {"golden": golden_cross_lens, "death": death_cross_lens},
            "notes": _TECH_NOTES}


def _technical_lenses_from_memory(contexts, memory_dir):
    """Same never-guess wiring as the CSP lens: parameters live ONLY in her fact."""
    from usermemory import get_fact
    fact = get_fact(memory_dir, _TECH_PARAMS_FACT)
    if fact is None:
        return {"available": False, "reason":
                f"memory fact '{_TECH_PARAMS_FACT}' not found in {memory_dir}/ — "
                "write it (Workflow 3: rsi_floor / golden_cross_lens / "
                "death_cross_lens / cross_lookback_sessions) to enable the "
                "technical lenses. No partial view is shown (never guess data)."}
    try:
        params = parse_technical_lens_params(fact["body"])
    except ValueError as exc:
        return {"available": False, "reason":
                f"memory fact '{_TECH_PARAMS_FACT}' body is malformed — {exc}. "
                "Fix the body; no partial view is shown (never guess data)."}
    out = technical_lenses(contexts, params["rsi_floor"], params["cross_lookback_sessions"],
                           params["golden_cross_lens"], params["death_cross_lens"])
    out["available"] = True
    out["params"] = params
    return out


def _rent_floor_from_memory(memory_dir):
    """QF-040: her rent floor read from the `overwrite-entry-floor` fact — a
    `rent_floor_pct: <x>` line when she has pinned it, else the
    `rent_floor_multiple: <x>` and `cash_yield_reference: ... <y>%` lines.
    Unreadable → (None, reason naming the fact); never a guessed floor."""
    import re
    from usermemory import get_fact
    fact = get_fact(memory_dir, "overwrite-entry-floor")
    if fact is None:
        return None, "memory fact 'overwrite-entry-floor' not found — remaining-rent floor unavailable"
    # One operative line (audit 2026-11-24, F-C7): a pinned floor wins and the
    # derivation below is not consulted. The fact used to hold both a floating
    # "2x cash" header and a later ruling pinning the floor; this parser read
    # only the first and the floor was applied at the wrong value.
    pin = re.search(r"^rent_floor_pct:\s*(.*)$", fact["body"], re.M)
    if pin:
        val = re.match(r"([\d.]+)\b", pin.group(1).strip())
        if not val:
            return None, ("overwrite-entry-floor has a rent_floor_pct line that is not a number — "
                          "fix the line; the floor is not derived around it")
        return float(val.group(1)), f"pinned {val.group(1)}% (overwrite-entry-floor, updated {fact.get('updated')})"
    m = re.search(r"^rent_floor_multiple:\s*([\d.]+)", fact["body"], re.M)
    y = re.search(r"^cash_yield_reference:.*?([\d.]+)\s*%", fact["body"], re.M)
    if not m or not y:
        return None, "overwrite-entry-floor lacks parseable rent_floor_multiple / cash_yield_reference lines"
    return round(float(m.group(1)) * float(y.group(1)), 2), f"{m.group(1)}x cash {y.group(1)}% (overwrite-entry-floor, updated {fact.get('updated')})"


def _loss_triggers_from_store(store_dir, memory_dir, quote_fn=None, today=None):
    """QF-016 wiring: her multiple from book-risk-params, positions from store.

    Missing/malformed fact or unset multiple -> the sweep reports itself
    unavailable NAMING the fact — never runs on a guessed multiple.
    """
    from usermemory import get_fact
    from bookrisk import parse_book_risk_params, loss_trigger_sweep
    from datastore import load_positions
    fact = get_fact(memory_dir, "book-risk-params")
    if fact is None:
        return {"available": False, "reason":
                "memory fact 'book-risk-params' not found — the loss-trigger "
                "sweep never runs on a guessed multiple. Write it (Workflow 3)."}
    try:
        params = parse_book_risk_params(fact["body"])
    except ValueError as exc:
        return {"available": False, "reason":
                f"memory fact 'book-risk-params' body is malformed — {exc}. "
                "Fix the body; the sweep never runs on a guessed multiple."}
    mult = params.get("loss_trigger_multiple")
    if not mult:
        return {"available": False, "reason":
                "loss_trigger_multiple not set in 'book-risk-params' — the "
                "sweep never runs on a guessed multiple. Set it (Workflow 3)."}
    floor, floor_note = _rent_floor_from_memory(memory_dir)
    out = loss_trigger_sweep(load_positions(store_dir), mult, quote_fn=quote_fn, today=today,
                             rent_floor_pct=floor)
    out["rent_floor_pct"], out["rent_floor_note"] = floor, floor_note
    out["available"] = True
    return out


def _csp_lens_from_memory(ranked, memory_dir):
    """FW-7.8 wiring: lens parameters live ONLY in the user's memory fact.

    Missing or malformed fact → the lens reports itself unavailable, naming
    the fact and the problem — never a partial or guessed view.
    """
    from usermemory import get_fact
    fact = get_fact(memory_dir, _CSP_PARAMS_FACT)
    if fact is None:
        return {"available": False, "reason":
                f"memory fact '{_CSP_PARAMS_FACT}' not found in {memory_dir}/ — "
                "write it (Workflow 3; body format in SCREENER.md: own_worthy / "
                "cap_usd / iv_ceiling_pct) to enable the acquisition CSP lens. "
                "No partial view is shown (never guess data)."}
    try:
        params = parse_csp_lens_params(fact["body"])
    except ValueError as exc:
        return {"available": False, "reason":
                f"memory fact '{_CSP_PARAMS_FACT}' body is malformed — {exc}. "
                "Fix the body (format in SCREENER.md); no partial view is "
                "shown (never guess data)."}
    return {"available": True, "entries": csp_lens(ranked, **params),
            "params": params, "notes": _CSP_NOTES}


def _spread_lens_from_memory(result, contexts, memory_dir, today, context_fn,
                             chain_fn, r):
    """FW-7.16 wiring (B-034): membership from two sources, parameters from memory.

    Missing or malformed `spread-lens-params` fact → unavailable naming the
    fact, no fetch spent. Otherwise: (1) every `index_etfs` ticker — an ETF
    not among the scan's contexts is fetched lazily via `context_fn` for the
    lens ONLY (reported under `extra_fetched`; it never enters `contexts`, so
    `ranked` / the other lenses are byte-identical with and without it) and
    run through the FW-7.3 hard screens; an excluded ETF is SHOWN with the
    reason, never dropped; (2) every `csp_lens` entry marked `spreads_only` or
    `cap_blocked` — the two places FW-7.8 already says "spreads only" —
    labelled extrapolation (§4s: all surviving evidence is index-level). A
    `csp_lens` outage degrades the single-name half only. The chain fetcher is
    `marketdata.spread_chain` anchored on `_CNDR_DTE_TARGET` unless injected.
    """
    from usermemory import get_fact
    fact = get_fact(memory_dir, _SPREAD_PARAMS_FACT)
    if fact is None:
        return {"available": False, "reason":
                f"memory fact '{_SPREAD_PARAMS_FACT}' not found in {memory_dir}/ — "
                "write it (Workflow 3; body format in SCREENER.md: index_etfs / "
                "max_loss_usd) to enable the spread lens. No partial view is "
                "shown (never guess data)."}
    try:
        params = parse_spread_lens_params(fact["body"])
    except ValueError as exc:
        return {"available": False, "reason":
                f"memory fact '{_SPREAD_PARAMS_FACT}' body is malformed — {exc}. "
                "Fix the body (format in SCREENER.md); no partial view is "
                "shown (never guess data)."}
    if chain_fn is None:  # same lazy-import pattern as leap_chain in _attach_b005
        from marketdata import spread_chain

        def chain_fn(symbol, day, spot):
            return spread_chain(symbol, day, spot, _CNDR_DTE_TARGET)
    by_symbol = {str(c.get("symbol", "")).upper(): c for c in contexts}
    members, extra = [], []
    for etf in params["index_etfs"]:
        c = by_symbol.get(etf)
        if c is None:
            try:
                c = context_fn(etf)
                extra.append(etf)
            except Exception as exc:  # per-name: a failed ETF fetch is one unavailable entry
                members.append({"symbol": etf, "basis": "index_etf",
                                "available": False, "reason": f"fetch failed: {exc}",
                                "event_status": _SPREAD_ETF_EVENT_STATUS})
                continue
        screened = screen([c])
        if screened["ranked"]:
            row = screened["ranked"][0]
            members.append({
                "symbol": row["symbol"], "basis": "index_etf", "spot": row["spot"],
                "atm_iv": row["atm_iv"], "as_of": row["as_of"],
                # the blanket EARNINGS flag does not apply to an ETF; the
                # crash / low-IV flags still do
                "flags": [f for f in row["flags"] if f != _EVENT_FLAG],
                "event_status": _SPREAD_ETF_EVENT_STATUS})
        else:
            why = (screened["excluded"] or [{}])[0].get("reason")
            members.append({
                "symbol": etf, "basis": "index_etf", "spot": c.get("spot"),
                "atm_iv": c.get("atm_iv"), "as_of": c.get("as_of"),
                "available": False,
                "reason": f"excluded by the FW-7.3 hard screens — {why}; shown, not dropped",
                "event_status": _SPREAD_ETF_EVENT_STATUS})
    csp = result.get("csp_lens") or {}
    if not csp.get("available"):
        single = {"available": False, "reason":
                  f"csp_lens unavailable — {csp.get('reason')}; the single-name "
                  "half needs its spreads_only / cap_blocked markers"}
    else:
        count = 0
        for e in csp.get("entries") or []:
            if not (e.get("spreads_only") or e.get("cap_blocked")):
                continue  # own-worthy, fits, under ceiling: the CSP itself is the answer
            count += 1
            members.append({
                "symbol": e["symbol"], "basis": "single_name_extrapolation",
                "basis_note": _SPREAD_BASIS_NOTE, "spot": e.get("spot"),
                "atm_iv": e.get("atm_iv"), "as_of": e.get("as_of"),
                "flags": list(e.get("flags") or []),   # a COPY: stamped independently
                "csp_markers": {"spreads_only": bool(e.get("spreads_only")),
                                "cap_blocked": bool(e.get("cap_blocked"))}})
        single = {"available": True, "count": count}
    entries = spread_lens(members, chain_fn, today, r, params["max_loss_usd"],
                          params.get("max_loss_usd_single_name"))
    return {
        "available": True,
        "entries": entries,
        "params": params,
        "extra_fetched": extra,
        "single_name": single,
        "constants": {"short_delta": _CNDR_SHORT_DELTA, "wing_delta": _CNDR_WING_DELTA,
                      "dte_target": _CNDR_DTE_TARGET,
                      "source": "RESEARCH §4s ST-1 (Cboe CNDR)"},
        "management": dict(_SPREAD_MANAGEMENT),
        "notes": _SPREAD_NOTES,
    }


_IV_HISTORY_KEYS = ("spot", "atm_iv", "realized_vol", "realized_vol_12m", "iv_regime")
# Sampling stamp (phase 1, audit 2026-11-24): which ATM-IV sampling produced the
# row and which contract it was read off. Written only when the context carries
# it (`marketdata.build_market_context` always does); a row WITHOUT
# `atm_iv_basis` is the earlier sampling (nearest strike on the 25-50d
# page) — the series must not be read as one homogeneous definition.
_IV_HISTORY_STAMP_KEYS = ("atm_iv_basis", "atm_iv_expiry", "atm_iv_strike")


def _append_iv_history(store_dir, today, contexts):
    """Persist one row per fetched name to `<store_dir>/scan/iv_history.jsonl`.

    RESEARCH §4p recommendation 3: Polygon has no IV history, and the scan
    already stamps `atm_iv` per name — the series is the missing asset for the
    ~1-year validation of any VRP definition against unconditional entry.
    Reporting machinery only: feeds no gate, size, or rank.

    Idempotent per (as_of, symbol): a same-day re-run REPLACES that day's rows
    for the names it fetched rather than duplicating them; other days and
    other names are kept byte-for-byte (an unparseable existing line is kept
    verbatim, never dropped). Atomic rewrite (tmp + os.replace), same idiom as
    the last_scan stamp. Returns a status dict; never raises — the caller
    isolates it like every other per-block lens.
    """
    path = os.path.join(store_dir, "scan", "iv_history.jsonl")
    status = {"path": path, "written": 0, "error": None}
    try:
        rows = [c for c in contexts if c.get("symbol")]
        if not rows:
            return status
        today_syms = {c["symbol"] for c in rows}
        kept = []
        if os.path.exists(path):
            with open(path) as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        old = json.loads(line)
                    except ValueError:
                        kept.append(line.rstrip("\n"))
                        continue
                    if old.get("as_of") == today and old.get("symbol") in today_syms:
                        continue  # replaced by today's re-run
                    kept.append(line.rstrip("\n"))
        new = [json.dumps({"as_of": today, "symbol": c["symbol"],
                           **{k: c.get(k) for k in _IV_HISTORY_KEYS},
                           **{k: c[k] for k in _IV_HISTORY_STAMP_KEYS if k in c}},
                          default=str)
               for c in rows]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            f.write("\n".join(kept + new) + "\n")
        os.replace(tmp, path)
        status["written"] = len(new)
    except Exception as exc:  # a series write must never kill the scan
        status["error"] = f"iv_history not written: {exc}"
    return status


@usagelog.engine_entry("discover", "scan", outcome=lambda r: "degraded" if r.get("degraded") else "ok")
def run_scan(symbols, store_dir="store", context_fn=None, today=None,
             memory_dir="memory", leap_chain_fn=None, leap_r=None,
             news_fn=None, spread_chain_fn=None, option_quote_fn=None, session_fn=None):
    """Fetch a context per symbol (errors excluded, never fatal), screen, stamp.

    Writes `<store_dir>/scan/last_scan.json` so `scan_is_stale` can drive the
    daily interaction-start auto-refresh (FW-7.6): when stale at the start of
    an advise/discover interaction, the agent RUNS the refresh in the
    foreground, announced in one line (G-022 closed;
    U22 foreground-and-announced posture kept). The
    same scan is also run on a schedule: the pre-market job
    (`premarket.py`, a weekday scheduled task) calls this function before the
    open, so a session may find today's stamp already on file; the foreground
    refresh covers the days it does not. Adds `csp_lens` (FW-7.8) parameterized from the
    csp-lens-params memory fact under `memory_dir` (repo-root `memory/` by
    default). Enriches `leap_lens` survivors with the B-005 extrinsic ESTIMATE
    (`_attach_b005`): lazy (survivors only), per-name degradable, and
    unavailable-with-reason when `leap_r` — the risk-free rate, stated at scan
    time, no authored default — is missing. Adds `spread_lens` (FW-7.16,
    B-034): the index-ETF condor / vertical VIEW parameterized from the
    spread-lens-params fact, chains via `spread_chain_fn` (default
    `marketdata.spread_chain`), credit ESTIMATE only, `leap_r` reused as the
    rate; ETF contexts it fetches feed the lens alone.
    """
    # B-061: the market session, so the readout can lead with it.
    # Fetched by default only on a live scan (no injected context_fn); a scan
    # run on injected data carries no session rather than a network call.
    if session_fn is None and context_fn is None:
        from marketdata import market_status as session_fn
    if context_fn is None:
        from marketdata import build_market_context
        context_fn = build_market_context
    today = today or date.today().isoformat()
    symbols = list(symbols)  # tolerate a generator without emptying the stamp

    contexts, failures = [], []
    for symbol in symbols:
        try:
            contexts.append(context_fn(symbol))
        except Exception as exc:  # per-name resilience: one bad feed never kills the scan
            failures.append({"symbol": symbol, "reason": f"fetch failed: {exc}"})

    result = screen(contexts)
    result["excluded"].extend(failures)
    # RESEARCH §4p rec. 3: persist the per-name IV/RV series from every scan
    # day (fetched names only — a failed fetch has nothing to record).
    result["iv_history"] = _append_iv_history(store_dir, today, contexts)
    result["csp_lens"] = _csp_lens_from_memory(result["ranked"], memory_dir)
    # Over ALL contexts, not result["ranked"] — the drawdown lens must be able to
    # see the downtrending and illiquid names the hard filter drops.
    result["technical"] = _technical_lenses_from_memory(contexts, memory_dir)
    # Same reason (FW-7.9): a crash readout that only saw ranked names would miss
    # the ones already excluded for downtrend.
    result["crash_speed"] = crash_speed_scan(contexts)
    # QF-049: per-name DESCRIPTIVE technical readout over
    # EVERY fetched context, ranked or excluded, so a name the options lenses
    # drop (illiquid chain, downtrend) never needs a hand pull again — two
    # names once were pulled by hand. B-015: numbers only, no verdict.
    result["technical_readout"] = technical_readout(contexts)
    # FW-7.10: read the same scan against the book already held. Loaded here (not
    # passed in) so the daily read-out gets the income side of her book for free —
    # the whole failure this closes was that nothing ever performed the join.
    # The FW-7.10 amendment: HER account-approvals fact (when it parses)
    # splits household `writable` into venue-aware `executable`/`non_executable`.
    approvals, result["account_approvals"] = _account_approvals_from_memory(memory_dir)
    _held = None    # the book, loaded once for both held-book blocks below
    try:
        from datastore import load_positions
        _held = load_positions(store_dir)
        result["overwrite_lens"] = overwrite_lens(_held, contexts, today,
                                                  approvals=approvals)
    except Exception as exc:  # per-block isolation, same as every other lens
        result["overwrite_lens"] = {"available": False, "reason":
                                    f"could not read positions from {store_dir}/: {exc}"}
    # G-042 (FW-5.5): the held-long momentum sweep BY CODE,
    # same book + same contexts as the overwrite lens. `held_long_momentum`
    # existed for weeks and nothing called it — one readout said "zero
    # flags" while a held name sat 9.5% under its SMA20. Readout only; the
    # `uncovered_with_prompt` names lead the overwrite-lens readout.
    try:
        from datastore import load_positions as _load_positions
        result["held_long_momentum"] = held_long_momentum_sweep(
            _held if _held is not None else _load_positions(store_dir), contexts, today)
    except Exception as exc:  # per-block isolation: unavailable with reason, never a dead scan
        result["held_long_momentum"] = {"available": False, "reason":
                                        f"held-long momentum sweep failed: {exc}"}
    _attach_b005(result["leap_lens"], leap_chain_fn, leap_r, today)
    # FW-7.16 (B-034): the spread VIEW — after csp_lens (its spreads_only /
    # cap_blocked markers are the single-name membership) and BEFORE the event
    # stamps below, which it joins. Per-block isolation: a wiring failure is an
    # unavailable block with the reason, never a dead scan.
    try:
        result["spread_lens"] = _spread_lens_from_memory(
            result, contexts, memory_dir, today, context_fn, spread_chain_fn, leap_r)
    except Exception as exc:
        result["spread_lens"] = {"available": False,
                                 "reason": f"spread lens failed: {exc}"}
    # FW-7.11 (B-020): stamp dated event windows from the earnings-calendar fact
    # onto ranked / csp_lens / overwrite_lens entries — AFTER the lenses exist,
    # since csp entries copy their flag lists. Unavailable fact → note + blanket
    # UNCONFIRMED flags stay; the scan never dies on its calendar.
    _calendar = _event_windows_from_memory(result, memory_dir, today)
    # G-028 (FW-7.12): jump-adjusted RV readout on ranked + overwrite entries —
    # AFTER the event stamps it conditions on exist. leap_lens shares ranked's
    # dicts, so it is covered without double-processing; ordering is untouched
    # (both lists were sorted on the RAW spread above and stay that way).
    attach_rv_ex_print(
        list(result["ranked"])
        + list((result.get("overwrite_lens") or {}).get("candidates") or []),
        contexts)
    # G-030 (FW-7.13): the recovery watch — HER registry of fundamentals-passed
    # names joined to signals this scan already computed. AFTER the event stamps
    # so a re-gate prompt landing days before a print carries the date (B-020
    # fields ride along); over ALL contexts (a watched name may be a hard-filter
    # exclusion). Fires RE-GATE prompts only, never entries.
    result["recovery_watch"] = _recovery_watch_from_memory(
        result, contexts, memory_dir, today)
    # G-029 (FW-7.14): unusual-news readout over HELD names — readout only,
    # never a gate/sizing/ranking input (test-enforced byte-identity of the
    # other blocks with and without hits). Attached BEFORE the stamp write so
    # its window starts at the PREVIOUS scan's date, not today's.
    result["news_lens"] = _news_lens_from_scan(store_dir, today, news_fn)
    # QF-016: sweep open short options against her 1.5x loss line
    # every scan session — a short call once fired, was recorded in a re-mark
    # note, and was never raised until much later. Fired triggers are a
    # mandatory readout line, like freshness warnings.
    # QF-039: time value on each swept short leg from the
    # chain snapshot (DELAYED close), spot from this scan's context — readout
    # only, the store-mark ratio stays her convention. A re-open trigger
    # written as a time-value level was not machine-read before this.
    if option_quote_fn is None:
        from marketdata import option_quote
        _spots = {c.get("symbol"): c.get("spot") for c in contexts if isinstance(c, dict)}
        option_quote_fn = lambda sym, exp, kind, k: option_quote(sym, exp, kind, k, spot=_spots.get(sym))
    result["loss_triggers"] = _loss_triggers_from_store(store_dir, memory_dir, quote_fn=option_quote_fn, today=today)
    # B-025 (FW-7.15): sweep HER written price levels over the
    # daily closes this scan already fetched — EVERY close since each level's
    # set date, never the latest close only: one written invalidation fired on
    # five closes inside a week and the price was back above the level before
    # anyone looked. Same failure family as the QF-016 miss; fired levels
    # are reassessment prompts, never orders. No new API calls in v1.
    result["price_levels"] = _price_levels_from_scan(contexts, memory_dir)
    # QF-027: join held long LEAPs
    # against the level registry — an uncovered LEAP is an ASK-line in the
    # readout, never a level the machine sets. Presence check only.
    if result["price_levels"].get("available"):
        _pl = result["price_levels"]
        _lines = ((_pl.get("fired") or []) + (_pl.get("watch") or [])
                  + (_pl.get("manual") or []) + (_pl.get("unevaluable") or []))
        try:
            from datastore import load_positions as _load_positions
            _pl["leap_invalidation_gaps"] = leap_invalidation_gaps(
                _load_positions(store_dir), _lines, today)
        except Exception as exc:  # degrade with reason, never kill the scan
            _pl["leap_invalidation_gaps"] = [
                {"symbol": None, "reason": f"gap check unavailable: {exc}"}]
    # B-039 (QF-050 runner): the Share-Path Checklist as a
    # READOUT over HER share-campaigns roster — joins crash_speed, the contexts'
    # B-015 fields, price_levels and the calendar this scan already produced.
    # PASS/FAIL/UNADDRESSED per leg, roster order, no ordering key (G-045/G-048);
    # legs 5-7 UNADDRESSED by design. Byte-identity of every other block is
    # test-enforced; a wiring failure is an unavailable block, never a dead scan.
    try:
        result["share_path"] = _share_path_from_memory(result, contexts, memory_dir, today, _calendar)
    except Exception as exc:
        result["share_path"] = {"available": False, "reason": f"share-path readout failed: {exc}"}
    # Dated-plans sweep: HER registry of dated plan items swept
    # every scan — five recorded misses in four weeks of the duty-without-sweep
    # pattern, while every family given a machine sweep (B-020/G-030/B-025/
    # QF-016) stopped missing. The block LEADS the day's first advise/discover
    # readout, before the lenses, overdue first (SCREENER.md). Reporting
    # machinery only: it feeds no gate, size, or rank.
    result["dated_plans"] = _dated_plans_from_memory(memory_dir, today)
    result["as_of"] = today
    # F-B6 (audit 2026-08-07): lens availability was not an input to
    # `degraded`, not persisted, and had no readout rule — one scan was
    # logged "clean" while the csp lens was silently down, and the outage
    # became unreconstructible when the next day's stamp overwrote the slot.
    # One summary block, persisted, so an unavailable lens is DATA.
    result["lens_status"] = _lens_status(result)
    try:
        result["session"] = session_fn() if session_fn else None
    except Exception as exc:  # noqa: BLE001 — a session read never kills a scan
        result["session"] = {"market": None, "calendar": None, "error": str(exc)}

    # Fetch-quality gate (audit F-A17). `if contexts:` meant ONE success out of
    # 40 stamped the day as scanned, and scan_is_stale only checks a date — so a
    # scan where 39 fetches died suppressed the re-run for the rest of the day
    # and its failures sat in `excluded` indistinguishable from real hard-filter
    # drops. A degraded scan reports itself and does NOT claim the day.
    requested, fetched = len(symbols), len(contexts)
    healthy = fetched >= max(1, int(_MIN_FETCH_RATIO * requested))
    result["requested"] = requested
    result["fetched"] = fetched
    result["degraded"] = not healthy
    if not healthy:
        result["degraded_reason"] = (
            f"only {fetched}/{requested} contexts fetched "
            f"(need {_MIN_FETCH_RATIO:.0%}); scan NOT stamped, so it will re-run")

    if healthy:
        scan_dir = os.path.join(store_dir, "scan")
        os.makedirs(scan_dir, exist_ok=True)
        # Persist what the scan actually produced. The old stamp kept only
        # {as_of, universe, ranked-symbols}, so exclusion REASONS, both extra
        # lenses, and the event-window flag survived only in that session's
        # transcript — a later session read "fresh" and had none of it.
        stamp = {
            "as_of": today,
            "universe": symbols,
            "requested": requested,
            "fetched": fetched,
            "ranked": [e["symbol"] for e in result["ranked"]],
            "excluded": [{"symbol": e.get("symbol"), "reason": e.get("reason")}
                         for e in result["excluded"]],
            "leap_lens": [e.get("symbol") for e in result.get("leap_lens", [])],
            "csp_lens": result.get("csp_lens"),
            # QF-2026-08-05: the stamp predated B-018/G-030/B-020, so the
            # overwrite/recovery views and every per-entry field (return_20d,
            # vrp_spread, dated event windows) survived only in that session's
            # transcript — a later same-day reader had a "fresh" scan with none
            # of it. Additive keys only; existing readers keep their shapes.
            "ranked_entries": result["ranked"],
            # FW-7.2 v2.11: which RV basis ordered `ranked` (additive key).
            "ranking_basis": result.get("ranking_basis"),
            "overwrite_lens": result.get("overwrite_lens"),
            # G-042 (FW-5.5): additive key, existing readers keep their shapes
            # (QF-015 precedent) — a later same-day session must see the
            # held-long roster and any uncovered-with-prompt name without
            # re-running the sweep.
            "held_long_momentum": result.get("held_long_momentum"),
            "recovery_watch": result.get("recovery_watch"),
            "loss_triggers": result.get("loss_triggers"),
            # B-025 (FW-7.15): additive key, existing readers keep their
            # shapes (the QF-015 precedent) — a later same-day session must
            # see which written levels fired without re-running the sweep.
            "price_levels": result.get("price_levels"),
            # B-039: additive key — a later same-day session must see the
            # share-path legs without re-running the join.
            "share_path": result.get("share_path"),
            # Dated-plans sweep: additive key, existing readers
            # keep their shapes (QF-015 precedent) — a later same-day session
            # must see which plans read overdue without re-running the sweep.
            "dated_plans": result.get("dated_plans"),
            # FW-7.9: a later session reading "fresh" must see which names were
            # crashing. That information once existed only in the
            # transcript, and the next session re-derived it by hand.
            "crash_speed": [e["symbol"] for e in result["crash_speed"]["crashing"]],
            # The scan NEVER pre-clears the earnings gate (SKILL.md:290). Carrying
            # that in the data means a later reader cannot forget it.
            "event_window": "UNCONFIRMED",
            # F-B6: QF-015 said "the stamp persists all lenses" and was false
            # for these two — a later same-day session read "fresh" with no
            # RSI/cross lenses and no news readout. Additive keys.
            "technical": result.get("technical"),
            # QF-049: additive key — the per-name readout for excluded names too.
            "technical_readout": result.get("technical_readout"),
            "news_lens": result.get("news_lens"),
            # FW-7.16 (B-034): additive key, existing readers keep their shapes.
            "spread_lens": result.get("spread_lens"),
            # F-B6: which lenses were actually up, so a later reader (or the
            # next audit) can see an outage instead of inferring "clean".
            "lens_status": result.get("lens_status"),
            "degraded": result.get("degraded"),
            "degraded_reason": result.get("degraded_reason"),
            # F-B6: fetch failures typed separately — they land in `excluded`
            # too (readers keep their shapes), but a 23/46 day must be
            # distinguishable from 23 real hard-filter drops.
            "fetch_failures": failures,
            # B-061: the market session (holidays / early closes), so a later
            # same-day reader still leads with it. Additive key.
            "session": result.get("session"),
        }
        path = os.path.join(scan_dir, "last_scan.json")
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(stamp, f, indent=2, default=str)
        os.replace(tmp, path)          # atomic: two same-day sessions can race
    return result


# Every lens block run_scan attaches — csp_lens (FW-7.8), technical (B-016),
# crash_speed (FW-7.9), overwrite_lens (FW-7.10), recovery_watch (FW-7.13),
# news_lens (FW-7.14), loss_triggers (QF-016), price_levels (FW-7.15),
# dated_plans, spread_lens (FW-7.16, B-034), held_long_momentum
# (FW-5.5 by code, G-042), share_path (QF-050 runner, B-039). A block that
# carries `available` reports it; the summary is the MANDATORY readout line's
# one lookup.
_LENS_BLOCKS = ("csp_lens", "technical", "crash_speed", "overwrite_lens",
                "recovery_watch", "news_lens", "loss_triggers", "price_levels",
                "dated_plans", "spread_lens", "held_long_momentum",
                "technical_readout", "share_path")


def _lens_status(result):
    """Per-lens availability summary (audit 2026-08-07, F-B6).

    A block that carries `available` reports it; a block that is a plain
    list/dict without one is up by construction. `unavailable` collects the
    names so the MANDATORY readout line (SCREENER.md) is one lookup, not
    eight.
    """
    status, down = {}, []
    for name in _LENS_BLOCKS:
        block = result.get(name)
        if isinstance(block, dict) and "available" in block:
            up = bool(block["available"])
            status[name] = {"available": up,
                            "reason": None if up else block.get("reason")}
        else:
            up = block is not None
            status[name] = {"available": up,
                            "reason": None if up else "block missing from result"}
        if not up:
            down.append(name)
    status["unavailable"] = down
    return status


def last_scan_age_days(store_dir="store", today=None):
    """Calendar days since the last scan stamp, or None if never scanned."""
    path = os.path.join(store_dir, "scan", "last_scan.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        stamp = json.load(f)
    today = date.fromisoformat(today) if today else date.today()
    return (today - date.fromisoformat(stamp["as_of"])).days


def scan_is_stale(store_dir="store", today=None, stale_after_days=None):
    """FW-7.6 daily freshness: True when never scanned or not scanned TODAY.

    Calendar days; the default (0 full days) means any scan older than today
    reads stale. When stale at the start of an advise/discover interaction,
    the agent RUNS the refresh in the foreground, announced in one line.
    The pre-market job (`premarket.py`, a weekday scheduled
    task) also runs the scan before the open, so this may already read fresh;
    the foreground refresh covers the days that run did not happen.
    `stale_after_days` lets a memory fact override the operational default
    (RESEARCH.md §5c).
    """
    if stale_after_days is None:
        stale_after_days = _STALE_AFTER_DAYS
    age = last_scan_age_days(store_dir, today)
    return age is None or age > stale_after_days


# A scan is only meaningful if most of the universe actually resolved.
_MIN_FETCH_RATIO = 0.5

# A ticker: 1-6 alphanumerics, optionally dotted/hyphenated (BRK.B, RDS-A).
_TICKER = re.compile(r"^[A-Z0-9]{1,6}(?:[.-][A-Z0-9]{1,4})?$")


def parse_universe(body):
    """Ticker list from a memory-fact body (commas and/or whitespace).

    Returns [] for an empty body — the caller decides what an empty universe
    means. VALIDATES tokens (audit F-A17): this used to upper-case any token, so a
    prose sentence in the `watch-universe` body became fabricated tickers that
    each "failed to fetch" — indistinguishable from a feed outage, which is the
    exact failure `parse_csp_lens_params` was hardened against and
    this parser never was. Raises naming the offending tokens so the fix is to
    the fact, not a guess.
    """
    tokens = [t.strip().upper() for t in str(body).replace(",", " ").split()]
    tokens = [t for t in tokens if t]
    # An empty body returns [] rather than raising: `parse_csp_lens_params`
    # reuses this parser for `own_worthy` and raises its own, better-named error
    # for an empty list, and the W6 caller reports the universe unavailable.
    bad = [t for t in tokens if not _TICKER.match(t)]
    if bad:
        raise ValueError(
            f"watch-universe body is not a ticker list: {', '.join(bad[:8])}"
            f"{' …' if len(bad) > 8 else ''}. Keep the body to tickers only "
            "(commas and/or whitespace) — prose here becomes fabricated symbols "
            "that look like feed failures."
        )
    return tokens
