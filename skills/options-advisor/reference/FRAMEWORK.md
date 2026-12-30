# Options Framework (distilled)

**Research basis: v2.14 (2026-10-14)** — distilled from `RESEARCH.md` (the single
research doc: v1 synthesis + the 13-claim adversarial audit CL-1..13 + G-011). v2.1
added the G-011 advisory IV-percentile signal (§1.4); v2.2 recorded the foundational-gate
verification (own-business, liquidity) and lowered the liquidity sell-zone band; v2.3
propagates the remaining open conflicts — CL-14 (own-business CC-only / CSP-advisory),
CL-10/G-010 (decline-speed downtrend gate), CL-9/G-009 (per-name HV sizing wired); v2.4
makes §5's DTE-as-gamma-risk-modulator explicit (CL-8 clarification, doc-only); v2.5
adds §7 candidate discovery (SCR-1..9 — cross-sectional IV−RV ordering, adverse-selection
red flags); v2.6 adds the held-longs momentum-break conversation trigger + defensive
overwrite defaults (§5 FW-5.5/5.6, RESEARCH §4h) and the cheap-vol LEAP lens (§7 FW-7.7,
RESEARCH §4j); v2.7 adds the acquisition-intent CSP lens (§7 FW-7.8) — **no new
research claim**: a composition of FW-7.2's verified ordering with the user's own
recorded parameters (memory fact `csp-lens-params`); v2.8 adds §8 book-level risk
(warn-only, user parameters); v2.9 demotes the FW-5.5 ordering to a house convention;
v2.10 (RESEARCH §4p) re-bases the §1.4 `iv_regime` realized-vol leg on **12-month HV**
(the window behind the validated construction, VRP-T1 3-0 — adoption is a §4p design
inference, validation pending via the `iv_history` series) and demotes a low reading
from a timing rule to a **sizing** input (VRP-T2/T7); v2.11 (RESEARCH §4p VRP-T1/T2 with
§4g SCR-1) moves the §7 FW-7.2 ranking key to IV minus **12-month** realized vol — the
Goyal–Saretto construction, ordering only — keeping the 30-day spread beside it as a
recent-quiet readout; v2.12 (RESEARCH §4s ST-1) adds the §7 FW-7.16 index-ETF condor /
vertical spread lens — a finds-only VIEW carrying Cboe CNDR's constants (0.20Δ short /
0.05Δ wings / expiry closest to 30 DTE / hold-to-expiry) with an ESTIMATE-only credit and
single-name use labelled extrapolation; no gate, size, or rank changed; v2.13 (no new
research claim) adds FW-7.16's **cap-fitted wing** — an OWNER sizing variant that holds the
CNDR short fixed and reports the widest listed protective wing under her RISK-LEVELS Level-3
`max_loss_usd`, labelled, beside the untouched CNDR pick. This is the single source of truth
for the strategy; the scripts implement it. When the research changes, follow
`UPDATING.md` to propagate it (framework → tests → scripts → docs) and bump this version; v2.14 adds the tenor-aware SHARE-LOT value line to FW-7.7 (owner parameter; the LEAP line is untouched; on the share ladder a construction straddle reads MARGINAL).

> **v2 recalibration (claims audit).** The audit *weakened* most load-bearing
> constants for the actual use case (single-name semis, taxable). Net effect:
> overwrite **less** and **more selectively**, default to **no-write** in strong
> uptrends, stop treating high IV as a reason to shrink size, and treat the
> index-derived edge as **not transferable** to single names without per-ticker
> validation. See `UPDATING.md` §3 + `RESEARCH.md` §5 for the rule→code→test map.

The decision rules this advisor applies. **This file is self-contained — you do
not need to read anything else to apply the framework.** It is distilled from
`RESEARCH.md` (same folder), the single research doc that holds the full evidence
base, every claim's vote tally, and citations if you ever want to verify a specific
claim — but that is an optional deep-dive, not a required read.

**Core thesis:** a durable edge in covered calls / LEAP structures comes from
*process quality, strike discipline, regime adaptation, and risk control* — not
from maximizing monthly "income." OTM / ~30-delta overwriting has historically
beaten full ATM overwriting *on the index*; on single-name semis in a taxable
account the "beats on return/drawdown while preserving upside" claim is
**WEAKENED** (CL-1) — the directional point (don't write ATM, don't cap winners)
survives, the magnitude does not. The default in a strong secular uptrend is to
**not write at all**.

The deterministic logic below is implemented in `../scripts/` and unit-tested —
prefer calling those scripts over re-deriving by hand.

**Rule IDs (U17).** Every rule below carries a stable ID — `FW-<section>.<n>` —
and each strategy constant in `scripts/` cites its ID in a comment. Grep an ID to
trace rule → code → provenance (`RESEARCH.md` §5). IDs are append-only: a retired
rule keeps its ID with a tombstone note; new rules take the next free number.

---

## 1. Pre-trade decision tree  → `scripts/filter.py` (`evaluate_candidate`)

Evaluate every candidate against these gates. Any failed gate = reject.

1. **Own the business? (FW-1.1)** Would you hold this tech name 6–18 months? **Covered calls:**
   No → reject (you may be assigned away / are capping a thesis-less position). **CSPs
   (CL-14):** this is *advisory only* — a CSP obligates *purchase*, not a 6–18mo hold, so
   the operative willingness test is gate 6 (assignment-acceptable: would you buy at the
   strike?). 6–18mo is an uncalibrated default (semis cyclical recovery argues 18–36mo).
2. **Event window? (FW-1.2)** Own/peer earnings or major product event within ~15 days?
   Yes → reject, *unless* the trade is explicitly an event-volatility sale. *Rationale
   (REVISED 2026-08-02, RESEARCH §4m):* the SCR-9 framing ("systematically overpriced
   earnings IV; the gate knowingly forgoes on-average-positive seller EV") **overstated the
   forfeit for single names** — pre-earnings IV is well-calibrated to the realized gap
   (3-0, J. Risk 2025) and unconditional single-name straddle selling is NOT profitable net
   of costs (3-0, Liu et al. 2023). The gate is nearly FREE where this repo lives: it buys
   ~5%-tail protection while giving up an edge the seller mostly could not have netted
   anyway. The `event_vol_sale` bypass stays available in code but has no verified basis —
   opening it requires new evidence (§4m Refresh-by 2027-02), and the bear-sleeve caps
   (defined-risk only, 1%/3%) bind it by default.
3. **Liquidity? (FW-1.3)** Can you enter/exit near the mid (tight spreads, real OI)? No → reject.
4. **IV regime (FW-1.4)** (vs the stock's own history): Low (current ATM IV under the
   stock's **12-MONTH** realized vol by ≥3 vol-pts) → **SIZE DOWN / lighter delta**;
   favor stock/LEAP for **new** exposure. **This is a sizing input, NOT a no-write
   timing rule** (RESEARCH §4p, 2026-09-04): no surveyed source supports a per-name
   "do not write" rule, and the only validated IV−RV construction (Goyal–Saretto,
   VRP-T1 3-0) measures RV over the most recent twelve months and is validated as a
   cross-sectional ranking device (VRP-T2), never as a single-name timer (VRP-T7:
   answered by absence). Normal → standard. High → **wider strike (keep)**. *Do not*
   shrink size or force partial-only on high IV alone (CL-7, WEAKENED): the VRP logic
   argues for *more* notional at high IV, and the size cut belongs to the **earnings
   gate** (§1.2), not the IV level.
   *RV windows (§4p):* the **30-day** realized vol stays on the context for the
   cross-sectional ranker (SCR-1), CL-9 sizing (HV30) and the readout — labeled a
   **recent-quiet measure with no timing evidence behind it**; it must not drive
   `iv_regime`, because a fixed short window flips sign by calendar aging (one
   observed case: crash days aged out, "VRP normalized", the write was admitted, the
   name ran +14% in 20 sessions). Consequence for FW-7.7: `leap_lens` membership
   (`iv_regime == low`) now reads against 12-month HV.
   *VRP-proxy note (CL-13, WEAKENED):* when `iv_regime` is supplied by the live feed
   (`marketdata.py`) it is an **implied-vs-realized-vol (VRP) proxy**, not a true
   historical IV rank (Polygon has no IV history). Treat as directional **only** when
   the spread is material — `marketdata` now requires an absolute IV−RV gap of **≥3
   vol-points** (not any positive ratio) before labelling high/low. Known gaps still
   open: earnings-window contamination and IV-spike suppression need a trailing-IV
   series we don't have (deferred — see `BACKLOG.md`).
   *IV-percentile selectivity (G-011, advisory):* when a browser is available, scrape
   a true 52-week **IV Percentile** (and IV Rank) from Market Chameleon for the name
   (Barchart, the original source, is blocked by the Chrome tool — see G-011-SPEC). IVP is
   the primary signal (spike-robust); IV Rank is only a cross-check — a >30-pt IVP/IVR
   gap means a post-earnings spike is distorting IVR, so distrust the read. Low IVP =
   thin premium → size down / prefer no-write (CSP: wait for higher IV; cash is
   reserved). Default floors 50 (general) / 66 (semis), **memory-tunable**. This is
   **advisory and LOW confidence** — the thresholds are index-derived, not
   single-stock-semis backtested (every adversarial verifier refuted on that point).
   It never rejects a trade. See `reference/G-011-SPEC.md`.
5. **Price regime (FW-1.5):** Strong uptrend → **default no-write** (CL-1); if writing,
   partial + ≤0.15 delta only. Sideways → standard (best environment). Downtrend →
   default no-write; reduce/hedge the long before selling calls for income.
   **Decline-speed gate (CL-10/G-010) — regime-independent:** whenever a 20-day return
   is supplied, a reading below **−10%** is *crash speed*, *whatever the trend label
   says*. The speed of the decline is the risk, not the label. This gate was previously
   nested inside the downtrend branch and was therefore unreachable when it mattered most:
   `marketdata.classify_price_regime` only says "downtrend" once spot < SMA50 **and**
   SMA50 < SMA200, so the first hard break of an uptrend is still labelled `sideways`
   while the name is collapsing (measured on one name: −44.6% over 20 sessions,
   classified `sideways`, passed every gate). Missing data is **not** a crash — with no
   20-day return the gate cannot fire, *except* in a confirmed downtrend, which keeps
   its **blanket reject** (conservative default). The slow-decline allowance stays
   downtrend-scoped: a *slow* decline (20-day return ≥ −10%) **with** positive VRP
   (high IV) → defensive **partial-only** (≤40% coverage, ≤0.20 delta) — fix the long
   thesis first.

   **What crash speed does depends on the structure (an owner scoping
   decision, *not* a new research claim; no constant added or
   moved).** The reading means the same thing for every structure; the action it should
   trigger does not.
   - **Cash-secured put, or any structure that commits NEW capital → hard reject**
     (unchanged). This is what the gate is for: it stops fresh capital being committed
     into a falling knife.
   - **Covered call on stock the account ALREADY holds → no longer a hard reject.** The
     downside exposure exists whether or not the call is written; writing it does not add
     risk — it slightly reduces it and monetises the elevated post-crash IV. The genuine
     objection to writing into a crash is **capping the rebound**, which is a different
     concern and needs a different answer, so it gets the framework's *existing*
     defensive treatment rather than a veto:
       - crash speed + **positive VRP (high IV)** → `modify`, **partial-only ≤40%
         coverage, ≤0.20 delta** — the same clamps the slow-decline allowance uses,
         which is precisely the answer to rebound-capping;
       - crash speed **without** positive VRP → **reject**. Thin premium plus a capped
         rebound is the worst of both, and it mirrors how the slow-decline path already
         treats a non-high-IV downtrend.
   - **Structure missing or unrecognised → hard reject.** Absent data is not an
     exemption.
   - The split applies to the regime-independent speed path only. A **confirmed
     downtrend** keeps its own behaviour exactly as before (blanket reject with no
     20-day return; crash speed rejects; slow decline + high IV → partial-only) —
     there the standing instruction is still *reduce or hedge the long first*.

   **Scope, stated explicitly:** the covered-call carve-out is for a call written against
   stock **already held**. *Buying* collapsing stock in order to write calls against it is
   a new capital commitment — exactly what the cash-secured-put reject exists to prevent —
   and is **not** covered. The engine has no "already held" flag and deliberately does not
   invent one; holding that line is the advisor's job at the point of advice, not the
   filter's.

   *Confidence unchanged:* CL-10 is **WEAKENED (1/3, medium)**. Neither the
   regime-independence fix nor this structure split strengthens it — the first made an
   already-approved rule reachable, the second routes an adjacent case to an
   already-authored treatment. No new claim, no constant moved.
6. **Assignment acceptable? (FW-1.6)** No → reject (never sell a call on stock you won't lose).

Verdict is `trade` (all gates clean, sideways/normal), `modify` (IV/uptrend
adjustments apply), or `reject` (with all reasons collected).

## 2. Strike / expiration defaults  → `scripts/regime.py` (`recommend`)

Regime table = **FW-2.1**:

| Regime | Delta | DTE | Coverage |
|---|---|---|---|
| Strong uptrend (low/normal IV) | **no-write default**; if writing, 0.10–0.15 partial | 21–45 (target 30) | 25–50% |
| Healthy uptrend (normal IV) | 0.18–0.32 | 21–45 (target 30) | full |
| Sideways/choppy (normal–high IV) | 0.22–0.37 | 21–45 (target 30) | full |
| Downtrend | — (default no-write) | — | none — reduce/hedge first. *Exception (§1 decline-speed gate, CL-10):* a **slow** decline + high IV → defensive partial ≤40%, ≤0.20Δ |

- **DTE: target 30, allowed 21–45 (FW-2.2)** (CL-6, WEAKENED). 45 is *not* a co-equal
  optimum — 30 is the mode; weeklies are a gamma-risk argument, not an income one
  (commissions collapsed, slippage is now name-conditional). The earnings gate
  (§1.2) pre-empts the calendar trigger every cycle on semis.
- **Bands intentionally overlap (FW-2.3)** (CL-2): delta is a continuum and the bands were
  *widened ±0.05* to drop false precision (they were practitioner heuristics, never
  quantitatively derived). The *regime* is the disambiguator — `recommend` is keyed
  on regime, so there is no run-time ambiguity. Within a band, **high IV leans to
  the lower-delta (wider-strike) end** (geometric, delta-preserving — the part of
  the old high-IV rule that transfers cleanly), low IV lightens coverage.
- **Strong uptrend → default no-write (FW-2.4)** (CL-1): overwriting a secular winner in a
  taxable account is a net drag once short-term-gains tax + capped upside are
  counted. If writing at all, cap delta at **0.15** and cover only part.
- **Low IV lightens everything (FW-2.5)** — favor stock/LEAP over selling cheap premium.
  Same input and basis as FW-1.4 (IV vs 12-month HV, RESEARCH §4p): a sizing lean —
  size down / lighter delta — never a no-write rule.
- PMCC **(FW-2.6)**: long LEAP **0.80–0.85** delta (CL-12 — raise the floor for single-stock
  semis; 0.70 is too permissive against gap risk), **365–450 DTE** (540 has no
  empirical support over 365); short front-month 0.20–0.30 delta (0.15–0.25 near
  earnings) above your near-term target; keep short strike above the long strike.

## 3. Underlier selection (tech-specific)

Start with the business, not the chain **(FW-3.1)**. Favor: recurring revenue, real FCF, net
cash / low leverage, liquid options across 30–90 DTE and LEAP maturities, valuation
sane vs its own history. **Size by per-name realized vol, not a sector binary
(FW-3.2)** (CL-9, WEAKENED): the old "semis < software" rule *inverts* in the current regime
(Jun-2026 HV30: two semiconductor names at 79% and 88% > a third at 46%; two software names > that third too). Target
equal dollar-delta; a name whose HV30 runs > ~1.5× the portfolio-median HV warrants
partial-only / a smaller lot, regardless of sector. *(Now wired (G-009):
`portfolio.check_vol_sizing` flags names HV30 > 1.5× the portfolio-median HV, warn-only,
on top of the placeholder single-name cap.)* Keep a *sector event calendar* **(FW-3.3)** — peer
earnings reprice your IV.

## 4. Risk scorecard  → `scripts/scorecard.py`

Track, per trade and per portfolio:
- **EV per trade (FW-4.1)** = P(win)·avg_win − P(loss)·avg_loss − costs (must be net of frictions).
- **Premium capture (FW-4.2)** = credit kept / initial credit.
- **Overwrite drag (FW-4.3)** = stock-only return − covered-call return (how much upside you gave up).
- **Sharpe / Sortino (FW-4.4)** for the sleeve.
- The metric that matters most **(FW-4.5)**: realized (implied − realized vol) spread after costs & taxes.

Portfolio controls **(FW-4.6)**: small single-name sizing; cap short-call notional, one-subindustry
exposure, count of positions with earnings inside a month, and net long LEAP vega.

## 5. Management & exits

- Manage in the **21–35 DTE** window **(FW-5.1)**, IV/earnings-conditioned — not at a hard 21-DTE
  mark (CL-8, WEAKENED): 21 DTE is rounded convention, not a mathematical
  discontinuity, and the "15–20% benefit" figure was proprietary/mid-price and did
  not replicate (independent tests find hold-to-expiry has comparable or better
  Sharpe). The override that *does* hold on semis: **manage before the earnings
  print**, every cycle — that, not the calendar, is the real trigger. For deep-OTM
  (Δ<0.15) shorts, 50%-profit / ~14-DTE is fine.
- Take the short call off after capturing most of the premium **(FW-5.2)**; roll only for a
  *reason* (better strike, more time, cleaner event risk) — not to dodge assignment.
- Treat assignment as a valid planned exit **(FW-5.3)**. Check ITM short calls before ex-dividend.
- **DTE is a risk modulator, not a timing trigger (FW-5.4)** (CL-8). The primary triggers
  are *event* (earnings/product) and *moneyness*; DTE earns **no** mechanical
  profit-taking exit — the "close at ~21 DTE for a 15–20% benefit" magnitude did
  not replicate. What *does* survive is its effect **through gamma**: as a short
  nears expiry, gamma rises, so an **ITM/ATM** short's delta and assignment
  probability swing harder per dollar of underlying. So the closer to expiry a
  short sits **while near its strike**, the less you leave the decision to chance —
  DTE sharpens how urgently the event/moneyness triggers fire, it doesn't fire on
  its own. Deep-OTM (Δ<0.15) it barely matters (the 50% / ~14-DTE rule already
  covers it); near-the-money into expiry it matters most. (Survives via CL-6's
  "only gamma-risk arg remains.")
- **Held-longs momentum-break check → conversation, never an order (FW-5.5)**
  (RESEARCH §4h). At every advise / daily-screener touch, run `marketdata.held_long_momentum`
  on each HELD long delta (LEAPs, shares): close below the 20-day SMA, or a
  distribution day (down day on ≥1.5× the 50-day average volume), → **raise the
  overwrite/hedge conversation**. Both thresholds are **house heuristics** — no
  calibrated backing exists (HLD-1) and down-breaks show no ≥10% follow-through
  26–49% of the time (HLD-2) — so the prompt is deliberately cheap to be wrong
  about. Volume weights severity, never gates (HLD-3, upside-calibrated). Pattern
  context (double-top failure, failed retest) is a judgment layer on top, not
  computed. When the break comes with elevated IV (IVR>50 — convention, not
  calibration, HLD-6), the default response to *discuss* first is selling calls
  against the position (overwrite / PMCC short leg) or a call-financed collar,
  in preference to outright put-buying. Swept by code in `run_scan` since
  2026-09-18 (G-042); the overwrite-lens readout leads with any held long that
  is uncovered while the prompt is live (SCREENER.md).

  > **This ordering is a HOUSE CONVENTION, not evidence (revised 2026-07-28).** It
  > was carried as "ordering-only evidence (HLD-4)" until a re-examination found
  > every source behind it — SET50 index options, BXM vs PPUT, Foltice — to be an
  > **index benchmark**, which this framework's own Honesty rule says does not
  > transfer to single-name tech. Present it to her as house practice, exactly like
  > FW-5.6, and never as a research finding.
  >
  > **Two rationales are now BARRED from supporting it.** (1) *"Buying puts when IV
  > is already elevated is worse"* — killed 0-3 (delta-hedged **index** puts, which
  > strip out the directional payoff a protective put exists to provide). (2) *"Long
  > puts bleed"* — the PPUT/CLL/AQR corpus measures a systematic always-on overlay,
  > not a discretionary response, and the single-name pricing case is ≈zero in both
  > directions. Argue the ordering from **cost and her stated income-first
  > preference**, which are true, or do not argue it.
  >
  > Never quote an expected cushion (all magnitudes killed).
- **Defensive-overwrite strike placement in a V-bounce (FW-5.6) — house
  heuristic, uncited (HLD-7).** When RSI is rising off oversold / a V-bounce is
  underway, place the short-call strike **above the nearest swing high and the
  50-day SMA**, accepting less premium; income-default strikes only in flat or
  fading tape. The strike-selection literature is silent on market-condition
  differentiation — present this as house practice, never as evidence-backed.
- **Held-LEAP appreciation check → harvest / roll-up / trim conversation, never
  an order (FW-5.7).** The upside mirror of FW-5.5: that check watches a held
  long delta breaking DOWN; this one watches it appreciating until the option
  stops being an option. When a **HELD** long LEAP's stored delta reaches
  **≥ 0.92** — an **OWNER parameter** (raised from an initial
  0.90 to restore separation from the QF-019
  entry-search ceiling at 0.90, so an extended-band entry never prompts
  harvest on day one; the practitioner vectors sit at 0.90 — §4f LEAP-3's
  verified test-vector row ("delta ≥ 0.90 → roll-up
  candidate") and the keeper LEAP-7 ("roll up at ≥ 0.90, reset to
  0.75–0.82") — so her line deliberately sits above them; ships as
  **practitioner-heuristic, not hard evidence — say so**) — the advisor raises a structured conversation and nothing else
  (never auto-acts, never places an order). Engineering hook:
  `bookrisk.leap_harvest_check` (report-only; a position with no stored delta
  is reported **unavailable with the reason — never guessed, never silently
  skipped**). The conversation MUST cover, every time:
  1. **Any roll target is re-gated**, not waved through: the B-007 **vol-only
     extrinsic ≤ 12%-of-premium** gate on the TARGET contract (§4f LEAP-3:
     run the extrinsic filter on roll targets, not just new entries) and
     re-entry into the **0.75–0.85 delta band** (owner parameters, source of
     truth `RISK-LEVELS.md`; roll targets run the same strike search as new
     entries, so the §4o conditional 0.87Δ extension reaches them
     **mechanically** — an inheritance of the shared search, not a separately
     recorded approval; see `RISK-LEVELS.md`).
  2. **Sleeve-cap recheck** against the `core-leap-sleeve` fact (single LEAP
     ≤ 25%, total ≤ 60% of account) — appreciation drifts a compliant
     position over a cap with no trade ever occurring.
  3. **Tax advisory flag** (§4f LEAP-9 posture): realizing gains has tax
     consequences — "consult tax guidance". Advisory only — the LTCG-clock
     mechanism was refuted 0-3; never compute or assert tax.
  4. **Roll economics computed with `optmath` at decision time** — the §4k
     precedent, opposite sign here: §4k rolls a deep-ITM **short** call up
     (IV crush widens the debit); this is the **long** leg, sell rich-delta /
     buy lower-delta. Compute the actual legs at live marks; never assert a
     direction from memory.

## 6. Failure modes to flag (anti-patterns)

**(FW-6.1)** Chasing premium · selling too close to spot (ATM) · overwriting strong winners ·
event blindness · weekly overtrading · refusing assignment · ignoring taxes ·
treating a PMCC like stock (it has vega and a finite life). *Note (CL-11):* a
covered call also embeds a convexity-driven equity-**reversal** exposure whose
compensation is uncertain — smaller for OTM strikes, unvalidated for single-name
tech; treat it as a framing caveat, not a calibrated drag.

## 7. Candidate discovery (screener)  → `scripts/screener.py` (`screen`, `run_scan`)

Research basis: §4g (SCR-1..9, 2026-07-06); ranking window §4p (VRP-T1/T2, 2026-09-04).
The screener *finds candidates*; it never
advises. The run's defining verification result — **structure survived, magnitudes
died** — shapes every rule below: the ranker orders, it does not promise edge.

1. **Funnel, never a parallel advice path (FW-7.1).** Screener output is a shortlist of
   candidates *to evaluate*; every pursued name still runs the full §1 decision tree
   with its own inputs. Every scan entry carries an explicit **`event window:
   UNCONFIRMED`** flag until earnings proximity is confirmed per §1.2 — the scan never
   pre-clears the event gate.
2. **Ranker = cross-sectional IV minus 12-MONTH realized-vol spread, descending —
   ordering only (FW-7.2)** (SCR-1, SCR-2; window per RESEARCH §4p VRP-T1/T2, v2.11).
   The only ranker with single-name academic support is the cross-sectional
   implied-minus-realized spread in Goyal–Saretto's construction — and that
   construction computes RV over the most recent **twelve months** (VRP-T1, 3-0), as
   a ranking device across names (VRP-T2), never a per-name timing threshold. The
   sort key is therefore `atm_iv − realized_vol_12m` (`vrp_spread_12m`); the 30-day
   spread (`vrp_spread`) is **reported beside it as a recent-quiet readout**, never
   the ordering input — a 30-session window re-orders the universe on one quiet or
   one jumpy month, which is exactly what the 12-month window damps (measured on the
   live survivor set; see `UPDATING.md` v2.11). The signal is not an
   earnings artifact, so it retains meaning under our separate earnings gate. All
   profitability magnitudes were killed in verification: attach **no expected-edge
   claim**, and disclose that within-universe discrimination in a compressed
   ~25-name (research figure; a live universe may run larger) set is untested (LOW confidence on fine ordering; the top-vs-bottom
   of the scan is meaningful, adjacent ranks are not). A survivor whose context lacks
   `realized_vol_12m` is **excluded with the reason stated** (an FW-7.3 extension) —
   never silently ordered on the 30-day figure. The result carries
   `ranking_basis: "12m_hv"` so a later reader of the stamp knows which basis
   ordered it.
3. **Hard screens before ranking (FW-7.3):** `chain_liquid` required (SCR-3 — the
   apparent mispricing concentrates in illiquid names where it is not capturable;
   reuses the §1.3 GATE-2 proxy); downtrend regime excluded (the §2 default for
   downtrends is no-write — the §1 decline-speed exception path stays available via a
   full advise on that name); names with missing IV/RV data excluded with the reason
   stated — **never ranked on guessed data**.
4. **Directional richness is a red flag, never attractiveness (FW-7.4)** (SCR-6/7/8).
   Steep put skew, puts bid relative to calls, and sharp put-IV run-ups mark informed
   negative-news flow: they predict underperformance (~10.9%/yr for steepest smirks,
   pre-decay) and the *worst next-quarter earnings shocks* — information the earnings
   gate does not capture (it reaches a quarter out). Operational veto thresholds are
   **unresolved research debt** (RESEARCH.md §6 screener debt, Q3): until a verified pass lands them, treat
   any observed directional-richness signal as a qualitative warning to surface, never
   a rank bonus. Never sell premium *because* skew is steep.
5. **Never rank on IV level, premium yield, or IVOL alone (FW-7.5)** (SCR-1 — no
   evidence; SCR-9 — without the event gate these top-rank imminent-earnings names;
   SCR-5 — the idiosyncratic-vol premium compensates exactly the risk an unhedged
   seller keeps). "Highest premium" is §6's chasing-premium anti-pattern given a
   ranking function.
6. **Scans are point-in-time (FW-7.6).** Results stale unless from the *same
   calendar day* (`screener.scan_is_stale` — daily-screener default since B-004,
   2026-07-15; operational default, memory-tunable via `stale_after_days`); when
   stale at the start of an advise/discover interaction the refresh runs
   foreground and announced (never scheduled/background); the feed is unreliable immediately
   post-earnings (stale close, glitched ATM IV — observed in live use), so re-scan
   rather than reuse, and distrust a scan taken right after a print. Cost framing for
   any downstream EV uses **effective** spreads (patient execution <40% of quoted,
   SCR-4), consistent with working orders near mid.


7. **Cheap-vol LEAP lens (FW-7.7)** (RESEARCH §4j). Names passing the same hard
   screens whose IV regime is **low** are surfaced under `leap_lens`: thin premium
   for selling, but potential **core-LEAP entry candidates** — the dual screen that
   once nearly missed a core-LEAP entry. Route any pursued name through the
   `RISK-LEVELS.md` core-LEAP checklist (value screen, support, written
   invalidation, staged-entry choice). **The value screen's PEG ladder is PINNED
   (RESEARCH §4n): fail > 1.6, marginal ~1.38 — an
   OWNER parameter, never presented as empirically derived (no study validates
   any cutoff; the fixed tenor argues stricter-than-shares; the quality-tier
   carve-out was researched and has NO backing). Construction pinned with it:
   forward P/E on next-FY consensus EPS ÷ consensus forward EPS growth; when
   constructions straddle a line, report the spread (§4l). Live values +
   provenance: `value-ladder-params` memory fact. Her written conviction
   override (the QF-001 pay-up clause) survives unchanged.** **Tenor-aware SHARE-LOT value line (v2.14 — owner parameter;
   a TENOR tier, not the quality tier §4n
   finding 4 rejected — the basis is §4n finding 3's asymmetry: a holder can
   wait out a de-rating, the option cannot): a STAGED SHARE LOT
   (`RISK-LEVELS.md` Share-Path Checklist leg 1) FAILS above PEG 2.0; 1.6–2.0
   reads MARGINAL and requires her one-line conviction note stated at the
   tranche. On the SHARE ladder only, a straddle reads MARGINAL, never PASS —
   'straddle' = the pinned construction above and the FY+2-forward construction
   landing on opposite sides of a line (the PAIR is an OWNER parameter;
   §4l still reports every construction). The LEAP ladder (fail > 1.6, marginal ~1.38, §4l
   report-the-spread) is UNTOUCHED. Her conviction override applies ABOVE 2.0 for shares
   exactly as on the LEAP ladder — no ceiling (owner parameter).
   The median-of-constructions variant is PARKED (G-047).
   The numbers are hers, not evidence-derived (§4n: no study validates
   any cutoff). Live values + provenance: `value-ladder-params`.** Checklist runs
   with the IVP **soft preference** <~40–45
   (author-synthesized — a 30-day IVP is an *unvalidated proxy* at LEAP tenor,
   LEAP-2, direction of the error unknown). Every entry criterion is convention,
   not evidence (LEAP-1/4/5), and being net long options pays a negative
   volatility premium (LEAP-3) — say both to the user. The lens finds candidates;
   the sleeve's caps decide. Since 2026-07-17, `run_scan` additionally attaches a
   contract-level **B-005 extrinsic ESTIMATE** to each lens entry
   (`b005_extrinsic`: best 0.75–0.85Δ, 18–36mo call by **vol-only extrinsic
   share** vs the **≤12%-of-premium** owner parameter, source of truth
   `RISK-LEVELS.md`) — estimate-basis labeled (BSM at the contract's own IV;
   this plan has no live option quotes) and finder-only: QF-001
   fundamentals-first still gates entry, and the B-005 gate itself fires at
   decision time on live platform quotes.

   *Conditional 0.90Δ search extension (owner parameter, raised
   from an initial 0.87; RESEARCH §4o).* The primary 0.75–0.85 band is
   **UNCHANGED** and remains
   her owner parameter. Only when **no** strike in the primary band passes
   the ≤12% vol-only gate (itself an INTERNAL calibration kept for want of a
   verified alternative, not positive evidence for 12 — §4o's own usage rule)
   does the strike SEARCH extend to **0.85–0.90Δ** —
   a sanctioned conditional fallback, never the default; the search returns
   the LOWEST vol-extrinsic passer, so shallower extension depths win
   whenever they clear. Backing (§4o,
   deep-research lite wf_7442203f-280, 2026-08-11): credible practitioner
   delta conventions span 0.70–1.00 (endpoint conventions verified 3-0 each),
   and §4o's measured single-name case ran 14–36% vol-only extrinsic across the
   0.75–0.85 band at IV ~51–55 while ≤12% was reachable at 0.86–0.87Δ. Extended results are
   always **labeled** (`extended_band: true`, the failing in-band best kept
   alongside — never silently mixed) and every readout carries the §4o
   leverage caveat: the deeper strike trades leverage for lower extrinsic,
   and whether reduced leverage at extended depths (0.85–0.90) still beats
   staged shares is §4o
   **open question 2** — her call + modeling, not settled evidence. The
   0.90-entry / 0.90-harvest adjacency this raise created was RESOLVED:
   the FW-5.7 harvest line moved to 0.92, restoring
   separation (an extended-band entry never prompts harvest on day one). When
   nothing passes in either range, behavior is unchanged (block/degrade,
   staged-share fallback per §4o's IV-regime finding).

   *B-005 gate re-base (B-007, owner parameter — supersedes the
   earlier raw ≤15%).* Raw extrinsic on a deep-ITM LEAP is two different
   costs: the **rate carry** `K(1−e^(−rT))` — the implicit financing cost of
   deferring the strike, offset in practice by interest earned on the unspent
   capital — and the **vol premium** actually paid for optionality. The gate
   now decomposes them and reads only the vol share:
   `vol_extrinsic = est_price − (S−K) − K(1−e^(−rT)) = est_price − S + K·e^(−rT)`,
   **PASS iff vol_extrinsic / est_price ≤ 12.0%** (boundary: exactly 12.0%
   passes, mirroring the old semantics). Both decompositions are reported at
   every enrichment (raw kept for transparency; `passes` keyed to the vol
   share). The form is **rate-self-adjusting**: the superseded raw 15% was a
   zero-rate-era practitioner convention (author-convention, RESEARCH §4j) —
   at 2026 rates the carry floor alone ran 15–26% of premium, and the raw gate
   passed ZERO candidates from its creation to the re-base.
   Evidence (measured on six names, r=4.26%): name A raw 26.2% → vol-only 10.1%
   PASS; name B 24.7% → 10.1% PASS; name C 26.4% → 10.9% PASS; name D 32.1% → 17.0%
   FAIL; name E 40.3% → 32.5% FAIL; name F 41.5% → 34.3% FAIL — exactly the
   quality-vs-expensive-vol discrimination the gate was built for. Caveats,
   stated with any use: the carry offset assumes freed capital earns near r
   (e.g. cash earning ~3.35% vs r 4.26% — ~80% offset), and q=0 still biases
   toward FAIL (ignoring dividends overstates est_price while carry is
   unaffected, so the vol share is overstated — the safe direction for a buy
   gate). Delta band, 18–36mo windows, q=0 basis, per-name failure isolation,
   and clip reporting are all unchanged.

8. **Acquisition-intent CSP lens (FW-7.8)** (no new research claim — composition of
   FW-7.2 + user parameters; built 2026-07-14 after three hand-assembled CSP tables).
   Names passing the same hard screens are additionally read as "which names could I
   be paid to buy": surfaced under `csp_lens` when they are (a) on the user's
   **wheelable own-worthy list**, (b) **ATM-collateral fit** vs the per-name CSP cap
   (`spot × 100 ≤ cap`), and (c) under the **acquisition IV ceiling**. Names on the
   list that fail (b) or (c) are **shown, never silently hidden**: cap misses carry a
   `cap_blocked` marker with the arithmetic; over-ceiling names carry a
   `spreads_only` marker (defined-risk structures only at that vol, via a full
   advise). All three parameters are the user's recorded decisions, read at scan time
   from the `csp-lens-params` memory fact — never hardcoded, never guessed; a missing
   or unparseable fact makes the lens report itself **unavailable, naming the fact**,
   rather than show a partial view. Ordering within the lens reuses FW-7.2's IV minus
   12-month-RV ordering (`vrp_spread_12m`, v2.11; ordering only — no expected-edge
   claim), with both spread columns carried on every entry. Every entry keeps the
   `event window: UNCONFIRMED` flag and states the **30-day expected move**
   (`atm_iv × √(30/365)`) so the gap a CSP underwrites is explicit. The lens FINDS
   candidates only; every pursued name still runs the full §1 gates (for CSPs the
   operative gate is FW-1.6 assignment-acceptable, per CL-14).

9. **Decline-speed readout on the scan (FW-7.9)** — **no new rule; it makes FW-1.5
   reachable at scan time.** The screener hard-screened on `price_regime ==
   "downtrend"` and never read `return_20d`, so a name collapsing while still
   labelled `sideways` ranked normally: `classify_price_regime` only says
   "downtrend" once spot < SMA50 **and** SMA50 < SMA200, which is exactly the
   condition a fast first break has not yet met. Measured once on a live
   40-name universe: **9 of 28 ranked names sat below the −10% line and every one
   was labelled `sideways`** (20-day returns from −10.8% to −33.9%). Until this
   readout the gap could only be worked around with out-of-band fetches.
   Every ranked entry therefore carries `return_20d` and a `crash_speed` boolean,
   and the scan returns a `crash_speed` block computed over **all** fetched
   contexts — including hard-filter exclusions, since a downtrending or illiquid
   name is precisely what a decline readout exists to surface (same posture as
   the technical lenses, B-016).
   **Crash-speed names stay in `ranked`, flagged, never hidden** (an owner
   choice): FW-1.5's *action* is structure-aware — a covered call on
   stock **already held** is clamped to a defensive partial-only write when VRP is
   positive, and only a structure committing **new capital** is hard-rejected — so
   dropping the name would hide legitimate overwrite candidates. The threshold is
   **not redefined here**: `screener` imports `filter._CRASH_SPEED_20D`, the single
   source of truth for CL-10/FW-1.5. Missing `return_20d` yields `None`, never
   `False` — absent data is not a crash, and the name is reported under
   `unevaluated` with its reason. **Read `breadth` first**, as with the technical
   lenses; a readout, never a rank input and never an edge claim.

10. **Held-long overwrite lens (FW-7.10)** — **no new rule; it makes the income side
    of an EXISTING book visible in the daily read-out.** `ranked`, `leap_lens` and
    `csp_lens` all answer questions about *new* capital or a *new* position. Nothing
    read the scan against the book she already owns, so a scan could be
    reported as "zero clean candidates" while a fully gateable overwrite on a held
    name sat inside it — to be found only by hand, off the read-out. Her `overwrite-check-on-held-longs` rule had
    already named the hand-assembly as the remaining gap.
    The lens joins held long deltas (shares in round lots, plus long calls as PMCC
    capacity) to the scan's contexts, **nets out contracts already written** so it
    never proposes writing against covered shares, and assigns each name a **posture
    mapped directly from FW-1.5** — no new threshold, no new constant:

    | Regime / speed | Posture | FW-1.5 source |
    |---|---|---|
    | sideways | `standard` | best overwrite environment |
    | strong uptrend | `shield_only` | default no-write; if writing, partial + ≤0.15 delta |
    | crash speed **with** positive VRP (`iv_regime` high) | `defensive_partial` | structure-aware carve-out for stock ALREADY held |
    | crash speed **without** positive VRP | `blocked` | reject — no edge to justify a defensive write |
    | **slow** downtrend (20-day return ≥ −10%) **with** positive VRP (`iv_regime` high) | `defensive_partial` | slow-decline allowance — partial-only, ≤40% coverage, ≤0.20 delta; fix the long thesis first |
    | any other downtrend (crash speed, no 20-day return, or no positive VRP) | `blocked` | reduce/hedge the long before selling calls for income |
    | no `price_regime` (fewer than 200 daily bars — `classify_price_regime` refuses a 50/200 label) and not crash-flagged | `no_gate_reading` | the gate refuses the candidate, so there is no posture: neither standard nor blocked, not counted as actionable — gate by hand |

    **The downtrend rows were corrected (an owner ruling — not an
    advisor inference):** the lens had printed `blocked` for *every* downtrend while
    `filter.evaluate_candidate` — FW-1.5's own slow-decline allowance, §1 above —
    admits a covered call in a slow downtrend with high IV as a partial-only write.
    The gate's reading governs. No rule, threshold or
    constant changed: the lens now reads the same three inputs the gate does, and a
    test sweeps the regime × IV × speed grid asserting the two agree **for every
    context that carries a valid `price_regime` and `iv_regime`**. (A context with
    no `price_regime` — fewer than 200 bars — has no gate reading at all, since
    `evaluate_candidate` refuses it; unless it was crash-flagged the lens used to
    fall through to `standard` there. **Closed:** such a
    name now reads `no_gate_reading` — neither standard nor blocked, not counted
    as actionable, no `regate_path` — and is gated by hand. A crash-flagged name
    with no label keeps its crash-speed reading, unchanged: the speed check is
    regime-independent.)

    **Every entry carries the ATM-IV window warning, and this is the point of the
    lens as much as the join is.** `build_market_context` samples ATM IV from the
    **25–50 day** window, which can *contain* an earnings print while the expiry
    actually being sold sits outside it. Measured once: the scan showed a held name
    at **+8.6** VRP; the expiry actually traded sat at **+0.95** — the difference
    was entirely an earnings print sitting inside the sampling window. **Price the
    traded expiry, never the scan's ATM IV, whenever an event sits between them.**
    A held name with no context is **reported with its reason**, never dropped.
    Ordering is by the FW-7.2 spread (IV minus 12-month RV since v2.11; the 30-day
    spread rides along as a recent-quiet readout), ordering only — **no
    expected-edge claim**, and the lens finds candidates only: a pursued name runs
    the full §1 path. `blocked` and `defensive_partial` entries also carry a
    **flat-price re-gate path readout** (`regate_path`, 2026-11-23: sessions until
    the decline-speed flag clears including any re-fire, sessions until the trend
    label changes, and the distance to the IV-high line) — a readout only, with no
    gate, size or rank effect, and clearance by aging is not recovery (FW-7.13).

    **Per-account options approval (amendment 2026-08-11):** `writable_contracts`
    stays the HOUSEHOLD number; `executable_contracts` is the venue-aware one.
    The store already stamps `broker` on every position record; the
    `account-approvals` memory fact (`broker-label: yes|no|unknown` lines,
    labels validated against the store's account whitelist) records HER
    per-account options-approval statements — **only her statements populate
    the fact**, never an inference. Capacity at an account whose approval is
    `no`, `unknown`, or unrecorded is **reported under `non_executable` with
    the venue reason** ("no approval ruling recorded — ask" when unrecorded) —
    never hidden, and never a guessed yes. No fact, or a malformed one, → the
    lens reads household-only, unchanged (a top-level note names the fact).
    Three misses drove this: a "writable" count that was the household number
    while fewer contracts were executable at the approved account; a delegated
    gate run that returned BLOCKED-ON-ASK because options approval was
    unrecorded for one account; and a covered call proposed on shares held at
    an account that does not allow options.

11. **Dated event windows on scan entries (FW-7.11, B-020 — G-016 wiring)** — **no
    new gate math; it reads the earnings calendar the system already holds against
    the scan.** The blanket `event window: UNCONFIRMED` stamp was correct but
    undated, so event-blocked names kept reaching the read-out as candidates:
    three names once screened rich with confirmed prints days away — in
    every case the rich scan IV WAS the earnings build (SCR-9) — and days later
    another name was presented as the top CSP candidate on VRP alone with its
    imminent print date flagged merely "unconfirmed" — the identical miss. `run_scan` now
    machine-reads the `earnings-calendar` memory fact
    (`TICKER: YYYY-MM-DD, confirmed|estimated[, source]` lines) and attaches
    `event_date`, `event_status`, `days_to_event` and `event_within_15d` to every
    entry in `ranked`, `csp_lens` and `overwrite_lens`, replacing the blanket flag
    with a dated, provenance-carrying one only where the calendar has the name.
    **Only a CONFIRMED date may ever set `event_within_15d` to `False`** — an
    estimated date is not a clearance: it reads `None` and its flag says confirm
    before entry. **A confirmed print more than 60 days in the past is not a
    clearance either** (owner decision, `screener._STALE_PRINT_DAYS`):
    it says nothing about the NEXT print, so it reads `None` with a
    next-print-UNCONFIRMED flag; a print 60 days old or newer keeps the
    post-print re-gate reading. A name absent from the calendar keeps the UNCONFIRMED flag and
    `None` fields — never guessed. The 15-day window is `filter`'s FW-1.2 constant,
    imported, never re-declared, and the §1.2 gate itself is untouched; a missing
    or malformed fact degrades to a top-level note naming the fact while the scan
    still runs.

12. **Jump-adjusted RV readout (FW-7.12, G-028)** — **readout only: no gate, no
    ordering, no threshold changes anywhere.** The other half of the window
    problem FW-7.10's caveat names: B-018 is the print sitting **inside** the
    sold IV window; this is the print sitting **behind** the trailing RV window.
    `realized_vol` uses a trailing 30-session window, so for ~30 sessions after
    an earnings print the jump day itself inflates RV and depresses the scan's
    30-day `vrp_spread` column (since v2.11 a readout, not the ordering input —
    FW-7.2). Measured on the scan's own code path (live bars +
    live 25–50d ATM IV): distortion **4.7–18.9 vol points** against the 3-pt
    materiality floor — name A −9.5 → −2.7, name B −5.6 → −0.9, name C −16.9 →
    **+2.0** (a sign flip). Where an entry's FW-7.11 event stamp is a
    **CONFIRMED** print falling inside the trailing RV window, the scan attaches
    `rv_ex_print` / `vrp_spread_ex_print` / `excluded_print_date` beside the raw
    numbers — **both numbers always shown**. The adjustment is a readout on the
    **30-day column** only; it never touches the ordering, which FW-7.2 sets on the
    RAW 12-month spread (v2.11) — a window in which one print day is a far smaller
    share than it is of 30 sessions.
    **House convention (session-timing pair drop — a mechanical fail-safe, NOT a
    tuned constant):** the earnings calendar records print *dates* but not
    reliably BMO/AMC, so the returns landing on **both** the print date D and
    the following session D+1 are dropped — a BMO print's reaction return lands
    on D, an AMC print's lands on D+1, and dropping the pair is the only variant
    that never misses the jump regardless of session timing, at the cost of one
    clean day out of ~30 (B-015 labeling discipline). Drop, never replace.
    **The exclusion is only defensible because the dropped day is a KNOWN
    scheduled print**: the jump is variance the market truly realized, and blind
    max-|move| exclusion was explicitly rejected in deliberation — it would
    lower RV on *every* name, including unscheduled informed-flow days, which is
    exactly what FW-7.4 calls a red flag, never attractiveness. An `estimated`
    date never triggers the adjustment, and no confirmed print inside the window
    → no adjusted number at all, never a guess. `filter.py` and every §1 gate
    are untouched.

13. **The recovery watch (FW-7.13, G-030)** — **a registry plus a readout: no new
    gate math, no new threshold, and a fired trigger yields a RE-GATE, never an
    entry.** Why it exists: the CSP blackout and the LEAP blackout are mechanically
    simultaneous — a fast decline spikes trailing RV (kills sell-side VRP), trips
    the FW-1.5 crash gate (kills new-capital structures), breaks support (kills the
    core-LEAP checklist), and spikes IV past her buy ladder, all off one underlying
    state (memory fact `crash-blackout-reconciliation`).
    Measured once: 6 of 13 leap-lens names crash-flagged, both B-005 passes
    non-crashed, crash breadth 18/41; the anchor class was two names with a value
    verdict on file (one PASS, one marginal) — both
    crash-blocked. So fundamentals-passed names waiting out price/vol blockers were
    hand-carried in prose facts, the exact hand-assembly failure mode B-018 closed
    for overwrites.
    The `recovery-watch` memory fact is a machine-read registry of names **with a
    fundamentals verdict on file** — verdict `pass` or `marginal` ONLY; a FAIL or
    INCOMPLETE name may not be listed (an unscored gate is not a passing gate,
    RESEARCH §4l) — each carrying its verdict date, refresh-by date, source slug,
    and an `active`/`dormant` state. The scan joins the registry daily to signals
    it ALREADY computes; **triggers are mechanical only**:
    - **crash-flag aging** (the workhorse): the flag clearing is reported as a
      re-gate prompt, with the warning that **aging can clear the flag at a FLAT
      price — clearance is not recovery** (memory fact
      `crash-gate-clears-by-aging-not-recovery`); the full §1 gate path applies
      at today's prices.
    - **IV vs her ladder**: ATM IV read against the fact's `iv_ceiling_pct` header
      (HER never-buy-options-above-IV-80 ladder — her number, from her fact; no
      header → the IV trigger reports unavailable, never a default).
    - **golden cross as CORROBORATION only**: G-024 measured crosses firing ~2x/yr
      universe-wide and RESEARCH HLD-1 records no out-of-sample predictivity, so a
      cross may corroborate a re-look, never drive one. Chart patterns are
      excluded entirely per G-025's kill.
    A `dormant` name reports nothing until the crash flag APPEARS (it then reads
    active-with-triggers-armed); an expired `refresh_by` flags the verdict stale —
    refresh the fundamentals before acting on it. A watched name absent from the
    scan is reported with the reason, never dropped (B-016 posture). The roster is
    HER call: the lens ships with no roster, and the fact is written from her
    stated picks. No expected-edge claim attaches to anything here.

14. **The news lens (FW-7.14, G-029)** — **readout only: no gate, no sizing, no
    ranking input, and no directional-timing claim anywhere.** An unusual-news
    readout over **HELD names only** (every open position's underlier — equity
    and option alike), attached to the daily scan: one news call per held name
    since the last scan stamp (fallback: two days back — an operational window,
    RESEARCH §5c class, not a strategy number), articles deduplicated by id
    across tickers, then passed through a **deterministic unusual-filter** over
    title + description + keywords. The surfaced classes: M&A / stake-building
    (acquisition, merger, tender, activist, 13D), forced liquidation / margin
    calls / unwinds / fire sales, bankruptcy / default, regulatory-legal action
    (DOJ, FTC, antitrust, investigation, probe, lawsuit, settlement), guidance
    cuts / withdrawals / preannouncements, CEO/CFO departures, and short
    reports — plus a pass-through for articles whose per-ticker sentiment
    insight for the held name is negative AND whose keywords name a discrete
    event. **Routine coverage stays out** — price-move recaps, analyst
    price-target changes, listicles — and that exclusion is test-enforced.
    Its value is the RESEARCH §4i framing, verbatim: **risk posture and
    context, never directional timing** — the same run that retired the
    Asia-semis "early warning" as a signal. So nothing here feeds a gate, a
    size, or a rank: `ranked`, `csp_lens` and `overwrite_lens` are
    byte-identical with and without news hits (test-enforced), and a fired
    readout is a prompt to read the source, never a verdict on the name.
    Every surfaced entry carries its ticker(s), published date, publisher
    name, article link and a one-line description, and a single-source story
    is labeled `unconfirmed: true` — verify before treating it as fact.
    Zero hits → an available-but-empty block and a SILENT read-out (FW-7.13's
    "silence is the design"); entries are capped per scan (oldest dropped,
    the drop count reported — an operational cap, §5c class). The keyword
    vocabulary is a **labeled operational convention** (module constant,
    §5c class), fail-safe by construction: a filter miss degrades to the
    status quo — no readout — never to wrong advice. Missing API key or a
    feed failure → the block reports itself unavailable WITH the reason;
    one bad ticker fetch degrades that one name, never the lens or the scan
    (the per-name isolation posture every lens carries).

15. **The price-level sweep (FW-7.15, B-025)** — **house process, no edge claim:
    written price levels are machine-swept from the `price-levels` memory fact.**
    Two misses in one failure family forced this: a short option's 1.5x
    loss trigger fired intraday and sat unraised in a note until the next day
    (QF-016 closed that rule), and a written invalidation (a daily-close
    level) fired on FIVE closes, unnoticed for days —
    zero cost only because the name whipsawed back up. Written levels lived in prose
    facts nothing machine-reads. `run_scan` now parses the fact
    (`screener.parse_price_levels`) and evaluates **every daily close since each
    level's `set` date** — never the latest close only, which would have read
    a name since recovered above its level as NOT FIRED and reproduced the exact miss. **A fired level is a
    REASSESSMENT PROMPT, never an entry/exit order** (advice-only guardrail);
    `kind=manual` levels (delta/TV/RSI expressions) are listed for visibility
    with an "unswept — check by hand" reminder and never evaluated. Missing
    closes for a listed symbol → `unevaluable` with the reason, never silence.

16. **Index-ETF condor / vertical spread lens (FW-7.16, B-034 — closes the G-027
    recurrence)** — **a VIEW, not a rule: no new gate, no sizing change, no
    re-ranking, no expected-edge claim.** The four single-leg lenses could not show
    a spread — spread requests recurred across the usage log (BACKLOG G-027 recurrence note), every one was hand-assembled off
    the read-out and the Level-3 defined-risk sleeve sat empty for weeks. `run_scan` now returns `spread_lens`: for each **index ETF** the
    user lists in the `spread-lens-params` fact (`index_etfs`, e.g. SPY/QQQ/IWM —
    `basis: index_etf`) and for each `csp_lens` entry already marked `spreads_only`
    or `cap_blocked` (`basis: single_name_extrapolation` — exactly the two places
    FW-7.8 already says "spreads only"), it emits an iron condor and its two
    vertical halves as STRUCTURE + strikes + DTE. Names that are neither are absent;
    that filter is the lens. **The constants are Cboe CNDR's and nothing else
    (RESEARCH §4s ST-1, 3-0, high):** short strikes at the listed put and call whose
    |delta| is closest to **0.20**, protective wings closest to **0.05**, the listed
    expiry whose calendar DTE is closest to **30** (closest LISTED expiry, weeklies
    included — the implementation's reading of CNDR's monthly cycle; an engineering
    choice, not evidence), held to expiration with no
    adjustment — the only condor constants with benchmark backing; a 16Δ short, a
    45-DTE entry or an IV-rank entry gate would be author-guessed (ST-1) and are
    absent. Strikes are picked by delta ONCE and the actual deltas reported; **there
    is no widen-or-shift-until-the-cap-passes search** (the G-036 gate-integrity
    rule) — a max loss over the user's `max_loss_usd` is shown `cap_blocked` with the
    arithmetic, never hidden and never re-searched. **The credit is an ESTIMATE,
    never a quote:** BSM at each contract's own IV (calendar-day T), short minus
    long, labelled `bsm_at_contract_iv` — this plan has no bid/ask, and the only
    quantified cost evidence says spreads are widest exactly where the wings sit
    (ST-4, ST-11); the final check is her platform quote. P(ITM) at the short
    strikes is N(±d2), never delta (§4e). The verticals are labelled `directional`:
    a single vertical is one half of the condor and §4s has no direct evidence for
    it. Management ships as two labelled lines — hold to expiration (backed, ST-1)
    and RISK-LEVELS' 50–60%-of-credit / short-strike-touched exit (house
    convention, NOT evidence-backed, ST-10). **Every surviving §4s figure is
    SPX/QQQ-level and gross of costs** (ST-3): index membership is the evidence's
    home; single-name entries carry a `basis_note` saying they are extrapolation.
    The defined-risk floor does not remove the tail (ST-5). ETF contexts fetched for
    the lens feed the lens only — `ranked`, `csp_lens`, `leap_lens`,
    `overwrite_lens`, `crash_speed` and `technical` are byte-identical with and
    without it (test-enforced). ETFs read `event_status: n/a` (no earnings;
    index-level macro events are not checked); single names keep FW-7.11's dated
    stamps. The lens FINDS candidates: the Level-3 caps (your per-trade and per-week max-loss caps,
    3 open — RISK-LEVELS) cut in the advise path and every pursued structure runs
    the full Workflow 2 gates; advice only, never an order. Calendars stay parked
    with no constants (G-037, ST-9); collars fold into the FW-5.5 posture
    conversation (G-038, ST-7/ST-8); naked delta-neutral structures stay out below
    L5 (RISK-LEVELS; ST-5 — the wrap changes per-trade max loss by construction,
    not the tail).

    **Cap-fitted wing (v2.13, 2026-09-07 — an OWNER SIZING RULE, not evidence).**
    Live runs the day the lens shipped showed every CNDR-delta structure on
    SPY/QQQ/IWM `cap_blocked` at her Level-3 `max_loss_usd` (0.05Δ wings sat 11–58 points from the short — a max loss several times the cap on file). The
    lens now also emits `cap_fitted` BESIDE the CNDR pick: per side, the 0.20Δ
    short strike is held EXACTLY as picked, and the protective long is the WIDEST
    listed, eligible contract between that short and the CNDR 0.05Δ wing whose
    estimated max loss (width × 100 − BSM credit × 100, the same estimate path)
    is ≤ her `max_loss_usd` — sizing to her recorded rule, the `csp_lens` `cap_usd`
    precedent, never a gate search: the short, the DTE and the evidence-backed
    structure do not move, only the width is sized, and nothing wider than the
    CNDR wing is ever considered. If even the adjacent strike exceeds the cap the
    side reads unavailable with that arithmetic; the cap-fitted condor exists only
    when both sides fit (its own max loss and cap fit are shown), and with no rate
    the block reads unavailable under the B-005 note because no credit — hence no
    fit — can be estimated. Every cap-fitted structure carries `basis:
    cap_fitted_sizing` and a note saying so out loud: RESEARCH §4s has NO
    cap-fitted or narrow-wing result; a narrower wing collects less credit for the
    same short-strike risk, and everything beyond the long is uncovered by
    construction (ST-5 — the floor never removes the tail). The CNDR `condor` /
    `verticals` blocks are value-identical (golden test) with and without the variant
    (test-enforced): the read-out reports both and says which one is the evidence
    and which one is her sizing. No new constant — the only number the variant
    reads is her `max_loss_usd` (RISK-LEVELS Level-3).

*§1.2 rationale — REVISED 2026-08-02 (RESEARCH §4m supersedes the SCR-9 framing):* the
earlier note here said the gate "knowingly forgoes on-average-positive seller EV" because
earnings-jump IV is systematically overpriced. **The single-name evidence does not support
that forfeit:** pre-earnings IV is well-calibrated to the realized gap (J. Risk 2025, 3-0)
and unconditional single-name straddle selling is unprofitable net of costs (Liu et al.
2023, 3-0). The gate is a risk control that costs approximately nothing in forgone edge on
liquid large-cap single names while avoiding the ~5% combined gap tail — nearly free, and
still not an EV improvement. Say THAT.

## 8. Book-level risk (portfolio state)  → `scripts/bookrisk.py`

**Everything in §1–§7 judges a TRADE. This section judges the BOOK.** Added
2026-07-28 (B-008) after a session in which several short-put positions moved against
her simultaneously — because they were functionally one trade — while every
per-name cap read compliant. The engine had no way to see that.

**No constant in this section is research-derived.** Every cap, trigger and cluster
map is a *user parameter* read from memory. Where a parameter is unset the check
REPORTS and returns `None`; `None` means "not set", never "passed". `bookrisk.py`
therefore adds nothing to `UPDATING.md`'s provenance map. All checks WARN; none block.

- **Roll-path feasibility at entry (FW-8.1).** Before opening a short option, ask
  where it could be rolled *to*. An expiry is clean iff the known event falls
  strictly after it (same-day is not clean — an AMC print lands after the close).
  When no later expiry is clean, the position is a **one-way door**: it can be
  closed or accepted, never repaired. That is a sizing and strike input, not a
  reject. An **unconfirmed** event date returns `None`, never "clean" (FW-1.2).
  *Evidence:* a short put was opened with no roll target — every listed
  expiry after it sat past the next earnings print. Knowable at entry; only discovered days later.

- **Assignment-cash capacity (FW-8.2).** Defined *risk* is not defined *cash need*.
  A vertical's short leg can assign while the long leg expires worthless, so
  obligation is measured **gross**, not net. Grouped by expiration, and the headline
  is the **worst single expiry** — summing across expiries invents a delivery day
  that cannot happen. *Evidence:* a narrow put spread measured with potential delivery
  worth more than twice the buying power on hand.

- **Loss-side review protocol (FW-8.3).** The mirror of the capture bands. Exits
  were documented only for winners; every loss decision was improvised, which is
  how one position ran to a large loss with no line to cross. The line is expressed in HER
  convention: **MARK as a multiple of credit received** (fires when mark ≥
  trigger × credit — "1.5x = mark 7.50" on a 5.00 credit), matching the QF-016
  sweep and every written line in her position notes; the trigger multiple is
  **hers**. (QF-030 2026-09-02: an earlier reading of this section as
  loss-over-credit made `loss_side_review` report "inside the band" on positions
  whose written lines had fired.) On a breach the three paths
  (close / accept / roll-per-FW-8.1) get costed in writing before any action.

- **Correlated-cluster exposure (FW-8.4).** Per-name caps can all pass while one
  factor carries the whole book. Clusters are **her** map — correlation groupings
  are a judgment about her holdings, not something the engine should author.
  Symbols outside the map are returned visibly; an unmapped name is an ASK, never
  a zero. **State the basis.** Three different bases exist in this system and must
  never be conflated: `portfolio.summarize_portfolio` = underlying *notional*;
  `bookrisk.short_put_assignment_notional` = worst-case *delivery obligation*; the
  broker's own figure = capital *actually held*. Measured on one day, the same book
  read roughly 6 : 2.5 : 1 on those three bases. A cap is meaningless until the
  basis is named.

- **Book stress (FW-8.5).** One number for "what does a shock to this cluster do
  to me". **First-order (delta) only** — it ignores gamma and vega and therefore
  understates large moves in both directions; say so whenever it is quoted.
  Positions with no stored delta are skipped **with a reason**, never assigned a
  guessed one.

- **Bear sleeve (FW-8.6) — sleeve accounting only; entry rules are OPEN.** A bear
  position is short delta and *not* an overwrite against something held (an
  overwrite is FW-5.5 management, not a directional position). Max loss is measured
  conservatively: a put debit spread bounds at width × 100 when the net debit is
  not stored; a lone long put uses its cost basis or reports unknown; an uncovered
  short call is **undefined risk** and flagged hard, because a sizing cap cannot
  express an unbounded loss. Cover is counted contract by contract under one
  `broker` label (the store's unit of account) — one round lot of shares, or one long call expiring on or after it, per
  short call (2026-11-24; it was symbol-level before). Caps are hers: the total
  cap bounds the sleeve, the single cap bounds each position, and a cap with no
  account value to measure against reads unevaluable, never passed (undefined
  risk still reads failed — no account value is needed to know that).
  > **The sleeve's ENTRY rules — which structures, what delta, what DTE, which
  > names, what regime trigger — are deliberately NOT specified here.** There is no
  > evidence base for them, and this framework does not carry constants it cannot
  > source. FW-8.6 is accounting and guardrails only: it can tell her what a bear
  > position costs her and whether it fits, but it must not tell her which one to open.

  **Research settled 2026-07-28** (`research/2026-07-28-bear-sleeve-entry-rules.md`,
  42 claims / 3 adversarial verifiers each / 27 confirmed / 15 killed). Two findings
  bind on this framework:

  - **The sleeve has no demonstrated edge, and its expected return IS its transaction
    cost** (~8% of capital at risk per round trip). **Turnover — not structure or
    strike — is the decisive variable**, so the turnover budget (`book-risk-params`,
    counted at the closing leg) is the sleeve's most important parameter. Never
    describe the sleeve as expected-value-positive; it is a capped behavioural expense.
  - **Entry rules remain UNRESOLVED and must be stated as such:** structure, delta,
    DTE, entry trigger, take-off rule. What *is* evidence-backed is entirely
    exclusionary: no put ratios, no collars, no far-OTM, no stop on a defined-risk
    position, and no importing the income side's capture band.

  **FW-8.6a — the IVP floors are a SELLING gate and must never be inverted into a
  buying gate.** `_IVP_FLOOR_DEFAULT=50` / `_IVP_FLOOR_SEMIS=66` (§7) say when premium
  is rich enough to *sell*. Nothing supports reading "IV is high" as a reason to prefer
  a credit structure or to stay out of a bought one — that folklore was killed 3-0, and
  the one quantitative study behind "buying into rich vol is worse" was killed 0-3 as a
  delta-hedged *index* result that strips out the directional payoff.

  > **Resolved 2026-07-28 (superseding the first note here, which was wrong).**
  > HLD-4 does **not** rest on the killed study — its sources are index benchmarks
  > (SET50, BXM vs PPUT, Foltice). The real defect was different and larger: HLD-4
  > applied *index* evidence to *single names*, against this framework's own transfer
  > rule. FW-5.5's ordering is now relabelled a **house convention** (§5) and the two
  > killed rationales are barred from supporting it.

---

**Honesty (strengthened in v2, CL-5 REFUTED).** The strongest evidence is
**index-based** (Cboe BXM/BXY/BXMD, S&P DJI, AQR) — and it does **not transfer** to
single-name tech. The index variance-risk premium is a *correlation-risk* premium
from institutional index hedging; at the single-stock level that premium is "often
zero or even positive" (Carr & Wu 2009) — a **category difference, not a magnitude
gradient**. Citing BXM/AQR to justify a single-name semis constant is a category
error. So: no constant is transferred from the index benchmarks; any write needs
**per-ticker, per-regime validation**, earnings clearance (§1.2), and jump-risk-aware
sizing. The VRP edge is also weaker post-2010 across the board — be selective, not
mechanical. This advisor advises; it never places trades.
